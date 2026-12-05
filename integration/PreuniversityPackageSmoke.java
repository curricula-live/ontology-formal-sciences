import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import live.curricula.api.catalog.JenaKnowledgeCatalog;
import live.curricula.api.rdf.FormalEvidenceCatalog;
import live.curricula.api.rdf.RdfKnowledgeExplorer;
import live.curricula.api.rdf.RdfReleaseStore;
import live.curricula.api.rdf.RdfReleaseVerifier;
import org.apache.jena.vocabulary.SKOS;

/** Smoke test using the API's verified release loader and public query services. */
class PreuniversityPackageSmoke {
    private static final String RC6_CANONICAL = "d477f0c4f2401d8ddfba21f12f29e204f172cc2a42b72b72a25b8b817b9af13d";
    private static final String RC6_FORMAL = "235b48ddc30ca048589784ac508a237328aa0343f01037a221d092f5f4bc94ce";
    private static final String RC6_CORPUS = "b48fba25cd30777f713149938bfdd524fba614950e2dba89716a97203295ab90";
    private static final String CONCEPT = RdfReleaseStore.BASE + "concept/";
    private static final Map<String, String> FOUNDATIONS = Map.of(
            "program-variable", "Program variable",
            "program-assignment", "Assignment",
            "programming-data-type", "Data type",
            "binary-numeral", "Binary number",
            "control-flow-sequence", "Sequence",
            "control-flow-selection", "Conditional branching",
            "control-flow-iteration", "Structura repetitiva",
            "array-data-structure", "Array",
            "spreadsheet", "Spreadsheet");

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        Path release = Path.of(args[0]);
        Path storePath = Path.of(args[1]);
        boolean candidate = Boolean.parseBoolean(args[3]);
        var formal = FormalEvidenceCatalog.open(Path.of(args[4]), RC6_FORMAL, RC6_CANONICAL, RC6_CORPUS);
        String digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest(Files.readAllBytes(release.resolve("manifest.json"))));
        var verified = RdfReleaseVerifier.verify(release, digest);
        try (var store = new RdfReleaseStore(storePath)) {
            var status = store.ingest(release, digest, args[2]);
            require(status.available() && status.namedGraphs().equals(verified.graphCounts()), "Release status mismatch");
            var catalog = new JenaKnowledgeCatalog(store);
            var explorer = new RdfKnowledgeExplorer(store);

            for (String slug : new String[]{"dpll-algorithm", "binary-search", "bayes-theorem", "operating-systems"}) {
                require(catalog.findBySlug(slug).orElseThrow().iri().equals(CONCEPT + slug), "Baseline slug " + slug);
            }
            require(explorer.relationships(CONCEPT + "dpll-algorithm", "asserted", 100).stream()
                    .anyMatch(edge -> edge.predicate().endsWith("/solves")
                            && edge.object().equals(CONCEPT + "boolean-satisfiability")), "Baseline SAT relationship");
            for (var entry : FOUNDATIONS.entrySet()) {
                String slug = entry.getKey();
                require(catalog.findBySlug(slug).isPresent() == candidate, "Unexpected existence for " + slug);
                if (candidate) {
                    require(catalog.search(entry.getValue(), 100).stream()
                            .anyMatch(concept -> concept.iri().equals(CONCEPT + slug)), "Search missed " + slug);
                    require(explorer.provenance(CONCEPT + slug, 100).stream()
                            .anyMatch(evidence -> SKOS.definition.getURI().equals(evidence.predicate())),
                            "Definition provenance missing for " + slug);
                }
            }
            if (candidate) {
                require(explorer.relationships(CONCEPT + "while-loop", "asserted", 100).stream()
                        .anyMatch(edge -> SKOS.broader.getURI().equals(edge.predicate())
                                && edge.object().equals(CONCEPT + "control-flow-iteration")), "While-loop parent");
            }
            var formalAvailability = formal.evidence(store, CONCEPT + "kruskal-s-algorithm", 0, 10).availability();
            var expectedAvailability = candidate ? FormalEvidenceCatalog.Availability.INCOMPATIBLE_PUBLICATION
                    : FormalEvidenceCatalog.Availability.AVAILABLE;
            require(formalAvailability == expectedAvailability, "Incorrect formal supplement availability");
            System.out.printf("PASS candidate=%s concepts=%d baseline-lookups=4 SAT-relationship=1 "
                            + "foundation-presence=%d foundation-search=%d definition-provenance=%d RC6-supplement=%s manifest=%s%n",
                    candidate, verified.concepts(), FOUNDATIONS.size(), candidate ? FOUNDATIONS.size() : 0,
                    candidate ? FOUNDATIONS.size() : 0, formalAvailability, digest);
        }
    }
}
