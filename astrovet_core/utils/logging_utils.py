"""CSV audit logging for AstroVet vetting runs."""
import csv
import logging
from datetime import date, timezone

from astrovet_core.config import AUDIT_CSV

logger = logging.getLogger(_name_)

CSV_HEADER = [
    "timestamp_utc",
    "module",
    "input_summary",
    "verdict",
    "details_json",
]


def ensure_audit_csv():
    if not AUDIT_CSV.exists():
        with open(AUDIT_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_HEADER)
        logger.info("Created audit CSV at %s", AUDIT_CSV)

    def log_audit(module: str, input_summary: str, verdict: str, details: dict):
        ensure_audit_csv()
        row = [
            datetime.now(timezone.utc).isoformat(),
            module,
            input_summary,
            verdict,
            str(details).replace("\n", " "),
        ]
        with open(AUDIT_CSV, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(row)