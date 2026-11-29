# Native formal-knowledge foundation

This document records the repository audit, source assessment, extraction
experiment, data model, and measured limits for Assignment 001. The work is an
initial vertical slice, not a comprehensive formal-library ingestion.

The [Assignment 002 report](formal-library-integration.md) records subsequent
library-wide runs and the updated terminology for compiled theorem observations.

## Repository audit and preserved contract

The implementation was made on branch `feat/formal-sciences` from commit
`c7bb08f54dc2b8909e93e1f1763a551b17eeea2c`. The pre-change canonical release
contained 2,940 SKOS concepts, 13,483 asserted quads, 3,093 inferred quads,
234 alignments, and 19,779 provenance quads, and its validation report
conformed. The existing source pipeline already provided checksum-pinned
acquisition, private source graphs, reviewed mapping ledgers, reproducible RDF
serialization, package checks, competency queries, and CI replay.

The audit also found three narrower formal-evidence mechanisms:

- a Mathlib source archive at revision
  `35f494609c32653bae53eb33f0cf2d899808909a`, with 8,728 modules and 23,864
  local imports staged as source structure;
- a conservative textual Lean header inventory with 230,400 declarations but
  zero elaborated signatures and zero kernel proof dependencies;
- a Lean 4.36.0 kernel probe over two repository-local theorem fixtures.

Those mechanisms remain intact. The six-file `curricula.rdf-release/v1`
contract remains the canonical curriculum release. Native formal declarations
are published as the separate, complementary `curricula.formal-corpus/v1`
profile under `formal/pilot/`. This avoids changing package consumers or
silently treating source declarations as curriculum concepts.

## Source registry and coverage

`formal/candidate-sources.json` records 24 candidates across Lean, Rocq,
Isabelle, Agda, Metamath, Mizar, ACL2, F*, Dafny, HOL4, and foundation-neutral
interchange. Unknown licenses and revisions are written as `unknown` and block
redistribution rather than being inferred. It is a candidate registry, so an
entry marked `discovered` is not verified admission evidence.

`formal/coverage-matrix.json` covers 26 required mathematical and computer
science areas. It records candidate sources, verified evidence available in
this iteration, canonical concept roots already present, imported declaration
proxies, reviewed alignments, gaps, and planned sources. Counts are explicitly
module-slice proxies and may overlap; they are not subject-completeness claims.

The computer-science-first source order is CSLib, Lean Core/Std, and then the
Mathlib revision selected by CSLib. Source pins verified for the experiment
are:

| Owner | Revision | Release or role | License |
| --- | --- | --- | --- |
| Lean Core and Std | `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9` | v4.36.0 | Apache-2.0 |
| CSLib | `22b39634cb3dc80d829683ad1f65c5680b722309` | v4.36.0 | Apache-2.0 |
| CSLib's Mathlib dependency | `fc4f59e577feb1a4956671bc04ac18aaaf8cd842` | v4.36.0 dependency | Apache-2.0 |
| Batteries dependency | `b4b25a3886a16daacaf6615c2eea7170a6e8f458` | dependency | Apache-2.0 |

Exact source metadata and repository URLs are in `formal/sources.json`.

## Extraction experiment

`pipeline/lean/FormalExtract.lean` uses Lean's native `Environment` and module
metadata APIs against compiled modules. For declarations owned by an exact
requested module it emits deterministic JSONL containing:

- declaration kind and qualified name;
- package, module, source revision, universes, and source range when present;
- the kernel-elaborated type and pretty-printed body when available;
- direct constants in the type and body, transitive axioms, structure fields
  and parents, and generated/internal flags;
- documentation and structure, class, unsafe, and partial status.

The experiment chose native APIs because they expose elaborated constants,
module ownership, declarations, bodies, and axioms in one version-matched
environment. `lean4export` remains a useful lower-level kernel interchange
option, and `doc-gen4` remains a useful documentation supplement, but neither
was needed to establish this first pipeline. The old regex-based header index
is retained only as a broad source inventory; it is not promoted to semantic
or kernel evidence.

The native pilot imports six exact modules:

| Source module family | Modules | Declarations |
| --- | ---: | ---: |
| gcd / number theory | 1 | 135 |
| list sorting | 2 | 187 |
| ordered maps | 1 | 143 |
| LRAT checking | 1 | 2 |
| bit-vector full-adder circuits | 1 | 84 |
| **Total** | **6** | **551** |

