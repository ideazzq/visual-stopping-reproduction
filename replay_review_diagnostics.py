"""Replay conditional stopping and describe agreement at the image level."""
from collections import Counter, defaultdict
import argparse
import json
from pathlib import Path
from zipfile import ZipFile


def standardized_trigger_rates(records, weights):
    policies = "claim_compatibility", "eagle_spatial_claim"
    sampled = Counter()
    triggered = Counter()
    for row in records["confirmation"]:
        key = row["dataset"], row["stratum"]
        sampled[key] += 1
        decisions = row["decisions"]
        extra_review = decisions[policies[1]]["continue"] and not decisions[policies[0]]["continue"]
        triggered[key] += int(extra_review)

    archived = Counter((row["dataset"], row["stratum"]) for row in records["spatial_only"])
    if triggered != archived:
        raise ValueError("Additional reviews differ from the archived queue.")
    estimates = {}
    expected_strata = {(dataset, stratum) for dataset, strata in weights.items() for stratum in strata}
    if expected_strata != sampled.keys():
        raise ValueError("Weighting and confirmation strata differ.")
    for dataset, strata in weights.items():
        if any(type(count) is not int or count <= 0 for count in strata.values()):
            raise ValueError(f"Nonpositive or invalid question count for {dataset}.")
        total = sum(strata.values())
        stratum_rates = {name: triggered[dataset, name] / sampled[dataset, name] for name in strata}
        estimates[dataset] = {
            "eligible_validation_questions": total,
            "balanced_rate": sum(triggered[dataset, name] for name in strata)
            / sum(sampled[dataset, name] for name in strata),
            "stratum_rates": stratum_rates,
            "standardized_rate": sum(count * stratum_rates[name] for name, count in strata.items()) / total,
        }
    return estimates


def evaluate_qwen8(case_sets, controls_path):
    conditions = ("same", "alternative", "omitted_witness")
    choices = {}
    for row in json.loads(controls_path.read_text(encoding="utf-8"))["records"]:
        key = row["dataset"], str(row["question_id"]), row["condition"]
        if key in choices or type(row["stop"]) is not bool:
            raise ValueError("Duplicate or missing 8B stop judgment.")
        choices[key] = row["stop"]
    if choices.keys() != {(ds, qid, name) for ds, qid in case_sets for name in conditions}:
        raise ValueError("8B judgments must match the full archived controlled set.")
    original = dict.fromkeys((*conditions, "paired"), 0)
    conditional = original.copy()
    for (ds, qid), scenarios in case_sets.items():
        stops = {name: choices[ds, qid, name] for name in conditions}
        replay = {
            name: row["only_claim"] and (row["geometry_and_claim"] or stops[name])
            for name, row in scenarios.items()
        }
        for counts, decisions in ((original, stops), (conditional, replay)):
            for name in conditions:
                counts[name] += int(decisions[name])
            counts["paired"] += int(decisions["alternative"] and not decisions["omitted_witness"])
    return original, conditional


def assess_scripted_review(review, both_answers_correct):
    if not both_answers_correct:
        return "other"
    dimensions = {
        "answer_visual_status": ("supported", "contradicted"),
        "evidence_validity": ("valid", "invalid"),
        "support_sufficiency": ("sufficient", "insufficient"),
    }
    states = [
        (report[key], positive, defect)
        for report in review["reports"] for key, (positive, defect) in dimensions.items()
    ]
    if len(states) != 6 or any(value not in (positive, defect, "uncertain") for value, positive, defect in states):
        raise ValueError("Invalid report in the scripted audit.")
    if any(value == defect for value, _, defect in states):
        return "other"
    relation = review["support_relation"]
    if any(value == "uncertain" for value, _, _ in states) or relation == "uncertain":
        return "uncertain"
    if relation in ("distinct_witness", "sufficient_set_containment"):
        return "alternative"
    if relation in ("shared_support", "overlap_granularity", "other"):
        return "other"
    raise ValueError("Invalid evidence relation in the scripted audit.")


