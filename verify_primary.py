"""Reconstruct the primary stopping decisions from archived parsed model calls."""

from collections import Counter
import json
from pathlib import Path

from frozen_geometry import spatial_alignment


HERE = Path(__file__).resolve().parent


def recognized_pair(answers):
    return len(answers) == 2 and answers[0] is not None and answers[0] == answers[1]


def accept(assessment):
    return (assessment['claims_compatible'] == 'compatible'
            and len(assessment['report_assessments']) == 2
            and all(row == ['accept', 'valid', 'sufficient'] for row in assessment['report_assessments']))


def verify(traces, expected_rows):
    expected = {(row['dataset'], row['question_id']): row for row in expected_rows}
    assert len(expected) == len(traces) == 128
    assert {(row['dataset'], row['question_id']) for row in traces} == set(expected)
    totals = Counter()
    for row in traces:
        case = expected[row['dataset'], row['question_id']]
        agreement = recognized_pair(row['initial_answers'])
        compatible = agreement and row['claim_aligned']
        stop = {
            'answer_agreement': agreement,
            'claim_compatibility': compatible,
            'eagle_spatial_claim': compatible and spatial_alignment(*row['initial_box_sets'], threshold=.4),
            'generic_image_review': agreement and accept(row['generic']),
            'task_sufficiency': agreement and accept(row['task_aware']),
        }
        continued = row['peer_answers']
        assert (continued is not None) == (not all(stop.values()))
        arbitrated = row['arbitration_executed']
        assert arbitrated == (continued is not None and not recognized_pair(continued))
        branch_answer = row['arbitration_answer'] if arbitrated else continued[0] if continued is not None else None
        branch_calls = (2 + int(arbitrated)) if continued is not None else 0
        answers = []
        for policy, stops in stop.items():
            answer = row['initial_answers'][0] if stops else branch_answer
            answers.append(answer)
            cost = 2 + 1 / len(traces) + int(policy != 'answer_agreement') + (0 if stops else branch_calls)
            stored = case['decisions'][policy]
            assert (not stops, cost, answer, answer == row['native_answer']) == (
                stored['continue'], stored['deployment_calls'], stored['final_answer'],
                stored['final_correct']), (row['question_id'], policy)
            totals[policy] += cost
        assert (len(set(answers)) == 1, answers[0] is None) == (case['same_final_answer'], case['unresolved'])
        if stop['claim_compatibility'] and not stop['eagle_spatial_claim']:
            totals['spatial_only_cases'] += 1
            totals['spatial_only_image_calls'] += branch_calls
    return dict(totals)


def verify_original_screening(traces, primary_reports, spatial_only):
    originals = {(row['dataset'], row['question_id']): row for row in primary_reports}
    screened = set()
    for row in traces:
        key = row['dataset'], row['question_id']
        record = originals[key]
        screening = record['original_image_screening']
        agreement = recognized_pair(row['initial_answers'])
        correct = [answer == row['native_answer'] for answer in row['initial_answers']]
        matched = spatial_alignment(*row['initial_box_sets'], threshold=.4)
        conditions = (
            ('recognized_same_answer_spatial_rejection', agreement and not matched),
            ('at_least_one_native_answer_not_correct', not all(correct)),
            ('both_native_answers_wrong', None not in row['initial_answers'] and not any(correct)),
            ('unrecognized_answer', None in row['initial_answers']),
            ('no_recognized_answer_agreement', not agreement),
            ('geometry_anomaly', any(screening['geometry_flags'].values())),
            ('empty_box_set', not all(row['initial_box_sets'])),
        )
        reasons = [name for name, present in conditions if present]
        assert reasons == screening['review_reasons'], key
        assert bool(reasons) == screening['review_required'], key
        assert bool(reasons) == (record['original_image_audit']['review_status'] == 'reviewed'), key
        if reasons:
            screened.add(key)
    continued = {(row['dataset'], str(row['question_id'])) for row in spatial_only}
    assert len(screened) == 65 and len(continued) == 37 and continued <= screened
    return {'initial_pairs': len(traces), 'reviewed_pairs': len(screened),
            'additional_reviews_included': len(continued)}


def verify_audits(audits, spatial_only):
    originals = {(row['dataset'], row['question_id']): row for row in audits['primary_reports']}
    assert len(originals) == 128 and len(spatial_only) == 37
    alternative_pairs = set()
    strata = {}
    for row in spatial_only:
        key = row['dataset'], str(row['question_id'])
        case = originals[key]
        ratings = case['original_image_audit']
        assert row['stratum'] == case['stratum'] and ratings['review_status'] == 'reviewed'
        assert row['confirmed_alternative_support'] == ratings['confirmed_alternative_support']
        if ratings['confirmed_alternative_support']:
            alternative_pairs.add(key)
            category = 'alternative'
        elif any(report['evidence_validity'] == 'invalid' or report['support_sufficiency'] == 'insufficient'
                 for report in ratings['agent_reviews']):
            category = 'issue'
        else:
            category = 'other'
        strata.setdefault(row['stratum'], Counter({'extra': 0, 'alternative': 0, 'issue': 0, 'other': 0}))
        strata[row['stratum']].update(('extra', category))
    initial_rates = {}
    for row in audits['blind_reviewer_transitions']['neutral']['both_agree']:
        key = row['dataset'], str(row['question_id'])
        pair = initial_rates.setdefault(key, {})
        assert row['agent'] not in pair
        pair[row['agent']] = row['transition'].split('_to_')[0]
    blind_pairs = {key for key in alternative_pairs if initial_rates[key] == {'A': 'pass', 'B': 'pass'}}
    source_pairs = {(row['dataset'], str(row['question_id']))
                    for row in audits['original_image_and_annotation_cross_check']
                    if row['different_sufficient_annotated_witness_sets']
                    and row['image_review_pair'] == 'both_sufficient'}
    assert source_pairs <= alternative_pairs
    return {
        'by_question_stratum': {key: dict(totals) for key, totals in strata.items()},
        'original_audit_alternatives': len(alternative_pairs),
        'also_pass_both_blind_models': len(blind_pairs),
        'also_pass_source_and_image_check': len(source_pairs),
        'pass_both_follow_up_checks': len(blind_pairs & source_pairs),
    }


if __name__ == '__main__':
    traces = json.loads((HERE / 'primary_traces.json').read_text(encoding='utf-8'))
    archive = json.loads((HERE / 'records.json').read_text(encoding='utf-8'))
    audits = json.loads((HERE / 'evidence_audit.json').read_text(encoding='utf-8'))
    measures = verify(traces['case_traces'], archive['confirmation'])
    measures['audit_breakdown'] = verify_audits(audits, archive['spatial_only'])
    measures['original_image_screening'] = verify_original_screening(
        traces['case_traces'], audits['primary_reports'], archive['spatial_only'])
    print(json.dumps(measures, indent=2, sort_keys=True))
