"""Compare native records against Lean's independently serialized export DAG."""
from array import array
import argparse
import json
from pathlib import Path

from pipeline.formal_partitions import rows

CHILDREN = {
    "app": ("fn", "arg"), "forallE": ("type", "body"), "lam": ("type", "body"),
    "letE": ("type", "value", "body"), "proj": ("struct",), "mdata": ("expr",),
}
KINDS = {
    "axiom": "axiom", "def": "definition", "thm": "theorem",
    "opaque": "opaque", "quot": "quotient",
}


def compare(raw, export, names):
    wanted = set(names)
    records = {row["name"]: row for row in rows(raw)
               if row["record_type"] == "formal_declaration" and row["name"] in wanted}
    if set(records) != wanted:
        raise ValueError(f"Native declarations absent: {sorted(wanted - records.keys())}")
    exported_names = [""]
    # LeanExport numbers expression nodes in postorder. A fixed width index
    # permits comparison against large exports without retaining full JSON trees.
    expressions = array("i")
    compared = []

    def dependencies(start):
        pending, seen, result = [start], set(), set()
        while pending:
            idx = pending.pop()
            if idx in seen:
                continue
            seen.add(idx)
            a, b, c, ref = expressions[4 * idx:4 * idx + 4]
            if ref >= 0:
                result.add(exported_names[ref])
            pending.extend(x for x in (a, b, c) if x >= 0)
        return result

    for row in rows(export):
        if "in" in row:
            if row["in"] != len(exported_names):
                raise ValueError("Unexpected LeanExport name index")
            node = row.get("str", row.get("num"))
            parent = exported_names[node["pre"]]
            tail = str(node.get("str", node.get("num")))
            exported_names.append((parent + "." if parent else "") + tail)
        elif "ie" in row:
            if row["ie"] * 4 != len(expressions):
                raise ValueError("Unexpected LeanExport expression index")
            field = next(k for k in row if k != "ie")
            expr = row[field]
            children = [expr[k] for k in CHILDREN.get(field, ())]
            ref = (expr["name"] if field == "const" else
                   expr["typeName"] if field == "proj" else -1)
            expressions.extend([*children, *([-1] * (3 - len(children))), ref])
        else:
            if "inductive" in row:
                declarations = [(kind, node) for key, kind in
                                (("types", "inductive"), ("ctors", "constructor"), ("recs", "recursor"))
                                for node in row["inductive"][key]]
            else:
                declarations = [(kind, row[tag]) for tag, kind in KINDS.items() if tag in row]
            for kind, node in declarations:
                name = exported_names[node["name"]]
                if name not in records:
                    continue
                expected = records[name]
                if kind == "definition" and node["hints"] == "abbrev":
                    kind = "abbreviation"
                if kind != expected["kind"]:
                    raise ValueError(f"Kind differs for {name}: {kind} versus {expected['kind']}")
                for export_field, native_field in (("type", "type_dependencies"),
                                                   ("value", "value_dependencies")):
                    actual = dependencies(node[export_field]) if export_field in node else set()
                    if actual != set(expected[native_field]):
                        raise ValueError(f"Export dependency disagreement for {name} {export_field}: "
                                         f"{sorted(actual ^ set(expected[native_field]))}")
                compared.append(name)
    if sorted(compared) != sorted(wanted):
        raise ValueError(f"LeanExport declaration coverage differs: {compared}")
    return {"declarations": sorted(compared), "expression_nodes": len(expressions) // 4,
            "checks": ["kind", "direct type references", "direct body references"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("export", type=Path)
    parser.add_argument("name", nargs="+")
    args = parser.parse_args()
    print(json.dumps(compare(args.raw, args.export, args.name), indent=2))


if __name__ == "__main__":
    main()
