# Formal knowledge consumption v1

The canonical ontology remains the existing six-file `curricula.rdf-release/v1`
package; it is the source of concepts, definitions, labels, classifications,
scientific edges and assertion provenance. The native inventory remains
`curricula.formal-corpus/v1`, with independent source revisions, partitions and
generation digest. Do not copy the full inventory into canonical concepts.

## Initial deployment scope

A separately pinned, read-only reviewed evidence supplement
(`curricula.formal-consumption/v1`) joins these products without changing their
IRIs or canonical release contract. Its full corpus stays in the existing
content-addressed archive. The reviewed projection is deliberately bounded and
is not a declaration search index. An independently supplied manifest digest
authenticates its bytes; the exact canonical manifest and exact corpus
generation must also be pinned. Its generation's canonical binding must match
the asserted Turtle and source-alignments hashes of the verified canonical
release. The original review digest remains in the binding for provenance.
The generator verifies the original canonical package and every consumed
corpus input, rejects unresolved reviewed targets and preserves licenses.

The projection directory contains:

- `manifest.json`: contract, scope, canonical manifest SHA-256, canonical
  binding, formal corpus contract and generation, full corpus and projection
  counts, exact artifact SHA-256 map.
- `reviewed.json`: arrays of reviewed alignments and distinct revision-owned
  declarations. IDs are the original source-owned stable and exact revision
  IRIs. Each alignment has its own IRI, concept IRI, exact revision IRI,
  predicate, role, review state, reviewed rationale and statement SHA-256.
- `NOTICE.md` and three license texts from the pinned corpus.

Declaration details retain native name, source library, formal system,
module, native statement, declaration kind, source revision and source URL,
range, documentation, statement/body fingerprints and verification metadata.
A JSON null means unavailable or unsupported; false is a recorded boolean,
not a substitute for missing metadata. The native statement contains its
hypotheses and parameters; do not infer a normalized hypothesis set from
its text. Distinct formalizations in different systems are reviewed
alternatives, not assertions of logical equivalence. Conjectures retain
source-reported mathematical status separately from native admission and
verification. External proof references are not guaranteed by this corpus
projection. The alignment role is intentionally not an automatic taxonomy
of theorem claims: correctness/optimality/termination/complexity scope
is limited to the recorded statement, reviewed rationale and canonical
scientific relationships.

Dependencies retain the original revision-owned RDF targets and predicates.
Type, definition and proof edges are direct native observations;
`formalUsesAxiom` reports transitive axiom observations. Reference states
are copied from RDF (`other-pinned-source`, `outside-publication-scope`,
`environment-only`, `unresolved-in-environment`,
`excluded-conflicting-observation`), not guessed from a dependency name.
An imported target can still be outside this reviewed projection.
No transitive closure or pedagogical prerequisite is inferred. Native
dependency-name arrays are preserved for audit, not treated as exact
cross-source identities. Each projected declaration includes both original
manifest shard entries (path, SHA-256, length and logical checksum) for
later selective access.

## Reproduction

Restore the qualified archive using the procedure in development-handoff.md.
All declaration source groups plus navigation and metadata are sufficient;
the large SQLite catalog is not needed for this generator. Use the actual
verified selection directory, not a mutable current pointer.

```sh
python -m pipeline.formal_consumer dist \
  57269f00045e7840659ce529448da78bbe3fc6400df4de8053a9dbe9a7b26da2 \
  work/restored/EXACT_SELECTION_DIRECTORY \
  b48fba25cd30777f713149938bfdd524fba614950e2dba89716a97203295ab90 \
  work/consumer
```

Choose a new empty directory. The compact fixture archive is separate from
`dist/`. The full corpus remains in the existing draft checkpoints.
The Java consumer requires no Python, proof assistant, SQLite, or new
microservice at runtime. Canonical and formal availability are independent.

## Consumer contract and failure behavior

Use existing concept search/detail, relationship and provenance services.
Add only bounded reviewed evidence, declaration detail and dependency
lookup, with explicit availability: AVAILABLE, NO_REVIEWED_EVIDENCE,
NOT_IN_PROJECTION, UNKNOWN_CONCEPT, FORMAL_UNAVAILABLE and
INCOMPATIBLE_PUBLICATION. NOT_IN_PROJECTION never means absent from the full
inventory. A bad formal manifest, artifact digest or generation pin rejects
that supplement. A valid canonical publication remains usable; a missing
canonical publication retains the existing knowledge-unavailable semantics.
Public requests cannot activate either product or supply paths or arbitrary
queries. Later iterations may add HTTP endpoints, wider retrieval and
separate persistent formal stores after actual measurements.

A prospective HTTP mapping is concept evidence (concept IRI plus
offset/limit), declaration detail (revision IRI), dependencies (revision IRI
plus offset/limit) and formal publication metadata; no whole-corpus response.
Runtime activation coordination and durable formal storage are deferred to
Iterations II–III. Scientific relationships remain distinct from educational
prerequisites and curriculum placement.

## Qualified RC5 consumer fixture

