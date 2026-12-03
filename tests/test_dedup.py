import json
import tempfile
import unittest
from pathlib import Path

from alcyone_prisma_dedup.cli import main
from alcyone_prisma_dedup.dedup import deduplicate_records
from alcyone_prisma_dedup.parser import BibRecord, load_records_from_path


EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


class TestPrismaDedup(unittest.TestCase):
    def test_multi_format_load_and_dedup_invariant(self) -> None:
        records = load_records_from_path(EXAMPLES_DIR)
        self.assertEqual(len(records), 5)
        res = deduplicate_records(records)
        counts = res["prisma_counts"]
        self.assertEqual(counts["records_identified_total"], 5)
        self.assertEqual(counts["duplicates_removed"], 2)
        self.assertEqual(counts["records_screened"], 3)
        self.assertTrue(counts["arithmetic_invariant_ok"])

    def test_pmid_and_fuzzy_title_fallback(self) -> None:
        recs = [
            BibRecord(record_id="a1", source_file="a.ris", source_format="ris", title="Deep Learning for Diabetic Retinopathy Screening", year="2024", pmid="991122"),
            BibRecord(record_id="b1", source_file="b.nbib", source_format="nbib", title="Different title", year="2024", pmid="991122"),
            BibRecord(record_id="c1", source_file="c.bib", source_format="bib", title="Deep Learning for Diabetic Retinopathy Screening:", year="2024"),
        ]
        res = deduplicate_records(recs, fuzzy_title_threshold=0.92)
        self.assertEqual(len(res["kept_records"]), 1)
        rules = [item["match_rule"] for item in res["audit_log"]]
        self.assertIn("exact_pmid", rules)
        self.assertTrue(any(r.startswith("fuzzy_title(") or r == "exact_title_year" for r in rules))

    def test_cli_end_to_end_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            out_ris = t / "merged.ris"
            out_csv = t / "merged.csv"
            audit_json = t / "audit.json"
            prisma_json = t / "prisma.json"
            rc = main(
                [
                    str(EXAMPLES_DIR / "pubmed_demo.ris"),
                    str(EXAMPLES_DIR / "scopus_demo.bib"),
                    str(EXAMPLES_DIR / "medline_demo.nbib"),
                    "--out-ris",
                    str(out_ris),
                    "--out-csv",
                    str(out_csv),
                    "--audit-json",
                    str(audit_json),
                    "--prisma-counts",
                    str(prisma_json),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(out_ris.is_file())
            self.assertTrue(out_csv.is_file())
            counts = json.loads(prisma_json.read_text(encoding="utf-8"))
            self.assertEqual(counts["records_screened"], 3)
            audit = json.loads(audit_json.read_text(encoding="utf-8"))
            self.assertEqual(len(audit), 2)


if __name__ == "__main__":
    unittest.main()
