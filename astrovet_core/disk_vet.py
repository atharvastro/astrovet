"""Module 1: Disk Detective astrometric screening via ESA Gaia DR4 (with DR3 fallback) TAP."""
import logging
import math
from typing import Any, Dict, List

from astroquery.gaia import Gaia
from astroquery.utils.tap.core import TapPlus

from astrovet_core.config import (
    GAIA_TAP_URL,
    GALAXY_PROB_THRESHOLD,
    RUWE_BINARY_THRESHOLD,
    PARALLAX_PASS_THRESHOLD,
)
from astrovet_core.utils.retry import retry_with_backoff
from astrovet_core.utils.logging_utils import log_audit

logger = logging.getLogger(__name__)

OUTER_CIRCLE_RADIUS = 15.0  # arcsec
INNER_CIRCLE_RADIUS = 5.0   # arcsec

ADQL_TEMPLATE = """
SELECT source_id, ra, dec, parallax, parallax_error, ruwe,
       phot_g_mean_mag, phot_bp_mean_mag, phot_rp_mean_mag,
       phot_g_mean_flux_over_error, phot_bp_mean_flux_over_error, phot_rp_mean_flux_over_error,
       classprob_dsc_combmod_galaxy,
       DISTANCE(POINT('ICRS', ra, dec), POINT('ICRS', {ra}, {dec})) * 3600.0 AS sep_arcsec
FROM {table_name}
WHERE 1=CONTAINS(
    POINT('ICRS', ra, dec),
    CIRCLE('ICRS', {ra}, {dec}, {radius_deg})
)
ORDER BY sep_arcsec ASC
"""


def _safe_float(val) -> float | None:
    if val is None or getattr(val, "mask", False):
        return None
    try:
        f = float(val)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


@retry_with_backoff(max_retries=2, base_delay=1.5)
def _run_tap_query(query: str):
    try:
        job = Gaia.launch_job(query)
        return job.get_results()
    except Exception as exc:
        logger.warning("Sync Gaia query failed: %s. Falling back to async.", exc)
    tap = TapPlus(url=GAIA_TAP_URL)
    job = tap.launch_job_async(query)
    return job.get_results()


def _query_gaia_with_fallback(
    ra: float, dec: float, radius_arcsec: float, prefer_dr4: bool = True
) -> tuple[Any, str, str]:
    """Query Gaia DR4 first (if preferred) and seamlessly fall back to Gaia DR3 if unavailable."""
    radius_deg = radius_arcsec / 3600.0
    candidates = (
        [
            ("gaiadr4.gaia_source", "Gaia DR4", "ESA Gaia DR4 (gaiadr4.gaia_source, ICRS)"),
            ("gaiadr3.gaia_source", "Gaia DR3 (Fallback)", "ESA Gaia DR3 fallback (gaiadr3.gaia_source, ICRS J2016.0)"),
        ]
        if prefer_dr4
        else [
            ("gaiadr3.gaia_source", "Gaia DR3", "ESA Gaia DR3 (gaiadr3.gaia_source, ICRS J2016.0)"),
        ]
    )

    last_exc = None
    for table_name, release_label, provenance in candidates:
        query = ADQL_TEMPLATE.format(
            table_name=table_name, ra=ra, dec=dec, radius_deg=radius_deg
        )
        try:
            tbl = _run_tap_query(query)
            return tbl, release_label, provenance
        except Exception as exc:
            logger.warning("Query against %s failed: %s", table_name, exc)
            last_exc = exc

    raise RuntimeError(f"All Gaia TAP queries failed. Last error: {last_exc}")


