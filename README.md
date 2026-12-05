# Formal sciences ontology

A curated RDF ontology spanning mathematics, computer science, logic and statistics. The independently buildable release uses stable Curricula IRIs, accepts reviewed evidence from external vocabularies and records its inference separately.

## Reproduce the release

Use Python 3.12 in a complete checkout. The CLI is run as a module from
that checkout, with dependencies installed from the lockfile. The release
build requires the authoring data trees and does not ship a standalone wheel
or console entry point.

    python -m venv .venv
    . .venv/bin/activate
    pip install -r requirements.lock
    python -m pytest -q
    python -m pipeline.cli build
    git diff --exit-code -- dist

The build and core tests run offline after installation. Use dist/formal-sciences.ttl for the asserted graph and dist/formal-sciences.trig or .nq when provenance, mapping and inference boundaries matter. A SPARQL example is available in docs/cross-domain.rq.

## Contribute and update

    python -m pipeline.cli sources status
    python -m pipeline.cli fetch --source cso
    python -m pipeline.cli ingest --source cso --offline
    python -m pipeline.cli align --source cso --offline
    python -m pipeline.cli audit --source cso --offline

Source documents land under sources/<id>/original and are verified on each access. Store large private snapshots outside Git. PyOxigraph streams a document into a private per-source named graph keyed by its SHA-256. A temporary store is promoted only after a complete parse. Non-RDF adapters extract a declared subset. Candidates are written to .cache/candidates. Move decisions into the review ledger with an evidence statement and rationale, update the canonical Turtle module or alignment and rebuild. The build and validation jobs check technical conformance. Maintainers review the scientific content and approve publication separately.

The scheduled network audit verifies pinned documents and flags newer repository revisions or changed downloads. To adopt a revision, retain the old byte snapshot, fetch the new document separately, verify its license and checksum, change its source manifest in a branch, ingest it and refresh ingestion.json from the successful run. Rerun alignment and audit, then review affected decisions before updating the exports. Source updates never overwrite accepted decisions automatically.

- [Processing scope, licensing and actual ingestion counts](docs/sources.md)
- [v1.0.0-rc.2 readiness](docs/release-candidate-rc2.md)
- [RDF package contract](docs/contract-v1.md)
- [Editorial policy, provenance, predicates and inference](docs/model.md)
- [v0.9.0 semantic audit](docs/semantic-audit-v0.9.md)
- [Canonical identity migrations](docs/canonical-identities.md)
- [v0.8.0 semantic audit](docs/semantic-audit-v0.8.md)
- [v0.7.0 semantic audit](docs/semantic-audit-v0.7.md)
- [v0.6.0 semantic audit](docs/semantic-audit-v0.6.md)
- [Continuation and remaining source work](docs/continuation.md)
- [Native formal-knowledge foundation and pilot](docs/formal-knowledge-foundation.md)

The complementary native Lean pilot is checked independently from the six-file
SKOS release. It preserves source declarations, elaborated types, proof and
definition dependencies, and reviewed concept links without treating formal
declarations as curriculum concepts:

    python -m pipeline.formal check

Re-extraction requires the exact Lean toolchain pin documented in
`formal/sources.json`; normalization from a captured JSONL extraction is
`python -m pipeline.formal build --input PATH`.

For library-wide extraction, corpus generation, and concept navigation, use
`python -m pipeline.formal_library --help`. The commands, measurements, and
source coverage are documented in [the comprehensive corpus report](docs/formal-library-integration.md).
The [Assignment 004 report](docs/semantic-integration-rc4.md) describes cross-system integration and recovery measurements.
The [Assignment 005 report](docs/assignment-005-report.md) records the current qualification evidence. The [development handoff](docs/development-handoff.md) provides the pinned inputs, restoration commands and remaining work.

The daily revision-proposal workflow rotates through fifteen ontology sources and accepts a source ID via manual dispatch. For a local proposal, use a disposable checkout and run `python -m pipeline.refresh SOURCE`. It verifies that the new snapshot parses, generates candidates and opens a draft PR on GitHub when the source bytes change. Sources with reviewed mapping decisions require explicit revision of the affected evidence before rebuilding. GitHub's workflow permission to create pull requests is required for automatic proposals. The read-only weekly audit covers all available sources.

To publish a numbered release after main review, set the intended version in ontology.yaml in the release PR, commit the regenerated dist files, then tag the accepted commit v<version>. The tag workflow checks main ancestry, version consistency and stable status before rebuilding, testing and attaching all six files.

See the [pre-university foundations pass](docs/preuniversity-foundations-pass1.md) for private corpus reconciliation, editorial replay, and the Java compatibility check.
See the [Pass 2 curriculum and formal-evidence handoff](docs/preuniversity-curriculum-pass2.md) for the staging pair and activation procedure.

## Review the source batches

Use `python -m pipeline.cli replay-batch --source opencs` to reproduce a
registered batch from its checksum-pinned original. The same command supports
`stato` and `ontomath-pro`. OntoMathPro uses the pinned ROBOT jar.
Append `--offline` to require local snapshot bytes. The offline release build
checks eligible source namespaces, license scope, ownership and reviewed
module digests without downloading the originals. Source replay also checks
the generated modules and pending queues against the source records.

Use `python -m pipeline.cli stats` for source, domain and relationship
coverage, `python -m pipeline.package_check dist` to verify a package
independently and `python -m pipeline.competency` to run the published
SPARQL queries. Compare two manifests with
`python -m pipeline.quality OLD_MANIFEST NEW_MANIFEST`.

See [external attribution and source notices](NOTICE.md) for the source-specific publication terms. Future release archives attach this notice separately from the six-file RDF package.
