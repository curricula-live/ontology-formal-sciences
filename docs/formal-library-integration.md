# Comprehensive Lean corpus

The tables below record the Assignment 002 baseline. See the [Semantic Expansion candidate](semantic-expansion-rc3.md) for current coverage, incremental checkpoints and archive recovery.

The native profile uses Lean 4.36.0 at
`611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9`. The measured source revision,
module inventory, declaration kinds, dependency families, metadata coverage,
sizes and timings are recorded in `formal/run-v11.json`. The corresponding
disciplinary evidence is in `formal/coverage-native-v11.json`.

| Source | Processed / discovered modules | Imported declarations |
| --- | ---: | ---: |
| Lean Core | 1,920 / 1,920 | 161,700 |
| Lean Std | 499 / 499 | 50,852 |
| CSLib | 307 / 307 | 16,891 |
| Mathlib | 3,184 / 8,713 | 269,541 |
| Batteries | 117 / 187 | 7,106 |

The canonical release has 2,965 concepts after 22 additions. The review ledger
connects 40 concepts to formal knowledge with 58 reviewed alignments. Thirteen
new scientific and algorithmic links carry pinned source citations. The
Thompson-construction example records an implementation, a correctness result
and a finite-state witness. In mathematics, the `LinearMap` alignment records
the semilinear scope of the general type.

## Reproduce the work

The repository’s ordinary offline build produces the six-file
`curricula.rdf-release/v1` package. The complementary Lean generation carries
the proposed development milestone `1.1.0-rc.2`.

```bash
python -m pipeline.cli build
python -m pipeline.package_check dist
ROBOT_JAR=/path/to/pinned/robot.jar python -m pytest -q
```

Use the official Lean Linux toolchain. Its archive SHA-256 is
`2b7ab1ed8b92d2e6abfaf41344823b510064dbc9c0260cac73eb496ab2dea6eb`.
Check out CSLib at `22b39634cb3dc80d829683ad1f65c5680b722309` and Mathlib
at `fc4f59e577feb1a4956671bc04ac18aaaf8cd842`. The CSLib Lake manifest pins
the same Mathlib revision and Batteries at
`b4b25a3886a16daacaf6615c2eea7170a6e8f458`.

```bash
export PATH=/path/to/lean-4.36.0-linux/bin:"$PATH"
export MATHLIB_CACHE_DIR=/path/to/writable/mathlib-cache

# In the pinned standalone Mathlib checkout
lake exe cache get
# Local compilation when the cache is unavailable
LEAN_NUM_THREADS=2 lake --no-cache --fail-fast build Mathlib:elabArts

# In the pinned CSLib checkout
LEAN_NUM_THREADS=2 lake --no-cache --fail-fast build Cslib:elabArts
```

Run extraction from the ontology checkout. Each package command can run
independently. When working with Mathlib inside the CSLib checkout, pass
`--lake-workspace` pointing to CSLib so Lake supplies the actual package
search path.

```bash
python -m pipeline.formal_library extract --source lean-core --lean /path/to/lean --output work/raw
python -m pipeline.formal_library extract --source lean-std --lean /path/to/lean --output work/raw
python -m pipeline.formal_library extract --source mathlib4 --lean /path/to/lean \
  --checkout /path/to/mathlib --batch-size 1700 --output work/raw
python -m pipeline.formal_library extract --source cslib --lean /path/to/lean \
  --checkout /path/to/cslib --output work/raw
python -m pipeline.formal_library build --raw work/raw --output work/corpus --require-complete
python -m pipeline.formal_library check work/corpus
```

`--available` enables extraction from an incomplete build. Leave off
`--require-complete` when intentionally publishing such a generation.
An unavailable module has a null discovered declaration count. Each known
inventory satisfies `discovered = imported + excluded + failed`. The
extraction report retains failing commands’ logs and the selected module list.
`--module` selects exact names and can be repeated. Retain the raw batches
and their report to reproduce a particular measured generation.

## What the native inventory establishes

Source paths come from the release archive for Core and Std and from Git
tracked files for Lake libraries. Core includes `Init` and `Lean`, including
compiler, parser, elaborator and metaprogramming internals. Lake, LeanExport
and tool executables sit outside that defined Core profile. For each loaded
module, Lean’s deserialized constant-name list is checked against a separate
traversal of the environment using Lean’s owning-module index. Source-local
identities incorporate the owner and qualified name. Typed reference targets
use the exact revision found in the originating environment.

The expanded Mathlib run produced six matching generated theorem sightings
in different batches. Importing the twelve owner modules together yielded
one declaration for each name. The corpus retains each declaration, records
the alternate occurrence, and accounts for the redundant sighting as an
explicit exclusion. A conflicting payload fails the generation.

The native output includes visible private declarations and generated
constants. Bodies are represented by Lean’s version-dependent expression
hash, which is a compact diagnostic fingerprint. Artifact and rendered
statement fingerprints use SHA-256. The elaborated type records hypotheses
and binders as rendered by Lean. Source ranges, documentation and theorem
bodies are available when the imported environment exposes them. Lean’s
native axiom collector uses imported axiom metadata and traverses accessible
bodies for other declarations.

