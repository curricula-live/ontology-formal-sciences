# Semantic Expansion candidate

The development milestone is **v1.1.0-rc.3**. The canonical manifest uses version `1.1.0`, candidate status, and Foundation maturity under `curricula.rdf-release/v1`. The complementary package remains `curricula.formal-corpus/v1`.

## Native corpus

The release uses Lean 4.36.0. The local Lake build completed after the earlier cache access returned HTTP 403. The resumed extraction reused every successful prior batch, added 3,220 remaining Mathlib modules, and then extracted the umbrella `Mathlib` module on its own.

| Source | Modules processed / eligible | Declarations imported |
| --- | ---: | ---: |
| Lean Core | 1,920 / 1,920 | 161,700 |
| Lean Std | 499 / 499 | 50,852 |
| CSLib | 307 / 307 | 16,891 |
| Batteries | 187 / 187 | 9,023 |
| Mathlib | 8,713 / 8,713 | 592,062 |
| Lean-SMT | 4 / 159 | 370 |
| **Total** | **11,630 / 11,785** | **830,898** |

Assignment 002 imported 506,090 declarations. The interruption checkpoint had 664,437. The final catalog contains 830,898 unique declarations across the six sources. Lean-SMT accounts for 155 modules outside the selected profile.

Mathlib produced 155 repeated declaration observations. The corpus reconciles identical generated observations across batches. Two instance names occur with different proof bodies in distinct modules. The prior `Mathlib.CategoryTheory.Abelian.Monomorphisms` revisions keep their published identifier. The corpus records the `Mathlib.CategoryTheory.Abelian.CommSq` observations in its inventories and directs references that resolve there to distinct excluded-observation IRIs. The two review decisions pin full raw record checksums in `formal/declaration-observation-policy.json`.

Source revisions, raw batch plans and checksums are in `formal/native-inputs-v12.json`. The exact packaged inventory is in `formal/corpus-manifest-v12.json`. The measured discipline matrix is `formal/coverage-native-v12.json`.

## Editorial changes

The canonical package grows from 2,965 to 3,078 concepts, adding 77 in computer science, 31 in mathematics, and 5 in logic. The expansion ledger admits 175 reviewed formal alignments, enriches 39 existing concepts, and supports 77 cited relationships. It retains two candidate and six rejected alignments. Including the previous 58 reviewed links, the complementary corpus carries 233 reviewed alignments across 187 concepts. The ledger and its pinned statements are in `formal/semantic-expansion.json` and `formal/semantic-evidence.json`.

| Neighborhood | Examples of verified scope |
| --- | --- |
| Automata and languages | Finite-state nondeterministic Büchi recognition, three omega-regular closure results, syntactic congruence and monoids, subset determinization, bounded state elimination, and two-way complementation. The finite-word Nerode right congruence and two-sided syntactic congruence have separate identities. |
| Replication and concurrency | Abstract executions, session guarantees, the scoped implications from linearizability to sequential consistency and from sequential consistency to causal consistency, and CCS congruence and parallel commutation. |
| Sorting and data structures | Batteries heapsort, permutation preservation, the transitivity premise for sorted output, the array max-heap invariant, and transitivity-qualified cardinality and minimum-key queries on tree maps. |
| Circuits and computability | De Morgan gate basis, depth and fan-in bounds, Shannon and Lupanov size bounds, the quotient representation of Turing machine half-tapes, and correctness of the TM1-to-TM0 translation. |
| Proof reconstruction | Std LRAT checker soundness and Lean-SMT’s binary resolution on list clauses, with explicit complementary pivots. |
| Mathematics | Uniform and pseudometric spaces, filter convergence, well-founded relations, category theory, semiring actions and localizations, and Noetherian modules. The probability-measure concept links to its mass-one predicate. |

Every admitted definition or result has a pinned declaration name, owner module, elaborated statement and digest. New scientific assertions carry clause-specific scope and source provenance. Type inheritance and term dependencies may contribute candidate evidence. The reasoning profile still computes only the documented SKOS inverses and symmetry.

## Discovery and evaluation

Before the interruption, the discovery run searched the 506,090-declaration baseline and emitted one record for each of the 3,051 canonical concepts. It retains 174 concepts with ranked candidates and records an explicit status for the others. Module and namespace grouping produced 576 families with existing-concept hints and 6,459 families for potential new concepts. The grouped examples include 58,392 dependency-based leads for editorial review.

