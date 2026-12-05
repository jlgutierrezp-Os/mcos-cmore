# CP-OIPC-001B — local verification runbook

Status: CP07B portable verifier implemented; CP06 native Wolfram procedure retained separately.

## A. Portable local verification (no Wolframscript)

Requirements: Python 3.10+ and Git for source provenance. No third-party Python packages, Wolfram installation, shell script, network connection or credentials are required.

From the MCOS repository root:

\`\`\`bash
python experiments/oipc_cp001b_native_adapter/verify_cp06_portable.py \
  experiments/oipc_cp001b_math_adversarial/corpus.json \
  --receipt cp-oipc-001b-07b-portable-receipt.json
\`\`\`

The command verifies:
- exact Git blob SHA-1 of the pinned CP04 corpus;
- strict UTF-8 and JSON parsing, including duplicate JSON member rejection;
- schema/campaign identity, policy, limits, case counts and unique IDs;
- all 14 bounded text cases and 10 exact-factorial cases;
- SHA-256 of exact base-10 factorial results;
- source commit and working-tree state when Git is available.

A successful portable run returns \`PASS_WITH_LIMITATIONS\`. It is independent of Wolfram and sufficient evidence for the portable structural/reference tier. It is not full Unicode 18 conformance: the receipt records the host Unicode database version and explicitly marks the complete Unicode NormalizationTest suite as not executed.

## B. Native Wolfram local import (separate gate)

Requirements: local Wolfram Engine / Mathematica with \`wolframscript\`; target comparison runtime Wolfram Language 15.0.1.

From the MCOS repository root:

\`\`\`bash
wolframscript -file experiments/oipc_cp001b_native_adapter/wolfram_local_import.wls \
  experiments/oipc_cp001b_math_adversarial/corpus.json \
  cp-oipc-001b-06-wolfram-receipt.json
\`\`\`

Preserve stdout, stderr, exit code, exact Wolfram version, source commit and receipt. Accept only exit code zero and receipt \`status=PASS\`, with exact corpus pin, schema/campaign identity, counts 14/10 and unique IDs.

The portable verifier does not close this native Wolfram gate. Conversely, the Wolfram gate is not required to run the portable verifier.

## C. Acceptance boundaries

- Portable tier: may pass without Wolfram.
- Native Wolfram tier: remains \`NOT_EXECUTED\` until the local command above is actually run.
- Full Unicode 18 conformance: not established by finite CP04 examples; requires execution of official Unicode 18.0.0 NormalizationTest data against each claimed normalization implementation.
- Neither tier proves formal mathematics or exactly-once effects across SQLite and JSONL.
- No merge, deployment, registration or runtime activation is authorized by these receipts.
