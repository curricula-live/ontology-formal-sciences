"""Candidate retrieval using multiple views of a native declaration."""
from collections import Counter, defaultdict
from functools import lru_cache

NORMAL_FORMS = {
    "accepting": "accept", "accepted": "accept", "accepts": "accept",
    "automata": "automaton", "automaton": "automaton",
    "bounded": "bound", "bounds": "bound", "bounding": "bound",
    "computability": "compute", "computable": "compute", "computing": "compute",
    "determinism": "deterministic", "evaluator": "evaluate", "evaluation": "evaluate",
    "eval": "evaluate", "evaluates": "evaluate", "exec": "execute",
    "execution": "execute", "executing": "execute", "executable": "execute",
    "languages": "language", "machines": "machine", "partially": "partial",
    "recursion": "recursive", "reducible": "reduce", "reduces": "reduce",
    "reduction": "reduce", "reductions": "reduce", "sorting": "sort", "sorted": "sort",
    "soundness": "sound", "terminates": "terminate", "termination": "terminate",
    "topo": "topological", "verification": "verify", "verified": "verify",
    "β": "beta", "λ": "lambda",
}
ABBREVIATIONS = {
    "cfg": ("configuration",), "dfa": ("deterministic", "finite", "automaton"),
    "dsu": ("disjoint", "set", "union"), "nfa": ("nondeterministic", "finite", "automaton"),
    "tm": ("turing", "machine"), "stlc": ("stlc", "simply", "typed", "lambda", "calculus"),
}
GLUE = frozenset({"for", "from", "under", "via", "over", "using", "whose", "which"})
GENERIC = frozenset({"algorithm", "property", "theorem", "principle", "definition", "method", "model"})
STRUCTURAL = {"Model", "Structure", "Formalism"}
RESULT = {"Result", "Property"}
EXECUTABLE = {"Algorithm", "Implementation", "Method"}


def normalize_terms(words):
    return tuple(normal for word in words if word not in GLUE
                 for normal in ABBREVIATIONS.get(word, (NORMAL_FORMS.get(word, word),)))


@lru_cache(maxsize=32768)
def module_features(words):
    return frozenset(normalize_terms(words))


def role_score(roles, group, leaf):
    if roles & STRUCTURAL:
        return 3 if group == "structure" else -2 if group == "theorem" or leaf & {"compute", "evaluate"} else 0
    if roles & RESULT:
        return 2 if group == "theorem" else -1
    if roles & EXECUTABLE:
        return 2 if group != "theorem" else -2
    return 0


class HybridRetrieval:
    def __init__(self, concepts, variants):
        self.roles = {cid: frozenset(concept["roles"]) for cid, concept in concepts.items()}
        self.index = defaultdict(list)
        queries = set()
        for cid, labels in variants.items():
            for words, qualifier in labels:
                phrase = normalize_terms(words)
                terms = frozenset(phrase) - GENERIC
                if len(terms) >= 2:
                    queries.add((cid, phrase, terms, frozenset(normalize_terms(qualifier))))
        frequency = Counter(word for _, _, terms, _ in queries for word in terms)
        for query in sorted(queries, key=lambda q: (q[0], q[1], sorted(q[3]))):
            for word in sorted(query[2], key=lambda t: (frequency[t], t))[:2]:
                self.index[word].append(query)

    def rank(self, *, name, leaf, module, documentation, signature, group):
        normalized_name = normalize_terms(name)
        normalized_leaf = normalize_terms(leaf)
        name_terms, leaf_terms = set(normalized_name), set(normalized_leaf)
        owner = module_features(module)
        doc_words = normalize_terms(documentation)
        doc_terms = set(doc_words)
        doc_text = " " + " ".join(doc_words) + " " if doc_words else ""
        signature_terms = set(normalize_terms(signature))
        named = name_terms | owner
        available = named | doc_terms | signature_terms
        evidence = {}
        visited = set()
        for word in available:
            for query in self.index.get(word, ()):
                if query in visited:
                    continue
                visited.add(query)
                cid, phrase, required, scope = query
                if scope and not scope & (owner | doc_terms | signature_terms):
                    continue
                match = required & available
                if len(match) != len(required) and (len(match) < 3 or len(match) * 4 < len(required) * 3):
                    continue
                fields = {}
                for key, values in (("name", name_terms), ("module", owner),
                                    ("documentation", doc_terms), ("signature", signature_terms)):
                    if values & match:
                        fields[key] = sorted(values & match)
                if phrase == normalized_leaf:
                    value = 11
                elif required <= name_terms and match & leaf_terms:
                    value = 9
                elif required <= doc_terms and " " + " ".join(phrase) + " " in doc_text:
                    value = 8
                elif match & leaf_terms and len(fields) >= 2 and len(match & named) >= 2:
                    value = 7 + (len(match) == len(required))
                elif required <= doc_terms and match & (name_terms | signature_terms):
                    value = 7
                else:
                    continue
                value += role_score(self.roles[cid], group, leaf_terms)
                if name and leaf and leaf[0] == "to":
                    value -= 2
                key = (-value, -len(match), phrase)
                if value >= 6 and (cid not in evidence or key < evidence[cid][0]):
                    evidence[cid] = (key, {"strategy": "multi-field", "terms": sorted(match), "fields": fields})
        return {cid: (-key[0], signals) for cid, (key, signals) in evidence.items()}
