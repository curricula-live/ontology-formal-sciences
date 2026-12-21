"""Private, content-addressed acquisition. Only the reviewer controls the approval file."""
import csv
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

from rdflib import Graph, Literal, RDF, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, V, read, write, checksum

KINDS = {
    "Definition": {"eq", "iff", "in"}, "Property": {"eq", "in", "includedIn"},
    "Proposition": {"eq", "implies", "iff"}, "Complexity": {"upperBound"},
    "Algorithm": {"returns"}, "Example": {"eq"}, "Counterexample": {"ne"},
    "Prerequisite": {"requires"}, "Implementation": {"implements"},
}
ARITY = {op: 2 for op in "eq ne lt le ge gt add sub mul implies iff in includedIn upperBound returns requires implements and or".split()}
ARITY.update(sorted=1, lowerBound=2, length=1, log=1, **{"not": 1})
ROLES = {"precondition": {"sorted", "in", "lt", "le", "eq"},
         "postcondition": {"eq", "in", "lt", "le", "ge", "gt"},
         "invariant": {"eq", "lt", "le", "ge", "gt"}}
LICENSES = {"BSD-3-Clause", "PSF-2.0", "CC0-1.0", "CC-BY-4.0", "MIT"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def secure(url):
    parsed = urlsplit(url)
    require(parsed.scheme == "https" and parsed.hostname and not parsed.username and
            not re.search(r'[\s<>"]', url), "invalid reference")


def rights(root, row, phase):
    secure(row["url"])
    secure(row["licenseUrl"])
    require(row["license"] in LICENSES and row[phase] == "approved" and row["reviewer"].strip()
            and row["revision"].strip(), "unresolved rights")
    evidence = root / "licenses" / row["licenseHash"]
    require(re.fullmatch("[a-f0-9]{64}", row["licenseHash"]) and evidence.stat().st_size
            and checksum(evidence) == row["licenseHash"], "license changed")


class PinnedLocation(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("unreviewed redirect")


def resolve(labels, term):
    """Abstain on ambiguities. No minted or fuzzy identities."""
    matches = {iri for label, iri in labels if label.strip().casefold() == term.strip().casefold()}
    return next(iter(matches)) if len(matches) == 1 else None


def acquire(root, registry, fetch=None):
    """Registry is a locally reviewed CSV. Pin bytes independently of tag names."""
    with registry.open(encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if row["acquire"] != "approved" or row["license"] not in LICENSES:
                continue
            rights(root, row, "acquire")
            key = row["sha256"]
            require(re.fullmatch("[a-f0-9]{64}", key), "missing digest")
            path = root / "objects" / key
            if not path.exists() or checksum(path) != key:
                if fetch:
                    data = fetch(row["url"])
                else:
                    with build_opener(PinnedLocation).open(row["url"], timeout=30) as response:
                        require(response.url == row["url"], "redirect")
                        data = response.read(64_000_001)
                require(len(data) <= 64_000_000 and digest(data) == key, "revision mismatch")
                path.parent.mkdir(exist_ok=True)
                temp = path.with_suffix(".part")
                temp.write_bytes(data)
                temp.replace(path)
            require(checksum(path) == key, "corrupt object")
            lines = path.read_bytes().decode().splitlines()
            for locator in row["ranges"].split(","):
                start, end = map(int, locator.split("-"))
                require(1 <= start <= end <= len(lines), "bad range")
                passage = "\n".join(lines[start-1:end])
                evidence = dict(row, locator="L%d-L%d" % (start, end), passageHash=digest(passage.encode()))
                pid = digest(encode(evidence).encode())
                write(root / "passages" / (pid + ".json"), evidence)
                if not (root / "candidates" / (pid + ".json")).exists():
                    yield pid, passage


def validate(c, entities):
    fields = {"concept", "kind", "variant", "domains", "expression", "conditions", "version"}
    require(fields <= c.keys() <= fields | {"verification", "code", "language"}, "fields")
    require(c["concept"] in entities and c["kind"] in KINDS, "unknown entity or kind")
    require(type(c["version"]) is int and c["version"] > 0 and
            re.fullmatch("[a-z][a-z0-9-]{0,63}", c["variant"]), "version or variant")
    if "verification" in c:
        secure(c["verification"])
    domains = c["domains"]
    require(isinstance(domains, dict), "domains")
    for name, domain in domains.items():
        require(re.fullmatch(r"[a-zA-Z]\w{0,31}", name) and
                (domain in ("Integer", "IntegerArray", "Index", "Boolean", ["false", "true"])
                 or isinstance(domain, str) and domain in entities), "domain")

    def tree(node, depth=0):
        require(isinstance(node, dict) and depth < 24, "tree")
        op = node["op"]
        if op in ("symbol", "number", "concept"):
            value = node["value"]
            require(set(node) == {"op", "value"} and
                    (op == "symbol" and value in domains or op == "number" and type(value) is int
                     or op == "concept" and value in entities), "unbound argument")
        else:
            require(set(node) == {"op", "args"} and op in ARITY and isinstance(node["args"], list)
                    and len(node["args"]) == ARITY[op], "unknown predicate or arity")
            for arg in node["args"]:
                tree(arg, depth+1)

    tree(c["expression"])
    kind = c["kind"]
    require(c["expression"]["op"] in KINDS[kind], "semantic role")
    require(isinstance(c["conditions"], list), "conditions")
    roles = set()
    for condition in c["conditions"]:
        role = condition["role"]
        require(set(condition) == {"role", "expression"} and role in ROLES and
                condition["expression"]["op"] in ROLES[role], "condition role")
        tree(condition["expression"])
        roles.add(role)
    if kind in ("Algorithm", "Implementation", "Complexity"):
        require("precondition" in roles, "missing assumptions")
    if kind in ("Algorithm", "Implementation"):
        require("postcondition" in roles, "missing guarantee")
    if kind in ("Algorithm", "Implementation") and c["expression"]["args"][1]["op"] == "lowerBound":
        output, function = c["expression"]["args"]
        array, target = function["args"]
        for node, domain in zip((array, target, output), ("IntegerArray", "Integer", "Index")):
            require(node["op"] == "symbol" and domains[node["value"]] == domain, "lower bound domain")
        require({"role": "precondition", "expression": {"op": "sorted", "args": [array]}}
                in c["conditions"], "missing sorted input")
        require({"role": "postcondition", "expression": {"op": "eq", "args": [output, function]}}
                in c["conditions"], "inconsistent result")
    if kind == "Implementation":
        require(c["language"] in ("python", "java", "go") and isinstance(c["code"], str)
                and 0 < len(c["code"]) <= 8192, "code")
    else:
        require("code" not in c and "language" not in c, "unexpected artifact")


def submit(root, pid, candidates, entities):
    require(re.fullmatch("[a-f0-9]{64}", pid) and (root/"passages"/(pid+".json")).exists(), "passage")
    require(isinstance(candidates, list), "expected list")
    for item in candidates:
        validate(item, entities)
    # Empty list records abstention. No approval state accepted from a generator.
    write(root/"candidates"/(pid+".json"), candidates)
    return digest(encode([pid, candidates]).encode())


def stage(root, approvals, entities):
    graph, slots = Graph(), {}
    for pid, approval in sorted(approvals.items()):
        require(re.fullmatch("[a-f0-9]{64}", pid), "passage")
        evidence = read(root/"passages"/(pid+".json"))
        require(digest(encode(evidence).encode()) == pid, "evidence changed")
        rights(root, evidence, "publish")
        rights(root, evidence, "acquire")
        require(re.fullmatch("[a-f0-9]{64}", evidence["sha256"]), "source hash")
        require(checksum(root/"objects"/evidence["sha256"]) == evidence["sha256"], "source changed")
        match = re.fullmatch(r"L([0-9]+)-L([0-9]+)", evidence["locator"])
        require(match, "locator")
        first, last = map(int, match.groups())
        lines = (root/"objects"/evidence["sha256"]).read_bytes().decode().splitlines()
        require(1 <= first <= last <= len(lines) and
                digest("\n".join(lines[first-1:last]).encode()) == evidence["passageHash"], "passage hash")
        items = read(root/"candidates"/(pid+".json"))
        require(approval["reviewer"].strip() and approval["digest"] == digest(encode([pid, items]).encode()),
                "review stale")
        if not items:
            continue
        source = URIRef(BASE+"passage/"+pid)
        graph.add((source, DCTERMS.source, URIRef(evidence["url"])))
        graph.add((source, DCTERMS.license, URIRef(evidence["licenseUrl"])))
        for key in ("revision", "locator", "sha256", "licenseHash", "passageHash", "license"):
            graph.add((source, V[key], Literal(evidence[key])))
        for c in items:
            validate(c, entities)
            key = tuple(c[k] for k in ("concept", "kind", "variant", "version"))
            body = encode(c)
            require(slots.setdefault(key, body) == body, "conflicting claims in one scope")
            claim = URIRef(BASE+"claim/"+digest(body.encode()))
            graph.add((claim, RDF.type, V[c["kind"]+"Claim"]))
            graph.add((claim, DCTERMS.subject, URIRef(c["concept"])))
            graph.add((claim, DCTERMS.hasVersion, Literal(c["version"])))
            graph.add((claim, PROV.wasDerivedFrom, source))
            graph.add((claim, DCTERMS.provenance, Literal(approval["reviewer"])))
            graph.add((claim, V.reviewState, Literal("reviewed")))
            graph.add((claim, V.claimBody, Literal(body, datatype=RDF.JSON)))
            if "verification" in c:
                graph.add((claim, DCTERMS.references, URIRef(c["verification"])))
    data = "".join(sorted(graph.serialize(format="nt").splitlines(True))).encode()
    out = root/"snapshots"/(digest(data)+".nt")
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(data)
    return out


def convert(row):
    """Return a review proposal and a field report, never a publication decision."""
    d = row.get("variableDomains", {})
    consumed = {"conceptIri", "id", "sourceIri", "kind", "reviewState", "claimScope"}
    proposal = None
    if row.get("kind") == "proposition" and not row.get("conditions"):
        if "expression" in row and d and all(v == ["false", "true"] for v in d.values()):
            op, variant, domains = row["expression"], row["id"].split("/")[-1], d
        elif d.get("chain") and d["chain"][0] == row["conceptIri"] and d["chain"][-1] == d["targetSet"]:
            op = {"op": "includedIn", "args": [{"op": "concept", "value": v}
                  for v in (row["conceptIri"], d["targetSet"])]}
            variant, domains = row["id"].split("/")[-1], {"x": d["x"]}
        else:
            op = None
        if op:
            proposal = dict(concept=row["conceptIri"], kind="Property" if op["op"] == "includedIn"
                            else "Proposition", variant=variant, domains=domains,
                            expression=op, conditions=[], version=1)
            consumed.update(("expression", "variableDomains"))
    return {"candidate": proposal, "retainedOnly": sorted(row.keys() - consumed),
            "original": row}


def inventory(path):
    """Stream without rewriting the release. Preserve the exact source line for rollback."""
    from pyoxigraph import parse, RdfFormat
    from rdflib.namespace import SKOS
    with path.open("rb") as stream:
        for index, line in enumerate(stream, 1):
            if not any(f"<{p}>".encode() in line for p in (SKOS.definition, V.scientificArticleEntry)):
                continue
            quad = next(parse(line, format=RdfFormat.N_QUADS))
            if quad.predicate.value == str(V.scientificArticleEntry):
                report = convert(json.loads(quad.object.value))
            elif quad.predicate.value == str(SKOS.definition):
                report = {"candidate": None, "retainedOnly": ["skos:definition"]}
            else:
                continue
            yield dict(report, line=index, raw=line.decode())


def propose(root, pid, term):
    require(re.fullmatch("[a-f0-9]{64}", pid) and (root/"passages"/(pid+".json")).exists(), "passage")
    require(isinstance(term, str) and 0 < len(term) <= 120, "term")
    write(root/"proposals"/(pid+".json"), {"term": term, "state": "unresolved"})


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="private workspace outside the publication checkout")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("acquire")
    commands.add_parser("stage")
    submitter = commands.add_parser("submit")
    submitter.add_argument("pid")
    submitter.add_argument("file", type=Path)
    audit = commands.add_parser("inventory")
    audit.add_argument("nquads", type=Path)
    args = parser.parse_args()
    root = args.root
    root.mkdir(exist_ok=True, parents=True, mode=0o700)
    if args.action == "acquire":
        for pid, _ in acquire(root, root/"registry.csv"):
            print(pid)
    elif args.action == "inventory":
        for report in inventory(args.nquads):
            print(encode({"line": report["line"], "retainedOnly": report["retainedOnly"],
                          "structured": report["candidate"] is not None}))
    else:
        entities = set(read(root/"entities.json"))
        for iri in entities:
            secure(iri)
        if args.action == "submit":
            print(submit(root, args.pid, read(args.file), entities))
        else:
            print(stage(root, read(root/"reviews.json"), entities))


if __name__ == "__main__":
    main()
