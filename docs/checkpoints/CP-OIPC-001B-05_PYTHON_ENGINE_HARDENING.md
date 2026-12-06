# CP-OIPC-001B-05 — Python engine hardening delta

Status: EXPERIMENTAL IMPLEMENTATION / EXACT-HEAD CI REQUIRED

## Scope

Harden the existing ANSCo producer and MCOS consumer branches in place. Preserve the CP04 contract, corpus, wire schema, request digest vector, and protocol version. No production codec, runtime registration, network transport, merge, release, or deployment is changed.

## Eight implementation findings

| ID | Finding | Implementation |
|---|---|---|
| H01 | Canonical JSON accepted values outside the restricted wire domain | Shared standard-library serializer validates allowed JSON types before serialization. |
| H02 | JSON parsing could lose duplicate object members | Strict byte parser rejects duplicate keys before dictionary construction. |
| H03 | Floating-point, non-finite and unsafe integer values were not uniformly excluded | Parser rejects floats/NaN/Infinity; serializer enforces interoperable safe integers. |
| H04 | Member names and Unicode scalar validity were not explicitly enforced | ASCII-only object member names and rejection of unpaired surrogates. |
| H05 | Request identity checks were incomplete | Validate UUID variant/version, idempotency key bounds and lowercase SHA-256 digest syntax; digest recomputation remains mandatory. |
| H06 | Receipt verification could accept a digest-valid but semantically wrong result | Bind operation, canonical value and deterministic object ID to the original request; verify result digest. |
| H07 | Receipt timestamp validation checked only a trailing Z | Parse ISO-8601 and require UTC offset zero. |
| H08 | SQLite terminal transition could silently update zero rows | finish uses an immediate transaction and requires exactly one IN_PROGRESS row; interrupted claims remain fail-closed and require reconciliation. |

## Preserved invariants

- CP04 contract Git blob: a8d0d3e0fe446fcf09b7e7107e6edb40a2be22aa
- CP04 corpus Git blob: 04fe8c46d9088e105d829bf33b51f3be8024eb2f
- Wire schema Git blob: e39e6495645181de2987c59b66919760ec210d53
- Protocol: cp-oipc-001b-05/1.0.0
- Existing request digest vector: 98447f2c8742f617b18bbad7bc81dc7e004ab5617214f860b29e3b1b1b1c2a14
- 2000! bounded decimal conversion remains local and does not modify Python's global integer-string limit.
- Wolfram is not a runtime dependency.
- No claim of exactly-once effects across SQLite and JSONL.

## Explicit limitations

- Unicode 18 full normalization conformance remains a separate gate; host UCD versions must be recorded and mismatches must not be presented as full conformance.
- Strict wire parsing applies to byte entrypoints. A preconstructed Python dictionary cannot reveal duplicate JSON members already discarded by an upstream parser.
- Cross-process/network transport is not exercised.
- An uncertain SQLite/JSONL boundary remains fail-closed; manual reconciliation is required.

## Acceptance

Accept only exact-head CI success in the declared Python matrix, unchanged pins and digest vector, negative parser tests, receipt semantic tests, and recovery tests. A passing experimental branch is not a production activation or merge authorization.
