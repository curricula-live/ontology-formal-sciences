# Assignment 004 implementation and recovery report

The original Assignment 004 run reached local commit `f6e603d` and corpus generation `8d420ceee7bd1a0120391b8d37557efdfca8476429bcfeead5e5f4b88398c25d`. Its build reported 885,489 declarations, 48,905,836 emitted RDF statements, 3,150 canonical concepts, and 380 reviewed alignments across 295 concepts. Its full regression suite reported 136 passes. The cloud workspace disconnected before that generation's validation, archive, and selective Fuseki outputs could be collected. The replacement workspace contained only an older checkout. GitHub held Assignment 003 at `19b72ba`, and no retained Assignment 004 checkpoint or candidate queue was available.

The implementation below was replayed from the synchronized Assignment 003 baseline and exact upstream pins. Its measurements apply to the selected recovery generation. Earlier full-corpus measurements remain historical evidence.

## Semantic integration

The verified canonical package contains **3,101 concepts**. It adds 23 concepts, 67 reviewed native alignments including the new concepts' primary witnesses, and eight cited scientific relationships. Thirty-four existing concepts gained reviewed evidence. The new concepts comprise 11 in computer science and 12 in logic. The successor comparison found 146 added canonical assertions and zero removed assertions. It added 23 inferences and preserved the canonical source alignment graph. Three current provenance assertions use updated hashes. Their prior module hashes remain recorded.

- The hash-table neighborhood links the abstract data structure to Std's separate-chaining maps and sets. It connects an executable insertion to a membership law with explicit `EquivBEq` and `LawfulHashable` premises. The related array binary searches retain the sorted range and comparator scope.
- Monadic Hoare triples, the pure rule, and the bind rule distinguish the specification from the weakest-precondition interpretation. The bind witness explicitly requires `WPMonad`.
- The SAT and SMT neighborhood includes compiled goal normalization and conditional congruence, and parallels integer and rational strict additive bounds under two strict inequality premises. The extended profile also supports congruence proof reconstruction for uninterpreted functions and integer polynomial normalization with a denotation-preservation theorem.
- Metamath and Lean provide reviewed alternative formalizations of Cartesian product. Metamath uses class membership and disjoint-variable requirements. Lean uses the product of two types. Set.mm also provides scoped alternatives for topology, monoids, groups, and other established concepts.
- TCSlib's Word RAM interpreter anchors the machine model, its instruction set, and fuel-bounded execution. Its signature carries a width and a step bound and returns an optional answer and machine memory.
- A review of recoverable leads admitted scoped evidence for finite automata, lambda calculus, and type preservation using exact statements in the retained Assignment 003 seal. The DFA declaration permits an arbitrary state type, so its reviewed mapping specifies a finite state type when used as a finite automaton.

The [decision ledger](../formal/semantic-expansion.json) records each scope. The [evidence seal](../formal/semantic-evidence.json) records declaration fingerprints, owning modules, and exact source revisions. The named graph carries reviewed native artifacts when their shards are present. The original 438-concept queue could not be restored. Its reported evaluation had 12 useful first-ranked leads out of 18, with four direct and eight scoped. The recovery run screens its own candidate population with preference for documentation subjects over incidental mentions and reuses exact source-revision review decisions. In the [recovery sample](../formal/review-evaluation-rc4.json), 15 of 18 first-ranked results supplied useful evidence, including four direct and 11 scoped. The second review admitted 14 of those mappings and retained one GCD instance as an example. It recorded three rejected concept–declaration pairs. The sample includes just one computer science result and measures usefulness under this source mix. The final discovery run screened all 3,101 canonical identifiers, grouped 178 candidate families and surfaced ranked leads for 135 concepts. The three rejected pairs did not reappear in the final ranking.

## Native source coverage

| Source | Pinned revision | Processed / eligible modules | Imported |
| --- | --- | ---: | ---: |
| Lean Core | `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9` | 4 / 1,920 | 2,527 |
| Lean Std | `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9` | 9 / 499 | 1,385 |
| Lean-SMT | `253c9233ae636fb2665b44f05f72909019eb8f7d` | 75 / 159 | 3,804 |
| Metamath set.mm | `4ff0bac046478ecb1a9996939c08efcd7d272534` | 1 / 1 | 51,546 |
| TCSlib | `0fbb65f2072e5cea340e1f69e0bdcd57cd56945b` | 1 / 1,014 | 65 |

