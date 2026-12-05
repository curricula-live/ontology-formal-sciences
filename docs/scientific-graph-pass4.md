# Scientific graph Pass 4

This candidate starts at Pass 3 commit `d37789e21974c9c5c6e3e2e06d1168de4cc13c1e`. It adds 399 canonical concepts, 423 English definitions and 26 Romanian aliases across computing, mathematics, logic and statistics. The canonical graph reaches 3,856 concepts. The graph comparison requires preservation of every Pass 3 statement, identifier, redirect, rights exclusion and the 82 verified curriculum placements.

| Domain | Pass 3 | Pass 4 |
| --- | ---: | ---: |
| Computer science | 1,546 | 1,909 |
| Logic | 217 | 223 |
| Mathematics | 1,193 | 1,214 |
| Statistics | 501 | 510 |

The eleven batches cover programming, infrastructure, data structures, networks, hardware, digital logic, representation, databases, engineering, AI, defensive security terminology, ICT and web vocabulary, and elementary mathematics. Admission requires a distinct concept, an original editorial definition in English, a Romanian name, a subject placement and a reference. A canonical entry does not depend on a complete formal theory. The separate scientific relationship roster defines scoped operations, constituents, input types, representations and subtype or set-inclusion claims. Formal projection context protection holds canonical changes that would alter reviewed-library targets.

## Legacy census and educational inventory

The [concept reconciliation](../reviews/approved/pass4/reconciliation.jsonl) covers every one of the 1,997 historical scientific IRIs. The [formal reconciliation](../reviews/approved/pass4/formal-reconciliation.jsonl) covers all 892 formal definitions, 1,433 guarded class definitions, 85 algorithm specifications and 1,020 models. The [historical relation inventory](../reviews/approved/pass4/historical-relations.jsonl) lists identified relation profiles and selected direct scientific claims. Provenance ties reviewed re-expressions to historical record IRIs and includes direct scientific links recovered for gate behavior, stack and queue operations and disciplines, and binary carry and borrow. The old editorial association records create no scientific assertion by themselves.

The concept ledger identifies unresolved identity scope, potential duplication, specific historical modelling defects and records left unprocessed. Those labels carry different implications. In particular, unprocessed concepts have no positive or negative admission decision. Educational and source-rights restrictions still apply independently of the scientific identity. The two October 2026 legacy audits continue to block the defective historical tree-root definitions, TCP transport pseudocode and A* contract. The replacement tree-root characterisation explicitly assumes a connected, nonempty, acyclic, undirected graph with a designated vertex. The TCP profile is strictly RFC 9293 Figure 1 and recovers only versioned numeric header properties.

The [corpus receipt](../reviews/quality/scientific-pass4-corpus.json) counts lexical candidates after resolved synonyms have been collapsed to canonical identities. The scan covers all previously verified in-scope members scanned on the authorized devices, with exact archive and individual source digest verification at extraction. W001 Batches 1 and 2 have inventory metadata and no embedded originals. The corpus method matches the 1,997 English/Romanian legacy identities and an independently named supplemental term list. It measures those candidates across scanned documents; it leaves out-of-dictionary free-text concepts outside this inventory. A lexical occurrence supplies a research lead rather than identity, source citation approval, or a curriculum placement. Private originals, held Teach Computing material and candidate passage contents stay private. The prior source and rights gaps remain enumerated in the [Pass 2 acquisition ledger](../reviews/pending/preuniversity/pass2-source-gaps.json).

## Formal evidence and Java article projection

Pass 4 writes bounded scientific documentation directly into the canonical provenance graph. The public RDF contains 40 new characterisation records, including numeric observations, descriptive or guarded definitions, algorithm contracts, and nine mechanically checked conditional propositions. The truth-table checker reuses the bounded Boolean evaluator. The new set-inclusion rule only composes explicitly named, asserted inclusions of the four designated number sets under their usual embeddings. It supplies ordered reification IRIs for the premises. A checked derivation is distinguishable from a kernel-verified theorem and from the existing SKOS navigation derivations.

