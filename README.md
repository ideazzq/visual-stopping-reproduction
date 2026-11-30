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

`verify_primary.py` reconstructs stopping decisions, policy charges, and the Table III audit. `reproduce_tables.py` recomputes Tables I and II, the paired bootstrap interval, and the mixed-model summary. The 128-image comparison attributes 37 additional reviews and 74 image-bearing calls to box coverage. The 95% paired bootstrap interval for extra calls per image is [0.438, 0.719]. See [the reproduction guide](REPRODUCTION.md) for details and limitations.

For a case from Figure 1, find CLEVR question `34731` in `evidence_audit.json`. It links the original image identifier to the agents’ initial reports and their recorded follow-up review. The repository contains the archived derived records. Obtain the original images and benchmark annotations from the [official GQA release](https://cs.stanford.edu/people/dorarad/gqa/download.html) and [official CLEVR release](https://cs.stanford.edu/people/jcjohns/clevr/). Source benchmark materials retain their respective attribution and terms.

The extra-witness script uses the object assignments and original boxes in the archive. It selects all four corroborated pairs with strict witness-set containment and reproduces the four changes from fail to pass after removing the extra witness boxes.

The review diagnostics script replays conditional stopping from the archived decisions on the 31 controlled images and verifies the absence of paired final-answer disagreements in the primary comparison. It also reports the independent-draw upper bound for that comparison.

The core reproduction files are available together in [reproduction.zip](reproduction.zip).
