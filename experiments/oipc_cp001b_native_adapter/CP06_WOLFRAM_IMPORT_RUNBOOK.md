# CP-OIPC-001B-06 — local Wolfram import verification runbook

Status: prepared, NOT EXECUTED. This is a local operator procedure; no Wolfram runtime is invoked by GitHub Actions in CP05.

## Preconditions
- Checkout the MCOS CP05 branch containing this runbook and script.
- Confirm the CP04 corpus Git blob is `04fe8c46d9088e105d829bf33b51f3be8024eb2f`.
- Use Wolfram Language 15.0.1 for comparable execution; record the exact version string.
- Run from a local checkout. Do not substitute mirrored literals for a filesystem Import.

## Procedure
1. Save `wolfram_local_import.wls` beside the corpus, or pass the absolute path to the corpus.
2. Execute:
   `wolframscript -file wolfram_local_import.wls /absolute/path/to/corpus.json /absolute/path/to/cp06-import-receipt.json`
3. Preserve stdout, stderr, exit code, Wolfram version, exact source commit, corpus path, and receipt.
4. The script verifies the Git blob SHA-1, RawJSON import, schema version, campaign ID, required top-level fields, case collection types, case-entry objects, non-empty unique test IDs, and exact case counts (14 name / 10 factorial).
5. Accept only a zero exit code and receipt with `status=PASS`, `import_mode=RawJSON`, exact `corpus_git_blob_sha`, `schema_version=1.0.0`, `campaign_id=CP-OIPC-001B-MATH-ADVERSARIAL-03`, counts 14/10, `unique_case_ids=true`, UTC timestamp, and recorded Wolfram version.
6. If import, hash, schema, identity, uniqueness, count, or runtime execution differs, preserve the failure receipt and do not promote.

## Acceptance boundary
This confirms local file import and corpus structural access only. It does not establish full Unicode conformance, ANSCo–MCOS runtime connectivity, production readiness, or formal proof. CP06 remains separate from CP05.