The established API supports `GET /concepts/{slug}/documentation` for definitions and `GET /concepts/{slug}/provenance?predicate=https://curricula.live/id/formal-sciences/vocab/hasScientificCharacterisation` for record discovery with stable record IRI, title, source and witness. J002 defines the optional `scientificArticle` payload. J003 at `e4a0842eaa845f5a87482f47cb849ebf1b639d07` defines editorial-neighbor navigation independently.

To add J002 projection in the Java agent, read the active canonical digest and the concept's provenance graph within the same dataset transaction as the documentation response. Follow the `hasScientificCharacterisation` relation and accept only records whose `dct:subject` equals the requested concept. Read the one `v:scientificArticleEntry` RDF JSON value on each record. Require release-authorized review state, unique HTTPS concept/evidence/rule IRIs, known J002 record types and bounds, and a resolved local premise for each checked derivation. Use the renderer's expression operators and limits. Carry the active digest at response level and in the article. Drop the article when there are no eligible entries, when a digest mismatches, or when prerequisites for a checked conclusion are unavailable. Apply the same projection to the slug and IRI paths. There is no Java change in this branch.

`article-candidates.json` contains the real evidence with `editorial-candidate` review state. `java-article-fixtures.json` illustrates the exact J002 payload for TCP header layout, rooted trees, prefix sums, number-set inclusion and Boolean absorption. Its fixture-only reviewed flags are synthetic and provide a renderer integration test. The candidate itself has no such review flags. Existing formal-library evidence remains available through the original Java endpoints.

## Staging and reproducibility

Use an archived Pass 3 release as `PASS3_DIST`, RC6 as `RC6_DIST`, and the unpacked `integration/formal-consumption-rc6.tar.gz` as `RC6_PROJECTION`. For private replay, point `LEGACY` at the pinned consolidated v1.0.0 JSON. Create an empty output directory `ARTIFACTS`.

```sh
python -m pipeline.reconcile_pass4 "$LEGACY" "$PASS3_DIST" "$RC6_PROJECTION"
python -m pipeline.cli build
python -m pipeline.package_check dist
python -m pipeline.pass4_delta "$PASS3_DIST" dist "$ARTIFACTS/pass3-delta.json"
python -m pipeline.competency > "$ARTIFACTS/competency.json"
python -m pipeline.formal_requalify "$RC6_DIST" dist "$RC6_PROJECTION" \
  "$ARTIFACTS/formal-projection" "$ARTIFACTS/formal-consumption-pass4.tar.gz" \
  "$ARTIFACTS/formal-qualification.json" --release formal-consumption-scientific-pass4
python -m pipeline.curate.profiles_pass4 dist "$ARTIFACTS"
python integration/assemble-canonical-pass3.py "$ARTIFACTS" --pass-number 4
python integration/smoke-scientific-pass4.py "$JAVA" "$JAVA_API_JAR" \
  "$ARTIFACTS/staging-bundle" "$RC6_PROJECTION" "$ARTIFACTS/java-staging"
```

For the authorized staging workflow, use `knowledge-activate STAGING_BUNDLE RECEIPT_SHA256` with the exact receipt digest and a disposable `CURRICULA_RDF_STORE`. Verify `/knowledge/publication`, `/knowledge/formal/publication`, and the supplied checks. The production deployment workflow controls activation.

For educational replay, run `python -m pipeline.scan_pass4 ARCHIVE_OR_W001_PATH PRIVATE_LEXICON PRIVATE_JSONL` on Tower or Paradis. The lexicon is keyed by historical identifier suffix with English/Romanian label arrays. Run the same command with the supplemental editorial terms; use archive receipt SHA checks and retain per-document hits privately. The aggregate reporting module accepts the collection summaries and authored term hits. The public receipt excludes raw texts and document-to-term hit lists.
