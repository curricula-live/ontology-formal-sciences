import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.Map;
import live.curricula.web.catalog.StructuredKnowledge;
import tools.jackson.databind.DeserializationFeature;
import tools.jackson.databind.json.JsonMapper;

/** Run the actual consumer in its two review states without modifying candidate records. */
public class Pass6ArticleContract {
    public static void main(String[] args) {
        var mapper = JsonMapper.builder().disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES).build();
        var bundle = mapper.readTree(Path.of(args[0]));
        var ledger = mapper.readTree(Path.of(args[1]));
        var decisions = new LinkedHashMap<String, Boolean>();
        for (var row : ledger.get("records")) {
            decisions.put(row.get("id").asString(),
                "ready-for-authorized-review".equals(row.get("reviewDecision").asString()));
        }
        var digest = bundle.get("manifestSha256").asString();
        int raw = 0, accepted = 0, held = 0, testedConcepts = 0;
        var examples = new ArrayList<Map<String, Object>>();
        for (var row : bundle.get("articles")) {
            var article = mapper.treeToValue(row, StructuredKnowledge.class);
            var expected = article.conceptIri();
            testedConcepts++;
            if (!article.sections(expected, digest).isEmpty()) throw new AssertionError("Candidate rendered publicly");
            var approved = new ArrayList<StructuredKnowledge.Entry>();
            for (var entry : article.entries()) {
                raw++;
                if (!decisions.get(entry.id())) { held++; continue; }
                approved.add(new StructuredKnowledge.Entry(entry.id(), entry.kind(), entry.title(), entry.text(),
                    entry.language(), entry.claimScope(), entry.scopeNote(), "published-reviewed", entry.sourceIri(),
                    entry.expression(), entry.conditions(), entry.derivation()));
            }
            var synthetic = new StructuredKnowledge(article.profile(), expected, digest, approved);
            int items = synthetic.sections(expected, digest).stream().mapToInt(s -> s.items().size()).sum();
            if (items != approved.size()) throw new AssertionError("Renderer rejected " + expected);
            if (!synthetic.sections(expected, "0".repeat(64)).isEmpty()
                    || !synthetic.sections(expected + "-other", digest).isEmpty()) {
                throw new AssertionError("Renderer failed publication/identity gate");
            }
            accepted += items;
            for (var chosen : java.util.List.of("array-indexing", "linear-search", "binary-addition", "math-right-triangle")) {
                if (expected.endsWith("/" + chosen)) {
                    examples.add(Map.of("slug", chosen, "manifestSha256", digest, "scientificArticle", synthetic));
                }
            }
        }
        mapper.writerWithDefaultPrettyPrinter().writeValue(Path.of(args[2]), Map.of(
            "fixtureOnly", true, "cases", examples));
        System.out.printf("concepts=%d candidates=%d fixtureAccepted=%d held=%d publicCandidateAccepted=0 wrongManifestAccepted=0 wrongConceptAccepted=0%n",
            testedConcepts, raw, accepted, held);
    }
}
