# Assignment 004 implementation report

The qualified corpus contains **888,111 declarations**, **49,085,553 RDF statements**, and **169,760 candidate declarations**. It combines the five replayed primary Lean libraries with Lean-SMT, Metamath set.mm, TCSlib and Formal Conjectures. GitHub Actions verified the RDF and restored the archive into a fresh directory. [Qualification run](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46302891274) · [Machine-readable evidence](../formal/rc4-final-validation.json)

## Native inventories

| Source | Modules processed / inventoried | Discovered declarations | Imported | Excluded | Failed | Revision |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Lean Core | 1,920 / 1,920 | 161,700 | 161,700 | 0 | 0 | `611c117` |
| Lean Std | 499 / 499 | 50,852 | 50,852 | 0 | 0 | `611c117` |
| Mathlib | 8,713 / 8,713 | 592,212 | 592,057 | 155 | 0 | `fc4f59e` |
| CSLib | 307 / 307 | 16,891 | 16,891 | 0 | 0 | `22b3963` |
| Batteries | 187 / 187 | 9,023 | 9,023 | 0 | 0 | `b4b25a3` |
| Lean-SMT | 130 / 159 | 5,453 | 5,453 | 0 | 0 | `253c923` |
| Metamath set.mm | 1 / 1 | 51,546 | 51,546 | 0 | 0 | `4ff0bac` |
| TCSlib | 14 / 1,014 | 580 | 580 | 0 | 0 | `0fbb65f` |
| Formal Conjectures | 1 / 2,188 | 9 | 9 | 0 | 0 | `7efc6d1` |

The primary replay processed all 11,626 pinned modules with Lean 4.36.0 and imported 830,523 declarations. Compared with Assignment 003, Mathlib has five fewer declarations. The partition comparison locates two in Computability, two in RingTheory and one in Algebra. The private, generated and theorem counters each decreased by five. The original archive is needed to determine the exact declaration identities. [Primary replay](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46278241620) · [Source pins and licenses](../formal/sources.json)

- **TCSlib.** The Lean 4.25.0 profile extends from Word RAM to Kruskal, coding bounds and Boolean function analysis. Kruskal's audited results concern connectivity preservation and weight comparisons with connectivity-preserving lists of input edges. The coding modules include the Singleton and Hamming bounds, entropy and Gilbert–Varshamov. The Boolean modules include decision trees, Fourier–Walsh expansion and Parseval. The profile contains 389 compiled theorems with bodies. [Native profile evidence](../formal/tcslib-native-rc4.json)
- **Lean-SMT.** Matching the runner's Clang and libc++ versions resolved the lean-cvc5 binding problem. The pinned Lean 4.36.0 main revision reconstructed three cvc5 1.3.2 UNSAT certificates covering integer order, congruence and propositional reasoning. Lean's axiom checks reported only `propext`, `Classical.choice` and `Quot.sound` for those examples. The broader native catalog labels five direct admissions and one transitive admission. [Solver rehearsal](../formal/lean-smt-native-rc4.json) · [Native extraction](../formal/lean-smt-extraction-rc4.json)
- **Formal Conjectures.** The Lean 4.33.1 complexity module contains nine native declarations. The three conjectures have separate source-reported open and direct-admission statuses. The full source annotation index covers 8,936 annotations across 1,902 files. [Native verification](../formal/formal-conjectures-native-validation-rc4.json)
- **Metamath.** The pinned Metamath 0.200.pre checker verified 48,458 proofs. The remaining 3,088 entries carry their native axiomatic-entry status. The Lean sources are under Apache-2.0 and set.mm is under CC0-1.0. [Corpus notice](../formal/NOTICE.md)

## Semantic integration and evaluation

The canonical ontology grew from 3,101 to 3,122 concepts after `b36dc1e`. The Assignment 004 ledger gained 43 reviewed alignments and 15 relationships, reaching 285 reviewed alignments and 100 relationships. With the earlier ledger included, the combined corpus resolves all 343 reviewed alignments across 261 concepts. It retains four candidate decisions and 14 rejections. The rebuilt queues contain 15,255 declaration families, of which 1,404 have existing-concept hints. They also contain 139,826 dependency leads and ranked candidates for 418 canonical concepts. [Semantic ledger](../formal/semantic-expansion.json) · [Qualification evidence](../formal/rc4-final-validation.json)

