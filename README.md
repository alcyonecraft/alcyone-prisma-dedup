# alcyone-prisma-dedup

Zero-dependency Python CLI for **deterministic RIS, BibTeX, and PubMed MEDLINE (`.nbib`) deduplication** with PRISMA 2020 count audit trails.

## Why It Exists

Systematic reviews frequently fail PRISMA 2020 arithmetic audits when teams manually delete duplicates across spreadsheet tabs (`n_identified - n_duplicates != n_screened`).

`alcyone-prisma-dedup` runs a 3-tier deterministic hierarchy:
1. **Exact normalized DOI** (`https://doi.org/`, `doi:` prefixes stripped)
2. **Exact PMID**
3. **Accent-folded normalized Title + Publication Year** (with optional `--fuzzy-title 0.92`)

Every dropped record is logged with `dropped_id`, `kept_id`, `match_rule`, and `source_file` so your PRISMA 2020 flowchart counts reconcile identically.

## Installation

```bash
pip install alcyone-prisma-dedup
```

## Quickstart

```bash
alcyone-prisma-dedup examples/pubmed_demo.ris examples/scopus_demo.bib examples/medline_demo.nbib \
  --out-ris merged_screen.ris \
  --out-csv merged_screen.csv \
  --audit-json dedup_audit.json \
  --prisma-counts prisma_counts.json
```

Example terminal output:

```text
PRISMA 2020 Deduplication Summary
  Records identified : 5
  Duplicates removed : 2
  Records screened   : 3
    - pubmed_demo.ris: 2
    - scopus_demo.bib: 2
    - medline_demo.nbib: 1
```

## Alcyone Open-Source Academic CLI Suite

- `alcyone-prose-lint` — De-AI prose & numeric conservation linter
- `alcyone-fig-qa` — Vector PDF font-size (>= 7 pt) & overlap QA
- `alcyone-cite-audit` — 5-state Crossref/OpenAlex DOI verification
- `alcyone-prisma-dedup` — Deterministic RIS/BibTeX/NBIB PRISMA 2020 deduplication

- **6-in-1 Free Browser Utilities**: https://alcyonecraft.github.io/tools.html
- **Full PRISMA 2020 + RoB 2 Toolkit (use `LAUNCH20` for 20% off)**: https://alcyonecraft.gumroad.com/l/prisma2020-review-kit?utm_source=pypi&utm_medium=readme&utm_campaign=alcyone_prisma_dedup
