"""Recompute the manuscript's two tables and core results from archived decisions."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np


POLICIES = ('answer_agreement', 'claim_compatibility', 'eagle_spatial_claim',
            'generic_image_review', 'task_sufficiency')
CONDITIONS = ('same', 'alternative', 'omitted_witness')
CHECKS = ('only_claim', 'geometry_and_claim', 'image_audit', 'qwen_image_audit')
SOURCE_ANNOTATION_AUDIT = 'local_validation_v1/source_annotation_audit/RESULT.json'
SOURCE_ANNOTATION_AUDIT_SHA256 = 'c1565484ae3bf9175547daa048d5313b9159434f182e6fe2b44b856e323a34cd'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def extract_records(root):
    sources = {}

    def read_source(relative):
        data = (root / relative).read_bytes()
        sources[relative] = hashlib.sha256(data).hexdigest()
        return json.loads(data)

    confirmation = read_source('local_validation_v1/reproduction_20261129/SCORED_CONFIRMATION.json')
    spatial = read_source('confirmation_v1/score_final_v1/SPATIAL_COST_DECOMPOSITION.json')
    controls = read_source('local_validation_v1/CONTROLLED_MESSAGES_RESULT.json')['rows']
    qwen_rows = {}
    for path in sorted((root / 'local_validation_v1/device_controlled_qwen4_v1').glob('*.json')):
        if len(path.stem) != 24 or any(char not in '0123456789abcdef' for char in path.stem):
            continue
        row = read_source(path.relative_to(root).as_posix())
        key = row['dataset'], str(row['question_id']), row['condition']
        assert key not in qwen_rows and type(row['stop']) is bool, key
        qwen_rows[key] = row['stop']
    for row in controls:
        key = row['dataset'], str(row['question_id']), row['condition']
        row['qwen_image_audit'] = qwen_rows.pop(key)
    assert not qwen_rows

    bridge = read_source('local_validation_v1/BRIDGE_QWEN4_V7_WITH_CLAIMS.json')
    main = []
    for row in confirmation['items']:
        archived = row['controllers']
        assert all(archived[policy]['final_available'] for policy in POLICIES)
        answers = [archived[policy]['final_answer'] for policy in POLICIES]
        main.append({
            'dataset': row['dataset'], 'stratum': row['stratum'], 'question_id': row['question_id'],
            'image_id': row['image_id'],
            'same_final_answer': all(answer == answers[0] for answer in answers),
            'unresolved': answers[0] is None,
            'decisions': {policy: {field: archived[policy][field]
                                   for field in ('continue', 'deployment_calls', 'final_answer', 'final_correct')}
                          for policy in POLICIES},
        })
    blind = {}
    for name in ('NEUTRAL', 'DIAGNOSTIC'):
        review = read_source(f'local_validation_v1/{name}_BLIND_RESULT.json')
        blind[name.lower()] = review['billing']['valid']
    joined = read_source('local_validation_v1/MECHANISM_JOIN.json')['coverage']
    concordance = read_source('local_validation_v1/reviewer_concordance_20261129/RESULT.json')
    source_audit = SOURCE_ANNOTATION_AUDIT
    if not (root / source_audit).is_file():
        # Recover the original path from the frozen provenance in older archives.
        provenance = read_json(Path(__file__).with_name('records.json'))['archive_sha256']
        source_audit = next(path for path, digest in provenance.items()
                            if digest == SOURCE_ANNOTATION_AUDIT_SHA256)
    source_check = read_source(source_audit)
    source_cases = [
        {
            'dataset': row['dataset'], 'question_id': row['question_id'],
            'extra_image_calls': row['recorded_extra_calls'],
            'matching_witness_sets': {report['original_agent_id']: report['annotation_screen']['witnesses']
                                      for report in row['reports']},
        }
        for row in source_check['cases']
        if row['different_sufficient_annotated_witness_sets'] and row['image_review_pair'] == 'both_sufficient'
    ]
    assert dict(Counter(row['dataset'] for row in source_cases)) == \
        source_check['source_alternatives_passing_image_review_by_dataset']
    assert sum(row['extra_image_calls'] for row in source_cases) == \
        source_check['recorded_calls_on_source_alternatives_passing_image_review']
    eagle = read_source('local_validation_v1/EAGLE_ONE_ROUND.json')
    paired = read_source('local_validation_v1/EAGLE_ONE_ROUND_PAIRED.json')
    m3 = read_source('m3ace_confirmation_v1/SCORED.json')
    replay = read_source('local_validation_v1/SELECTIVE_REVIEW_SENSITIVITY_V2.json')['pooled']
    return {
        'confirmation': main,
        'spatial_only': spatial['groups']['fixed_balanced_mixture']['case_records'],
        'controlled_messages': controls,
        'mixed_team': bridge['images'],
        'secondary_archived_summaries': {
            'blind_judgments': blind,
            'revision_evidence_joint_summary': joined,
            'initial_evidence_concordance': concordance,
            'source_annotation_crosscheck': {
                'cases': source_cases,
                'counts_by_dataset': source_check['source_alternatives_passing_image_review_by_dataset'],
                'extra_image_calls': source_check['recorded_calls_on_source_alternatives_passing_image_review'],
                'deterministic_screen_controls': source_check['deterministic_screen_controls'],
            },
            'eagle_one_round_correct': eagle['counts']['native_correct'],
            'eagle_one_round_attributed_calls': eagle['total_attributed_calls'],
            'eagle_vs_shared_resolver_correctness_ci': paired['bootstrap_95'],
            'm3_ace_correct_returned': sum(row['selected_and_correct'] for row in m3['items']),
            'm3_ace_actual_calls': m3['actual_experiment_cost']['calls'],
            'conditional_review_replay': replay,
        },
        'archive_sha256': sources,
    }


def summarize(records):
    rows = records['confirmation']
    assert len(rows) == 128 and len({(row['dataset'], row['image_id']) for row in rows}) == 128
    table1 = {}
    for policy in POLICIES:
        decisions = [(row['dataset'], row['decisions'][policy]) for row in rows]
        continued = Counter(dataset for dataset, row in decisions if row['continue'])
        table1[policy] = {
            'continued': {source: continued[source] for source in ('clevr', 'gqa')},
            'attributed_calls': sum(row['deployment_calls'] for _, row in decisions),
            'final_correct': sum(row['final_correct'] for _, row in decisions),
        }

    cases = {(row['dataset'], str(row['question_id'])): row for row in records['spatial_only']}
    triggered = {(row['dataset'], str(row['question_id'])) for row in rows
                 if row['decisions']['eagle_spatial_claim']['continue']
                 and not row['decisions']['claim_compatibility']['continue']}
    assert set(cases) == triggered and len(cases) == len(records['spatial_only'])
    extra_calls = np.array([cases.get((row['dataset'], str(row['question_id'])), {}).get('extra_calls', 0)
                            for row in rows])
    groups = defaultdict(list)
    for index, row in enumerate(rows):
        groups[row['dataset'], row['stratum']].append(index)
    assert len(groups) == 8 and all(len(indices) == 16 for indices in groups.values())
    rng = np.random.default_rng(20261128)
    samples = np.concatenate([rng.choice(indices, size=(10_000, len(indices)))
                              for _, indices in sorted(groups.items())], axis=1)
    means = extra_calls[samples].mean(axis=1)
    sufficient = [row for row in cases.values() if row['confirmed_alternative_support']]

    controls = records['controlled_messages']
    decision_pairs = defaultdict(dict)
    for row in controls:
        key = row['dataset'], str(row['question_id'])
        assert row['condition'] not in decision_pairs[key]
        decision_pairs[key][row['condition']] = row
    assert len(decision_pairs) == 31 and all(set(pair) == set(CONDITIONS) for pair in decision_pairs.values())
    table2 = {}
    for check in CHECKS:
        table2[check] = {condition: sum(pair[condition][check] for pair in decision_pairs.values())
                         for condition in CONDITIONS}
        table2[check]['accept_alternative_and_reject_omission'] = sum(
            pair['alternative'][check] and not pair['omitted_witness'][check]
            for pair in decision_pairs.values())

    bridge = records['mixed_team']
    assert len(bridge) == 128 and len({(row['dataset'], row['question_id']) for row in bridge}) == len(bridge)
    bridge_triggers = Counter(row['dataset'] for row in bridge if row['both_packets_available']
                             and row['recognized_agreement'] and row['claim_aligned'] and not row['spatial_aligned'])
    return {
        'table_1': table1,
        'all_policy_final_answers_same': all(row['same_final_answer'] for row in rows),
        'unresolved_final': sum(row['unresolved'] for row in rows),
        'spatial_only_images': len(cases),
        'spatial_only_image_calls': int(extra_calls.sum()),
        'additional_calls_per_image': float(extra_calls.mean()),
        'bootstrapped_95_percent_interval': np.quantile(means, [0.025, 0.975]).tolist(),
        'verified_sufficient_pairs': len(sufficient),
        'verified_sufficient_pair_calls': sum(row['extra_calls'] for row in sufficient),
        'table_2': table2,
        'mixed_team': {
            'images': len(bridge),
            'paired_grounded_packets': sum(row['both_packets_available'] for row in bridge),
            'recognized_agreements': sum(row['recognized_agreement'] for row in bridge if row['both_packets_available']),
            'spatial_only_triggers': dict(sorted(bridge_triggers.items())),
        },
        'secondary_archived_summaries': records['secondary_archived_summaries'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive-root', type=Path, help='optional workspace directory containing the frozen experiments')
    parser.add_argument('--records', type=Path, default=Path(__file__).with_name('records.json'))
    parser.add_argument('--output', type=Path, help='optional path for recomputed JSON')
    args = parser.parse_args()
    if args.archive_root:
        records = extract_records(args.archive_root)
        write_json(args.records, records)
    else:
        records = read_json(args.records)
    result = summarize(records)
    if args.output:
        write_json(args.output, result)
    else:
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
