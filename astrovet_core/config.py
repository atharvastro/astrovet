"""Central configuration for AstroVet."""
import os
from pathlib import Path

BASE_DIR = Path(_file_).resolve().parent.parent
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

AUDIT_CSV = LOG_DIR / "astrovet_audit.csv"

GAIA_TAP_URL = "https://gea.esac.esa.int/tap-server/tap"

DISK_DETECTIVE_RADIUS = 5.0
NEO_MATCH_RADIUS = 15.0

GALAXY_PROB_THRESHOLD = 0.2
RUWE_BINARY_THRESHOLD = 1.4
PARALLAX_PASS_THRESHOLD = 0.5