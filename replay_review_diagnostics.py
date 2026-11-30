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


def analyze(archive, weights_path=None):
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
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, default=Path(__file__).with_name("reproduction.zip"))
    local_counts = Path(__file__).with_name("validation_stratum_counts.json")
    parser.add_argument("--stratum-counts", type=Path, default=local_counts if local_counts.is_file() else None)
    args = parser.parse_args()
    print(json.dumps(analyze(args.archive, args.stratum_counts), indent=2))


if __name__ == "__main__":
    main()
