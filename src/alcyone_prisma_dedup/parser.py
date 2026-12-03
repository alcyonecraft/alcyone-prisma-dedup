"""Parsers for RIS, BibTeX (.bib), and PubMed MEDLINE (.nbib) exports."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class BibRecord:
    record_id: str
    source_file: str
    source_format: str
    title: str = ""
    year: str = ""
    doi: str = ""
    pmid: str = ""
    authors: list[str] = field(default_factory=list)
    journal: str = ""
    abstract: str = ""
    raw_type: str = "JOUR"


def normalize_doi(raw: str) -> str:
    val = (raw or "").strip().lower()
    val = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", val)
    val = re.sub(r"^doi:\s*", "", val)
    val = val.rstrip(".,;)]")
    return val.strip()


def normalize_year(raw: str) -> str:
    m = re.search(r"\b(19\d{2}|20\d{2})\b", raw or "")
    return m.group(1) if m else ""


def _parse_ris(text: str, source_file: str) -> list[BibRecord]:
    records: list[BibRecord] = []
    cur: dict[str, list[str]] = {}
    idx = 0

    def _flush() -> None:
        nonlocal idx, cur
        if not cur:
            return
        idx += 1
        title = " ".join(cur.get("TI", []) + cur.get("T1", [])).strip()
        year = normalize_year(" ".join(cur.get("PY", []) + cur.get("Y1", []) + cur.get("DA", [])))
        doi = normalize_doi(" ".join(cur.get("DO", []) + cur.get("DI", [])))
        pmid = "".join(re.findall(r"\d+", " ".join(cur.get("AN", []) + cur.get("PM", []))))
        authors = cur.get("AU", []) + cur.get("A1", [])
        journal = " ".join(cur.get("JO", []) + cur.get("JF", []) + cur.get("T2", [])).strip()
        abstract = " ".join(cur.get("AB", []) + cur.get("N2", [])).strip()
        raw_type = (cur.get("TY", ["JOUR"])[0] or "JOUR").strip()
        records.append(
            BibRecord(
                record_id=f"{Path(source_file).stem}#{idx}",
                source_file=source_file,
                source_format="ris",
                title=title,
                year=year,
                doi=doi,
                pmid=pmid,
                authors=authors,
                journal=journal,
                abstract=abstract,
                raw_type=raw_type,
            )
        )
        cur = {}

    last_tag = ""
    for line in text.splitlines():
        m = re.match(r"^([A-Z0-9]{2})\s{1,2}-\s?(.*)$", line)
        if m:
            tag, val = m.group(1), m.group(2).strip()
            if tag == "TY":
                _flush()
                cur = {"TY": [val]}
            elif tag == "ER":
                _flush()
            else:
                cur.setdefault(tag, []).append(val)
            last_tag = tag
        elif last_tag and line.strip() and cur:
            cur[last_tag][-1] = (cur[last_tag][-1] + " " + line.strip()).strip()
    _flush()
    return records


def _parse_nbib(text: str, source_file: str) -> list[BibRecord]:
    records: list[BibRecord] = []
    cur: dict[str, list[str]] = {}
    idx = 0

    def _flush() -> None:
        nonlocal idx, cur
        if not cur:
            return
        idx += 1
        pmid = "".join(re.findall(r"\d+", " ".join(cur.get("PMID", []))))
        title = " ".join(cur.get("TI", [])).strip()
        year = normalize_year(" ".join(cur.get("DP", [])))
        doi = ""
        for aid in cur.get("AID", []) + cur.get("LID", []):
            if "[doi]" in aid.lower():
                doi = normalize_doi(re.sub(r"\[doi\].*$", "", aid, flags=re.IGNORECASE))
                break
        authors = cur.get("FAU", []) or cur.get("AU", [])
        journal = " ".join(cur.get("JT", []) or cur.get("TA", [])).strip()
        abstract = " ".join(cur.get("AB", [])).strip()
        records.append(
            BibRecord(
                record_id=f"{Path(source_file).stem}#{idx}",
                source_file=source_file,
                source_format="nbib",
                title=title,
                year=year,
                doi=doi,
                pmid=pmid,
                authors=authors,
                journal=journal,
                abstract=abstract,
            )
        )
        cur = {}

    last_tag = ""
    for line in text.splitlines():
        if not line.strip():
            _flush()
            last_tag = ""
            continue
        m = re.match(r"^([A-Z]{2,4})\s*-\s+(.*)$", line)
        if m:
            tag, val = m.group(1), m.group(2).strip()
            if tag == "PMID" and cur:
                _flush()
            cur.setdefault(tag, []).append(val)
            last_tag = tag
        elif last_tag and line.startswith("      ") and cur:
            cur[last_tag][-1] = (cur[last_tag][-1] + " " + line.strip()).strip()
    _flush()
    return records


def _extract_bib_field(body: str, field_name: str) -> str:
    m = re.search(rf"(?:^|[\s,]){field_name}\s*=\s*", body, flags=re.IGNORECASE)
    if not m:
        return ""
    idx = m.end()
    if idx >= len(body):
        return ""
    ch = body[idx]
    if ch == "{":
        depth = 0
        start = idx + 1
        for k in range(idx, len(body)):
            if body[k] == "{":
                depth += 1
            elif body[k] == "}":
                depth -= 1
                if depth == 0:
                    return re.sub(r"\s+", " ", body[start:k]).strip()
        return re.sub(r"\s+", " ", body[start:]).strip()
    if ch == '"':
        start = idx + 1
        for k in range(start, len(body)):
            if body[k] == '"' and body[k - 1] != "\\":
                return re.sub(r"\s+", " ", body[start:k]).strip()
        return re.sub(r"\s+", " ", body[start:]).strip()
    m_bare = re.match(r"([^,\r\n}]+)", body[idx:])
    return m_bare.group(1).strip() if m_bare else ""


def _parse_bib(text: str, source_file: str) -> list[BibRecord]:
    records: list[BibRecord] = []
    i = 0
    while i < len(text):
        at = text.find("@", i)
        if at == -1:
            break
        hm = re.match(r"@([a-zA-Z]+)\s*\{\s*([^,\s]+)\s*,", text[at:])
        if not hm:
            i = at + 1
            continue
        open_idx = text.find("{", at)
        depth = 0
        end_idx = len(text)
        for k in range(open_idx, len(text)):
            if text[k] == "{":
                depth += 1
            elif text[k] == "}":
                depth -= 1
                if depth == 0:
                    end_idx = k
                    break
        entry_type = hm.group(1).lower()
        cite_key = hm.group(2).strip()
        body_start = at + hm.end()
        body = text[body_start:end_idx]
        if entry_type not in {"comment", "preamble", "string"}:
            raw_authors = _extract_bib_field(body, "author")
            authors = [a.strip() for a in re.split(r"\s+and\s+", raw_authors) if a.strip()] if raw_authors else []
            records.append(
                BibRecord(
                    record_id=f"{Path(source_file).stem}#{cite_key}",
                    source_file=source_file,
                    source_format="bib",
                    title=_extract_bib_field(body, "title").strip("{}"),
                    year=normalize_year(_extract_bib_field(body, "year")),
                    doi=normalize_doi(_extract_bib_field(body, "doi")),
                    pmid="".join(re.findall(r"\d+", _extract_bib_field(body, "pmid"))),
                    authors=authors,
                    journal=_extract_bib_field(body, "journal") or _extract_bib_field(body, "booktitle"),
                    abstract=_extract_bib_field(body, "abstract"),
                )
            )
        i = end_idx + 1
    return records


def load_records_from_path(path: Path) -> list[BibRecord]:
    """Load RIS, BibTeX, or NBIB records from a file or directory."""
    if path.is_dir():
        out: list[BibRecord] = []
        for child in sorted(path.iterdir()):
            if child.is_file() and child.suffix.lower() in {".ris", ".bib", ".nbib", ".txt"}:
                out.extend(load_records_from_path(child))
        return out

    text = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix.lower()
    fname = path.name
    if suffix == ".bib" or re.search(r"^\s*@[a-zA-Z]+\s*\{", text, flags=re.MULTILINE):
        return _parse_bib(text, fname)
    if suffix == ".nbib" or re.search(r"^PMID-\s*\d+", text, flags=re.MULTILINE):
        return _parse_nbib(text, fname)
    return _parse_ris(text, fname)
