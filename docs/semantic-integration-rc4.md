# Assignment 004 implementation and recovery report

The original Assignment 004 run reached local commit `f6e603d` and corpus generation `8d420ceee7bd1a0120391b8d37557efdfca8476429bcfeead5e5f4b88398c25d`. Its build reported 885,489 declarations, 48,905,836 emitted RDF statements, 3,150 canonical concepts, and 380 reviewed alignments across 295 concepts. Its full regression suite reported 136 passes. The cloud workspace disconnected before that generation's validation, archive, and selective Fuseki outputs could be collected. The replacement workspace contained only an older checkout. GitHub held Assignment 003 at `19b72ba`, and no retained Assignment 004 checkpoint or candidate queue was available.

The implementation below was replayed from the synchronized Assignment 003 baseline and exact upstream pins. Its measurements apply to the selected recovery generation. Earlier full-corpus measurements remain historical evidence.

## Semantic integration

The verified canonical package contains **3,098 concepts**. It adds 20 concepts, 50 reviewed native alignments including the new concepts' primary witnesses, and seven cited scientific relationships. The successor comparison found 127 added canonical assertions and zero removed assertions. It added 20 inferences and preserved the canonical source alignment graph. Three current provenance assertions use updated hashes. Their prior module hashes remain recorded.

- The hash-table neighborhood links the abstract data structure to Std's separate-chaining maps and sets. It connects an executable insertion to a membership law with explicit `EquivBEq` and `LawfulHashable` premises. The related array binary searches retain the sorted range and comparator scope.
- Monadic Hoare triples, the pure rule, and the bind rule distinguish the specification from the weak-precondition interpretation. The bind witness explicitly requires `WPMonad`.
- The SAT and SMT neighborhood includes compiled goal normalization and conditional congruence, and parallels integer and rational strict additive bounds under two strict inequality premises.
- Metamath and Lean provide reviewed alternative formalizations of Cartesian product. Metamath uses class membership and disjoint-variable requirements. Lean uses the product of two types. Set.mm also provides scoped alternatives for topology, monoids, groups, and other established concepts.
- TCSlib's Word RAM interpreter anchors the machine model, its instruction set, and fuel-bounded execution. Its signature carries a width and a step bound and returns an optional answer and machine memory.
- A review of recoverable leads admitted scoped evidence for finite automata, lambda calculus, and type preservation using exact statements in the retained Assignment 003 seal. The DFA declaration permits an arbitrary state type, so its reviewed mapping specifies a finite state type when used as a finite automaton.

The [decision ledger](../formal/semantic-expansion.json) records each scope. The [evidence seal](../formal/semantic-evidence.json) records declaration fingerprints, owning modules, and exact source revisions. The named graph carries reviewed native artifacts when their shards are present. The original 438-concept queue could not be restored. Its reported evaluation had 12 useful first-ranked leads out of 18, with four direct and eight scoped. The recovery run screens its own candidate population with preference for documentation subjects over incidental mentions and reuses exact source-revision review decisions. A search result is an editorial lead.

## Native source coverage

| Source | Pinned revision | Processed / eligible modules | Imported |
| --- | --- | ---: | ---: |
| Lean Core | `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9` | 4 / 1,920 | 2,527 |
| Lean Std | `611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9` | 9 / 499 | 1,385 |
| Lean-SMT | `253c9233ae636fb2665b44f05f72909019eb8f7d` | 71 / 159 | 3,222 |
| Metamath set.mm | `4ff0bac046478ecb1a9996939c08efcd7d272534` | 1 / 1 | 51,546 |
| TCSlib | `0fbb65f2072e5cea340e1f69e0bdcd57cd56945b` | 1 / 1,014 | 65 |

Lean Core, Std and Lean-SMT use Lean 4.36.0. TCSlib uses Lean 4.25.0 at compiler commit `cdd38ac5115bdeec5f609e9126cce00f51ae88b3`, with Mathlib `029db123ddaa7f8fd0d18cea3b1b33bf84dacd1e` and PFR `e1095d58b7c6f10734988816f7764f2103b9bf29`. Its references retain the older environment's exact dependencies. The extractor omits compiler package-extension metadata unavailable in Lean 4.25.0. Both documented Mathlib cache hosts responded with HTTP 403. The source build recovered the Word RAM module and attempted Kruskal and the Singleton bound through its pinned dependencies.

Of the 80 Lean-SMT modules attempted with the toolchain's Core and Std, 71 compiled, two hit compiler errors, and seven depended on blocked modules. The module profile has 1,476 compiled theorems with bodies, five direct admissions and one transitive admission. The remaining modules require native compatibility work or extra dependencies. Its locked external packages include Mathlib `fc4f59e577feb1a4956671bc04ac18aaaf8cd842`, Lean Auto `1b07c5c089785e5811165f2c67d11ec3ffb3e58c` and cvc5 bindings `8744fd2b77e226858177cd41de600b7ff6041fa9`. The measured profile covers local reconstruction and translation. No external solver run was verified.