The pilot’s 307 theorem bodies were observations of compiled declarations
with accessible bodies. The production profile records that status directly,
reports explicit axioms and direct or transitive `sorryAx` separately, and
sets independent rechecking to false. Ordinary dependencies on
`Classical.choice` or `propext` remain foundational dependencies.
`tests/fixtures/formal/Admission.lean` exercised all three cases under the
pinned toolchain. A separate Lean exporter comparison matched kinds and
direct type and body references for three declarations per primary source.

```bash
# From the pinned CSLib workspace
lake env leanexport Cslib.Algorithms.Lean.Query.Sort.Merge.Lemmas \
  Cslib.Foundations.Semantics.LTS.Execution -- \
  Cslib.Query.mergeSort Cslib.Query.eval_mergeSort Cslib.LTS.Execution \
  > /path/to/work/leanexport-cslib-sample.ndjson
# From the ontology checkout
python -m pipeline.formal_export_check /path/to/raw-cslib-batch.jsonl \
  /path/to/work/leanexport-cslib-sample.ndjson \
  Cslib.Query.mergeSort Cslib.Query.eval_mergeSort Cslib.LTS.Execution
```

The original 656 pilot reference targets included eight short structure-field
labels. The full Core and Std inventories resolve the other 648 names. The
production extractor emits qualified projection-function names for those
structural links. The RDF also distinguishes targets in other pinned
packages, targets outside the published scope, and unresolved names. This
run found one environment-only reference, `Lake.toUpperCamelCase`, in the
bundled Lake tooling.

The historical Mathlib archive and its 230,400 text-scanned headers remain
registered at their original revision. The same-revision text comparison
uses the native-run revision and matches by owning module, source line and
header token, with a separate weaker unique-token match. Multi-declaration
commands, elaborator-generated constants, private names and textual scanner
boundaries account for different native and textual inventories.

```bash
python -m pipeline.formal_text_check /path/to/mathlib work/raw/mathlib4/extraction.json
python -m pipeline.formal_coverage work/corpus
```

## Artifacts and navigation

Each corpus generation is a content-addressed directory. The manifest
indexes compressed JSONL and N-Quads partitions, the module inventories, an
embedded SQLite search catalog, the review queue, source notices and the
Apache license text. Artifact hashes cover physical bytes and each
compressed record stream also carries a logical SHA-256. The catalog’s
primary key detects duplicate source/revision/name records across batches.
RDF statement counts measure serialized lines, including repeat descriptions
of shared RDF resources where partitions require them. The RDF graph union
has set semantics.

The extractor reuses successful checksummed batches. Build resolves references
in a second pass and writes a new generation when the input or canonical
release changes. An atomic pointer selects the completed generation.
`build --rebuild` regenerates the same inputs for byte comparison.
`check` validates catalog integrity, hash and count reconciliation,
decompressed bytes and streaming N-Quads parsing.

```bash
python -m pipeline.formal_library search work/corpus --concept thompson-construction
python -m pipeline.formal_library search work/corpus --declaration RegularExpression.language_toEpsilonNA
python -m pipeline.formal_library search work/corpus --terms 'Nerode AND congruence'
```

An RDF consumer can load the canonical N-Quads and the selected formal
partitions plus `navigation.nq.gz` together and run
`docs/formal-navigation.rq`. Binding the declaration’s name instead of the
concept IRI supports the reverse lookup.

The review ledger distinguishes definitions, implementations, property
witnesses, correctness results, alternatives and related declarations. The
candidate queue uses declaration kind, structure flags, modules,
documentation, statement fingerprints and canonical label or synonym hints
with existing external identifiers where available. Candidate hints require
editorial judgment. A hash-ranked review of 16 early exact-label hints found
six usable with scoped roles, nine mismatches and one uncertain case.
`formal/candidate-evaluation-v11.json` records the individual judgments.

## Build recovery

The initial CSLib run encountered failures of this form while compiling
dependencies with Lake cache lookup enabled.

```bash
lake --try-cache build Cslib.Computability.Automata.EpsilonNA.ThompsonConstruction
```

```text
error: no such file or directory (error code: 2)
  file: …/.lake/packages/mathlib/.lake/build/lib/lean/Mathlib/Order/Filter/Defs.olean
```

The same error occurred for `Mathlib/Algebra/FiniteSupport/Defs.olean`.
The exact Lean, Lake and package revisions agreed with the lock. Both modules
are present after the bounded `--no-cache` rebuild. This establishes a
working recovery at the same pins. The earlier interrupted run did not
identify a specific Lake race.

The official Mathlib client first encountered a read-only cache directory.
After configuring `MATHLIB_CACHE_DIR`, its anonymous download attempts to
`https://cache.mathlib.org` failed with
`curl exit code 56: CONNECT tunnel failed, response 403`.
It reported 9,117 failed downloads and zero decompressions. The Apache-2.0
sources remained available for local compilation. CSLib’s root build
completed 6,799 Lake jobs and compiled the original Thompson-construction
target. Its build log also confirms Myhill–Nerode, Boolean circuit complexity,
and the FLP impossibility development. Mathlib’s independently executed
library build and the compiled subset used for the measured corpus are
identified in the run report.