A stratified sample held out 24 concepts from the admission ledger and examined each first-ranked candidate against its formal signature and upstream documentation. The refinement suppressed seven mismatches and two useful scoped results. Before refinement, 12 of 24 candidates offered direct or scoped support. After refinement, 10 of the 15 returned candidates did. Useful suppressed results concerned normal forms in the SKI calculus and prediction error in PAC learning. Ambiguous retained candidates include coverings of quivers, SAT-solver statistics and a fixed Unicode cardinality. The paired exercise diagnosed ranking errors and informed the refinement. Its small size and reuse place limits on generalizing the result.

After the interruption, a contextual review queue recovered both useful results that the first refinement had suppressed. Inclusion in that queue requires a matching name, a matching phrase in native documentation, and corroborating scope terms from the formal signature. A second sample, selected after freezing the ranking rules and excluding the first sample and the admission ledger, covered nine computer science and nine mathematics concepts. Four leads supplied direct support and ten supplied scoped support. Four remained unsuitable. These checks measure usefulness among sampled candidates.

The final discovery run searched all 830,898 imported declarations against 3,078 canonical concepts. It found primary leads for 273 concepts and contextual-only leads for two. It grouped 15,210 declaration families, including 1,294 with existing-concept hints and 13,916 for review as possible new families. Family records carry 139,577 dependency-based leads. The separate native declaration candidate queue contains 118,016 records.

The observations, candidate checksums and dispositions are in `formal/discovery-evaluation-v12.json`. Dependency relations and lexical similarities remain supporting evidence for further review. The canonical projection reads only the explicit editorial ledger.

## Validation and downstream use

Generation `84710252d0c899780de39c53768f002405e570b706c7e03ec2c5bb34c6e94245` contains 45,049,554 RDF statements. The build took 382.6 seconds from verified raw batches, including 327.4 seconds of RDF and JSONL serialization. The archive is 1,749,422,080 bytes across 532 files. Its SHA-256 is `081c61cc09287eb66c1e7a1bbadc239cf14f79e1bc3be56ba2a9b84d2a0a57b0`. Restoration into a fresh directory reproduced the corpus counts and supported both heapsort concept lookup and reverse lookup of `Turing.TM1to0.tr_eval`.

The corpus observes 16,209,828 proof dependency edges and 1,701,063 transitive axiom-use edges. Of 33,536,749 declaration dependency targets, 33,525,253 resolve to imported declarations. The remainder includes 11,482 targets in other pinned sources, 11 outside the selected scope, 2 excluded conflicting proofs and 1 environment-only targets. Verification metadata describes compiled declarations and records explicit assumptions. Independent rechecking of proof bodies remains out of scope for this generation.

Fuseki 5.6.0 loaded the canonical package, navigation graph and selected CSLib, Mathlib and Lean-SMT shards into TDB2. Uploading 218,485,725 bytes took 16.7 seconds and produced 517,711 stored quads. Nine representative queries returned in 9–63 ms. The theorem-discovery result survived a TDB2 reopen. The measurements in `formal/fuseki-v12.json` cover this selected load.

The complete corpus passed the RDF parse, logical digest, catalog, and inventory checks. Replaying the unchanged raw batch recipe returned the same generation in 6.1 seconds. All 131 regression tests passed with ROBOT. An isolated offline build reproduced the six canonical files byte for byte. The four-module Lean-SMT pilot produced the same raw hash on a fresh compile and extraction.

## Reproduce and inspect

The [native Lean reproduction guide](formal-library-integration.md) gives the toolchain, build commands, source pins and extraction protocol. The Assignment 002 checkpoint is `fb7fa39`. Merge `2dcd1e7` combines it with remote `e4cef29`. The merge retained RC3 rights rules and scientific reviews, regenerated the conflicting manifest and archived three old authoring-module digests. The historical RC3 packet is under `reviews/quality/rc3`. The successor packet is under `reviews/quality/semantic-expansion`.

```bash
python -m pipeline.cli build
python -m pipeline.package_check dist
ROBOT_JAR=/path/to/robot.jar python -m pytest -q
python -m pipeline.curate.formal_semantics /path/to/evidence-corpus --supplement /path/to/lean-smt-pilot
python -m pipeline.formal_discovery work/corpus work/semantic-discovery
```