def summarize_scripted_audit(bundle, records, audit_path):
    def key(row):
        return row["dataset"], str(row["question_id"])

    archive_rows = json.loads(bundle.read("evidence_audit.json"))["primary_reports"]
    archive = {key(row): row for row in archive_rows if row["original_image_screening"]["review_required"]}
    traces = {key(row): row for row in json.loads(bundle.read("primary_traces.json"))["case_traces"]}
    spatial = {key(row) for row in records["spatial_only"]}
    scripted = json.loads(audit_path.read_text(encoding="utf-8"))["records"]
    scripted_keys = {key(row) for row in scripted}
    if len(scripted_keys) != len(scripted) or scripted_keys != archive.keys() or not spatial <= scripted_keys:
        raise ValueError("Scripted audit cases must match the entire frozen initial-image screen.")
    support = {}
    for row in scripted:
        item = key(row)
        original = archive[item]
        trace = traces[item]
        correct = trace["initial_answers"] == [trace["native_answer"]] * 2
        if row["image_sha256"] != original["image_sha256"] or row["both_initial_answers_correct"] != correct:
            raise ValueError("Scripted audit references differ from the frozen original audit.")
        support[item] = (original["original_image_audit"]["confirmed_alternative_support"],
                         assess_scripted_review(row["assessment"], correct))

    result = {}
    for group, keys in (("screened", scripted_keys), ("added_reviews", spatial)):
        pairs = [support[item] for item in keys]
        result[group] = {
            "pairs": len(pairs),
            "archived_alternatives": sum(original is True for original, _ in pairs),
            "scripted_alternatives": sum(label == "alternative" for _, label in pairs),
            "both_certified_alternatives": sum(original is True and label == "alternative" for original, label in pairs),
            "scripted_uncertain": sum(label == "uncertain" for _, label in pairs),
        }
    return result


def analyze(archive, weights_path=None, controls_path=None, audit_path=None):
    with ZipFile(archive) as bundle:
        records = json.loads(bundle.read("records.json"))
    case_sets = defaultdict(dict)
    for row in records["controlled_messages"]:
        key = row["dataset"], str(row["question_id"])
        case_sets[key][row["condition"]] = row

    comparisons = {}
    for judge in ("image_audit", "qwen_image_audit"):
        groups = {"same": 0, "alternative": 0, "omitted_witness": 0, "paired": 0}
        def stop(row):
            return row["only_claim"] and (row["geometry_and_claim"] or row[judge])
        for scenarios in case_sets.values():
            decisions = {name: stop(row) for name, row in scenarios.items()}
            for name, decision in decisions.items():
                groups[name] += int(decision)
            groups["paired"] += int(decisions["alternative"] and not decisions["omitted_witness"])
        comparisons[judge] = groups

    cohort = records["confirmation"]
    methods = "claim_compatibility", "eagle_spatial_claim"
    discordances = sum(
        row["decisions"][methods[0]]["final_answer"] != row["decisions"][methods[1]]["final_answer"]
        for row in cohort
    )
    assert discordances == 0
    n = len(cohort)
    result = {
        "conditional_paired": comparisons,
        "controlled_images": len(case_sets),
        "natural_conditional_replay": records["secondary_archived_summaries"]["conditional_review_replay"],
        "primary_images": n,
        "paired_outcome_disagreements": discordances,
        "outcome_resolution_percentage_points": 100 / n,
        "independent_draw_disagreement_upper_95_percent": (1 - 0.05 ** (1 / n)) * 100,
    }
    if weights_path is not None:
        weights = json.loads(weights_path.read_text(encoding="utf-8"))["question_counts"]
        result["validation_question_standardization"] = standardized_trigger_rates(records, weights)
    if controls_path is not None:
        original, conditional = evaluate_qwen8(case_sets, controls_path)
        result["qwen8_original_image"] = original
        result["conditional_paired"]["qwen8_image_audit"] = conditional
    if audit_path is not None:
        with ZipFile(archive) as bundle:
            result["scripted_initial_audit"] = summarize_scripted_audit(bundle, records, audit_path)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, default=Path(__file__).with_name("reproduction.zip"))
    local_counts = Path(__file__).with_name("validation_stratum_counts.json")
    parser.add_argument("--stratum-counts", type=Path, default=local_counts if local_counts.is_file() else None)
    local_controls = Path(__file__).with_name("qwen8_controls.json")
    parser.add_argument("--qwen8-controls", type=Path, default=local_controls if local_controls.is_file() else None)
    local_audit = Path(__file__).with_name("scripted_initial_audit.json")
    parser.add_argument("--scripted-audit", type=Path, default=local_audit if local_audit.is_file() else None)
    args = parser.parse_args()
    print(json.dumps(analyze(args.archive, args.stratum_counts, args.qwen8_controls, args.scripted_audit), indent=2))


if __name__ == "__main__":
    main()
