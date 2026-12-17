import csv
from datetime import datetime, timezone
from astrovet_core.config import AUDIT_CSV

CSV_HEADER = ["timestamp_utc", "module", "input_summary", "verdict", "details_json"]


def log_audit(module: str, input_summary: str, verdict: str, details: dict):
    if not AUDIT_CSV.exists():
        with open(AUDIT_CSV, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(CSV_HEADER)
    row = [
        datetime.now(timezone.utc).isoformat(),
        module,
        input_summary,
        verdict,
        str(details).replace("\n", " "),
    ]
    with open(AUDIT_CSV, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(row)