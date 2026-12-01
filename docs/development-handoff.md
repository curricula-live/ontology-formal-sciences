# Formal Sciences Ontology development handoff

## Repository and verified starting point

Use the `feat/formal-sciences` branch of `curricula-live/ontology-formal-sciences`. Assignment 005 began from `6d5d464`. The expanded assembly and proof-checking inputs are pinned by `06906014f93d7f54b38527347f5dfa034321a4a8`. The signed-in GitHub Actions runner can read the repository’s unpublished checkpoint release. The maintained branch also contains this handoff and the final receipts. [Feature branch](https://github.com/curricula-live/ontology-formal-sciences/tree/feat/formal-sciences) · [Assembly commit](https://github.com/curricula-live/ontology-formal-sciences/commit/06906014f93d7f54b38527347f5dfa034321a4a8) · [Draft checkpoints](https://github.com/curricula-live/ontology-formal-sciences/releases/tag/untagged-8b7abbc60372e7e06b71)

The latest qualified generation is `b48fba25cd30777f713149938bfdd524fba614950e2dba89716a97203295ab90`. It contains **918,654 declarations**, **50,453,374 RDF statements**, **174,076 candidate declarations** and **469 reviewed alignments across 353 concepts**. The canonical package validates with **3,203 concepts** and **150 passing regression tests**. [Qualification receipt](../formal/rc5-final-validation.json) · [Receipt commit](https://github.com/curricula-live/ontology-formal-sciences/commit/6da1ada)

The canonical build preserves all 3,122 earlier concept identifiers and 14,481 asserted triples on those concepts. It adds 81 concepts, 126 reviewed formal alignments, and 43 scoped scientific relationships. The package checksum is `57269f00045e7840659ce529448da78bbe3fc6400df4de8053a9dbe9a7b26da2` for `dist/manifest.json`. [Additive preservation evidence](../formal/rc5-semantic-validation.json)

## Architecture and entry points

| Layer | Entry points and data |
| --- | --- |
| Canonical RDF ontology | `pipeline.cli build` generates `dist/` under `curricula.rdf-release/v1`. Schema and constraints live in `domains/_shared/vocabulary/` and `domains/_shared/shapes/`. Domain packages, explicit review decisions, named graphs and provenance remain independently buildable. [Distribution contract](contract-v1.md) |
| Formal sources and identities | [Source registry](../formal/sources.json) pins repositories, revisions, toolchains and licenses. [Identity helpers](../pipeline/formal.py) assign stable source/declaration and exact revision IRIs. [Lean extractors](../pipeline/lean), [native library CLI](../pipeline/formal_library.py), [Metamath adapter](../pipeline/formal_metamath.py) and [Rocq adapter](../pipeline/formal_rocq.py) export native observations. |
| Corpus and provenance | [Corpus writer](../pipeline/formal_partitions.py) serializes compressed N-Quads and JSONL shards, rights notices, module inventories, navigation and SQLite catalog. [Observation policy](../formal/declaration-observation-policy.json) retains one stable identity for overlapping names and preserves scoped excluded observations and their distinct reference targets. |
| Canonical reviews | [Decision ledger](../formal/semantic-expansion.json) records concepts, reviewed/candidate/rejected decisions and scientific relationships. [Evidence seal](../formal/semantic-evidence.json) pins native statements and hashes. [Sealing and build integration](../pipeline/curate/formal_semantics.py) validates evidence and generates provenance. |
| Discovery and evaluation | [Queue generator](../pipeline/formal_discovery.py) reads the corpus catalog and native dependency hints. [Hybrid ranking](../pipeline/formal_retrieval.py) adds aliases, names, documentation, module context and rendered types. [Holdout evaluator](../pipeline/formal_retrieval_eval.py) measures independent strata. [Disciplinary review packet](../pipeline/formal_review_neighborhoods.py) selects typed observations across ten areas. |
| Artifact retention and consumers | [Native checkpoints](../pipeline/formal_raw_checkpoint.py), [draft storage](../pipeline/formal_offsite.py), [archive partitions](../pipeline/formal_archive_parts.py), [selective consumer](../pipeline/formal_select.py) and [Fuseki benchmark](../pipeline/formal_fuseki.py). |

## Restore the qualified files

The Assignment 005 archive index has SHA-256 `32616f1753774543bae6adb202ae6dc9c78520fb4de1da41c75e454369bd1462`. It lists 15 tar parts totaling 1,975,255,040 bytes. TCSlib and the required metadata also restored independently from two parts. The broader Rocq build archive has SHA-256 `c17dafb746763d730b3a55121aa28993f0aaeca928f1e8c26829867f88e115c4` and its native batch manifest has SHA-256 `db2ae31804373150982b371533c7249d89ad64802a1ccb42a218eb73ae15b869`. The exact TCSlib, Formal Conjectures, Lean-SMT and Metamath seed and extraction hashes are pinned in the combined plan. [Current archive and discovery receipts](../formal/rc5-final-validation.json) · [Native plan](../formal/rc5-secondary-inputs.json) · [Assignment 004 fallback index](../formal/rc5-partition-validation.json)

The draft release uses filenames of the form `<sha256>-<original-name>`. The helper below uses the signed-in GitHub CLI and verifies downloads before restoring them. It reads the exact index and parts from the committed qualification receipt. The source-only case uses the group `tcslib` with the required metadata and leaves the full-generation pointer untouched.

```sh
git clone --branch feat/formal-sciences https://github.com/curricula-live/ontology-formal-sciences.git
cd ontology-formal-sciences
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.lock
gh auth status

# Use "full" or "tcslib".
python - full <<'PY'
from pathlib import Path
import subprocess
import sys
from pipeline.common import read
from pipeline.formal_archive_parts import restore_parts, selected_parts
from pipeline.formal_offsite import DraftStore

choice = sys.argv[1]
assert choice in {"full", "tcslib"}
sources = [] if choice == "full" else [choice]
commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
store = DraftStore("curricula-live/ontology-formal-sciences", commit)
qualified = Path("formal/rc5-final-validation.json")
if qualified.exists():
    receipt = read(qualified)["archive_index"]
else:
    fallback = read(Path("formal/rc5-partition-validation.json"))
    receipt, = (r for r in fallback["draft_receipts"]
                if r["asset_name"].endswith(fallback["generation"] + "-parts.json"))
parts = Path("work/rc5-parts")
parts.mkdir(parents=True, exist_ok=True)
index_name = receipt["asset_name"].removeprefix(receipt["sha256"] + "-")
index = parts / index_name
store.get(receipt["sha256"], index_name, index)
for part in selected_parts(read(index), sources):
    store.get(part["sha256"], part["filename"], parts / part["filename"])
print(restore_parts(index, parts, Path("work/rc5-" + choice), sources=sources))
PY
```

The portable corpus is derived data. To retain new raw batches, run extraction with the existing draft checkpoint parameters and save its extraction manifest before combined qualification. New archives should use `formal_archive_parts`; the older `formal_artifacts restore` command still supports Assignment 004’s monolithic checkpoint. Authenticate with repository access to draft releases. Keep the existing checkpoint release in draft. [Archive implementation](../pipeline/formal_archive_parts.py) · [Assignment 004 fallback](../formal/rc4-final-validation.json)

## Reproduce, test and extend

### Canonical ontology and reviewed evidence

```sh
mkdir -p work/tools
curl -fL https://github.com/ontodev/robot/releases/download/v1.9.8/robot.jar \
  -o work/tools/robot.jar
printf '%s  %s\n' "$(cat pipeline/parse/robot.sha256)" work/tools/robot.jar | sha256sum -c
export ROBOT_JAR="$PWD/work/tools/robot.jar"
python -m pipeline.cli build
python -m pipeline.package_check dist
git diff --exit-code -- dist
python -m pytest -q
python -m pipeline.rc_review --output work/review-reproduction
diff -ru reviews/quality/semantic-expansion work/review-reproduction
```

To extend the ledger, add explicit scope and a witness reference in `formal/semantic-expansion.json`. Seal against a restored corpus with `python -m pipeline.curate.formal_semantics work/rc5-full`. This replaces the evidence file with normalized module URLs. Carry forward verified line anchors when useful and regenerate the canonical package and review reports. Preserve the previous ledger digest in the historical module list when replacing its active digest. Commit the ledger, seal, affected distribution files and active review packet together. Corpus qualification independently validates every witness type and source path. [Editorial module](../pipeline/curate/formal_semantics.py) · [Historical module hashes](../reviews/quality/formal-module-history.json)

### Native sources

For CI reproduction, rerun the recorded Actions job from its exact input commit. It restores verified primary and secondary raw batches, including the broader Rocq profile, and qualifies them without compiler work. The feature branch owns these workflow definitions. Isolated changes to a workflow or its pinned plan trigger the corresponding job when pushed to that branch.

```sh
gh run view 46515551996 --repo curricula-live/ontology-formal-sciences
# To intentionally reproduce the same inputs, after inspecting the current status
gh run rerun 46515551996 --repo curricula-live/ontology-formal-sciences
gh run watch 46515551996 --repo curricula-live/ontology-formal-sciences --exit-status
```

| Source or operation | Reproducible route |
| --- | --- |
| Primary Lean | Restore the five raw inventories via `python -m pipeline.formal_restore_primary curricula-live/ontology-formal-sciences "$(git rev-parse HEAD)" formal/native-inputs-v12.json work/primary-raw`. Follow [formal-reconstruct.yml](../.github/workflows/formal-reconstruct.yml) only when reconstructing unavailable inputs. Lean 4.36.0 and each upstream library revision are pinned. |
| Specialized profile assembly | The exact seeds and incremental manifests are pinned in [rc5-secondary-inputs.json](../formal/rc5-secondary-inputs.json). [formal-combine.yml](../.github/workflows/formal-combine.yml) retrieves and verifies the seed archives, then runs `python -m pipeline.formal_restore_primary curricula-live/ontology-formal-sciences "$(git rev-parse HEAD)" formal/rc5-secondary-inputs.json work/secondary-raw --secondary`. Seed restoration must precede the secondary command. |
| TCSlib | Use Lean 4.25.0 with the project's pinned Lake dependencies. `python -m pipeline.formal_expansion tcslib-computation CHECKOUT` prints the native module list. The four profiles and immutable compiled receipts are recorded in [the profile plan](../formal/rc5-lean-profiles.json) and the [computation](../formal/rc5-tcslib-computation.json), [information](../formal/rc5-tcslib-information.json) and [Boolean](../formal/rc5-tcslib-boolean.json) receipts. Where the source has conflicting names, retain the native module, statement, exact full-row hash and the reason for the stable identity choice. |
| Formal Conjectures | Use Lean 4.33.1 with the exact source’s compatible Mathlib pin. `python -m pipeline.formal_expansion conjectures CHECKOUT` prints the native profile. `python -m pipeline.formal_conjecture_index CHECKOUT work/conjecture-annotations.json` produces the broader source annotation index. The typed declaration, admission state, source category and external proof reference remain separate. [Native receipt](../formal/rc5-conjectures.json) |
| Lean-SMT | Reuse the compiled checkpoint under the pins in [lean-smt-native-rc4.json](../formal/lean-smt-native-rc4.json). On Lean 4.36.0 with the matching Clang/libc++ toolchain, the main smoke runs from the pinned checkout as `lake env lean --plugin=.lake/packages/cvc5/.lake/build/lib/libcvc5_cvc5.so ONTOLOGY/pipeline/lean/SMTProofSmoke.lean`. The same command on the pinned `no_mathlib` checkout with `SMTAdditionalProofs.lean` checks the two new cases. [Compiler and binding setup](../.github/workflows/formal-specialized.yml) · [Rehearsal pins and transcript hashes](../formal/lean-smt-extension-rc5.json) |
| Metamath | Use the pinned set.mm checkout and checker from [the registry](../formal/sources.json). `python -m pipeline.formal_metamath CHECKOUT CHECKER work/metamath-raw` runs the proof verifier before exporting declarations. The durable RC4 seed is already included in the combined plan. |
| Rocq | Use the pinned 9.2 OCI digest and exact checkout from [the source registry](../formal/sources.json). Restore the compiled archive in [rc5-rocq-broad.json](../formal/rc5-rocq-broad.json), then run `python -m pipeline.formal_rocq CHECKOUT work/rocq-raw --repository curricula-live/ontology-formal-sciences --commit "$(git rev-parse HEAD)"` to reuse or retain the module batches. With Docker host UID mapping, the pinned image uses `HOME=/home/rocq` for its existing Opam switch. [Workflow](../.github/workflows/formal-rocq.yml) |

The Lean-SMT extension also has an independent restore-only replay. Its compiled Lean-SMT modules, cvc5 wrapper and compiled Quote4 and Lean Auto libraries are pinned by checksum; the hosted replay produced the same transcript byte for byte. [Runtime receipts](../formal/lean-smt-extension-rc5.json) · [Exact restore and proof commands](../.github/workflows/formal-smt-replay.yml) · [Hosted replay](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46518436884)

Given the two restored input directories, rebuild and verify the combined corpus as follows. The full qualification workflow performs additional agreement checks on the historical inventory, the typed witness seal and the downstream workload.

```sh
python -m pipeline.formal_library build --raw work/primary-raw --raw work/secondary-raw --output work/corpus
python -m pipeline.formal_library check work/corpus
python -m pipeline.formal_archive_parts pack work/corpus work/parts
```

### Discovery, review and consumer checks

```sh
python -m pipeline.formal_discovery work/rc5-full work/hybrid --method hybrid
python -m pipeline.formal_discovery work/rc5-full work/baseline --method baseline
python -m pipeline.formal_retrieval_eval work/rc5-full work/baseline work/hybrid work/evaluation \
  --salt new-independent-holdout \
  --exclude formal/discovery-cohort-rc4-holdout.json \
  --exclude formal/rc5-retrieval-v1.json --exclude formal/rc5-retrieval-v2.json \
  --exclude formal/rc5-retrieval-v3.json
generation="$(jq -r .generation work/rc5-full/current.json)"
python -m pipeline.formal_review_neighborhoods "work/rc5-full/$generation" \
  formal/rc5-review-neighborhoods.json work/neighborhoods.json
python -m pipeline.formal_select plan work/rc5-full --concept many-one-reduction
```

To replay the measured Fuseki 5.6.0 workload locally, use the same concepts and jar digest.

```sh
mkdir -p work/fuseki
curl -fL https://archive.apache.org/dist/jena/binaries/apache-jena-fuseki-5.6.0.tar.gz \
  -o work/fuseki/engine.tar.gz
tar -xzf work/fuseki/engine.tar.gz -C work/fuseki
jar="$PWD/work/fuseki/apache-jena-fuseki-5.6.0/fuseki-server.jar"
printf '%s  %s\n' "$(jq -r .fuseki.engine_jar_sha256 formal/rc5-final-validation.json)" "$jar" | sha256sum -c
args=()
while IFS= read -r concept; do args+=(--concept "$concept"); done \
  < <(jq -r '.benchmark_concepts[]' formal/rc5-final-validation.json)
JAVA_TOOL_OPTIONS='-Xmx4g -XX:ActiveProcessorCount=4' \
  python -m pipeline.formal_fuseki "$jar" work/rc5-full "${args[@]}" \
  --repetitions 10 --output work/fuseki/replay.json
```

The operational API endpoint returned a proxy 403 in this environment. The verified interfaces are the RDF package, checksum-gated shard plan and local HTTP SPARQL workload. [Curricula package contract](contract-v1.md)

## Workflows and remaining risks

The combined qualification, broader Rocq extraction and restore-only Lean-SMT replay completed successfully. The earlier pilot corpus run reached the typed evidence check and identified five legacy source paths. `59e4a60` corrected those paths, and `0690601` moved the additional evidence check after archive retention. The Rocq workflow preserved 40 native batch checkpoints. At handoff, all three qualification workflows had finished. [Combined qualification](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46515551996) · [Rocq qualification](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46469081329) · [Lean-SMT replay](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46518436884)

- **Mathlib inventory.** The five historical declaration identifiers require the original Assignment 003 archive or raw files. All 13 batch module sets matched and five raw batch hashes were identical. The discrepancy is localized to Computability, RingTheory and Algebra and agrees with fewer private/generated theorem observations. [Historical evidence](../formal/rc5-historical-reconciliation.json)
- **Rocq completeness.** The completed source extraction covers 640 processed modules from 700 tracked source modules, with 602 failed declaration probes accounted for separately. Some source-indexed locales and parameterized syntax abbreviations lack a directly checkable global type. The adapter exports statements and assumption reports. It does not expose complete native proof bodies, and assumption names without a resolved module remain external references. [Verified source evidence](../formal/rc5-rocq-broad.json)
- **Lean-SMT compatibility.** The main pin includes 130 of 159 modules. Optional sources still use a private `Simp.Context` constructor, obsolete `RBMap` and ambiguous tactic state APIs, or fail to elaborate arithmetic such as overloaded multiplication in certified reconstruction. The alternate working solver run exercises bitwise and quantified proofs. Its wraparound proof illustrates a concrete reconstruction gap. [Native coverage](../formal/lean-smt-extraction-rc4.json) · [Reconstruction evidence](../formal/lean-smt-extension-rc5.json)
- **Ranking and curation.** On the final independent computer science cohort, three of ten previously reviewed targets appear in the top three and five of twenty questions have a useful first result. Residual errors involve overly broad terms, algorithm preprocessing and missing match candidates. The mathematics top-three result declined on the final cohort. Holdout results refer to the exact Assignment 004 catalog used for the experiment. [Evaluation and verdicts](../formal/rc5-retrieval-v3.json)

## Prioritized backlog and development without Codex

1. **Improve high-value retrieval using fresh cohorts.** Start with general sorting and topological sorting, complexity-class terminology, and exact definitions such as natural transformation. Add negatives for sorted-input preprocessing, PAC complexity, and incidental name matches. Have ordinary ChatGPT review the typed first-result logs, propose candidate features or test cases, and edit the notes. Verify behavior using the pinned corpus and a fresh disjoint holdout before merging changes.
2. **Review the existing candidate families.** Start with circuit addition correctness `BoolCircuit.adderFamily_language`, the native deterministic advice class `Complexity.DTIMEAdvice`, Rocq synthetic reducibility facts, and the newly inventoried graph connectivity and Boolean-analysis neighborhoods. Use queue and review-packet provenance, inspect the formal statement and its proof status, and add narrowly justified canonical alignments or scientific edges. A text-only assistant can draft rationale and review verdicts using the checked-in evidence and artifact previews. Kernel and corpus verification still require the local tools or CI.
3. **Close selected native coverage gaps.** Investigate the 60 Rocq modules without compiled artifact pairs after the default build. Start with useful computability modules whose dependencies are already compiled, and distinguish modules omitted by the target list from compile or export failures. Improve global-name failure classification. For Lean-SMT, test the current public simp context API and map replacement in one isolated example before touching certified arithmetic. Keep any patched source under its own provenance and review its admission state. Formal Conjectures and TCSlib extension should follow demonstrated demand in the review queues.
4. **Exercise production consumption when access exists.** Test the published RDF package and checksum-gated shard plan in the actual Curricula consumer, then measure a wider TDB2 workload with the relevant storage limits. Retain the same generation digest and include actual load, memory and storage results. The inexpensive preparatory work is query and fixture review against the pinned local benchmark.
5. **Leave historical proof identities unresolved until the bytes are available.** If the exact Assignment 003 archive reappears, verify its digest and diff the three affected Mathlib partitions by native name and statement fingerprint. Keep original identifiers and retain a review for any observation that changed ownership.

The [implementation and qualification report](assignment-005-report.md) summarizes the delivered changes and links to the measured evidence.

## Pre-deployment Iteration I — knowledge consumption

The canonical package at producer commit
`fabcb3662459f52c7f192c5790c7e7718a3f1ef8` was imported by the actual Java
TDB2 consumer without changing any of its six files. The reviewed-only
supplement is defined in [formal-consumption-v1.md](formal-consumption-v1.md).
Producer implementation and pinned fixture: commit
[ee17d9acd4dd388506718597e4d46f88af7e4b3c](https://github.com/curricula-live/ontology-formal-sciences/commit/ee17d9acd4dd388506718597e4d46f88af7e4b3c).
Java adapter, fixture downloader, and CI integration:
[1e36d1389f1a6b82d60eb2e33511bf793b3ce5ba](https://github.com/curricula-live/api.curricula.live/commit/1e36d1389f1a6b82d60eb2e33511bf793b3ce5ba).

Actual local validation on tower: 14 checksummed archive parts restored
(source groups, navigation and metadata; not the SQLite catalog), all
469 reviewed alignments across 353 concepts resolved to 395 distinct
revision-owned declarations; 15,240 dependency observations. The producer's
three new pytest cases passed. Java 25 compilation and three real-fixture
integration tests passed with no skips, including a repeat from artifacts
downloaded directly from the pinned GitHub commits. Full hosted regression
CI was still running when the local validation finished.

The next iteration should add bounded HTTP endpoints and optional catalog
configuration, concept-centered evidence retrieval, exact revision lookup,
and a separate fuller-corpus retrieval path using the existing shard/catalog
contracts. A projection miss must not be interpreted as absence from the
corpus. Full inventory search, transitive traversal, runtime paired
activation, durable formal persistence, throughput measurement and final
deployment qualification remain open. No production deployment, canonical
migration or full-corpus TDB2 loading was performed.

## Pre-deployment Iteration II — query and retrieval

The operational Spring Boot implementation is
[8848b12437e68546c3071fc3a07dcb3eb0bcb6eb](https://github.com/curricula-live/api.curricula.live/commit/8848b12437e68546c3071fc3a07dcb3eb0bcb6eb).
The API's measured performance receipt and Iteration III operational
handoff are in
[da74a6b59de40d1b379580c07d5c6f16af95a344](https://github.com/curricula-live/api.curricula.live/commit/da74a6b59de40d1b379580c07d5c6f16af95a344).
The actual hosted Java verify workflow
[46636479755](https://github.com/curricula-live/api.curricula.live/actions/runs/46636479755)
completed successfully with 32 tests, zero failures, errors or skips.

Producer commit
[54065cb4d124a52ba0ce6707dff2c526e7cb4727](https://github.com/curricula-live/ontology-formal-sciences/commit/54065cb4d124a52ba0ce6707dff2c526e7cb4727)
adds the compact selected native RC5 fixture and offline exact lookup.
Five focused Python tests passed. The entire original reviewed projection
was regenerated from the restored qualified inputs and both its manifest
and archive were byte-identical to the Iteration I fixture.

The Java API now exposes eight read-only routes for formal metadata,
evidence, summaries, detail, dependencies, reviewed search and selected
native lookup. All 469 reviewed links were read via real HTTP. The
selected native test shard exposes 65 original declarations, including
the imported but non-projected WordRAM.Instr.reject dependency. The
running application passed a 2,400-request local benchmark. The canonical
package and all three existing contract IDs are unchanged.

Start Iteration III from the exact runtime configuration, HTTP contracts,
benchmark receipt and operational checklist in
[docs/rdf-consumer.md](https://github.com/curricula-live/api.curricula.live/blob/da74a6b59de40d1b379580c07d5c6f16af95a344/docs/rdf-consumer.md).
Focus on durable installation, paired activation/rollback, local
partition provisioning and isolated deployment rehearsal, not scientific
expansion or fundamental query endpoint implementation.

Iteration III provisioned two original TCSlib shard pairs from the exact
RC5 generation, including the 991-declaration Complexity 0015 shard in
addition to the 65-declaration Programs shard. A fresh restore of the
metadata, navigation and TCSlib archive parts from the pinned archive
index (SHA-256 32616f1753774543bae6adb202ae6dc9c78520fb4de1da41c75e454369bd1462)
reproduced the provisioned native directory and provisioning JSON byte
for byte. The complete corpus remains separately archived. Use the
producer's LICENSE and NOTICE.md at the canonical commit for the managed
consumer receipt's canonical_rights entries. No dist or scientific
knowledge changes are part of this iteration.