For an incremental extraction, pass the newly compiled module names as repeated `--module` arguments and use a separate `--output`. A rerun of the same extraction plan reuses a batch when its recorded checksum matches. For the measured generation, the base and subsequent selections are recorded with the manifest and run data under `formal/`.

```bash
python -m pipeline.formal_incremental --base work/base-raw --delta work/delta-raw --output work/merged-raw
python -m pipeline.formal_smt_pilot /path/to/pinned/lean-smt /path/to/lean work/smt
python -m pipeline.formal_library build --raw work/merged-raw --raw work/smt --output work/corpus
python -m pipeline.formal_library check work/corpus
python -m pipeline.formal_library search work/corpus --concept heap-sort
python -m pipeline.formal_library search work/corpus --declaration Language.IsRegular.iff_finite_syntacticMonoid
python -m pipeline.formal_fuseki /path/to/fuseki-server.jar work/corpus --output work/fuseki.json
```

The build reuses verified raw extraction bytes. Serialization considers all imported revisions together so dependency targets can resolve as module coverage grows. Use `--require-complete` when the inputs consist of fully selected sources. The combined corpus includes the intentionally limited Lean-SMT pilot alongside the five complete source profiles. In search results, `reviewed`, `candidate` and `rejected` are explicit dispositions. Each result carries a stable declaration revision IRI.

### Archive and restore

```bash
python -m pipeline.formal_artifacts pack work/corpus /path/to/artifact-store
python -m pipeline.formal_artifacts restore /path/to/artifact-store/GENERATION.tar work/restored \
  --generation GENERATION --sha256 ARCHIVE_SHA256
```

The portable archive has one immutable filename per manifest digest and contains the source and module shards, module inventories, license notice, navigation data and SQLite catalog. Restore verifies the pinned manifest and every inventory entry, then activates the restored generation atomically. The checked-in manifest identifies the packages and shards for selective loading. The archive is retained in the workspace. Long-term independent storage remains pending. The same digest-named tar can serve as an immutable object in a project artifact store.

### Additional source checks

| Source | Observed scope and integration decision |
| --- | --- |
| LeanSAT | Archived upstream snapshot `b83b5d8631ee54bc913b0e6aaf44711c34a50e0d` uses an August 2024 nightly. Its verified SAT tooling moved to Std, which already supplies LRAT and bit-blasting declarations in the native corpus. [Upstream migration note](https://github.com/leanprover/leansat/tree/b83b5d8631ee54bc913b0e6aaf44711c34a50e0d) |
| TCSlib | Snapshot `0fbb65f2072e5cea340e1f69e0bdcd57cd56945b` targets Lean 4.25.0. Its Boolean function analysis and coding theory address coverage gaps. A separate toolchain and cross-revision module map would be required. [TCSlib snapshot](https://github.com/Shilun-Allan-Li/tcslib/tree/0fbb65f2072e5cea340e1f69e0bdcd57cd56945b) |
| Lean-SMT | Apache-2.0 snapshot `253c9233ae636fb2665b44f05f72909019eb8f7d` pins the same Lean and Mathlib versions. Direct source inspection found two Mathlib imports with no corresponding source file at the pinned revision. The full Lake build brings additional compatibility checks for Mathlib imports, Lean Auto and cvc5 bindings. The measured four-module, Lean-only pilot covers propositional and Boolean proofs. [Lean-SMT snapshot](https://github.com/ufmg-smite/lean-smt/tree/253c9233ae636fb2665b44f05f72909019eb8f7d) |
| Formal Conjectures | Apache-2.0 snapshot `7efc6d1bc4e8a3ade51d63269ac108058fd6f3cc` targets Lean 4.33.1. Its conjecture classifications and proof status warrant a separate ingestion adapter. [Formal Conjectures snapshot](https://github.com/google-deepmind/formal-conjectures/tree/7efc6d1bc4e8a3ade51d63269ac108058fd6f3cc) |

The Lean-SMT pilot adds a sixth source owner. Coding theory, end-to-end SMT proof reconstruction, verified systems and consensus remain underrepresented. Iteration 4 should review the highest-ranked Boolean function, transition, ordered-container and certificate families, then test a source-specific adapter on one gap with a pinned build and independent scientific review.
