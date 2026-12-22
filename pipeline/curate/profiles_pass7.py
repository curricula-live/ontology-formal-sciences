"""Publish additive Pass 7 chapter-readiness scientific article candidates."""
from urllib.parse import urlsplit

from pipeline.common import BASE, C, ROOT, read
from pipeline.curate.expression_ast import validate_complexity, validate_conditions, validate_expression
from pipeline.curate.profiles_pass4 import publish_entries

DATA = ROOT / "reviews/approved/pass7"
ARTICLE = BASE + "article/pass7/"
VALID_KINDS = {"definition", "observation", "specification", "proposition"}
VALID_CLAIM_SCOPES = {"descriptive", "scoped", "algorithm-variant", "conditional"}


def make_entry(raw: dict) -> dict:
    concept_slug = raw["concept"]
    key = raw["key"]
    kind = raw["kind"]
    title = raw["title"]
    source = raw["sourceIri"]
    scope = raw["scopeNote"]
    claim_scope = raw["claimScope"]
    text = raw["text"]
    if kind not in VALID_KINDS:
        raise ValueError(f"Unsupported Pass 7 article kind: {kind!r}")
    if claim_scope not in VALID_CLAIM_SCOPES:
        raise ValueError(f"Unsupported Pass 7 claimScope: {claim_scope!r}")
    if urlsplit(source).scheme != "https":
        raise ValueError(f"Pass 7 sourceIri must be HTTPS: {source!r}")
    if not scope.strip() or not text.strip():
        raise ValueError(f"Pass 7 entry requires non-empty scopeNote and text: {concept_slug}/{key}")
    item = {
        "conceptIri": str(C[concept_slug]),
        "id": f"{ARTICLE}{concept_slug}/{key}",
        "kind": kind,
        "title": title,
        "sourceIri": source,
        "scopeNote": scope,
        "claimScope": claim_scope,
        "language": "en",
        "text": text,
    }
    domains = raw.get("variableDomains", {})
    if not isinstance(domains, dict) or not all(
        isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip()
        for k, v in domains.items()
    ):
        raise ValueError("variableDomains must map symbol names to nonempty domain descriptions")
    free_vars = frozenset(domains)
    if domains:
        item["variableDomains"] = domains
    if "expression" in raw:
        validate_expression(raw["expression"], free_vars=free_vars)
        item["expression"] = raw["expression"]
    if "conditions" in raw:
        validate_conditions(raw["conditions"], free_vars=free_vars)
        item["conditions"] = raw["conditions"]
    if "complexity" in raw:
        validate_complexity(raw["complexity"], free_vars=free_vars)
        item["complexity"] = raw["complexity"]
    if "reviewState" in raw and raw["reviewState"] != "editorial-candidate":
        raise ValueError(f"Pass 7 entries cannot self-promote reviewState: {raw['reviewState']!r}")
    return item


def entries():
    raw_rows = read(DATA / "articles.json")
    for raw in raw_rows:
        yield make_entry(raw)


def publish(graph, provenance):
    items = list(entries())
    stats = publish_entries(graph, provenance, items, witness_rules=set(), rule_count=0)
    stats["concepts_touched"] = len({item["conceptIri"] for item in items})
    stats["records_with_expression"] = sum("expression" in item for item in items)
    stats["records_with_structured_conditions"] = sum(
        any("expression" in c for c in item.get("conditions", [])) for item in items
    )
    stats["records_with_complexity"] = sum("complexity" in item for item in items)
    stats["complexity_claims"] = sum(len(item.get("complexity", [])) for item in items)
    return stats
