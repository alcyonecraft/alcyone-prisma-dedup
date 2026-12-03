"""Zero-dependency RIS, BibTeX, and NBIB deduplication for PRISMA 2020."""

from .dedup import deduplicate_records
from .parser import BibRecord, load_records_from_path

__all__ = ["BibRecord", "deduplicate_records", "load_records_from_path"]
__version__ = "0.1.0"
