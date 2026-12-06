# CP-OIPC-001B-05 — MCOS native ANSCo adapter

Status: experimental T2 branch / draft PR / non-production.

The adapter consumes the pinned CP04 request contract locally, applies the same bounded text and exact-factorial rules, maps the canonical result into MCOS MathObject, validates and appends it to the existing JSONL store, and records a durable SQLite idempotency receipt.

## Immutable CP04 pins
- Contract Git blob SHA: `a8d0d3e0fe446fcf09b7e7107e6edb40a2be22aa`
- Corpus Git blob SHA: `04fe8c46d9088e105d829bf33b51f3be8024eb2f`
- Unicode NormalizationTest 18.0.0 SHA-256: `25a50d816764b04abfb4a646d3eb2b2a803284c3873d9a06757b94fe4513dde3`

## Mapping
- `normalize_name` -> `MathObject(object_type="Definition", formal_system="ANSCo_CP04_NFC")`
- `factorial_exact` -> `MathObject(object_type="SimulationResult", formal_system="ANSCo_CP04_FACTORIAL")`
- Both retain CP04 hashes, request digest, request ID, operation and idempotency key in metadata.
- MCOS status remains `open`; the adapter does not infer mathematical proof or verification from successful transport.\n\nThe raw request payload is intentionally not copied into graph metadata: `input_retention=digest_only` records this policy. The canonical value, request digest, request ID, idempotency key and CP04 pins are retained. This is a documented canonicalization boundary, not a lossless raw-input archive.

## Replay and uncertainty
Same key + same canonical request digest returns REPLAY and does not append another JSONL node. Same key + different digest raises IDEMPOTENCY_KEY_CONFLICT. IN_PROGRESS/UNCERTAIN requires explicit reconciliation. No exactly-once distributed effect is claimed: SQLite and JSONL are separate persistence systems.

## Non-activation
The adapter is a directly callable experimental Python module only. No API route, CLI command, MCP server, network listener, automatic ingestion hook, production registration or runtime activation is added.
