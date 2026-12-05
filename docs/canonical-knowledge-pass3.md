# Canonical knowledge Pass 3

Pass 3 starts at Pass 2 commit `01caf7dbd4f1198d9ed419515391a5fa9add1b3f`. It adds 216 canonical concepts, 234 English definitions, 18 Romanian alternate labels and 104 typed scientific relations. The 216 concepts comprise 199 legacy migrations and 17 independent concepts, two of which came from verified education sources. The publication enriches 18 existing concepts and adds no curriculum placements. The Pass 2 comparison preserves every existing assertion, redirect, canonical/source alignment and 82 curriculum placements. The release remains a candidate.

| Domain | Pass 2 | Pass 3 |
| --- | ---: | ---: |
| Computer science | 1,358 | 1,546 |
| Mathematics | 1,171 | 1,193 |
| Logic | 216 | 217 |
| Statistics | 496 | 501 |
| Total | 3,241 | 3,457 |

The main batches cover programming languages and control, collections and graph terminology, algorithms and software engineering, databases, machine architecture and Boolean logic, data representation, operating systems, networking, defensive security terminology, and machine learning. Elementary additions cover positional number systems, graph connectivity, prediction error and classification evaluation. The typed relation ledger includes three links between schemes. SKOS remains the editorial navigation hierarchy. Scientific subtyping uses the explicit `specializes` predicate under the definitions stated in the ledger. The release makes no new prerequisite or equivalence claims.

## Legacy identity and source processing

The [complete ledger](../reviews/approved/pass3/reconciliation.jsonl) records 1,997 authoritative scientific IDs and the [summary](../reviews/approved/pass3/reconciliation-summary.json) counts 49 represented, 17 represented and enriched, 199 migrated, 114 ambiguous and 1,618 deferred. The ledger records historic formal record counts for each ID. Four typed values are outside the concept census. The v0.6.0 inventory contains 1,938 labels shared with the v1.0.0/Tower CSV, whose 1,995 rows predate the authoritative 1,997-concept consolidated file. The Tower `96430f3` consolidated file is byte-identical to the file in the v1.0.0 archive. The scans and archive pins are recorded in the [corpus receipt](../reviews/quality/canonical-pass3-corpus.json).

Batch admission reuses independently authored bilingual records, explicit overlap decisions, a scientific relation roster and selective source citations. The legacy crosswalk is documentary provenance; every IRI maintains its own scope. Lexical overlap alone sends a candidate to review. A historical formal status alone does not permit publication of the record. Monitor especially generic versus model-specific tree and graph terms, guard completeness, representational units versus mathematical objects, and database notions whose scope differs between the relational model and SQL. Product-specific ICT, web and media terms require a separate subject and rights review. The ledger provides the old IRI and a disposition reason for every remaining candidate.

The reusable scanner verified and processed 1,034 embedded W001 originals after the Teach Computing hold, with 1,021 distinct byte digests and 741 records with candidate vocabulary. It also processed 46 eligible Tower members, including the two historical curriculum extractions, DigComp 3.0 JSON-LD and two workbooks, and 36 Paradis curriculum PDFs. The archives overlap. Use the Pass 1 reconciliation to count distinct corpus coverage. W001 Batches 1 and 2 have inventory metadata and no embedded originals. The 516 inventory-only records remained outside evidence. Paradis members in other subjects or unclassified by path, metadata and unsupported members stayed outside this scan. Some older scanned HTML/RST reflects course material such as OpenDSA and Illustrative Mathematics. Candidate extraction stayed private and created no rights-excluded source citation in the public graph. OpenDSA remains excluded from the canonical package, and the 44 W001 Teach Computing records remain on hold. The six Tower held or mixed files, including its merged PDF, were excluded.

Cambridge IGCSE and AS/A Level, AP CSA, and Romanian Lyceum supplied 11 new page/section vocabulary citations. These discovery citations are separate from Pass 2 placements. Pass 2 coverage remains 19 Cambridge, 17 AP, 7 K–12 CS Framework, 25 Romanian, 5 IB and 9 Pearson IAL placements. Acquisition gaps for Cambridge Primary and Lower Secondary and 2026 CSTA are inherited from the [Pass 2 report](preuniversity-curriculum-pass2.md). Scans provide research leads for those and other programmes only where originals were available.

