"""Publish editorial topic placements backed by verified curriculum editions."""

import argparse
from collections import Counter
import re
from pathlib import Path
from urllib.parse import urlsplit

from rdflib import Literal, Namespace, RDF, SKOS, URIRef
from rdflib.namespace import DCTERMS, PROV

from pipeline.common import BASE, C, ROOT, read
from pipeline.curate.preuniversity import verify_originals
from pipeline.curate.relations import statement_for

LEDGER = ROOT / "reviews/approved/preuniversity-curriculum-pass2.json"
EDUCATION = Namespace("https://curricula.live/ns/education#")
RIGHTS = {
    "official-text-reference": "Factual bibliographic placement in an official administrative text.",
    "publisher-citation-only": "Independently authored, selective topic-level references. Source prose, tasks, examples and curriculum tables are outside the approved channel.",
    "restricted-framework-citation-only": "Independent factual citations with attribution. Framework prose and adaptations are outside the approved channel.",
}


def source_records():
    sources = read(LEDGER)["sources"]
    for key, source in sources.items():
        url = urlsplit(source["url"])
        if (not re.fullmatch(r"[a-z0-9][a-z0-9-]*", key) or url.scheme != "https"
                or not url.hostname or url.fragment or source["policy"] not in RIGHTS
                or not re.fullmatch(r"[a-f0-9]{64}", source["sha256"])
                or not all(source[field].strip() for field in
                           ("programme", "course", "stage", "edition", "attribution", "terms", "rights_reference"))):
            raise ValueError(f"Incomplete or unapproved curriculum source: {key}")
    return sources


def rights_entries():
    return {
        "curriculum:" + key: {
            "terms": source["terms"], "attribution": source["attribution"],
            "notice_or_source": source["rights_reference"], "source_sha256": source["sha256"],
            "channels": ["citations", "source-identifiers"], "disposition": "verified",
            "basis": RIGHTS[source["policy"]],
        }
        for key, source in source_records().items()
    }


def apply(graph, provenance):
    counts = Counter()
    for key, source in source_records().items():
        course = URIRef(f"{BASE}curriculum/{key}")
        for predicate, value in (
            (RDF.type, PROV.Entity),
            (DCTERMS.title, Literal(source["course"], lang="en")),
            (DCTERMS.isPartOf, Literal(source["programme"], lang="en")),
            (DCTERMS.audience, Literal(source["stage"], lang="en")),
            (DCTERMS.hasVersion, Literal(source["edition"])),
            (DCTERMS.identifier, Literal(source["sha256"])),
            (DCTERMS.creator, Literal(source["attribution"])),
            (DCTERMS.rights, Literal(source["terms"])),
            (PROV.hadPrimarySource, URIRef(source["url"])),
        ):
            provenance.add((course, predicate, value))
        if "registry_id" in source:
            provenance.add((course, DCTERMS.identifier, Literal(source["registry_id"])))
        for section_id, section in source["sections"].items():
            page, targets = section["pdf_page"], section["concepts"]
            publication_page = section.get("publication_page", page)
            if (not re.fullmatch(r"[a-z0-9][a-z0-9-]*", section_id) or type(page) is not int or page < 1
                    or type(publication_page) is not int or publication_page < 1
                    or not section["label"].strip() or not section["anchor"].strip()
                    or not targets or len(set(targets)) != len(targets)):
                raise ValueError(f"Invalid curriculum section: {key}/{section_id}")
            locator = URIRef(f"{course}/{section_id}")
            url = URIRef(f'{source["url"]}#page={publication_page}')
            stage = section.get("stage", source["stage"])
            description = f'{source["course"]} | {source["edition"]} | {stage} | {section["label"]} | PDF p. {publication_page}'
            provenance.add((locator, RDF.type, PROV.Entity))
            provenance.add((locator, DCTERMS.isPartOf, course))
            provenance.add((locator, DCTERMS.description, Literal(description, lang="en")))
            provenance.add((locator, DCTERMS.audience, Literal(stage, lang="en")))
            provenance.add((locator, PROV.hadPrimarySource, url))
            for slug in targets:
                subject = C[slug]
                if (subject, RDF.type, SKOS.Concept) not in graph:
                    raise ValueError(f"Unknown curriculum topic: {slug}")
                triple = (subject, EDUCATION.curriculumMapping, locator)
                statement = statement_for(triple)
                provenance.add((statement, RDF.type, RDF.Statement))
                provenance.add((statement, DCTERMS.type, Literal("curriculum-placement")))
                provenance.add((statement, DCTERMS.identifier, Literal(description)))
                provenance.add((statement, DCTERMS.source, url))
                provenance.add((statement, PROV.wasDerivedFrom, locator))
                for predicate, term in zip((RDF.subject, RDF.predicate, RDF.object), triple):
                    provenance.add((statement, predicate, term))
                counts[key] += 1
    return {"placements_by_source": dict(sorted(counts.items())), "placements": sum(counts.values()),
            "placement_evidence_assertions": sum(counts.values()), "new_canonical_concepts": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("originals", type=Path)
    parser.add_argument("--source", action="append")
    args = parser.parse_args()
    sources = source_records()
    verify_originals({key: sources[key] for key in args.source} if args.source else sources, args.originals)