def classify_disk_astrometry(
    n_inner: int,
    n_outer: int,
    parallax: float | None,
    parallax_error: float | None,
    ruwe: float | None,
    gal_prob: float | None,
    release_label: str = "Gaia DR4",
) -> Dict[str, Any]:
    """Scientifically responsible astrometric vetting for Disk Detective candidates."""
    passed_checks = []
    failed_checks = []
    missing_checks = [
        "Manual visual inspection of unWISE W1-W3 frames (outer-circle bleed / blending)",
        "Optical/NIR high-resolution cutout check (PanSTARRS / SkyMapper / 2MASS)",
        "Full SED infrared-excess & extinction review",
        "External SIMBAD / literature cross-check",
    ]

    if n_inner == 0:
        failed_checks.append(f"No {release_label} counterpart detected within 5.0 arcsec")
        return {
            "verdict": "NO_GAIA_COUNTERPART",
            "passed_checks": passed_checks,
            "failed_checks": failed_checks,
            "missing_checks": missing_checks,
        }

    extra_inner = max(0, n_inner - 1)
    if extra_inner > 0:
        failed_checks.append(
            f"Detected target + {extra_inner} additional {release_label} source(s) within 5.0\" ({n_inner} total)"
        )
    else:
        passed_checks.append(
            f"1 {release_label} target within 5.0\" (0 additional resolved inner neighbors; unresolved companions not ruled out)"
        )

    if n_outer > 0:
        failed_checks.append(
            f"Detected {n_outer} {release_label} neighbor(s) in 5.0\"–15.0\" outer annulus (#multiple_outer)"
        )
    else:
        passed_checks.append(f"0 {release_label} detections in 5.0\"–15.0\" outer annulus")

    if gal_prob is not None:
        if gal_prob > GALAXY_PROB_THRESHOLD:
            failed_checks.append(f"High Gaia DSC classifier extragalactic probability ({gal_prob * 100:.2f}%)")
        else:
            passed_checks.append(
                f"Low Gaia DSC classifier extragalactic probability ({gal_prob * 100:.2f}%; classifier output, not stellar proof)"
            )
    else:
        missing_checks.append(f"Gaia DSC extragalactic probability unavailable (missing in {release_label} record)")

    if ruwe is not None:
        if ruwe >= RUWE_BINARY_THRESHOLD:
            failed_checks.append(
                f"Elevated Gaia RUWE ({ruwe:.2f} >= {RUWE_BINARY_THRESHOLD}): possible astrometric anomaly (alone cannot prove binarity)"
            )
        else:
            passed_checks.append(
                f"Astrometrically well-behaved RUWE ({ruwe:.2f} < {RUWE_BINARY_THRESHOLD}; does not alone rule out binarity)"
            )
    else:
        missing_checks.append(f"{release_label} RUWE unavailable")

    if parallax is not None:
        if parallax > PARALLAX_PASS_THRESHOLD:
            passed_checks.append(
                f"Meets parallax distance-selection criterion ({parallax:.4f} > {PARALLAX_PASS_THRESHOLD} mas)"
            )
        else:
            failed_checks.append(
                f"Below parallax distance-selection criterion ({parallax:.4f} <= {PARALLAX_PASS_THRESHOLD} mas)"
            )
    else:
        missing_checks.append(f"{release_label} parallax unavailable")

    if extra_inner > 0:
        verdict = "INNER_CIRCLE_CONTAMINATION"
    elif n_outer > 0:
        verdict = "OUTER_CIRCLE_CONTAMINATION"
    elif gal_prob is not None and gal_prob > GALAXY_PROB_THRESHOLD:
        verdict = "EXTRAGALACTIC_CANDIDATE"
    elif ruwe is not None and ruwe >= RUWE_BINARY_THRESHOLD:
        verdict = "POSSIBLE_ASTROMETRIC_ANOMALY"
    elif parallax is not None and parallax > PARALLAX_PASS_THRESHOLD and (ruwe is None or ruwe < RUWE_BINARY_THRESHOLD):
        verdict = "PRELIMINARY_CANDIDATE"
    else:
        verdict = "INCONCLUSIVE_ASTROMETRY"

    return {
        "verdict": verdict,
        "passed_checks": passed_checks,
        "failed_checks": failed_checks,
        "missing_checks": missing_checks,
    }


