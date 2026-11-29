"""Replay the all-box coverage check on archived strict-containment cases.

Run with Python 3. Read reproduction.zip from the script directory by default,
or supply the path to the published archive as the first argument.
"""
import json
import sys
from pathlib import Path
from zipfile import ZipFile


def iou(left, right):
    width = max(0, min(left[2], right[2]) - max(left[0], right[0]))
    height = max(0, min(left[3], right[3]) - max(left[1], right[1]))
    intersection = width * height
    areas = [(box[2] - box[0]) * (box[3] - box[1]) for box in (left, right)]
    return intersection / (sum(areas) - intersection)


def coverage_score(first, second):
    if not first or not second:
        return 0.0
    return min(
        max(iou(box, peer) for peer in peers)
        for boxes, peers in [(first, second), (second, first)]
        for box in boxes
    )


def replay(archive):
    with ZipFile(archive) as bundle:
        audits = json.loads(bundle.read("evidence_audit.json"))
        records = json.loads(bundle.read("records.json"))
    key = lambda row: (row["dataset"], str(row["question_id"]))
    original = {key(row): row["initial_reports"] for row in audits["primary_reports"]}
    recorded_scores = {key(row): row["minimum_best_iou"] for row in records["spatial_only"]}
    corroborated = [
        row for row in audits["original_image_and_annotation_cross_check"]
        if row["different_sufficient_annotated_witness_sets"] and row["image_review_pair"] == "both_sufficient"
    ]
    results = []
    for row in corroborated:
        cases = {report["original_agent_id"]: report["annotation_screen"] for report in row["reports"]}
        witnesses = {agent: set(screen["witnesses"]) for agent, screen in cases.items()}
        if witnesses["A"] < witnesses["B"]:
            larger, smaller = "B", "A"
        elif witnesses["B"] < witnesses["A"]:
            larger, smaller = "A", "B"
        else:
            continue
        reports = original[key(row)]
        boxes = {agent: [item["box"] for item in report["grounding_boxes"]] for agent, report in reports.items()}
        assignments = cases[larger]["assignments"]
        assert len(assignments) == len(boxes[larger])
        extras = witnesses[larger] - witnesses[smaller]
        retained = [box for obj, box in zip(assignments, boxes[larger]) if obj not in extras]
        full_score = coverage_score(boxes[larger], boxes[smaller])
        assert abs(full_score - recorded_scores[key(row)]) < 1e-5
        trimmed_score = coverage_score(retained, boxes[smaller])
        results.append(dict(dataset=row["dataset"], question_id=row["question_id"], extended_report=larger,
                            boxes_removed=len(assignments)-len(retained), original=full_score,
                            extra_boxes_removed=trimmed_score,
                            fail_to_pass=(full_score <= 0.4 < trimmed_score)))
    return dict(corroborated_pairs=len(corroborated), threshold=0.4, strict_containment=results)


if __name__ == "__main__":
    archive = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("reproduction.zip")
    print(json.dumps(replay(archive), indent=2))