Metamath 0.200.pre at `580b4bd5ae6f2a0d746398b0033cddccba1b418b` verified all 48,458 proofs in set.mm. The adapter also imports 3,088 axiomatic entries, split into 126 logical axioms, 1,477 definitions and 1,485 syntax declarations. It preserves native scopes, immediate proof references, transitive axiom use, source lines and hashes of native proof encodings. The source foundation is set.mm's classical first-order logic and set theory. Lean's dependent type theory has distinct source and foundation metadata.

The Lean and TCSlib rows use Apache-2.0. Set.mm uses CC0-1.0. The corpus carries the exact upstream CC0 text and Apache-2.0 attribution. The Formal Conjectures index reads the Apache-2.0 checkout at `7efc6d1bc4e8a3ade51d63269ac108058fd6f3cc` under the declared Lean 4.33.1 profile. It records upstream status and proof-link annotations with source file digests, and assigns `source-metadata-only` verification. An upstream “research solved” annotation can accompany an admitted theorem with an external proof reference.

## Validation and updates

`pipeline.formal_update diff` compares statement and body fingerprints and distinguishes absent declarations from modules outside the selected scope. Replaying Lean-SMT's four-module predecessor against the 71-module profile preserved all 370 observations and added 2,852 newly observed declarations. A controlled test covers proof-body changes, removals, additions and scopes that stop being observed. `pipeline.formal_update observe` reports the stable, revision, and distinct module-observation identities. The previous Mathlib collision policy and reviewed provenance remain in use.

The pinned-generation archive and restore commands use the inventory and its SHA-256 for all content. The selector finds physical RDF shards from reviewed concept links, and fetch verifies each download before installing it. The downstream profile probes cross-foundation navigation before and after adding the Metamath shard, Metamath proof premises and axioms, HashMap insertion and its premises, and Lean-SMT arithmetic and preprocessing.

The [recovered generation manifest](../formal/corpus-manifest-rc4-recovery.json) reconciles **58,745 declarations**, 3,993,396 RDF statements and 52,505 native candidate rows. All RDF shards parsed and all inventory and compressed checksums matched. It exposes 60 reviewed alignments across 49 concepts from the sources physically present. Its 70-file archive is 157,409,280 bytes with SHA-256 `803b33854f0cc9c84bc4e655d94d14d281b5380ad33b2d429928e9602532833e`. Restoration into a fresh directory reproduced all counts. A local HTTP rehearsal recovered 11 manifest-listed shards and rights files, totaling 51,777,597 bytes, and checked reverse lookup of `df-xp` from the restored catalog.

The [Fuseki and TDB2 rehearsal](../formal/fuseki-rc4-recovery.json) stored **3,949,100 quads** in 1,747,656,334 bytes. Peak Java RSS was 2,180,056 KiB. Four representative queries took 99–204 ms. The product query returned only the Lean witness before the incremental Metamath shard load and then returned both foundations. Restart took 13.722 seconds and all query row counts were stable. The corpus check exercised every recovery shard. The Fuseki benchmark exercised the selected shards for the named concepts.

The canonical SHACL check passed. A clean isolated rebuild reproduced all six canonical files byte for byte. The first complete regression run passed 133 tests. The cross-system fixture run passed all four focused tests, including the two new tests for changed proof bodies and source annotation scope. The [run evidence](../formal/run-rc4-recovery.json) and [coverage matrix](../formal/coverage-native-rc4-recovery.json) retain the measured state.

## Distribution and remaining limits

GitHub's tagged release workflow requires a stable commit accepted on `main`. Release assets have a 2 GiB limit per asset and allow up to 1,000 assets per release. Public Actions artifacts have bounded retention of up to 90 days. A versioned HTTPS object store can serve the same immutable generation directory and selective shard URLs. Its cost depends on storage region, retained versions, requests and egress. The available network path returned 403 for the GitHub Releases API and `api.curricula.live`. Offsite storage and production compatibility remain open. [GitHub Releases](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) · [Actions retention](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization) · [Example object-store pricing](https://aws.amazon.com/s3/pricing/)

The rebuilt native corpus covers deliberately selected Lean modules, including the entire pinned Metamath database. It lacks the complete Assignment 003 Mathlib, CSLib, Batteries, Core and Std batches that were present in the interrupted workspace. Reinstating those inputs, verifying a durable offsite copy, extending TCSlib coding and Boolean analysis, and testing the remainder of Lean-SMT are outstanding release qualifications. The expanded semantic ledger and generation reports are on the feature branch.
