"""Module 1: Disk Detective vetting via Gaia DR3 TAP."""
import logging
from typing import Any, Dict

from astroquery.gaia import Gaia
from astroquery.utils.tap.core import TapPlus

from astrovet_core.config import (
    GAIA_TAP_URL,
    DISK_DETECTIVE_RADIUS,
    GALAXY_PROB_THRESHOLD,
    RUWE_BINARY_THRESHOLD,
    PARALLAX_PASS_THRESHOLD,
)
from astrovet_core.utils.retry import retry_with_backoff
from astrovet_core.utils.logging_utils import log_audit

logger = logging.getLogger(__name__)

ADQL_TEMPLATE = """
SELECT source_id, ra, dec, parallax, parallax_error, ruwe,
       classprob_dsc_combmod_galaxy
FROM gaiadr3.gaia_source
WHERE 1=CONTAINS(
    POINT('ICRS', ra, dec),
    CIRCLE('ICRS', {ra}, {dec}, {radius_deg})
)
"""


@retry_with_backoff(max_retries=3, base_delay=2.0)
def _query_gaia(ra: float, dec: float, radius_arcsec: float):
    radius_deg = radius_arcsec / 3600.0
    query = ADQL_TEMPLATE.format(ra=ra, dec=dec, radius_deg=radius_deg)
    try:
        job = Gaia.launch_job(query)
        return job.get_results()
    except Exception as exc:
        logger.warning("Sync Gaia query failed: %s. Falling back to async.", exc)
    tap = TapPlus(url=GAIA_TAP_URL)
    job = tap.launch_job_async(query)
    return job.get_results()


def vet_disk_detective(ra: float, dec: float) -> Dict[str, Any]:
    table = _query_gaia(ra, dec, DISK_DETECTIVE_RADIUS)
    n_sources = len(table)

    result: Dict[str, Any] = {
        "ra": ra,
        "dec": dec,
        "n_sources_in_5arcsec": n_sources,
        "verdict": None,
        "parallax": None,
        "parallax_error": None,
        "ruwe": None,
    }

    if n_sources == 0:
        result["verdict"] = "NO_GAIA_COUNTERPART"
        log_audit("disk_vet", f"RA={ra}, Dec={dec}", result["verdict"], result)
        return result

    if n_sources > 1:
        result["verdict"] = "CONTAMINATION"
        log_audit("disk_vet", f"RA={ra}, Dec={dec}", result["verdict"], result)
        return result

    row = table[0]
    parallax = float(row["parallax"]) if row["parallax"] is not None else None
    parallax_error = float(row["parallax_error"]) if row["parallax_error"] is not None else None
    ruwe = float(row["ruwe"]) if row["ruwe"] is not None else None
    gal_prob = float(row["classprob_dsc_combmod_galaxy"]) if row["classprob_dsc_combmod_galaxy"] is not None else None

    result["parallax"] = parallax
    result["parallax_error"] = parallax_error
    result["ruwe"] = ruwe

    if gal_prob is not None and gal_prob > GALAXY_PROB_THRESHOLD:
        result["verdict"] = "GALAXY"
    elif ruwe is not None and ruwe >= RUWE_BINARY_THRESHOLD:
        result["verdict"] = "FLAG_POSSIBLE_BINARY"
    elif parallax is not None and parallax > PARALLAX_PASS_THRESHOLD and (ruwe is None or ruwe < RUWE_BINARY_THRESHOLD):
        result["verdict"] = "PASS_TYGO_READY"
    else:
        result["verdict"] = "INCONCLUSIVE"

    log_audit("disk_vet", f"RA={ra}, Dec={dec}", result["verdict"], result)
    return result