All 551 discovered declarations were imported, with zero exclusions and zero
failures. Source attribution yields 322 Lean Core declarations and 229 Lean
Std declarations. The normalized sidecar includes 308 source ranges, 120
documentation strings, and fingerprints for all 539 available bodies. The RDF
artifact contains 24,338 quads, 2,061 dependencies whose targets occur inside
the slice, and 656 explicitly typed external dependency targets.

The CSLib v4.36.0 tag and its matching Lean/Mathlib pins were checked. A native
build experiment was started for the Thompson-construction automata module.
The dependency build did not provide a complete, reliable compiled closure in
this iteration, so no CSLib declarations are included in the committed pilot.
That is a recorded gap, not an exclusion disguised as coverage.

## Identity and graph model

A source declaration and a curriculum concept have different identifiers and
different types. A source-local identity is stable across revisions:

    …/formal/{source}/declaration/{qualified-name}

The revision identity includes the source commit:

    …/formal/{source}/revision/{revision}/declaration/{qualified-name}

The qualified name alone is never treated as globally unique. This separates
same-name declarations owned by different packages and allows a stable source
entity to point to version-specific statement and body fingerprints.

Formal declarations use `v:FormalDeclaration`; they are never
`skos:Concept`. Revision records use `v:FormalDeclarationRevision`. Type,
definition-body, theorem-proof, axiom, structure-field, structure-parent, and
associated-declaration edges have distinct predicates. Missing targets are
preserved as typed `v:ExternalFormalReference` nodes instead of being dropped.
These formal dependencies are not mapped to `skos:broader`, `v:uses`,
`v:precedes`, or other semantic and pedagogical relations.

Concept-to-declaration links live in a separate alignment graph. Four links
were reviewed, one remains a candidate, and one generated-helper proposal was
rejected. Every decision has a reified provenance record and rationale.
Verification status is separate from mathematical or historical status: a
kernel-checked proof term does not by itself establish that a statement is the
canonical theorem intended by an editor.

## Storage and release policy

The pilot commits three deterministic artifacts:

- `declarations.jsonl`, the normalized source/revision sidecar without full
  bodies but with their SHA-256 fingerprints;
- `formal-knowledge.nq.gz`, deterministic gzip-compressed RDF dataset with
  asserted, alignment, and provenance graphs;
- `manifest.json`, inventory reconciliation and artifact hashes.

The raw extractor output contains pretty-printed bodies and is deliberately a
rebuild input under `.cache`, not a release artifact. The normalized JSONL and
compressed RDF are about 1.30 MB together. This is small enough for the pilot,
while the separate profile prevents the main SKOS release from ballooning.
Larger library ingestion should shard by source revision and module family,
retain compact fingerprints in Git, and publish bulk graph artifacts through
release storage or an external object store. Partial extraction output must
never replace a previously reconciled artifact.

## Reproduction and checks

The committed result can be validated offline after dependency installation:

    python -m pipeline.formal check
    python -m pytest -q tests/test_formal_corpus.py

To repeat native extraction, download or build the exact official Lean 4.36.0
toolchain whose `lean --version` reports commit
`611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`, then run:

    python -m pipeline.formal extract-lean-pilot \
      --lean /path/to/lean --output .cache/formal-pilot-raw.jsonl
    python -m pipeline.formal build \
      --input .cache/formal-pilot-raw.jsonl --output formal/pilot
    python -m pipeline.formal check

The extractor compiles with warnings as errors. It sorts declaration and
dependency names, the normalizer sorts records and N-Quads, and gzip uses an
epoch timestamp. A repeated native extraction produced byte-identical raw
JSONL, and rebuilding from it produced byte-identical JSONL, compressed RDF,
and manifest artifacts.

## Known limits and next work

- This is six modules, not full Lean Core, Std, CSLib, or Mathlib coverage.
- Imported environments do not expose source-private declarations as public
  source identities; generated constants are flagged rather than silently
  interpreted.
- Pretty-printed statement and body fingerprints are coupled to the pinned
  toolchain and pretty-printer. They are revision evidence, not cross-prover
  semantic hashes.
- Documentation and source ranges are absent for some compiled declarations.
- Direct body references and transitive axioms are available, but this pilot
  does not attempt tactic-step proof traces or theorem equivalence.
- Candidate sources outside the verified Lean pins require license, revision,
  and native-export review before admission.
- The next computer-science milestone is a complete CSLib build followed by
  automata, algorithms, complexity, semantics, distributed systems, and
  cryptography module slices. Native Mathlib extraction should then address
  the mathematical gaps recorded in the coverage matrix.