The checked-in `integration/formal-consumption-rc5.tar.gz` (approximately
394 KiB) is the compressed reviewed-only projection, not the corpus.
It is intentionally small enough for immutable cross-repository CI
fixtures; the 14 restored source/navigation/metadata archive parts stay
outside Git. Its independently pinned manifest SHA-256 is
`6975ef7d5a043841acf92ec1896dd15386b05fc959e38794506bdbae052430bb`.
Archive SHA-256:
`3062bd1df4e87610411d4cac6edd95440a94c1a642684064ad867ab36ae8214f`.
The actual projection resolves 469 reviewed alignments across 353 concepts
to 395 distinct declarations from three formal systems, with 15,240
dependency edges. The full native inventory is 918,654 declarations.
No canonical artifact was changed. To reproduce the compact archive add
`--archive work/formal-consumption-rc5.tar.gz` to the generator invocation.


## RC6 rights-scoped candidate (pending independent approval)

The rights-remediated `formal-sciences` 1.1.0 RC6 candidate is pinned by
`dist/manifest.json` SHA-256
`d477f0c4f2401d8ddfba21f12f29e204f172cc2a42b72b72a25b8b817b9af13d`. Its
review-only consumer projection is `integration/formal-consumption-rc6.tar.gz`
(SHA-256 `033153d6caed81e16c12a0e68d69d924a2a93ab74436c92c20cfef89ba96a29e`), bound to that exact manifest and the new asserted graph.
OpenMath derived expressions and identifiers, STATO axiom projections, and
D2L/OpenDSA/OpenStax evidence channels are temporarily excluded; three
dependent claims lacking retained evidence are withheld. The candidate builds
and validates with 3,203 concepts and 14,919 asserted triples. Its RC6
independent-review packet remains unassessed. The original RC5 artifact,
consumer fixture and managed receipt are unchanged. No RC6 managed application
receipt has been issued or activated.

## Iteration II — selected native declaration lookup

The complete reviewed projection was independently regenerated from the
restored qualified RC5 source/navigation/metadata files on tower; both
the projection manifest and the gzip tar archive were byte-identical to
the committed Iteration I fixture (82.98 s including verification/build).
No compiler or re-extraction was invoked.

The operator tool `python -m pipeline.formal_lookup CORPUS GENERATION
REVISION --shard MANIFEST_DECLARATION_PATH` provides exact native lookup
within 1–8 explicitly selected verified shard pairs. It verifies the
generation, compressed shard hashes, declaration identity/fingerprint,
source module URL and formal system. It never interprets a selected-shard
miss as global absence or evaluates review status.

The compact test fixture `integration/formal-native-selected-rc5.tar.gz`
contains the original qualified manifest, navigation RDF, rights files
and one original TCSlib shard pair (65 declarations). SHA-256:
`fc60851a06c14caddc48788a0d27e27aae06d5d40e3ac169127b7d4eb9796199`.
It is deliberately incomplete and not a new corpus generation.
`WordRAM.Instr.reject` is a real imported dependency of the reviewed
`WordRAM.exec` declaration, not itself in the reviewed projection.
The exact revision is recovered from the original shard:
`tcslib/0fbb65f2072e5cea340e1f69e0bdcd57cd56945b/0000-TCSlib.Programs.jsonl.gz`.
A second local rehearsal resolved `BoolCircuit.CVALPrefix` from the
TCSlib Complexity shard. Neither lookup creates a reviewed alignment.

The Java runtime can separately index explicitly selected local shard
pairs at startup, using the same generation pin. Its distinct
`selected-local-shards-only` endpoint must never be treated as a full
inventory search. No public request can choose a file or download a
checkpoint. Full revision-to-shard indexing and persistent paired
activation remain deployment-stage work.

### Bounded native provisioning for managed installations

Restore the required source group using the existing checksum-verified
formal_archive_parts mechanism (pin the archive index independently).
From the restored generation directory run:

    python3 -m pipeline.formal_provision CORPUS GENERATION OUTPUT_NATIVE \
      --shard tcslib/0fbb65f2072e5cea340e1f69e0bdcd57cd56945b/0000-TCSlib.Programs.jsonl.gz \
      --shard tcslib/0fbb65f2072e5cea340e1f69e0bdcd57cd56945b/0015-TCSlib.Complexity.jsonl.gz

The command copies only the exact manifest, original rights, navigation and
selected declaration/RDF pairs, checks their compressed and logical hashes,
and emits sorted paths and identities for the operator's receipt. It rejects
unsafe paths, missing or corrupt artifacts and over-budget scopes (eight
pairs, 20,000 records, 64 MiB per logical file and 128 MiB total).
Select a reviewed concept or reviewed revision via --concept/--revision with
--projection and --projection-digest instead of guessing paths; explicit
shards can be combined with these selectors. For a dependency outside the
projection, select a known manifest shard and require the exact revision with
--require-revision. A miss does not establish global absence.

Iteration III reproduced the original TCSlib Programs shard and added the
TCSlib Complexity 0015 shard: 1,056 declarations, 32,332,669 logical bytes
including navigation, 1,453,084 compressed bytes excluding manifest and
rights. WordRAM.Instr.reject and BoolCircuit.CVALPrefix were both found.
No native extraction, source compilation or scientific change was required.