def vet_disk_detective(ra: float, dec: float, prefer_dr4: bool = True) -> Dict[str, Any]:
    table, release_label, provenance = _query_gaia_with_fallback(
        ra, dec, OUTER_CIRCLE_RADIUS, prefer_dr4=prefer_dr4
    )
    id_prefix = "Gaia DR4" if "DR4" in release_label else "Gaia DR3"

    inner_rows = []
    outer_rows = []
    detected_sources: List[Dict[str, Any]] = []
    outer_neighbors: List[Dict[str, float]] = []

    for r in table:
        sep = _safe_float(r["sep_arcsec"])
        if sep is None:
            continue
        src_id = str(r["source_id"]) if "source_id" in r.colnames else "Unknown"
        s_ra = _safe_float(r["ra"])
        s_dec = _safe_float(r["dec"])
        g_m = _safe_float(r["phot_g_mean_mag"])
        s_plx = _safe_float(r["parallax"])
        s_ruwe = _safe_float(r["ruwe"])

        if sep <= INNER_CIRCLE_RADIUS:
            zone = "Primary Target (0\"–5\")" if len(inner_rows) == 0 else "Inner Companion (0\"–5\")"
            inner_rows.append(r)
        elif sep <= OUTER_CIRCLE_RADIUS:
            zone = "Outer Neighbor (5\"–15\")"
            outer_rows.append(r)
            if s_ra is not None and s_dec is not None:
                outer_neighbors.append({"ra": s_ra, "dec": s_dec, "sep_arcsec": sep})
        else:
            continue

        detected_sources.append({
            "Role / Zone": zone,
            "Gaia Source ID": f"{id_prefix} {src_id}",
            "Separation (arcsec)": round(sep, 2),
            "RA (deg)": round(s_ra, 6) if s_ra is not None else None,
            "Dec (deg)": round(s_dec, 6) if s_dec is not None else None,
            "G Mag": round(g_m, 2) if g_m is not None else None,
            "Parallax (mas)": round(s_plx, 3) if s_plx is not None else None,
            "RUWE": round(s_ruwe, 2) if s_ruwe is not None else None,
            "Catalog Provenance": provenance,
        })

    n_inner = len(inner_rows)
    n_outer = len(outer_rows)
    nearest_outer = min((n["sep_arcsec"] for n in outer_neighbors), default=None)

    result: Dict[str, Any] = {
        "catalog_used": release_label,
        "provenance_note": provenance,
        "ra": ra,
        "dec": dec,
        "target_ra": ra,
        "target_dec": dec,
        "target_sep_arcsec": None,
        "inner_radius_arcsec": INNER_CIRCLE_RADIUS,
        "outer_radius_arcsec": OUTER_CIRCLE_RADIUS,
        "n_sources_in_5arcsec": n_inner,
        "n_extra_inner": max(0, n_inner - 1),
        "n_sources_5_to_15arcsec": n_outer,
        "detected_sources": detected_sources,
        "outer_neighbors": outer_neighbors,
        "nearest_outer_arcsec": nearest_outer,
        "parallax": None,
        "parallax_error": None,
        "parallax_snr": None,
        "est_distance_pc": None,
        "ruwe": None,
        "gal_prob_pct": None,
        "g_mag": None,
        "bp_mag": None,
        "rp_mag": None,
        "g_mag_err": None,
        "bp_mag_err": None,
        "rp_mag_err": None,
    }

    if n_inner == 0:
        cls = classify_disk_astrometry(
            0,
            n_outer,
            None,
            None,
            None,
            None,
            release_label=release_label
        )
        result.update(cls)
        log_audit(
            "disk_vet",
            f"RA={ra}, Dec={dec} ({release_label})",
            result["verdict"],
            result
        )
        return result

    row = inner_rows[0]
    t_ra = _safe_float(row["ra"]) or ra
    t_dec = _safe_float(row["dec"]) or dec
    parallax = _safe_float(row["parallax"])
    parallax_error = _safe_float(row["parallax_error"])
    ruwe = _safe_float(row["ruwe"])
    gal_prob = _safe_float(row["classprob_dsc_combmod_galaxy"])

    result["target_ra"] = t_ra
    result["target_dec"] = t_dec
    result["target_sep_arcsec"] = _safe_float(row["sep_arcsec"])
    result["parallax"] = parallax
    result["parallax_error"] = parallax_error
    result["ruwe"] = ruwe
    result["gal_prob_pct"] = (
        round(gal_prob * 100.0, 2) if gal_prob is not None else None
    )

    if parallax is not None and parallax_error is not None and parallax_error > 0:
        result["parallax_snr"] = parallax / parallax_error
    if parallax is not None and parallax > 0:
        result["est_distance_pc"] = 1000.0 / parallax

    for mag_col, snr_col, out_mag, out_err in [
        ("phot_g_mean_mag", "phot_g_mean_flux_over_error", "g_mag", "g_mag_err"),
        ("phot_bp_mean_mag", "phot_bp_mean_flux_over_error", "bp_mag", "bp_mag_err"),
        ("phot_rp_mean_mag", "phot_rp_mean_flux_over_error", "rp_mag", "rp_mag_err"),
    ]:
        m_val = _safe_float(row[mag_col])
        snr_val = _safe_float(row[snr_col])
        result[out_mag] = m_val
        if m_val is not None and snr_val is not None and snr_val > 0:
            result[out_err] = 1.085736 / snr_val

    cls = classify_disk_astrometry(
        n_inner,
        n_outer,
        parallax,
        parallax_error,
        ruwe,
        gal_prob,
        release_label=release_label,
    )
    result.update(cls)
    log_audit(
        "disk_vet",
        f"RA={ra}, Dec={dec} ({release_label})",
        result["verdict"],
        result
    )
    return result