Lean Core, Std and Lean-SMT use Lean 4.36.0. TCSlib uses Lean 4.25.0 at compiler commit `cdd38ac5115bdeec5f609e9126cce00f51ae88b3`, with Mathlib `029db123ddaa7f8fd0d18cea3b1b33bf84dacd1e` and PFR `e1095d58b7c6f10734988816f7764f2103b9bf29`. Its references retain the older environment's exact dependencies. The extractor omits compiler package-extension metadata unavailable in Lean 4.25.0. Both documented Mathlib cache hosts responded with HTTP 403. The source build recovered the Word RAM module. It built more than 560 local dependency jobs before the Kruskal and Singleton-bound targets were deferred. The earlier interrupted workspace recorded six TCSlib modules, including Kruskal.

Of the 80 Lean-SMT modules attempted with the toolchain's Core and Std, 71 compiled, two hit compiler errors, and seven depended on blocked modules. Adding the locked Qq dependency at `ff055a2fcc835935e0ae607339b455a5f5896b4b` validated four more modules. These cover integer and rational polynomial normalization, uninterpreted-function congruence and a built-in reconstruction tactic. The combined profile has 1,674 compiled theorems with bodies, five direct admissions and one transitive admission. An isolated build of Lean Auto did not yet complete. The remaining modules require native compatibility work or extra dependencies. Its locked external packages include Mathlib `fc4f59e577feb1a4956671bc04ac18aaaf8cd842`, Lean Auto `1b07c5c089785e5811165f2c67d11ec3ffb3e58c` and cvc5 bindings `8744fd2b77e226858177cd41de600b7ff6041fa9`. The measured profile covers local reconstruction and translation. No external solver run was verified.

Metamath 0.200.pre at `580b4bd5ae6f2a0d746398b0033cddccba1b418b` verified all 48,458 proofs in set.mm. The adapter also imports 3,088 axiomatic entries, split into 126 logical axioms, 1,477 definitions and 1,485 syntax declarations. It preserves native scopes, immediate proof references, transitive axiom use, source lines and hashes of native proof encodings. The source foundation is set.mm's classical first-order logic and set theory. Lean's dependent type theory has distinct source and foundation metadata.

The Lean and TCSlib rows use Apache-2.0. Set.mm uses CC0-1.0. The corpus carries the exact upstream CC0 text and Apache-2.0 attribution. The Formal Conjectures index reads the Apache-2.0 checkout at `7efc6d1bc4e8a3ade51d63269ac108058fd6f3cc` under the declared Lean 4.33.1 profile. The index found 8,936 annotations in 1,902 files. It records upstream status and proof-link annotations with source file digests, and assigns `source-metadata-only` verification. An upstream “research solved” annotation can accompany an admitted theorem with an external proof reference.

## Validation and updates

`pipeline.formal_update diff` compares statement and body fingerprints and distinguishes absent declarations from modules outside the selected scope. Replaying Lean-SMT's four-module predecessor against the 71-module profile preserved all 370 observations and added 2,852 newly observed declarations. The Qq expansion preserved all 3,222 observations from the 71-module profile and added 582. A controlled test covers proof-body changes, removals, additions and scopes that stop being observed. `pipeline.formal_update observe` reports the stable, revision, and distinct module-observation identities. The previous Mathlib collision policy and reviewed provenance remain in use.

The pinned-generation archive and restore commands use the inventory and its SHA-256 for all content. The selector finds physical RDF shards from reviewed concept links, and fetch verifies each download before installing it. The downstream profile probes cross-foundation navigation before and after adding the Metamath shard, Metamath proof premises and axioms, HashMap insertion and its premises, and Lean-SMT arithmetic and preprocessing.

