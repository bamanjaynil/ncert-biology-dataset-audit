"""Clean baseline NCERT Biology passages while preserving canonical source Page IDs."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

REPRINT_RE = re.compile(r"^Reprint\s+\d{4}-\d{2}$")
PAGE_NUM_RE = re.compile(r"^\d{1,3}$")
UPPER_HEADER_RE = re.compile(r"^[A-Z][A-Z0-9\s:,'&().-]{2,}$")
SECTION_START_RE = re.compile(r"^(\d+\.\d+(?:\.\d+)?)\s*(.*)$")
LIST_START_RE = re.compile(r"^(?:\([ivx]+\)|\([a-z]\)|\d+\.|Figure\s+\d+|Table\s+\d+|Summary|Exercises)\b")
HYPHEN_SPLIT_RE = re.compile(r"([a-z]{2,})-\n([a-z]{2,})")


def strip_headers_and_footers(text: str) -> tuple[str, dict[str, int]]:
    stats = {"footers": 0, "headers": 0}
    lines = [ln.rstrip() for ln in text.splitlines()]

    while lines and not lines[-1].strip():
        lines.pop()
    if lines and REPRINT_RE.match(lines[-1].strip()):
        lines.pop()
        stats["footers"] += 1

    while lines and not lines[0].strip():
        lines.pop(0)

    if len(lines) >= 2:
        first, second = lines[0].strip(), lines[1].strip()
        if (PAGE_NUM_RE.match(first) and UPPER_HEADER_RE.match(second)) or (
            UPPER_HEADER_RE.match(first) and PAGE_NUM_RE.match(second)
        ):
            lines = lines[2:]
            stats["headers"] += 1

    return "\n".join(lines).strip(), stats


def unwrap_and_dehyphenate(text: str) -> tuple[str, int]:
    joined_hyphens = 0

    def _join_match(m: re.Match[str]) -> str:
        nonlocal joined_hyphens
        joined_hyphens += 1
        return f"{m.group(1)}{m.group(2)}"

    # Join line-wrapped lowercase words broken by PDF column width
    text = HYPHEN_SPLIT_RE.sub(_join_match, text)

    lines = [ln.strip() for ln in text.splitlines()]
    merged: list[str] = []
    for ln in lines:
        if not ln:
            continue
        # Merge standalone section number line ("8.1") with following heading line
        if merged and re.fullmatch(r"\d+\.\d+(?:\.\d+)?", merged[-1]):
            merged[-1] = f"{merged[-1]} {ln}"
            continue
        if (
            not merged
            or SECTION_START_RE.match(ln)
            or LIST_START_RE.match(ln)
            or UPPER_HEADER_RE.match(ln)
            or UPPER_HEADER_RE.match(merged[-1])
            or merged[-1].endswith((".", "?", "!", ":"))
        ):
            merged.append(ln)
        else:
            merged[-1] = f"{merged[-1]} {ln}"

    return "\n".join(merged), joined_hyphens


def split_sections(text: str, min_chunk_chars: int = 80) -> list[str]:
    lines = text.splitlines()
    chunks: list[list[str]] = [[]]
    for ln in lines:
        if SECTION_START_RE.match(ln) and chunks[-1]:
            chunks.append([ln])
        else:
            chunks[-1].append(ln)

    raw_texts = ["\n".join(c).strip() for c in chunks if any(line.strip() for line in c)]
    if len(raw_texts) <= 1:
        return [text]

    # Merge tiny TOC/sidebar fragments back with neighbors so we don't emit empty/stub chunks
    coalesced: list[str] = []
    for chunk in raw_texts:
        if coalesced and len(chunk) < min_chunk_chars:
            coalesced[-1] = f"{coalesced[-1]}\n{chunk}"
        elif coalesced and len(coalesced[-1]) < min_chunk_chars:
            coalesced[-1] = f"{coalesced[-1]}\n{chunk}"
        else:
            coalesced.append(chunk)
    return coalesced


def clean_passages(input_path: Path, output_path: Path) -> dict[str, int]:
    totals = {
        "input_passages": 0,
        "output_passages": 0,
        "footers_removed": 0,
        "headers_removed": 0,
        "hyphens_joined": 0,
        "split_pages": 0,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with input_path.open(encoding="utf-8") as src, output_path.open("w", encoding="utf-8", newline="\n") as dst:
        for line in src:
            record = json.loads(line)
            totals["input_passages"] += 1
            stripped, s_stats = strip_headers_and_footers(record["text"])
            cleaned, h_count = unwrap_and_dehyphenate(stripped)
            totals["footers_removed"] += s_stats["footers"]
            totals["headers_removed"] += s_stats["headers"]
            totals["hyphens_joined"] += h_count

            chunks = split_sections(cleaned) if cleaned else [record["text"]]
            if len(chunks) > 1:
                totals["split_pages"] += 1

            base_id = record["passage_id"]
            if base_id.endswith("-001"):
                prefix = base_id[:-4]
            else:
                prefix = base_id

            for idx, chunk_text in enumerate(chunks, start=1):
                if not chunk_text.strip():
                    continue
                out_row = {
                    "passage_id": f"{prefix}-{idx:03d}",
                    "document_id": record["document_id"],
                    "physical_page_number": record["physical_page_number"],
                    "text": chunk_text,
                    "source_page_ids": list(record["source_page_ids"]),
                }
                dst.write(json.dumps(out_row, ensure_ascii=False, separators=(",", ":")) + "\n")
                totals["output_passages"] += 1

    return totals


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Baseline passages JSONL")
    parser.add_argument("--output", type=Path, required=True, help="Improved passages JSONL")
    args = parser.parse_args()
    stats = clean_passages(args.input, args.output)
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
