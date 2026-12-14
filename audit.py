"""Compare local NCERT PDFs with the chapter manifest and page registry."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import pymupdf


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True, help="NCERT_RAG_DATA directory")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--pages", type=Path, required=True)
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    documents = manifest["documents"]
    document_ids = {doc["document_id"] for doc in documents}
    positions = defaultdict(Counter)
    ids = Counter()
    problems = []
    with args.pages.open(encoding="utf-8") as registry:
        for line in registry:
            row = json.loads(line)
            ids[row["page_id"]] += 1
            positions[row["document_id"]][row["physical_page_number"]] += 1

    for doc_id in sorted(positions.keys() - document_ids):
        problems.append(f"Unknown document in page registry: {doc_id}")
    for page_id, count in ids.items():
        if count > 1:
            problems.append(f"Duplicate Page ID: {page_id} ({count} records)")

    pdf_totals, page_totals = Counter(), Counter()
    for doc in documents:
        doc_id = doc["document_id"]
        expected_count = doc["physical_page_count"]
        registered = positions[doc_id]
        expected = set(range(1, expected_count + 1))
        for position in sorted(expected - registered.keys()):
            problems.append(f"{doc_id}: missing physical page {position}")
        for position in sorted(registered.keys() - expected):
            problems.append(f"{doc_id}: unexpected physical page {position}")
        for position, count in registered.items():
            if count > 1:
                problems.append(f"{doc_id}: duplicate physical page {position} ({count} records)")

        relative = Path(doc["relative_path"]).relative_to("NCERT_RAG_DATA")
        pdf = args.dataset / relative
        if not pdf.is_file():
            problems.append(f"Missing PDF: {pdf}")
            continue
        try:
            with pymupdf.open(pdf) as opened:
                actual_count = opened.page_count
        except (OSError, RuntimeError, ValueError) as exc:
            problems.append(f"Cannot read {relative}: {exc}")
            continue
        grade = doc["class"]
        pdf_totals[grade] += 1
        page_totals[grade] += actual_count
        if actual_count != expected_count:
            problems.append(f"{relative}: expected {expected_count} pages, found {actual_count}")
        with pdf.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum != doc["sha256"]:
            problems.append(f"{relative}: SHA-256 differs from the manifest")

    print(f"Dataset: {manifest['corpus_version']}")
    for grade in sorted({doc["class"] for doc in documents}):
        print(f"Class {grade}: {pdf_totals[grade]} PDFs, {page_totals[grade]} pages")
    print(f"Total: {sum(pdf_totals.values())} PDFs, {sum(page_totals.values())} pages")
    print(f"Unique Page IDs: {len(ids)}")
    for problem in problems:
        print(problem)
    print(f"Problems: {len(problems)}")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