## Formal evidence and Java

The two October 18 historical independent audits at `96430f3` served as review controls. The delta keeps the audited legacy A* and TCP specifications out. It records unresolved historical tree-root uniqueness conditions and avoids treating abstract algorithm families as runnable specifications or importing guarded relations as universal assertions. The NOT gate realizes logical negation and enters the circuit-gate hierarchy, with no Boolean-algebra subtype claim.

The reviewed-only formal supplement is the existing RC6 payload requalified against the exact Pass 3 manifest. The workflow replays stable declaration and revision IDs, fingerprints, all 469 alignments and graph context for 353 projected concepts. Pass 3 separately provides three independently authored algorithm variants and three conditional Boolean propositions, with 12 resolvable assignment witnesses checked by one exhaustive finite Boolean rule. The checked conclusions and rule provenance live in the public provenance graph. The existing derived navigation graph retains its release contract. Full expressions and algorithm guards are available in the separately bound article review file.

J003 at `e4a0842eaa845f5a87482f47cb849ebf1b639d07` describes approximate navigation from shared editorial parents. The Pass 3 article review file carries stable record and assertion IRIs, rule ID, explicit Boolean scope and ordered premise references. It is an editorial candidate. Serving it to the J002 article renderer requires scientific review, allowing only reviewed entries, projecting the active `manifestSha256` and concept IRI into the existing API, and resolving every premise against the same publication. The existing Java loader can already serve canonical definitions, typed relationships, assertion sources and the requalified formal supplement. No new application inference service is required for this pass.

## Replay and staging

Run the following from the repository with the pinned source bytes. Set `PASS2_DIST` to the archived Pass 2 dist directory, `RC6_DIST` to the archived RC6 dist directory, `RC6_PROJECTION` to the extracted `integration/formal-consumption-rc6.tar.gz`, and `ARTIFACTS` to a new output directory. Set `LEGACY` to the verified private v1.0.0 `ontology-consolidated.json`. Set `JAVA` and `JAVA_API_JAR` to the Java 25 binary and the existing API jar.

```sh
python -m pipeline.reconcile_pass3 "$LEGACY" "$PASS2_DIST" "$RC6_PROJECTION"
python -m pipeline.cli build
python -m pipeline.package_check dist
python -m pipeline.pass3_delta "$PASS2_DIST" dist "$ARTIFACTS/pass2-delta.json"
python -m pipeline.competency > "$ARTIFACTS/competency.json"
python -m pipeline.rc_review --output "$ARTIFACTS/review"
python -m pipeline.formal_requalify "$RC6_DIST" dist "$RC6_PROJECTION" \
  "$ARTIFACTS/formal-projection" "$ARTIFACTS/formal-consumption-pass3.tar.gz" \
  "$ARTIFACTS/formal-qualification.json" --release formal-consumption-canonical-pass3
python -m pipeline.curate.finite_evidence dist "$ARTIFACTS/scientific-article-review.json"
python integration/assemble-canonical-pass3.py "$ARTIFACTS"
python integration/smoke-canonical-pass3.py "$JAVA" "$JAVA_API_JAR" \
  "$ARTIFACTS/staging-bundle" "$RC6_PROJECTION" "$ARTIFACTS/java-staging"
```

For source research, run `python -m pipeline.scan_pass3_corpus PATH --private-output PRIVATE_FILE` on Tower or Paradis. Point `PATH` to a pinned ZIP or the W001 directory containing the Batch 3–5 ZIPs. Keep the candidate output on the authorized device.

For managed staging, supply `staging-bundle` and the SHA-256 of its `receipt.json` to the existing Java `knowledge-activate` command with a disposable `CURRICULA_RDF_STORE`. Verify `/knowledge/publication`, `/knowledge/formal/publication` and the smoke queries before promoting through the deployment workflow. Production activation and approval belong to that workflow.
