# Shared Answers, Different Evidence

Offline reproduction materials for *The Cost of Spatial Consensus in Multi-Agent Visual Question Answering*. The archive contains the recorded reports and stopping decisions, evidence audits, prompt templates, and scripts for reproducing the manuscript tables. The replay uses archived outputs. It runs locally without model access and does not generate new responses.

## Reproduce the results

With Python 3 and NumPy available, run from this directory:

```sh
python verify_primary.py
python reproduce_tables.py --output recomputed.json
python replay_extra_witnesses.py
python replay_review_diagnostics.py
```

`verify_primary.py` reconstructs stopping decisions, policy charges, and the audit by question type. `reproduce_tables.py` recomputes the shared-policy results, controlled paired test, paired bootstrap interval, and mixed-model summary. The 128-image comparison attributes 37 additional reviews and 74 image-bearing calls to box coverage. The 95% paired bootstrap interval for extra calls per image is [0.438, 0.719]. The [archived reproduction guide](REPRODUCTION.md) uses the original order of these tables.

For a case from Figure 1, find CLEVR question `34731` in `evidence_audit.json`. It links the original image identifier to the agents’ initial reports and their recorded follow-up review. The repository contains the archived derived records. Obtain the original images and benchmark annotations from the [official GQA release](https://cs.stanford.edu/people/dorarad/gqa/download.html) and [official CLEVR release](https://cs.stanford.edu/people/jcjohns/clevr/). Source benchmark materials retain their respective attribution and terms.

The extra-witness script uses the object assignments and original boxes in the archive. It selects all four corroborated pairs with strict witness-set containment and reproduces the four changes from fail to pass after removing the extra witness boxes.

The review diagnostics script replays conditional stopping on the 31 controlled images and computes the independent-draw upper bound on paired final-answer disagreement. [Validation question counts](validation_stratum_counts.json) let the same script reweight additional-review rates by the eligible validation stratum counts for CLEVR and GQA separately. The [initial-image audit](initial_image_audit.md) documents the screening and label criteria.

The same script recomputes the [scripted initial-image re-audit](scripted_initial_audit.json) against the 65 archived audit cases. It also reproduces the [Qwen3-VL-8B-Instruct](qwen8_controls.json) row of the controlled paired comparison from all 93 recorded decisions. The 8B record includes the exact prompt and image hash per request, model hashes, and runtime parameters.

The core reproduction files are available together in [reproduction.zip](reproduction.zip).
