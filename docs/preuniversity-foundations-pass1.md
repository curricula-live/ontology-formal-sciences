# Pre-university foundations pass 1

The candidate builds on the rights-scoped RC6 publication at
`f631e446882003555650bbe5315d76625071b001`, whose direct parent is Tower's
`f297e4c47e7a5f00de347e89a59f4cd983ff0dd2`. The current `main`
at `97c2250` predates both. The remote also contained native checkpoint
branches, a pending QUDT revision proposal, and a draft RC4 checkpoint
release. This branch carries the later RC6 rights decisions and reviewed
Formal Sciences work. The candidate retains the RDF v1 package contract
and 1.1.0 candidate version.

## Coverage

| Source or curriculum | Candidate coverage | Next review |
| --- | --- | --- |
| Rust Book and Python 3.12 Tutorial | 39 evidence mappings. General programming topics include variables, assignment, types, binary representation, sequence, selection, iteration, arrays and indexed access, collections and functions. Existing operator and associative-array IDs receive citations. | Language-independent input and output, debugging, test cases, decomposition and objects. |
| Romanian Informatics and ICT, OMEN 3393/2017 | 16 topic placements across grades V–VIII, spanning programming, operating systems, digital information, device and data protection, and spreadsheets. | Verify lyceum and Bacalaureat track and edition. Integrate Grade VIII spreadsheet formulas and the supporting mathematics after review. |
| DigComp 3.0 | 7 definition citations and 8 framework correspondences. The cited statement identifiers were also checked against the Tower JSON-LD supplement. | Collaboration, content creation, problem solving and AI competence progression. |
| Cambridge | Verified Upper Secondary IGCSE and AS/A-Level evidence placed in the review queue. | Primary and Lower Secondary stage frameworks are inventory-only. Confirm Upper Secondary publication scope and edition-specific coverage. |
| CSTA and K–12 CS Framework | Seven verified W001 framework PDFs are private research evidence. The 2026 CSTA standards record is inventory-only. | Obtain the standards snapshot and publication decisions for both frameworks. Record the grade bands independently. |
| AP CSA and CSP | Both Paradis course descriptions were verified and read in place. The pending queue has unit/page locators for arrays and control flow in CSA, and for lists, binary representation and variables in CSP. | Confirm edition and publication scope. |
| IB and UK exam boards | Tower IB DP and Pearson IAL evidence has review locators. Verified Paradis exam-board originals are in the reconciliation. | Separate IB SL and HL, and track board, level and syllabus edition. Keep Teach Computing acquisitions on hold. |
| Other national curricula and mathematics | Paradis KMK Abitur informatics includes an array example. French SNT/NSI records identify official landing sources. | Review qualification versions, source terms, and specific links to mathematics. |
| ACM, IEEE-CS and AAAI CS2023 | SDF-A and SDF-B corroborate the breadth of the foundations. SDF-A and SDF-D identify remaining I/O, exception handling, testing and debugging coverage. | The recovered ACM CCS XML provides classification coverage only. Review remaining concept gaps before importing more terms. [CS2023 SDF](https://csed.acm.org/sdf-cs-core/) |

The 38 new concepts have English and Romanian preferred labels. The
70 source mappings are 46 concept-evidence citations, 16 curriculum
placements, and 8 competence correspondences. Placements and competence
correspondences live in the provenance graph with a source and PDF
locator. SKOS broader edges carry editorial topic scope. Potential
prerequisite claims and ambiguous identity mappings remain in the
[pending review queue](../reviews/pending/preuniversity/).
The [legacy crosswalk](../reviews/pending/preuniversity/legacy-crosswalk.json)
records ten provisional and final Computing IDs for review of ownership
and definition scope. The historical packages and their redirects keep
their existing publication scope.

## Replay the source reconciliation

The [aggregate receipt](../reviews/quality/preuniversity-source-reconciliation.json)
records the archive hashes, prior ontology comparisons and record counts.
Run the reconciliation beside the private archives. The attached bundle
exceeds the Cloud attachment transfer limit. Both copies on Tower had
the same digest, and the 12 inner entries matched the bundle manifest.
All three remote archive digests matched before their members were read.
Run the per-archive fingerprint mode on the source device if the archive
is stored elsewhere, and transfer the private checksum receipt.

```sh
python -m pipeline.reconcile_preuniversity \
  --fingerprint /private/Paradis-STEM-Curricula-Originals.zip \
  --expected-sha256 5dd861ca84c8efc57ad345f2e739106f450edc11519e657e5bbe6626f116823a \
  --output /private/paradis-receipt.json

python -m pipeline.reconcile_preuniversity \
  --bundle /private/Ontology-Import-Bundle.zip \
  --tower /private/Tower-Ontology-Legacy-Sources.zip \
  --previous /private/Tower-Previous-Ontology-96430f3.zip \
  --paradis-receipt /private/paradis-receipt.json \
  --original /private/acm_ccs2012-1626988337597.xml \
  --output /private/reconciliation.json
```

The report holds one entry per registry record and retains SHA-256 alias
groups, original locations, rights status and match basis. A member can
resolve more than one record. The inventory-only group includes records
with structured extracts and links whose original bytes are absent.
The 44 held Teach Computing records count separately even where bytes
are present. The three historical Teach Computing workbooks on Tower
were handled under the same restriction. The GCSE/non-GCSE workbook
inspection covered workbook and sheet structure. No worksheet assertions
entered the public package. The per-record reconciliation and originals
are stored on the source devices.

## Replay the candidate

The [approval ledger](../reviews/approved/preuniversity-foundations.json)
contains the editorial concepts, URLs, input hashes, locations and mapping
types. Save the exact linked Rust and Python revisions under the listed
file names in a private directory. Use the verified Tower copies
`JRC144121_01.pdf` and `Informatică și TIC, clasele V-VIII (OMEN 3393-2017).pdf`
under the ledger file names. PDF replay uses `pdftotext`. The curriculum
placement channel for the Romanian ministerial annex uses factual locators
under Article 9(b) of the Romanian copyright law. [Official text](https://legislatie.just.ro/Public/DetaliiDocument/7816)

```sh
python -m pipeline.curate.preuniversity --originals /private/evidence
python -m pipeline.curate.preuniversity --check
python -m pipeline.cli build
python -m pipeline.package_check dist
python -m pipeline.competency
python -m pipeline.preuniversity_delta /private/rc6/dist dist /private/rc6-delta.json
python -m pipeline.rc_review --output /private/preuniversity-review
ROBOT_JAR=/private/tools/robot.jar python -m pytest -q -rs
```

The delta check pins the RC6 manifest and validates both six-file packages.
It checks all RC6 quads and redirects, new concept IDs, lexical duplicates,
taxonomy cycles, statement evidence, source URLs and the public exclusion
ledger. CI uses that comparison for the candidate release.
The independent RC6 review packet remains a historical artifact.
The candidate packet is regenerated by `pipeline.rc_review` and has its
own committed digest receipt.

## Java consumer

Build the Java 25 API at
`curricula-live/api.curricula.live@2dda73fc5767f3ec6f01e35864f50293e80eece6`.
After Maven `test-compile` and `dependency:build-classpath`, run
[PreuniversityPackageSmoke.java](../integration/PreuniversityPackageSmoke.java)
with the API's `target/classes` and resolved dependencies on the
classpath. Its arguments are the RDF package directory, an empty store
directory, the full ontology commit, a candidate boolean, and the
extracted `formal-consumption-rc6.tar.gz` directory. Run it once per
package with a separate store directory. The harness imports through
`RdfReleaseStore` and uses `JenaKnowledgeCatalog`, `RdfKnowledgeExplorer`
and `FormalEvidenceCatalog` for the query checks.

The Java smoke test finds the same four baseline concepts and SAT
relationship in both packages. The candidate also returns the nine
sampled foundations through lookup, search and definition provenance.
The RC6 formal supplement returns `AVAILABLE` against canonical RC6
and `INCOMPATIBLE_PUBLICATION` against this candidate. The canonical
package remains queryable. Deployment with a formal supplement requires
a separately qualified formal generation or projection bound to the
candidate's canonical digest. Production activation belongs to the
deployment workflow.

## Validation results

- The six-file build, standalone package verification, SHACL and editorial
  conformance checks passed. The full suite passed 158 tests with no
  skips, including the ROBOT/OWLAPI tests with the original OntoMathEdu
  snapshot. There were 612 upstream deprecation warnings.
- All 44 competency query outputs matched RC6 byte-for-byte, including
  four intentionally empty results from the rights-scoped package.
- The package grew from 3,203 to 3,241 concepts. Counts moved from 14,919
  to 15,155 asserted triples, 3,408 to 3,446 inferred triples, and 20,171
  to 22,286 provenance triples. All 234 identity alignments and the
  existing redirect edge were retained. No quads were removed. The
  delta check found zero new preferred-label duplicates, hierarchy cycles,
  missing statement citations or unapproved citation URLs. All five RC6
  exclusion entries were preserved.
- The candidate manifest SHA-256 is
  `15307babda154b7ce7f3589db57b6285186c9a602d0fa57fe4e7a6bd31a4f738`.
