# Pass 5 proof-of-concept release candidate

Pass 5 starts at Pass 4 commit `d3293321f4d425959a33968bca3a979691947ed1`. Its publication preserves every Pass 4 graph statement, identifier, redirect, rights exclusion, reviewed source alignment and curriculum placement. The canonical package and the separately reviewed formal supplement share the exact manifest identity used in Java staging.

| Metric | Pass 4 | Pass 5 |
| --- | ---: | ---: |
| Canonical concepts | 3,856 | 4,252 |
| Computer science | 1,909 | 2,244 |
| Logic | 223 | 229 |
| Mathematics | 1,214 | 1,259 |
| Statistics | 510 | 520 |
| Concepts with a definition | 1,441 | 1,867 |
| Concepts with a definition backed by a source reification | 696 | 1,122 |
| Typed scientific relationships with source evidence | 1,132 | 1,780 |
| Concepts with at least one typed scientific relationship | 1,211 | 1,868 |
| Scientifically isolated concepts | 2,645 (68.59%) | 2,384 (56.07%) |
| Concepts with preferred labels in multiple languages | 653 | 1,049 |
| Romanian alternate labels | 44 | 75 |
| Concepts with structured article characterisations | 40 | 74 |
| Pass 4 and Pass 5 structured definitions | 8 | 29 |
| Pass 4 and Pass 5 structured algorithm specifications | 9 | 19 |
| Pass 4 and Pass 5 checked propositions | 9 | 15 |
| Pass 4 and Pass 5 rule families | 2 | 3 |
| Curriculum placements | 82 | 82 |

Scientific degree counts explicit typed edges between canonical concepts, excluding editorial hierarchy, role membership, source alignments, and evidence pointers. Among the original 3,856 concepts, 289 gained their first typed scientific connection. The [approved Pass 5 subject batches](../reviews/approved/pass5/batches/) cover school programming, text and collections, arithmetic and probability, SQL, file and media formats, computing hardware and systems, data encoding, network protocols, AI, testing, security concepts and accessibility. The crosswalk enables stable lookups for P001 and R001 independently of elective subject display, planner state, and resource metadata.

## Legacy census and acquisition

The [concept reconciliation ledger](../reviews/approved/pass5/reconciliation.jsonl) processes all 1,997 scientific identities. Pass 5 adds 408 resolved historical identities, including 313 migrations, 63 alignments to existing identities, 25 enrichments and seven merges of redundant historical identities. The 927 private records are a continuing scientific review queue, with candidate signals and reasons by domain. These classifications identify work left to do. The 23 explicitly deferred records have identity, modelling, evidential or specific scope blockers recorded separately. See the [reconciliation summary](../reviews/approved/pass5/reconciliation-summary.json). The audited historical A* executable specification remains withheld while its general scientific identity resolves to the existing canonical A* concept. A protected-edge review ledger retains the 14 candidate edges requiring formal-library context qualification.

The 733 previously pending educational candidates were reconciled once across overlapping collections. The [aggregate receipt](../reviews/quality/final-pass5-education.json) reports 175 admitted, 63 mapped to existing concepts, 483 retained privately, and 12 with scientific or identity blockers. Separately, free-text discovery scanned previously verified originals with headings, glossaries, topic lists, objectives, short layout lines, and notation rules. It returned 3,365 distinct retained phrase fingerprints. These include administrative and curriculum text. Of these, 25 match newly admitted canonical labels, 167 match earlier labels, 11 carry a documented related-context hint, three match multiple identities, and 3,159 remain unresolved. The phrase-match categories and bounded educational counts overlap. A heading match is a discovery signal. Each public definition and scientific edge has an independent, scoped reference. Corpus passages, document-level hits, and rights-restricted originals stay on the private processing devices. The prior [source and rights ledger](../reviews/pending/preuniversity/pass2-source-gaps.json) remains the place to track Cambridge framework access, CSTA 2026 redistribution, IB guide access, and the Teach Computing hold.

## Scientific evidence and the Java handoff

The [formal reconciliation ledger](../reviews/approved/pass5/formal-reconciliation.jsonl) carries all 3,430 source records forward, with 52 records linked to original scoped re-expressions. Pass 5 publishes 41 structured RDF article entries, including 21 definitions, four observations, ten bounded algorithm specifications and six mechanically checked propositions. The new reusable rule enumerates exact word encodings for widths of two, four, or eight bits in these claims. The scope and finite witness are explicit, and the rule is distinct from verified-library declarations or a proof for arbitrary widths. Introductory examples include fixed-width ranges, integer square root, set operations, the Euclidean algorithm, BFS and DFS, stable counting sort, and SQL three-valued filtering. The audited transport executable model stays out of the article data, and the improved TCP control-bit concepts use the versioned RFC.

Java already serves canonical definitions, typed edges and scoped record provenance from the verified publication. J002 rendering still requires approval of the release review state and structured projection. Reuse the [Pass 4 J002 contract](scientific-graph-pass4.md) and pass both the concept IRI and exact active manifest digest into the existing authorisation check. For the API implementation, project only active-publication records whose concept, source and premises resolve. Preserve the explicitly stated range guard and rule identity. The export includes actual `editorial-candidate` records and independent fixture-only reviewed flags for tests. The rules, classification and formal-library statuses are separate. P001 and R001 should consume `canonical-identity-crosswalk.json` and canonical labels as identifier data; they own their planner and resource data.

## Reproduction and activation

Use `PASS4_DIST` from the exact predecessor commit, `RC6_DIST` from the archived RC6 package and `RC6_PROJECTION` from the reviewed RC6 projection archive. Create an empty `ARTIFACTS` directory. The private legacy reconciliation additionally uses the pinned consolidated source JSON as `LEGACY`.

```sh
python -m pipeline.reconcile_pass5 "$LEGACY" "$PASS4_DIST" "$RC6_PROJECTION"
python -m pipeline.cli build
python -m pipeline.package_check dist
python -m pipeline.pass5_quality "$PASS4_DIST" dist "$ARTIFACTS"
python -m pipeline.competency > "$ARTIFACTS/competency.json"
python -m pipeline.formal_requalify "$RC6_DIST" dist "$RC6_PROJECTION" \
  "$ARTIFACTS/formal-projection" "$ARTIFACTS/formal-consumption-pass5.tar.gz" \
  "$ARTIFACTS/formal-qualification.json" --release formal-consumption-final-pass5
python -m pipeline.curate.profiles_pass5 dist "$ARTIFACTS"
python integration/assemble-canonical-pass3.py "$ARTIFACTS" --pass-number 5
python integration/smoke-final-pass5.py "$JAVA" "$JAVA_API_JAR" \
  "$ARTIFACTS/staging-bundle" "$RC6_PROJECTION" "$ARTIFACTS/java-staging"
```

The previous Pass 4 characterisation competency query now explicitly filters to Pass 4 entry IRIs, preserving its result set as planned. The new query checks the new derivations separately. Reproduce private text discovery with `python -m pipeline.discover_pass5 ARCHIVE_OR_W001_DIRECTORY PRIVATE_JSONL` on each authorized machine and locally join its scanned summary fingerprints against the graph using `pipeline.education_pass5`.

The supplied staging receipt is evidence for a disposable staging store. D001 controls production approval and activation. On a disposable store, use `knowledge-activate STAGING_BUNDLE RECEIPT_SHA256` with that exact receipt digest and an explicitly isolated `CURRICULA_RDF_STORE`. Verify the matched manifest at `/knowledge/publication`, formal availability and binding at `/knowledge/formal/publication`, and the documented API smoke checks.
