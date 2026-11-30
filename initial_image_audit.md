# Initial-image audit

The archived initial-image audit used gpt-6-astra and gpt-6.2-sol in recorded OpenAI Codex interactive evaluation sessions. It inspected only the original image, question, initial reports, benchmark annotations, and the fixed parser and geometry rules. Review outcomes were linked to the labels after the audit. The frozen label SHA-256 was `7fbdc6a8b5dd32d0dd7d211c3b57032c6f960bbab0f0579e52ae85ac8e656665`.

The deterministic screen inspected all 128 initial pairs for answer agreement with failed mutual box coverage at IoU > 0.4, incorrect or unparsed answers, lack of recognized agreement, or grounding anomalies. Original images were inspected for all 65 required pairs. Cases outside that set carry an explicit unreviewed state.

Evaluate the reports separately for visible answer support, the validity of the claimed details and cited boxes, and sufficiency for the question. Affirmative existence requires at least one matching object. Relative size, material, and shape questions also require the reference object. For absence, inspect the scope required by the question and rule out all matching candidates. For exact counts, check the complete matching set. For conjunctions, check every required clause. CLEVR projected centers identify objects, and GQA scene-graph omissions do not establish visual absence.

Classify a pair as a sufficient alternative when both answers match the benchmark, both reports provide valid and independently sufficient support, and the evidence sets either contain distinct valid witnesses or differ by an additional valid witness. Tag unsupported details and ambiguous evidence separately. Use the original-image audit fields in `evidence_audit.json` for the recorded decisions and justifications.

Run `python verify_primary.py` after extracting `reproduction.zip` to reconstruct the screening and audit counts from the archived decisions. The prompt archive includes the scripted blind report ratings and paired image checks. The initial-image audit followed these criteria in recorded interactive VQA evaluation sessions.

A scripted re-audit assessed the same 65 screened images and reports in a non-interactive batch of isolated Codex CLI requests with gpt-6.2-sol and low reasoning effort. It used the benchmark annotations and excluded downstream review results. The exact rubric, request manifest hash, usage, and case decisions are in [scripted_initial_audit.json](scripted_initial_audit.json). Recompute the comparison against the archived audit with `python replay_review_diagnostics.py`.
