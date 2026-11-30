"""Replay conditional stopping and describe agreement at the image level."""
from collections import defaultdict
import argparse
import json
from pathlib import Path
from zipfile import ZipFile


def analyze(archive):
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
    return {
        "conditional_paired": comparisons,
        "controlled_images": len(case_sets),
        "natural_conditional_replay": records["secondary_archived_summaries"]["conditional_review_replay"],
        "primary_images": n,
        "paired_outcome_disagreements": discordances,
        "outcome_resolution_percentage_points": 100 / n,
        "independent_draw_disagreement_upper_95_percent": (1 - 0.05 ** (1 / n)) * 100,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, default=Path(__file__).with_name("reproduction.zip"))
    args = parser.parse_args()
    print(json.dumps(analyze(args.archive), indent=2))


if __name__ == "__main__":
    main()
