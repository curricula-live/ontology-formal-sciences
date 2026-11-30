"""Rank canonical candidates and group public Lean declarations for editorial review."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
import gzip
import json
import re
import sqlite3
from pathlib import Path
from unicodedata import combining, normalize

from rdflib import Dataset, Graph, OWL, RDF, SKOS, Literal

from pipeline.common import C, V, checksum, read, write
from pipeline.formal_partitions import (CANONICAL, CANONICAL_MAPPINGS, Compressed, candidate_group,
                                       encoded, generation_path)
from pipeline.formal_retrieval import HybridRetrieval

STOP = frozenset("a an and by for in is of on or the to with that this its each be are".split())
GENERATED = re.compile(r"^(inst[A-Z]|mk$|rec(On)?$|casesOn$|noConfusion|injEq$|match_|_aux|coe$|«)")
CONVERSION = re.compile(r"^to[A-Z_]")
ENGINEERING = {"elab", "meta", "parser", "syntax", "tactic", "widget", "linter", "server", "pretty"}
RELATION_HINTS = {V.uses, V.requiresPremise, V.guarantees, V.hasProperty, V.implementsAlgorithm}
SCOPE_SIGNALS = {
    "rewriting": {"redex", "reduction", "rewriting", "transgen"},
    "statistical": {"measure", "distribution", "likelihood", "random", "variance"},
}
# Common source spellings and specialized implementations that merit candidate review.
SOURCE_ALIASES = {
    "binary-search": ("bin search", "bin search contains"),
    "disjoint-set-data-structure": ("union find",),
    "finite-automaton": ("dfa", "nfa"),
    "hash-table": ("hash map", "hash set"),
    "kruskal-s-algorithm": ("kruskal",),
    "lrat-certificate-checking": ("lrat checker", "check lrat"),
}


def tokens(text):
    text = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])|(?<=[a-z0-9])(?=[A-Z])", " ", text)
    text = "".join(letter for letter in normalize("NFKD", text) if not combining(letter))
    text = text.replace("ω", " omega ").replace("Ω", " omega ")
    return tuple(w for w in re.findall(r"[^\W_]+", text.casefold()) if w not in STOP)


def artifact(module, name):
    leaf = name.rsplit(".", 1)[-1]
    if GENERATED.search(leaf):
        return True
    if module.startswith(("Std.Tactic.BVDecide.LRAT.", "Std.Tactic.BVDecide.Bitblast.")):
        return False
    return bool(ENGINEERING.intersection(tokens(module + "." + name)))


def label_variants(label):
    label = str(label)
    yield tokens(label), ()
    bare, separator, scope = label.partition(" (")
    if separator:
        yield tokens(bare), tokens(scope)


def score(alias, leaf, qualified, opening, signature, context, role, group, *, conversion=False):
    phrase = " " + " ".join(alias) + " "
    if alias == leaf:
        rank = 9 if len(alias) > 1 else 6
    elif alias == qualified[-len(alias):] and len(alias) > 1:
        rank = 6
    elif len(alias) > 1 and (opening.startswith(phrase) or opening.startswith(" define" + phrase)):
        rank = 7
    elif len(alias) > 1 and phrase in opening:
        rank = 3
    else:
        return 0
    rank += min(2, len(context & (set(qualified) | signature)))
    if group == "theorem" and role & {"Structure", "Model", "Algorithm", "Implementation"}:
        rank -= 2
    if role & {"Result", "Property"} and group == "theorem":
        rank += 1
    if role & {"Model", "Structure"} and group == "structure":
        rank += 1
    if conversion and not {"conversion", "coercion"}.intersection(alias):
        rank -= 3
    return rank


def contextual_evidence(alias, qualifier, leaf, qualified, opening, signature):
    """Keep a scoped lead when documentation and structural tokens independently corroborate it."""
    if " " + " ".join(alias) + " " not in opening:
        return []
    if alias != leaf and (len(alias) < 2 or alias != qualified[-len(alias):]):
        return []
    signals = set().union(*(SCOPE_SIGNALS.get(word, ()) for word in qualifier))
    return sorted(signals & signature)


def connect_families(root, groups, *, owned):
    examples = {}
    anchors = {r["name"] for family in groups.values() for r in family["anchors"]}
    exact = {(r["source"], r["revision"], r["name"]): r
             for family in groups.values() for r in family["anchors"]}
    for (source, revision, _, _), family in groups.items():
        family["links"] = []
        for row in [*family["anchors"], *family["theorems"]]:
            examples[source, revision, row["name"]] = family
    for source in read(root / "manifest.json")["sources"]:
        for partition in source["partitions"]:
            with gzip.open(root / partition["declarations"]["path"], "rt", encoding="utf-8") as stream:
                for line in stream:
                    row = json.loads(line)
                    family = examples.get((row["source"], row["revision"], row["name"]))
                    if family is None or len(family["links"]) >= 12:
                        continue
                    for basis in ("structure_parents", "type_dependencies", "value_dependencies"):
                        targets = sorted(anchors.intersection(row[basis]) - {row["name"]})
                        for name in targets[:4]:
                            if len(family["links"]) >= 12:
                                break
                            link = {"from": row["name"], "to_name": name, "basis": basis}
                            if owned:
                                target = exact.get((row["source"], row["revision"], name))
                                if target is None:
                                    continue
                                link.update(state="candidate", source=target["source"], revision=target["revision"],
                                            target_module=target["module"], target_fingerprint=target["fingerprint"])
                            family["links"].append(link)


def search(corpus, output, per_concept=8, *, method="hybrid"):
    root = generation_path(corpus)
    out = Path(output)
    out.mkdir(parents=True, exist_ok=True)
    graph = Graph().parse(CANONICAL)
    mappings = defaultdict(set)
    external = Dataset()
    external.parse(CANONICAL_MAPPINGS, format="trig")
    for subject, _, obj, _ in external.quads():
        mappings[subject].add(str(obj))
    concepts, label_index, variants = {}, defaultdict(list), {}
    for subject in graph.subjects(RDF.type, SKOS.Concept):
        cid = str(subject).removeprefix(str(C))
        labels = {variant for pred in (SKOS.prefLabel, SKOS.altLabel)
                  for x in graph.objects(subject, pred) if x.language in {None, "en"}
                  for variant in label_variants(x)}
        labels.update((tokens(alias), ()) for alias in SOURCE_ALIASES.get(cid, ()))
        parent_words = {t for p in graph.objects(subject, SKOS.broader)
                        for l in graph.objects(p, SKOS.prefLabel) for t in tokens(str(l))}
        role = {str(r).removeprefix(str(V)) for r in graph.objects(subject, V.hasScientificRole)}
        def_words = Counter(tokens(str(graph.value(subject, SKOS.definition) or "")))
        related = {t for p, o in graph.predicate_objects(subject) if p in RELATION_HINTS
                   for label in graph.objects(o, SKOS.prefLabel) for t in tokens(str(label))}
        context = parent_words | related | {t for t, _ in def_words.most_common(12)}
        concepts[cid] = dict(label=str(graph.value(subject, SKOS.prefLabel, any=True)),
                             scheme=str(graph.value(subject, SKOS.inScheme)), roles=sorted(role),
                             external=sorted(mappings[subject]), context=context,
                             retired=(subject, OWL.deprecated, Literal(True)) in graph)
        if not concepts[cid]["retired"]:
            variants[cid] = labels
            for alias, qualifier in sorted(labels):
                if alias:
                    label_index[alias[0]].append((alias, qualifier, cid))

    retriever = HybridRetrieval(concepts, variants) if method == "hybrid" else None
    hits, contextual, hit_counts, groups = defaultdict(list), defaultdict(list), Counter(), {}
    scanned, excluded, eligible = Counter(), Counter(), Counter()
    with closing(sqlite3.connect(root.joinpath("catalog.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        decisions = {
            (concept, source, revision, name): state
            for concept, source, revision, name, state in db.execute("""
                SELECT concept,source,revision,name,state FROM alignments
                ORDER BY CASE state WHEN 'reviewed' THEN 2 WHEN 'rejected' THEN 1 ELSE 0 END
            """)
        }
        for s, rev, name, module, kind, statement, doc, fp, private, internal, structure, cls in db.execute("""
            SELECT source,revision,name,module,kind,statement,documentation,fingerprint,
                   private,internal,structure,type_class FROM declarations
            ORDER BY source,revision,module,name
        """):
            scanned[s] += 1
            basename = name.rsplit(".", 1)[-1]
            legacy_artifact = artifact(module, name)
            if private or internal or GENERATED.search(basename) or (legacy_artifact and retriever is None):
                excluded[s] += 1
                continue
            group = candidate_group(module, name, kind, statement, structure, cls)
            if group is None:
                continue
            eligible[s] += 1
            qualified, leaf = tokens(name), tokens(basename)
            conversion = bool(CONVERSION.match(basename))
            doc_words = tokens(doc[:240]) if doc else ()
            opening = " " + " ".join(doc_words) + " "
            match, indirect = {}, {}
            signature = None
            owner_terms = None
            for tok in (set(qualified) | set(doc_words)) if not legacy_artifact else ():
                for alias, qualifier, cid in label_index.get(tok, ()):
                    if signature is None:
                        signature = set(tokens(statement[:500]))
                    if qualifier:
                        if owner_terms is None:
                            owner_terms = set(tokens(module)) | set(doc_words)
                        if not owner_terms.intersection(qualifier):
                            evidence = contextual_evidence(alias, qualifier, leaf, qualified, opening, signature)
                            if evidence:
                                indirect.setdefault(cid, set()).update(evidence)
                            continue
                    rank = score(alias, leaf, qualified, opening, signature, concepts[cid]["context"],
                                 set(concepts[cid]["roles"]), group, conversion=conversion)
                    if rank >= 6:
                        match[cid] = max(rank, match.get(cid, 0))
            paths = {}
            if retriever is not None:
                for cid, (rank, signals) in retriever.rank(
                    name=qualified, leaf=leaf, module=tokens(module), documentation=tokens(doc[:1600]) if doc else (),
                    signature=tokens(statement[:700]), group=group, kind=kind, conversion=conversion,
                ).items():
                    if rank >= match.get(cid, 0):
                        match[cid] = rank
                        paths[cid] = signals
            identity = dict(source=s, revision=rev, name=name, module=module, fingerprint=fp, kind=kind)
            for cid, rank in match.items():
                state = decisions.get((cid, s, rev, name), "unreviewed")
                if state == "rejected":
                    continue
                hit_counts[cid] += 1
                pool = hits[cid]
                witness = dict(identity, review_state=state)
                if retriever is not None:
                    witness["retrieval_evidence"] = paths.get(cid, {"strategy": "lexical"})
                pool.append((-rank, s, name, witness))
                pool.sort(key=lambda row: row[:3])
                del pool[per_concept:]
            for cid, signals in indirect.items():
                if cid in match:
                    continue
                pool = contextual[cid]
                pool.append((-len(signals), s, name, dict(identity, signature_signals=sorted(signals))))
                pool.sort(key=lambda row: row[:3])
                del pool[per_concept:]
            owner = name.rpartition(".")[0]
            # Group documented definitions and theorems by source module and namespace.
            if doc or structure or cls:
                family = groups.setdefault((s, rev, module, owner), {
                    "counts": Counter(), "anchors": [], "theorems": [], "canonical_hints": set()})
                family["counts"][group] += 1
                family["canonical_hints"].update(match)
                ranked = family["theorems" if group == "theorem" else "anchors"]
                if len(ranked) < 8:
                    row = dict(identity, evidence=statement)
                    ranked.append(row)

    connect_families(root, groups, owned=retriever is not None)
    schemes, family_counts = defaultdict(Counter), Counter()
    with ExitStack() as stack:
        matches = Compressed(stack, out / "canonical-candidates.jsonl.gz")
        families = Compressed(stack, out / "declaration-families.jsonl.gz")
        for cid, info in sorted(concepts.items()):
            status = ("retired" if info["retired"] else "candidate" if cid in hits
                      else "contextual-only" if cid in contextual else "no-ranked-candidate")
            schemes[info["scheme"]][status] += 1
            matches.line(encoded({k: v for k, v in info.items() if k not in {"context", "retired"}} |
                                  dict(concept=cid, state=status, matches=hit_counts[cid],
                                       candidates=[dict(row, score=-rank) for rank, _, _, row in hits[cid]],
                                       contextual_candidates=[row for _, _, _, row in contextual[cid]])))
        for (source, revision, module, namespace), family in sorted(groups.items()):
            if not family["anchors"]:
                continue
            matched = family["canonical_hints"]
            state = "existing-concept-hints" if matched else "possible-new-family"
            family_counts[state] += 1
            families.line(encoded(dict(family, canonical_hints=sorted(matched), state=state,
                                       source=source, revision=revision, module=module, namespace=namespace)))
    metrics = {"generation": root.name, "canonical_sha256": checksum(CANONICAL),
               "per_concept": per_concept, "retrieval_method": method, "declarations_scanned": dict(scanned),
               "artifact_or_private": dict(excluded), "public_groupable": dict(eligible),
               "canonical_candidates": matches.info(out), "family_candidates": families.info(out),
               "formal_dependency_hints": sum(len(family["links"]) for family in groups.values()
                                              if family["anchors"]),
               "contextual_candidates": sum(map(len, contextual.values())),
               "canonical_coverage": dict(schemes), "families": dict(family_counts)}
    write(out / "discovery.json", metrics)
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--method", choices=("baseline", "hybrid"), default="hybrid")
    args = parser.parse_args()
    print(encoded(search(args.corpus.absolute(), args.output, method=args.method)))
