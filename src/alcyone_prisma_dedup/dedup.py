"""3-tier deterministic deduplication engine + PRISMA 2020 arithmetic summary."""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any

from .parser import BibRecord


def normalize_title(title: str) -> str:
    """Fold Unicode accents, strip punctuation, and normalize whitespace."""
    nfkd = unicodedata.normalize("NFKD", title or "")
    ascii_only = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-z0-9\s]", " ", ascii_only.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def deduplicate_records(
    records: list[BibRecord],
    *,
    fuzzy_title_threshold: float | None = None,
) -> dict[str, Any]:
    """Deduplicate records by DOI -> PMID -> Title+Year (and optional fuzzy title)."""
    kept: list[BibRecord] = []
    audit_log: list[dict[str, Any]] = []
    per_source_identified: dict[str, int] = {}

    seen_doi: dict[str, BibRecord] = {}
    seen_pmid: dict[str, BibRecord] = {}
    seen_title_year: dict[tuple[str, str], BibRecord] = {}
    norm_titles_by_year: dict[str, list[tuple[str, BibRecord]]] = {}

    for rec in records:
        per_source_identified[rec.source_file] = per_source_identified.get(rec.source_file, 0) + 1
        match_rule = ""
        surviving: BibRecord | None = None

        if rec.doi and rec.doi in seen_doi:
            match_rule = "exact_doi"
            surviving = seen_doi[rec.doi]
        elif rec.pmid and rec.pmid in seen_pmid:
            match_rule = "exact_pmid"
            surviving = seen_pmid[rec.pmid]
        else:
            nt = normalize_title(rec.title)
            if nt:
                ty_key = (nt, rec.year)
                if ty_key in seen_title_year:
                    match_rule = "exact_title_year"
                    surviving = seen_title_year[ty_key]
                elif fuzzy_title_threshold is not None:
                    for cand_nt, cand_rec in norm_titles_by_year.get(rec.year, []):
                        ratio = SequenceMatcher(None, nt, cand_nt).ratio()
                        if ratio >= fuzzy_title_threshold:
                            match_rule = f"fuzzy_title({ratio:.3f})"
                            surviving = cand_rec
                            break

        if surviving is not None:
            audit_log.append(
                {
                    "dropped_id": rec.record_id,
                    "dropped_source": rec.source_file,
                    "kept_id": surviving.record_id,
                    "kept_source": surviving.source_file,
                    "match_rule": match_rule,
                    "doi": rec.doi or surviving.doi,
                    "title": rec.title,
                }
            )
            continue

        kept.append(rec)
        if rec.doi:
            seen_doi[rec.doi] = rec
        if rec.pmid:
            seen_pmid[rec.pmid] = rec
        nt = normalize_title(rec.title)
        if nt:
            seen_title_year[(nt, rec.year)] = rec
            norm_titles_by_year.setdefault(rec.year, []).append((nt, rec))

    identified = len(records)
    removed = len(audit_log)
    screened = len(kept)
    if identified - removed != screened:
        raise RuntimeError(f"PRISMA arithmetic invariant failed: {identified} - {removed} != {screened}")

    return {
        "kept_records": kept,
        "audit_log": audit_log,
        "prisma_counts": {
            "records_identified_total": identified,
            "duplicates_removed": removed,
            "records_screened": screened,
            "arithmetic_invariant_ok": True,
            "per_source_identified": per_source_identified,
        },
    }
