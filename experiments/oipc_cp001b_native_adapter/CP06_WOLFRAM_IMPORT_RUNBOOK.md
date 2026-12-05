# CP-OIPC-001B-06 — local Wolfram import verification runbook

Status: prepared, NOT EXECUTED. This is a local operator procedure; no Wolfram runtime is invoked by GitHub Actions in CP05.

## Preconditions
- Checkout the exact CP05 ANSCo branch/commit recorded in its draft PR.
- Confirm the CP04 source Git blob is `a8d0d3e0fe446fcf09b7e7107e6edb40a2be22aa`.
- Confirm the CP04 corpus Git blob is `04fe8c46d9088e105d829bf33b51f3be8024eb2f`.
- Use Wolfram Language 15.0.1 for comparable execution; record the exact version string.
- Run from a local checkout. Do not substitute mirrored literals for a filesystem Import.

## Procedure
1. Save `wolfram_local_import.wls` beside the corpus, or pass the absolute path to the corpus.
2. Execute:
   `wolframscript -file wolfram_local_import.wls /absolute/path/to/corpus.json /absolute/path/to/cp06-import-receipt.json`
3. Preserve stdout, stderr, exit code, Wolfram version, exact source commit, corpus path, and receipt.
4. Inspect the receipt. Required fields: status=PASS, import_mode=RawJSON, corpus_git_blob_sha exact, name_case_count=14, factorial_case_count=10, timestamp_utc, wolfram_version.
5. If import, hash, schema, or count differs, status=FAIL; preserve the receipt and do not promote.

## Acceptance boundary
This confirms local file import and corpus structural access only. It does not establish full Unicode conformance, ANSCo–MCOS runtime connectivity, production readiness, or formal proof. CP06 remains separate from CP05.
