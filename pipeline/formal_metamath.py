"""Extract pinned set.mm assertions and their verified native proof dependencies."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
import re
import subprocess
import tempfile

from pipeline.common import checksum, read
from pipeline.formal import SOURCES, digest_text
from pipeline.formal_library import atomic_write, git
from pipeline.formal_partitions import encoded

SOURCE = "metamath-set-mm"
MODULE = "Metamath.Set"
TOKEN = re.compile(r"\$\(.*?\$\)|\S+", re.S)


def tokens(text):
    line, previous = 1, 0
    for match in TOKEN.finditer(text):
        line += text.count("\n", previous, match.start())
        previous = match.start()
        yield match.group(), line


def sequence(stream, end="$."):
    result = []
    for term, _ in stream:
        if term == end:
            return result
        if not term.startswith("$("):
            result.append(term)
    raise ValueError(f"Unterminated Metamath sequence, expected {end}")


def references(proof, mandatory, kinds):
    if not proof or "?" in "".join(proof):
        raise ValueError("Empty or incomplete proof")
    if proof[0] == "(":
        end = proof.index(")")
        labels = mandatory + proof[1:end]
        used, number = [], 0
        for code in "".join(proof[end + 1:]):
            if "U" <= code <= "Y":
                number = 5 * number + ord(code) - ord("U") + 1
            elif "A" <= code <= "T":
                index = 20 * number + ord(code) - ord("A")
                if index < len(labels):
                    used.append(labels[index])
                number = 0
            elif code != "Z":
                raise ValueError(f"Invalid Metamath proof code: {code}")
        if number:
            raise ValueError("Truncated compressed Metamath proof number")
    else:
        used = proof
    return sorted({label for label in used if kinds[label] in {"$a", "$p"}})


def statements(text):
    stream = iter(tokens(text))
    kinds, scopes, assumptions, distinct = {}, [], [], []
    comment = None
    for token, line in stream:
        if token.startswith("$("):
            comment = " ".join(token[2:-2].split()) or None
            continue
        if token in {"$c", "$v", "$d"}:
            values = sequence(stream)
            if token == "$d":
                distinct.extend(combinations(values, 2))
        elif token == "${":
            h, d = len(assumptions), len(distinct)
            scopes.append((h, d))
        elif token == "$}":
            h, d = scopes.pop()
            del assumptions[h:]
            del distinct[d:]
        elif token.startswith("$"):
            raise ValueError(f"Unsupported Metamath directive {token} at line {line}")
        else:
            kind = next(stream)[0]
            if kind not in {"$e", "$f", "$a", "$p"} or token in kinds:
                raise ValueError(f"Invalid or duplicate label {token} at line {line}")
            kinds[token] = kind
            expression = sequence(stream, "$=" if kind == "$p" else "$.")
            if kind in {"$f", "$e"}:
                assumptions.append((token, kind, expression))
            else:
                needed = set(expression)
                for _, form, hypothesis in assumptions:
                    if form == "$e":
                        needed.update(hypothesis)
                hypotheses = [(label, formula) for label, form, formula in assumptions
                              if form == "$e" or formula[1] in needed]
                proof = sequence(stream) if kind == "$p" else None
                deps = references(proof, [label for label, _ in hypotheses], kinds) if proof is not None else []
                yield token, kind, expression, hypotheses, sorted({tuple(sorted(pair)) for pair in distinct
                    if needed.issuperset(pair)}), proof, deps, comment, line
        comment = None
    if scopes:
        raise ValueError("Unclosed Metamath scope")


def native_check(checkout, executable, log):
    result = subprocess.run([executable.resolve(), "SET SCROLL CONTINUOUS", "READ set.mm", "VERIFY PROOF *", "EXIT"],
                            cwd=checkout, capture_output=True, text=True, check=True, timeout=300)
    output = result.stdout + result.stderr
    log.write_text(output, encoding="utf-8")
    counts = re.search(r"(\d+) are \$a and (\d+) are \$p", output)
    if counts is None or not re.search(r"All proofs in the database were verified", output, re.I) or re.search(
            r"\?Error|\?Warning: (?:The )?proof", output, re.I):
        raise ValueError(f"Native verification did not certify the database. See {log}")
    return tuple(map(int, counts.groups()))


def extract(checkout, executable, output):
    pin = read(SOURCES)["sources"][SOURCE]
    revision = git(checkout, "rev-parse", "HEAD")
    if revision != pin["revision"] or git(checkout, "status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Use the clean pinned set.mm checkout")
    original = checkout / "set.mm"
    if checksum(checkout / "LICENSE") != checksum(SOURCES.parent / "metamath-CC0-1.0.txt"):
        raise ValueError("Pinned set.mm license differs")
    dest = output / SOURCE
    dest.mkdir(parents=True, exist_ok=True)
    log = dest / "verification.log"
    native_counts = native_check(checkout, executable, log)
    assertions = list(statements(original.read_text(encoding="utf-8")))
    counts = Counter(row[1] for row in assertions)
    if (counts["$a"], counts["$p"]) != native_counts:
        raise ValueError("Parser inventory differs from the proof checker")
    axioms, kinds = {}, Counter()
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        staged = Path(scratch) / "set-mm.jsonl"
        with staged.open("w", encoding="utf-8") as stream:
            def emit(row):
                stream.write(encoded({"source": SOURCE, "revision": revision, "module": MODULE, **row}) + "\n")

            emit(dict(record_type="module_inventory", discovered=len(assertions), imports=[], shadowed_module_entries=0))
            for name, native_kind, expr, hypotheses, disjoint, proof, deps, doc, line in assertions:
                proved = native_kind == "$p"
                kind = ("theorem" if proved else "definition" if name.startswith("df-") else
                        "axiom" if expr[0] == "|-" else "syntax")
                axioms[name] = (set().union(*(axioms[dep] for dep in deps)) if proved else
                                {name} if kind == "axiom" else set())
                kinds[kind] += 1
                statement = "\n".join([*("Hypothesis " + label + ": " + " ".join(f) for label, f in hypotheses),
                                       *("Disjoint: " + " ".join(pair) for pair in disjoint), " ".join(expr)])
                emit(dict(record_type="formal_declaration", name=name, kind=kind, elaborated_type=statement,
                          formal_system="Metamath", documentation=doc, metamath_hypotheses=hypotheses,
                          metamath_disjoint_variables=disjoint, type_dependencies=[], value_dependencies=deps,
                          transitive_axioms=sorted(axioms[name]), related_declarations=[], structure_fields=[],
                          structure_parents=[], source_range={"start_line": line}, is_private=False,
                          is_generated_or_internal=False, is_structure=False, is_type_class=False,
                          explicit_axiom=not proved, direct_admission=False, opaque=False, body_available=proved,
                          body_hash64=None, native_proof_sha256=digest_text(" ".join(proof)) if proved else None,
                          native_proof_verified=proved))
        target = dest / staged.name
        staged.replace(target)
    report = {"source": SOURCE, "revision": revision, "toolchain": pin["checker"],
              "input_sha256": checksum(original), "verifier_sha256": checksum(executable),
              "native_log_sha256": checksum(log), "counts": dict(kinds), "modules": {MODULE: "set.mm"},
              "eligible": [MODULE], "selected": [MODULE], "missing_compiled_artifact": [],
              "context": {SOURCE: {"revision": revision, "modules": [MODULE]}},
              "batches": [{"raw": target.name, "modules": [MODULE], "returncode": 0, "sha256": checksum(target)}]}
    atomic_write(dest / "extraction.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("executable", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(encoded(extract(args.checkout, args.executable, args.output)))
