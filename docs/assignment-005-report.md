# Assignment 005 implementation report

Assignment 005 qualified **918,654 formal declarations**, **50,453,374 RDF statements** and **3,203 canonical concepts**. The combined corpus resolves **469 reviewed formal alignments across 353 concepts**. It includes the complete five primary Lean inventories, the inherited Metamath and Lean-SMT sources, and the expanded TCSlib, Formal Conjectures and Rocq inventories. [Hosted qualification](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46515551996) · [Machine-readable results](../formal/rc5-final-validation.json)

## Computer science retrieval

The hybrid ranker uses canonical labels and aliases together with declaration names, native modules, documentation, normalized terminology and elaborated signatures. It distinguishes models and algorithms from incidental uses of the same words. The previous ranker often required an intact name or documentation phrase and filtered broad namespaces. That omitted `WordRAM.exec`, whose signature renders the step budget as an unnamed natural number. Its documentation supplies the missing bound. The tokenized name and native typing judgment provide the evidence for CSLib’s full-beta progress theorem. The model-aware ranker also distinguishes a native Turing machine type from computational complexity properties of a machine. [Ranker](../pipeline/formal_retrieval.py) · [Regression cases](../tests/test_formal_retrieval.py)

Candidate generation retains field-level evidence. Native Lean expression dependencies also supply bounded, revision-owned links within declaration families. Those links lead to review and carry the precise target fingerprint. Canonical assertions use the reviewed typed statements and the scopes recorded in the ledger. [Discovery implementation](../pipeline/formal_discovery.py) · [Decision ledger](../formal/semantic-expansion.json)

The three evaluations used disjoint deterministic cohorts with separate computer science and mathematics strata. The sampling salt selected concepts after each ranker revision was fixed. The cohorts included previously reviewed witnesses, multiple reviewed witnesses where the stratum was available, ambiguous labels and concepts with unreviewed coverage. All ranker comparisons in this table use the exact Assignment 004 catalog. “Ranked” counts any returned candidate. “At 3” and “At 8” count a previously reviewed witness at or above that rank within the known-target subset.

| Fresh cohort | Discipline | Queries / known targets | Ranked, old → hybrid | Reviewed at 3 | Reviewed at 8 |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Computer science | 20 / 10 | 7 → 9 | 3 → 6 | 3 → 6 |
| 1 | Mathematics | 20 / 10 | 7 → 9 | 1 → 2 | 1 → 2 |
| 2 | Computer science | 20 / 10 | 1 → 7 | 1 → 4 | 1 → 5 |
| 2 | Mathematics | 15 / 5 | 4 → 6 | 1 → 1 | 1 → 1 |
| 3 | Computer science | 20 / 10 | 2 → 6 | 1 → 3 | 1 → 3 |
| 3 | Mathematics | 15 / 5 | 6 → 8 | 1 → 0 | 1 → 1 |

On the third cohort, review of the first results found 5 useful computer science answers out of 20 with the hybrid ranker, versus 2 with the previous ranker. It found 5 useful mathematics answers out of 15, versus 6. Useful scoped results include the Nerode-state minimality criterion, the finite-union characterization of omega-regular languages and an undirected path definition in Metamath. The remaining errors include confusing PAC sample complexity with computational complexity and surfacing an incidental algebraic geometry structure for “natural transformation.” These usefulness judgments were made during this assignment and were separate from the ranker's retrospective match to an existing alignment. [Cohort 1](../formal/rc5-retrieval-v1.json) · [Cohort 2](../formal/rc5-retrieval-v2.json) · [Cohort 3 and case judgments](../formal/rc5-retrieval-v3.json)

The earlier eight computer science cases were used to diagnose the ranker and separately retested. The final ranker returned candidates on seven, with six useful first results. Four previously reviewed targets rose to rank one, including `WordRAM.exec` and full-beta progress. The native single-tape Turing machine and Mathlib’s many-one reducibility were also useful first results. General sorting still surfaced a deduplication operation first, and topological sorting still had no ranked result. The fresh cohorts provide the independent comparison.

## Scientific knowledge and source coverage

