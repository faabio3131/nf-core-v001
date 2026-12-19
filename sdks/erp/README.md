# NFCore ERP Connector SDK — authoring and certification

This SDK extends the existing universal ERP integration; it is not a second
Bridge API, installation registry, credential store or fiscal rules engine.
All examples are synthetic and do not enable production or provider I/O.

## 1. Generate a candidate

From the repository root with the project development/ERP extras installed:

```sh
python -m kordena_fiscal.integrations.erp_sdk_cli \
  --template contracts/erp/v1/examples/sdk-certification-fixtures.json \
  --source-contract contracts/erp/v1/schemas/erp-facts.schema.json \
  --approved-source-sha256 202fea77013302364d64e80763bdf5ddc094e3598329e5da90f8aeeaaa910f95 \
  --version 1.0 > candidate-v1.json
```

The command writes the exact canonical manifest bytes to stdout and the digest
plus `approval=NOT_GRANTED` to stderr. Exit 2 means rejected. Use a separate
output file for each version. Independently approve the source contract pin;
the example pin is the existing ERP-02 schema at the time of this delivery.
Do not derive trust by simply hashing an unreviewed input and calling it approved.
Repeat with version 2.0 and compare both approved descriptors with
`compare_connector_versions`. A structural PASS is not a runtime certification.

The template's `connector` declares provider, product, exact versions, profile,
source reference and hash, and operations with explicit capability, protocol,
mode, schema direction and record kinds. No URLs, dynamic imports, secrets,
default tax classifications or fiscal decisions belong in a manifest. Only
`canonical_facts_sandbox` / `in_process` operations can execute in this sandbox.
Reference-only provider declarations cannot be converted into executable ones
by this tool; use reviewed sandbox fixture contracts instead.

## 2. Compose against existing authorities

1. Review and pin the generated manifest in the existing
   `ErpConnectorRegistry`. Resolve an active `ErpInstallationSelection` from
   the server's canonical four-axis partition, configuration revision and enabled
   operations. Never construct that authority from a provider's envelope.
2. Resolve facts through `ErpConnectorRuntime.resolve_facts`. Use
   `build_mapping_candidate(runtime, resolved, mapping_id=..., revision=...,
   record_kind=..., rules=...)` with the structural rules in the versioned
   `mapping-fixtures.json` template. Independently approve the resulting digest
   and construct the existing `ErpMappingEngine` using those exact bytes.
   A new version/configuration revision needs a new pin; incomplete or changed
   source fields require review. No default NCM, CFOP, CST or tax amount.
3. Prepare credentials using `ErpCredentialGateway.prepare` in its context
   manager. Use existing S2S authorization, consent, secret binding and
   egress approvals, not a second credential store. The synthetic transport
   does not perform network calls. A protocol version upgrade does not inherit
   the old version's credential or egress grant. Never log credential material.
4. Compose `ErpDurableIngress` and the existing `ErpPullCoordinator`. For an
   in-process test, `FixturePullTransport` accepts an exact resolved operation,
   explicit bounded request-to-page bytes, the synthetic signature verifier and
   clock. Its optional one-time failure set tests retries; it cannot bypass
   the existing signature/contract validation or cursor transaction.
5. Use the opt-in existing HTTP sandbox router with signed mapped packets and
   explicitly approved mapping authority, or push a canonical envelope.
   Validate replay, scope, malformed source and conflict via the existing
   inbox/outbox, then run the review worker. A review receipt is not issuance.
6. When a mirror capability is declared, use the existing `ErpMirrorService`
   and approved archive projection. `FixtureMirrorTransport` simulates only
   the exact result grant and key, confirms the expected digest and can lose
   one acknowledgement. It stores only test digests in memory; no external
   delivery or durable provider behavior is implied.

## 3. Reproduce certification

```sh
ruff check .
mypy
pytest -q tests/contracts/test_erp_sdk.py tests/contracts/test_erp_credentials.py tests/contracts/test_erp_mirror.py
```

Use the existing disposable CI PostgreSQL service (`NFCORE_TEST_POSTGRES_DSN`)
for the real database journeys. Never point that suite at a real customer
database; the preexisting credential tests reset the test schema. The full
CI remains authoritative, not just the focused test command.

The reference tests prove:

- exact candidate bytes, independent contract pin and rejection of malformed
  templates; no automatic approval;
- declarative registration of a new ERP and explicit upgrade, stable business
  identity across versions, stale mapping/version and changed facts rejected;
- actual mapping and inverse, signed pull timeout/retry, HTTP mapped event,
  durable dedupe, conflict, redacted rejection and review worker;
- old credential grants and secret references do not authorize a new version,
  separately provisioned version-two binding/egress/consent, closed credential
  material and revoked consent blocked;
- archive-bound mirror with digest validation and one publish after lost ack;
- real SQLite and PostgreSQL integration, without fiscal execution;
- the existing Bling v3 pin, reference fixture and reference-only mode.
  The current Bling contract explicitly has `provider_xml_import=false`.
  Real Bling adaptation remains ERP-08, not part of this delivery.

No real provider transport, operational homologation, production readiness,
distributed quota or fiscal issuance is certified by these synthetic journeys.