The [final recovery manifest](../formal/corpus-manifest-rc4.json) reconciles **59,327 declarations**, 4,013,766 RDF statements and 52,508 native candidate rows. All RDF shards parsed and all inventory and compressed checksums matched. The generation exposes 77 reviewed alignments across 65 concepts from the sources present. Another 232 historical review decisions name source or declaration shards outside this selection. The 72-file archive is 158,310,400 bytes with SHA-256 `2036704138f336deee5f2bf3d082b3971450c164c86ca962ea19f4c47fe46d40`. A fresh restoration reproduced all three counts. A local HTTP mirror served 12 manifest-listed shards and rights files, totaling 52,077,653 bytes. The restored catalog supported reverse lookup from `df-xp` to the canonical Cartesian product.

The [Fuseki and TDB2 rehearsal](../formal/fuseki-rc4.json) stored **3,968,784 quads** in 1,756,416,501 bytes. Ten uploads took 110.304 seconds. Peak Java RSS was 2,231,272 KiB. Five representative queries took 21–35 ms. The Cartesian-product query returned one Lean witness before the incremental Metamath shard load and then returned both foundations. A separate query retrieved the integer normalization preservation theorem. Restart took 2.559 seconds and all five query row counts were stable. These measurements cover the selected named graphs.

The canonical SHACL check passed. A clean isolated rebuild reproduced all six canonical artifacts byte for byte. The final regression suite passed **135 tests**. The [final run evidence](../formal/run-rc4.json), [coverage matrix](../formal/coverage-native-rc4.json) and [initial recovery run](../formal/run-rc4-recovery.json) provide independent evidence for each measured stage.

## Distribution and remaining limits

GitHub's tagged release workflow requires a stable commit accepted on `main`. Release assets have a 2 GiB limit per asset and allow up to 1,000 assets per release. Public Actions artifacts have bounded retention of up to 90 days. A versioned HTTPS object store can serve the same immutable generation directory and selective shard URLs. Its cost depends on storage region, retained versions, requests and egress. The available network path returned 403 for the GitHub Releases API and `api.curricula.live`. Offsite storage and production compatibility remain open. [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) · [Actions retention](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization) · [Example object-store pricing](https://aws.amazon.com/s3/pricing/)

The rebuilt native corpus covers selected Lean modules and the entire pinned Metamath database. It lacks the complete Assignment 003 Mathlib, CSLib, Batteries, Core and Std batches that were present in the interrupted workspace. Reinstating those inputs, verifying a durable offsite copy, extending TCSlib coding and Boolean analysis, and testing the remainder of Lean-SMT are outstanding release qualifications. The expanded semantic ledger and generation reports are on `feat/formal-sciences`. Commits `9c80dec`, `7df8edd`, `54473b0` and `7996c54` record the recovered source adapters, initial curated knowledge, recovery evidence, and expanded SMT and concept decisions.


## Reproduction

The [run record](../formal/run-rc4.json) lists the exact selected modules, raw batch digests and dependency environment for each source. Reuse the pinned native profiles in `formal/sources.json`. Build Qq from the locked checkout using Lean 4.36.0 and `lake build +Qq:olean`. For the TCSlib slice, run Lean 4.25.0 and `lake build TCSlib.Programs.WordRAM.Basic:olean`, then extract the module with `pipeline.formal_library extract --source tcslib`. Use the release compiler and the run record’s module lists to extract Core and Std. Run the pinned Metamath checker from its upstream build or compile its C sources with `gcc -O2 -o metamath-exe src/*.c -lm`.

```bash
python -m pipeline.formal_smt_pilot "$SMT_CHECKOUT" "$LEAN_436" "$RAW_SMT" \
    --profile formal/lean-smt-rc4-expanded-modules.json --dependency Qq "$QQ_CHECKOUT"
python -m pipeline.formal_metamath "$SET_MM" "$MM_CHECKER" "$RAW_MM"
python -m pipeline.formal_library build --raw "$RAW_BUNDLED" --raw "$RAW_TCS" \
    --raw "$RAW_SMT" --raw "$RAW_MM" --output "$CORPUS"
python -m pipeline.formal_library check "$CORPUS"
python -m pipeline.formal_artifacts pack "$CORPUS" "$ARCHIVES"
python -m pipeline.formal_artifacts restore "$ARCHIVE" "$RESTORED" \
    --generation "$GENERATION" --sha256 "$ARCHIVE_SHA256"
python -m pipeline.formal_select plan "$RESTORED" --concept cartesian-product \
    --concept smt-integer-polynomial-evaluation-preservation
```