The canonical package grew from **3,122 to 3,203 concepts**. The 81 additions include 63 in computer science, 17 in mathematics and one in logic. The assignment added 126 reviewed formal alignments and 43 explicitly reviewed scientific relationships. The 45 alignment decisions beyond the primary witness for each new concept touch 28 existing concepts and ten newly created concepts. Review used native types, documentation and source bodies where a definition’s signature alone left its meaning unclear. The ledger preserves the exact declaration, source revision, signature fingerprint and rationale. [Decision ledger](../formal/semantic-expansion.json) · [Native evidence](../formal/semantic-evidence.json) · [Classification and review](../reviews/quality/semantic-expansion/coverage.json)

- **Computing.** New neighborhoods cover machine models and reductions, infinitary automata, SKI and typing preservation, oracle-query algorithms, monadic weakest-precondition soundness, pseudo-consensus, information-theoretic privacy and PAC sample complexity. Examples bind the comparison-query merge-sort evaluation to ordinary list merge sort and bind the pseudo-consensus counterexample to its one-fault premise. [Typed review queue](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46464460618) · [Reviewed changes](https://github.com/curricula-live/ontology-formal-sciences/commit/13f15c1)
- **TCSlib.** The native additions cover the finite-source leftover hash lemma, coding volume and distance bounds, the KKL and Friedgut junta results, circuit value evaluation, circuit satisfiability, Tseitin gate constraints and depth or fan-out bounds for circuit transforms. The 14 overlapping names in the upstream graph theory chapters had separately compiled observations. The reviewed selection preserves one stable catalog identity per name and records each scoped alternative with its native module and checksum. Published Word RAM observations were retained when extension profiles overlapped. [Information source](../formal/rc5-tcslib-information.json) · [Boolean source](../formal/rc5-tcslib-boolean.json) · [Computation source](../formal/rc5-tcslib-computation.json) · [Observation audit](../formal/rc5-tcslib-observation-audit.json)
- **Formal Conjectures.** Seven source-reported open statements received typed links with their direct admission preserved. They concern exact square-root sum comparisons, the Ramsey number R(5,5), linear arboricity, graph configurations and the extended Riemann hypothesis. The expanded native evidence preserves source categories and linked external proof references separately. For example, the source labels its generalized Riemann hypothesis entry “research solved” and names an external formalization. The local declaration is directly admitted. The linked project was outside this assignment’s proof-checking workflow. [Source checkpoint and review](../formal/rc5-conjectures.json) · [Upstream entry](https://github.com/google-deepmind/formal-conjectures/blob/7efc6d1bc4e8a3ade51d63269ac108058fd6f3cc/FormalConjectures/Millennium/RiemannHypothesis.lean#L83)
- **Rocq.** The adapter uses the pinned Rocq 9.2 image, compiler `.glob` exports matched against the source digest, compiled interfaces and Rocq `Check` and `Print Assumptions`. The repository includes the upstream MPL-2.0 notice. Mathlib and Rocq now share the canonical many-one reduction entry. Mathlib has primcodable domains and a separate computability witness. Rocq uses an existential map of types and pointwise equivalence in its synthetic setting. The Rocq proof of undecidability transport and the Post correspondence result are both closed under the global context. The conclusions use the library’s synthetic criterion relative to machine halting. [Source metadata](../formal/rc5-rocq-pilot.json) · [Cross-foundation decisions](https://github.com/curricula-live/ontology-formal-sciences/commit/b06f4db) · [License](../formal/rocq-undecidability-MPL-2.0.txt)
- **Lean-SMT.** Two additional cvc5 1.3.2 UNSAT certificates were reconstructed and kernel-accepted in Lean 4.36.0 using the pinned upstream `no_mathlib` revision. They cover 32-bit bitwise conjunction commutativity and universal instantiation, with the three reported standard Lean axioms and no admitted dependency. A four-bit wraparound case was UNSAT in cvc5 and left unsolved Lean goals. These logs record solver behavior and in-Lean reconstruction. No independent external certificate checker was run for these two proofs. The main source inventory remains at 130 of 159 modules. The optional modules still encounter upstream errors such as use of the private `Simp.Context` constructor. [Validation evidence](../formal/lean-smt-extension-rc5.json) · [Accepted transcript](../formal/lean-smt-proof-rc5.txt) · [Wraparound transcript](../formal/lean-smt-wraparound-rc5.txt)

The canonical package passed **150 tests**, conformed to SHACL and rebuilt byte for byte in a clean checkout. The broad Rocq run processed 640 of 700 tracked source modules and imported 13,881 of 14,483 exported global observations. The 602 failed native probes are recorded in the source inventory. The standalone RDF check parsed 202,532 statements. The two Lean-SMT extension proofs also replayed byte for byte on a fresh runner using restored compiled dependencies. [Canonical checks](../formal/rc5-semantic-validation.json) · [Rocq native checks](../formal/rc5-rocq-broad.json) · [Lean-SMT restore-only replay](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46518436884)

| Native source | Modules processed / inventoried | Observations | Imported | Excluded | Failed probes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Lean Core | 1,920 / 1,920 | 161,700 | 161,700 | 0 | 0 |
| Lean Std | 499 / 499 | 50,852 | 50,852 | 0 | 0 |
| Mathlib | 8,713 / 8,713 | 592,212 | 592,057 | 155 | 0 |
| CSLib | 307 / 307 | 16,891 | 16,891 | 0 | 0 |
| Batteries | 187 / 187 | 9,023 | 9,023 | 0 | 0 |
| Lean-SMT | 130 / 159 | 5,453 | 5,453 | 0 | 0 |
| Metamath set.mm | 1 / 1 | 51,546 | 51,546 | 0 | 0 |
| TCSlib | 229 / 1,014 | 16,786 | 16,754 | 32 | 0 |
| Formal Conjectures | 73 / 2,188 | 497 | 497 | 0 | 0 |
| Rocq Undecidability | 640 / 700 | 14,483 | 13,881 | 0 | 602 |

The five complete primary Lean sources contribute 830,523 imported declarations. The project appended the broader Rocq batches to the pilot and preserved its already reviewed module observations. Rocq reported 8,544 theorems closed under the global context and 209 with global assumptions in the broader extraction. [Final inventory and native pins](../formal/rc5-final-validation.json) · [Rocq receipt](../formal/rc5-rocq-broad.json)

## Corpus validation, access and performance

The workflow rebuilt the combined corpus from restored native batch bytes and reconciled all five primary inventories. It checked the full RDF, compressed and logical hashes, catalog integrity and every module’s declaration accounting. It independently resealed 357 native witness records and matched all 469 reviewed links. The discovery export contains 174,076 candidate declarations, 18,285 declaration families and 149,708 revision-owned dependency leads. It ranked candidates for 261 computer science concepts and 528 mathematics concepts. The queues and review cohorts were retained by checksum. [Qualification and queue receipts](../formal/rc5-final-validation.json)

The draft release holds 15 verified tar parts totaling 1,975,255,040 bytes. The largest part is 956,774,400 bytes. The archive index SHA-256 is `32616f1753774543bae6adb202ae6dc9c78520fb4de1da41c75e454369bd1462`. GitHub verified each part by independently downloading it during upload. A separate TCSlib-only retrieval restored two parts, including the metadata. The complete archive reconstructed generation `b48fba25cd30777f713149938bfdd524fba614950e2dba89716a97203295ab90` with matching counts. [Archive index and receipts](../formal/rc5-final-validation.json) · [Unpublished checkpoint store](https://github.com/curricula-live/ontology-formal-sciences/releases/tag/untagged-8b7abbc60372e7e06b71)

Fuseki 5.6.0 loaded 22 concept-selected files and stored 5,881,256 RDF statements. The HTTP load requests totaled 67.732 seconds. All 15 competency queries passed, including Lean–Rocq many-one reduction, Lean–Metamath products, circuit satisfiability, Kruskal, coding, Boolean influence, explicit assumptions and source-reported open problems. Across ten warm requests per query, the median per query ranged from 4.337 to 5.655 ms. The highest per-query p95 was 10.269 ms. The TDB2 store used 2,677,463,090 bytes and reopened in 1.246 seconds with identical answers. Peak Java resident memory was 3,823,680 KiB. [Fuseki measurements and workload](../formal/rc5-final-validation.json)

Given the archive index and its checksum-verified parts, a repository checkout can restore the generation and plan the shards for a reviewed concept.

```sh
python -m pipeline.formal_archive_parts restore INDEX PARTS CORPUS
python -m pipeline.formal_select plan CORPUS --concept many-one-reduction
```

With only the metadata and TCSlib parts present, the same restore command accepts `--source tcslib` for independent source retrieval. [Archive and shard contracts](../pipeline/formal_archive_parts.py) · [Consumer](../pipeline/formal_select.py)

The native source inventory records five fewer Mathlib declarations relative to Assignment 003. All 8,713 pinned Mathlib modules were processed, with the same 155 excluded observations and zero failures. The three affected partition counts are lower by two in Computability, two in RingTheory and one in Algebra. The public candidate and source-range counts agree. The draft-store comparison matched all 13 historical raw batch module sets, with five byte-identical batches. It did not find the exact original archive. The differences in private, generated/internal and theorem counters are consistent with a change in generated theorem observations. The missing names and exact cause remain unresolved. [Assignment 003 manifest](../formal/corpus-manifest-v12.json) · [Historical draft and batch check](../formal/rc5-historical-reconciliation.json) · [Prior reconciliation](../formal/rc4-primary-replay.json)

The production compatibility check was blocked by the workspace’s HTTP CONNECT proxy, which returned 403 for `https://api.curricula.live/`. The existing Curricula RDF package contract and checksum-gated shard reader were exercised locally. The Fuseki results apply to the measured selected workload. Full-corpus TDB2 loading and the production API were outside verified coverage.

## Synchronized milestones and remaining coverage

| Change | Commit |
| --- | --- |
| Hybrid retrieval and its holdout workflow | [`01a08ae`](https://github.com/curricula-live/ontology-formal-sciences/commit/01a08ae) |
| Documented step budgets and revision-owned family hints | [`c9ae2ea`](https://github.com/curricula-live/ontology-formal-sciences/commit/c9ae2ea) |
| Native algorithms and machine model ranking | [`9590685`](https://github.com/curricula-live/ontology-formal-sciences/commit/9590685) |
| Source-partition archive and restore | [`b6f8f43`](https://github.com/curricula-live/ontology-formal-sciences/commit/b6f8f43) |
| Expanded TCSlib and conjecture profiles | [`dd821fa`](https://github.com/curricula-live/ontology-formal-sciences/commit/dd821fa) |
| Information, coding, algorithms and mathematics decisions | [`16a4d9e`](https://github.com/curricula-live/ontology-formal-sciences/commit/16a4d9e) · [`13f15c1`](https://github.com/curricula-live/ontology-formal-sciences/commit/13f15c1) |
| Boolean influence, conjecture and circuit complexity decisions | [`ecfd0bf`](https://github.com/curricula-live/ontology-formal-sciences/commit/ecfd0bf) · [`c69b835`](https://github.com/curricula-live/ontology-formal-sciences/commit/c69b835) |
| Rocq native proofs and Lean–Rocq navigation | [`0a806dd`](https://github.com/curricula-live/ontology-formal-sciences/commit/0a806dd) · [`b06f4db`](https://github.com/curricula-live/ontology-formal-sciences/commit/b06f4db) |
| Expanded combined inputs and qualification | [`0690601`](https://github.com/curricula-live/ontology-formal-sciences/commit/0690601) · [`6da1ada`](https://github.com/curricula-live/ontology-formal-sciences/commit/6da1ada) |
| Durable Lean-SMT runtime and replay | [`dbb7baa`](https://github.com/curricula-live/ontology-formal-sciences/commit/dbb7baa) · [`459c719`](https://github.com/curricula-live/ontology-formal-sciences/commit/459c719) |

Remaining work includes formal source coverage outside the selected profiles, retrieval errors on general sorting and complexity terminology, the original Mathlib archive discrepancy and deployment compatibility under production access. [Development handoff](development-handoff.md)
