"""CLI entry point for alcyone-prisma-dedup."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from .dedup import deduplicate_records
from .parser import BibRecord, load_records_from_path


def _write_ris(records: list[BibRecord], out_path: Path) -> None:
    lines: list[str] = []
    for rec in records:
        lines.append(f"TY  - {rec.raw_type or 'JOUR'}")
        if rec.title:
            lines.append(f"TI  - {rec.title}")
        for au in rec.authors:
            lines.append(f"AU  - {au}")
        if rec.year:
            lines.append(f"PY  - {rec.year}")
        if rec.journal:
            lines.append(f"JO  - {rec.journal}")
        if rec.doi:
            lines.append(f"DO  - {rec.doi}")
        if rec.pmid:
            lines.append(f"AN  - {rec.pmid}")
        if rec.abstract:
            lines.append(f"AB  - {rec.abstract}")
        lines.append("ER  - ")
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def _write_csv(records: list[BibRecord], out_path: Path) -> None:
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["record_id", "source_file", "year", "doi", "pmid", "title", "authors", "journal"])
        for rec in records:
            writer.writerow(
                [
                    rec.record_id,
                    rec.source_file,
                    rec.year,
                    rec.doi,
                    rec.pmid,
                    rec.title,
                    "; ".join(rec.authors),
                    rec.journal,
                ]
            )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="alcyone-prisma-dedup",
        description="Deterministic RIS, BibTeX, and NBIB deduplication with PRISMA 2020 audit trails.",
    )
    p.add_argument("inputs", nargs="+", help="Input .ris, .bib, .nbib files or directories.")
    p.add_argument("--out-ris", default="", help="Write deduplicated records as merged RIS.")
    p.add_argument("--out-csv", default="", help="Write deduplicated records as screening CSV.")
    p.add_argument("--audit-json", default="", help="Write dropped-duplicate audit log JSON.")
    p.add_argument("--prisma-counts", default="", help="Write PRISMA 2020 count summary JSON.")
    p.add_argument(
        "--fuzzy-title",
        type=float,
        default=None,
        help="Optional SequenceMatcher threshold (e.g. 0.92) for near-identical titles within same year.",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    all_records: list[BibRecord] = []
    for raw in args.inputs:
        p = Path(raw)
        if not p.exists():
            print(f"Error: input path not found: {raw}", file=sys.stderr)
            return 2
        all_records.extend(load_records_from_path(p))

    if not all_records:
        print("Error: zero bibliographic records parsed from inputs.", file=sys.stderr)
        return 2

    res = deduplicate_records(all_records, fuzzy_title_threshold=args.fuzzy_title)
    counts = res["prisma_counts"]
    kept: list[BibRecord] = res["kept_records"]

    if args.out_ris:
        _write_ris(kept, Path(args.out_ris))
    if args.out_csv:
        _write_csv(kept, Path(args.out_csv))
    if args.audit_json:
        Path(args.audit_json).write_text(json.dumps(res["audit_log"], indent=2), encoding="utf-8")
    if args.prisma_counts:
        Path(args.prisma_counts).write_text(json.dumps(counts, indent=2), encoding="utf-8")

    print("PRISMA 2020 Deduplication Summary")
    print(f"  Records identified : {counts['records_identified_total']}")
    print(f"  Duplicates removed : {counts['duplicates_removed']}")
    print(f"  Records screened   : {counts['records_screened']}")
    for src, cnt in counts["per_source_identified"].items():
        print(f"    - {src}: {cnt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