The 32-query diagnostic included 12 computer science, 12 mathematics, four logic and four statistics queries. Source aliases and a penalty for generic conversion names increased ranked-query coverage from five to seven and useful first results from four to seven. The review promoted eight alignments and recorded three rejections. [Diagnostic audit](../formal/discovery-review-rc4-pilot.json)

The separate 16-query holdout used eight computer science and eight mathematics queries. Six mathematics queries returned useful scoped first results. In computer science, seven queries produced no ranked witness and the remaining query ranked a polynomial-time computability witness first for the general Turing machine concept. Known native witnesses such as `WordRAM.exec` and the CSLib full-beta progress theorem were among the missed results. These counts measure retrieval and first-result usefulness on the declared sample. [Holdout evidence](../formal/rc4-final-validation.json)

## Validation, performance and retention

The canonical build conformed to the ontology constraints, regenerated the four principal distribution files byte for byte in an isolated checkout, and passed 143 regression tests. The final corpus archive contains 644 files and 1,906,206,720 bytes. Its SHA-256 is `8c9b134befff1b362fab2d8cb4c0753951d4cb0a4cec50e12d166b2b9439e5ba`. A fresh restore reproduced the same corpus generation and counts. [Validation and checksums](../formal/rc4-final-validation.json)

Fuseki 5.6.0 loaded 5,614,521 RDF statements across 15 selected files. Measured load requests totaled 64.562 seconds. Ten competency queries returned their expected rows in 7–15 milliseconds, including the Lean–Metamath product comparison, Kruskal, Singleton, Fourier–Walsh and the open P versus NP statement with its admission status. The 2.45 GB TDB2 store reopened in 1.393 seconds. These measurements are for the concept-selected workload. [Fuseki results](../formal/rc4-final-validation.json)

The native batches, solver and TCSlib compilations, discovery queues, and full corpus archive were retained via checksum-verified downloads from the GitHub checkpoint store. The release remains in draft. The data-only checkpoint branch also retains secondary inputs and the solver rehearsal. Hosted Actions used existing repository permissions. Direct release API access from the execution VM was denied. [Draft checkpoint store](https://github.com/curricula-live/ontology-formal-sciences/releases/tag/untagged-8b7abbc60372e7e06b71) · [Secondary checkpoint branch](https://github.com/curricula-live/ontology-formal-sciences/tree/checkpoints/rc4-native-inputs)

## Commits and remaining work

Key commits include [`b3be6ba`](https://github.com/curricula-live/ontology-formal-sciences/commit/b3be6ba) for primary replay, [`63f0b5e`](https://github.com/curricula-live/ontology-formal-sciences/commit/63f0b5e) for Kruskal, [`bd428c2`](https://github.com/curricula-live/ontology-formal-sciences/commit/bd428c2) for coding theory, [`a37f669`](https://github.com/curricula-live/ontology-formal-sciences/commit/a37f669) for discovery review, [`a56e960`](https://github.com/curricula-live/ontology-formal-sciences/commit/a56e960) for conjecture integration, [`714b75d`](https://github.com/curricula-live/ontology-formal-sciences/commit/714b75d) for Lean-SMT extraction, and [`0ba6760`](https://github.com/curricula-live/ontology-formal-sciences/commit/0ba6760) for Boolean analysis. The generation binds to [`59f420b`](https://github.com/curricula-live/ontology-formal-sciences/commit/59f420b).

The original VM, its review queue and its declaration-level archive remain unavailable. At the pinned Lean-SMT revision, 29 optional modules lack compiled artifacts because of upstream elaboration errors, including a private `Simp.Context` constructor. TCSlib and Formal Conjectures have selected native profiles, with 1,000 and 2,187 inventoried modules outside selection. The held-out computer science results identify a continuing coverage and ranking gap. [Specialized source replay](https://github.com/curricula-live/ontology-formal-sciences/actions/runs/46301627642) · [Review evidence](../formal/rc4-final-validation.json)
