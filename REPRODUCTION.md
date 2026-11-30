# Offline reproduction of the visual collaboration study

The archive contains the parsed primary calls, the prompts, and the per-image decisions used in the manuscript tables and mixed-model replication. Source SHA-256 digests identify the underlying workspace artifacts.

## Run

Reconstruct the stopping decisions, answers, call charges, original-image screening, and Table III with Python 3:

```text
python verify_primary.py
```

Recompute Tables I and II, the paired interval, and the replication summaries with NumPy installed:

```text
python reproduce_tables.py --output recomputed.json
```

The table replay was verified with NumPy 2.5.2. The output should match `replay_summary.json`. Table I uses one native question per image in a fixed 128-image mixture. Each policy is charged one batched routing call, both initial reports, its own check if applicable, and the recorded resolver calls for the images it continues. The 74 spatial-only image calls are the observed peer checks on the 37 images continued after adding the spatial condition. The 95% interval uses 10,000 paired resamples stratified by source and question type. Table II joins decisions across three controlled messages per original image. The mixed-model check uses 128 separate originals and reports initial continuation decisions.

When rebuilding from a frozen workspace with `--archive-root`, the source annotation audit summary can be read from `local_validation_v1/source_annotation_audit/RESULT.json`. Earlier archive layouts are resolved from the recorded source digest.

## Files

| File | Contents |
|---|---|
| `prompts.json` | Verbatim system prompts or user-side templates for 11 recorded stages, expected input fields, focus instructions, model identifiers, and image-attachment counts. |
| `primary_traces.json` | The original-pixel box sets, normalized answers, model gate ratings, and resolver branches needed for replay. A null arbitration answer with an executed branch records an unresolved model answer. |
| `evidence_audit.json` | Questions, strata, original-image identifiers and hashes, screening reasons, initial and resolver reports, original-image audit labels, blind model-based evidence ratings, and conservative annotation matches. CLEVR question 135857 includes the absence-case rationale, native program, and three scene objects. |
| `frozen_geometry.py` | Frozen bidirectional box-coverage implementation. |
| `records.json` | Source/question/image identifiers, archived policy decisions and charges, controlled-message decisions, replication decisions, the eight source-corroborated witness pairs, and supporting summaries. |
| `verify_primary.py` and `reproduce_tables.py` | Offline verification entry points. |

## Dataset and archive access

Download the original data from the [GQA release](https://cs.stanford.edu/people/dorarad/gqa/download.html) and the [CLEVR release](https://cs.stanford.edu/people/jcjohns/clevr/). Dataset and question identifiers in the decision records identify the corresponding validation questions. The controls are variations of evidence messages for unchanged native questions. The package contains the decisions and supporting numerical summaries.

Recorded OpenAI Codex interactive evaluation sessions used `gpt-6-astra` and `gpt-6.2-sol` for the initial VQA report audit and preserved the audit rationales. The scripted re-audit used isolated, non-interactive Codex CLI requests with `gpt-6.2-sol`. The blinded report ratings use the same two model configurations as those used for initial VQA report generation, through separate requests that hide the agent identity and generation stage. The source check combines deterministic matches to the benchmark objects with a separate interactive `gpt-6.2-sol` evaluation of the free-text claims against the original images. The audit replay reconstructs the three counts and their overlap, as well as the question-type breakdown in Table III.

For the absence case in Table III, locate CLEVR question `135857` in `evidence_audit.json`. The query checks whether another metallic object shares the reference cylinder's color. Report A rules out both non-reference objects by color. Report B identifies the green cube as the only other metallic object and rules it out by color. The cyan cube is rubber. The two sufficient reports therefore differ by inclusion. This example contributes to the original-image audit in Table III. The source-annotation count of eight applies to positive-witness cases.

This package replays the archived parsed results. Fresh inference depends on access to the documented model configurations. In the full study archive, `REPRODUCIBILITY_GUIDE.md` locates original requests, raw responses, frozen protocols, graphics, and the full scorer. `local_validation_v1/LOCAL_VALIDATION_RESULTS.md` indexes the supporting audits and workflow adaptations.
