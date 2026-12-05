# Pre-university curriculum Pass 2

This candidate builds on Pass 1 at `0e4d7cfb056c6ee2724255a30a143ffd7231563f`.
It publishes 82 topic placements, each with a public evidence assertion,
plus one taxonomy replacement evidence assertion. The canonical vocabulary
still has 3,241 concepts. Placement statements use
`education:curriculumMapping` in the provenance graph, with publisher,
programme, course, edition, grade or stage, section and a cited page.
A placement describes topic coverage in an edition. It carries no SKOS
equivalence, prerequisite or alignment endorsement.

| Curriculum | Placements | Evidence scope |
| --- | ---: | --- |
| Cambridge IGCSE 0478 | 8 | 2026–2028 v6, programming and arrays, §§8.1–8.2 |
| Cambridge International AS & A Level 9618 | 11 | 2027–2029 v2, AS content, §§9–11 |
| AP Computer Science A | 10 | Fall 2025, units 1, 2 and 4 |
| AP Computer Science Principles | 7 | Fall 2023, Big Ideas 2 and 3 |
| K–12 Computer Science Framework | 7 | 2016, pp. 113 and 121 of the PDF, grades 3–5 and 6–8 |
| Romanian Bacalaureat Informatics | 14 | OMECTS 4800/2010 annex 2, the 2011 mathematics-informatics syllabus |
| Romanian lyceum, intensive Informatics | 9 | OMEC 4370/2026 annexes 8–11, classes IX/X/XI/XII have 3/3/1/2 placements, with progressive application from the class IX 2026–2027 cohort |
| Romanian lyceum, digital and media literacy | 2 | OME 4800/2022 annex 1, optional across classes IX–XII |
| IB Diploma Programme Computer science | 5 | 2027 first assessment subject brief, common SL/HL content and a distinct HL-only abstract data types placement |
| Pearson Edexcel International Advanced Level | 9 | 2026 first teaching, XCP01/YCP01, IAS topics 2, 4 and 8 |

The ledger cites verified private originals. Its rights entries identify
the editorial citation channel and source terms. Cambridge, AP, IB and
Pearson placements use only independent topic references with bibliographic
locators. The K–12 framework's CC BY-NC-SA 4.0 governs its source text and
adaptations. Only selected independently authored factual topic citations
enter this candidate, with attribution. Romanian official orders use the
same Article 9(b) placement basis as Pass 1. For the intensive Informatics
annexes, the ledger stores both the page of each hashed Tower extract and
the page of the full published Gazette. The full Gazette URL points to a
public mirror of the official issue.

The [pending acquisition and rights ledger](../reviews/pending/preuniversity/pass2-source-gaps.json)
records exact sources and gaps. Cambridge 0059 and 0860 Stage Frameworks
remain behind the registered-school support hub. The official CSTA 2026
PDF was acquired and checksum-verified on Paradis, and kept privately under
its BY-NC-SA terms. The 6930/2025 final annex fetch returned 403 from all
three available workspaces. The approved 4370/2026 intensive track is
separate from that blocked source and uses the verified final Gazette
excerpts already in the corpus. Issue and track scope remain explicit
for the Bacalaureat 2011 syllabus. Full IB guides, other exam-board
editions, and the Teach Computing acquisition hold remain open.

## Number taxonomy revision

[The separate taxonomy commit](https://github.com/curricula-live/ontology-formal-sciences/commit/6c70813545a4ad3cd5c8c2950b6cf0373363598a)
retains `ontomath-pro-e2114`. Its source is the [pinned OntoMathPro E2114 class](https://github.com/CLLKazan/OntoMathPro/blob/ebb4083adec275e079bb6210df24cfcd11d2767c/OntoMathPro.omn#L2516-L2524).
E2114 subclasses E34, Mathematical knowledge object. The imported broader
edge came from the Curricula `scope.tsv` editorial collection for Number
theory. The candidate uses Mathematics as its broader editorial topic.
The Number theory edge and its inverse leave the active graphs. The old
edge remains as superseded provenance with the source module digest.

## Reproduce the release

The [approval ledger](../reviews/approved/preuniversity-curriculum-pass2.json)
pins each private member, SHA-256, local replay file name, and locator.
Stage the originals at those local file names outside Git. Pass 1 remains
the source reconciliation for the existing archives.

```sh
python -m pipeline.curate.curriculum /private/pass2-originals
python -m pipeline.cli build
python -m pipeline.package_check dist
python -m pipeline.curriculum_delta /private/pass1/dist dist /tmp/pass2-delta.json
tar -xzf integration/formal-consumption-rc6.tar.gz -C /private/rc6-projection
python -m pipeline.formal_requalify /private/rc6/dist dist /private/rc6-projection \
  /tmp/pass2-projection /tmp/pass2-projection.tar.gz /tmp/pass2-projection-report.json
cmp /tmp/pass2-projection.tar.gz integration/formal-consumption-preuniversity-pass2.tar.gz
```

Requalification checks the independently pinned RC6 canonical package and
projection, the exact source alignment graph and formal decision ledger,
and asserted and inferred statements incident to all 353 projected
concepts. It checks all 469 reviewed links and all 395 declaration
identities and fingerprints. The 15,240 dependency observations and
license payloads remain byte-identical in the requalified projection.
The new manifest binds the reviewed-only projection to this candidate.
Native shard selection is empty.

## Java staging and deployment handoff

The staging pair uses the unmodified Java 25 API
`curricula-live/api.curricula.live@2dda73fc5767f3ec6f01e35864f50293e80eece6`.
The release artifacts are the canonical files in `dist/`, canonical
`LICENSE` and `NOTICE.md`, and the reviewed-only supplement in
`integration/formal-consumption-preuniversity-pass2.tar.gz`.
The staging bundle follows the existing managed installation receipt
contract, with `canonical/`, `reviewed/` and `receipt.json`.
Verify the receipt digest before using the Java operator commands.

```sh
export CURRICULA_RDF_STORE=/staging/curricula-rdf
java -jar /staging/curricula-api.jar knowledge-install /staging/pass2-bundle RECEIPT_SHA256
java -jar /staging/curricula-api.jar knowledge-select RECEIPT_SHA256
java -jar /staging/curricula-api.jar knowledge-status
```

Run the operator during a stopped API window on an isolated staging store.
Start the API with the chosen store, then check
`/api/v1/knowledge/publication` and
`/api/v1/knowledge/formal/publication` against the receipt. The committed
[HTTP smoke harness](../integration/smoke-curriculum-pass2.py) exercises
the managed staging installation and a separate legacy installation that
deliberately pairs the candidate canonical package with the RC6 supplement.
It expects HTTP 409 `INCOMPATIBLE_PUBLICATION` for the old pair. Production
approval and activation remain in the deployment workflow.

## Candidate artifact pins

| File | SHA-256 |
| --- | --- |
| Canonical `dist/manifest.json` | `3ffbb04038b5a596f6d2919a627b1347f020277c30c79b075b66ccd0bc6187dc` |
| Canonical six-file archive | `e8d16610be81a1026792613da34a1bdd6d7a9f9c60581c5b5ce8565569a8e6ae` |
| Reviewed projection manifest | `76ebcb0aac1f16a3af9ea536dc3d73bf6b25e7cde24094c3f255459044be4b43` |
| Reviewed projection archive | `9f092d561a569a0508e91995f31c2c0ac8a88b51b0f82ddf9207ee08659df166` |
