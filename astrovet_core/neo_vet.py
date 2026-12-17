"""Module 3: Daily Minor Planet / NEO astrometric vetting via JPL Horizons & IAU MPC."""
import math
from typing import Any, Dict
import requests
from astropy.coordinates import SkyCoord
import astropy.units as u
from astropy.time import Time
from astroquery.jplhorizons import Horizons
from astrovet_core.utils.logging_utils import log_audit

NEO_RESIDUAL_CUTOFF_ARCSEC = 15.0

def _to_float(val) -> float | None:
    if val is None or getattr(val, "mask", False):
        return None
    if hasattr(val, "value"):
        val = val.value
    try:
        f = float(val)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None

def vet_daily_minor_planet(
    ra_deg: float,
    dec_deg: float,
    epoch_utc: str,
    designation: str | None = None,
) -> Dict[str, Any]:
    """Compare measured subject coordinates against JPL Horizons ephemeris or MPC MPChecker."""
    try:
        t = Time(epoch_utc)
        jd = t.jd
        obs_sc = SkyCoord(ra=ra_deg * u.deg, dec=dec_deg * u.deg, frame="icrs")

        # Case A: Candidate Designation provided -> exact O-C residual from NASA JPL Horizons
        if designation and designation.strip():
            obj = Horizons(id=designation.strip(), location="500", epochs=jd)
            eph = obj.ephemerides()
            row = eph[0]
            pred_ra = _to_float(row["RA"])
            pred_dec = _to_float(row["DEC"])
            vmag = _to_float(row["V"])
            ra_rate = _to_float(row["RA_rate"])
            dec_rate = _to_float(row["DEC_rate"])

            if pred_ra is None or pred_dec is None:
                return {"verdict": "ERROR", "error": "JPL Horizons returned no RA/DEC for this designation/epoch."}

            pred_sc = SkyCoord(ra=pred_ra * u.deg, dec=pred_dec * u.deg, frame="icrs")
            sep_arcsec = float(obs_sc.separation(pred_sc).arcsec)
            sky_rate = (
                math.hypot(ra_rate, dec_rate) / 60.0
                if (ra_rate is not None and dec_rate is not None)
                else None
            )

            verdict = (
                f"EPHEMERIS_MATCH ({designation.strip()})"
                if sep_arcsec <= NEO_RESIDUAL_CUTOFF_ARCSEC
                else f"RESIDUAL_EXCEEDS_CUTOFF ({designation.strip()})"
            )
            res = {
                "verdict": verdict,
                "reference_source": "NASA JPL Horizons (Geocentric 500)",
                "epoch_utc": epoch_utc,
                "match_separation_arcsec": sep_arcsec,
                "predicted_v_mag": vmag,
                "sky_motion_arcsec_per_min": sky_rate,
            }
            log_audit("neo_vet", f"RA={ra_deg}, Dec={dec_deg}, Desig={designation}", verdict, res)
            return res

        # Case B: Blind coordinate search -> query official IAU MPC MPChecker web service
        mpc_url = "".join(["https://", "minorplanetcenter.", "net", "/cgi-bin/mpcheck.cgi"])
        dt_obj = t.to_datetime()
        day_frac = dt_obj.day + (dt_obj.hour + dt_obj.minute / 60.0 + dt_obj.second / 3600.0) / 24.0
        payload = {
            "year": str(dt_obj.year),
            "month": f"{dt_obj.month:02d}",
            "day": f"{day_frac:.2f}",
            "which": "pos",
            "ra": f"{ra_deg / 15.0:.5f}",
            "decl": f"{dec_deg:+.4f}",
            "TextArea": "",
            "radius": "5",
            "limit": "22.0",
            "oc": "500",
            "sort": "d",
            "mot": "h",
            "tmot": "s",
            "pdes": "u",
            "needed": "f",
            "ps": "n",
            "type": "p",
        }
        r = requests.post(mpc_url, data=payload, timeout=18)
        if r.ok:
            if "No known minor planets" in r.text:
                res = {
                    "verdict": "UNCATALOGED_CANDIDATE (No known MPC object within 5' at epoch)",
                    "reference_source": "IAU Minor Planet Center (MPChecker)",
                    "epoch_utc": epoch_utc,
                    "match_separation_arcsec": 0.0,
                    "predicted_v_mag": None,
                    "sky_motion_arcsec_per_min": None,
                }
                log_audit("neo_vet", f"RA={ra_deg}, Dec={dec_deg}", res["verdict"], res)
                return res

            res = {
                "verdict": "KNOWN_MPC_OBJECT_IN_FIELD (Inspect MPChecker table / enter designation for exact O-C)",
                "reference_source": "IAU Minor Planet Center (MPChecker)",
                "epoch_utc": epoch_utc,
                "match_separation_arcsec": None,
                "predicted_v_mag": None,
                "sky_motion_arcsec_per_min": None,
            }
            log_audit("neo_vet", f"RA={ra_deg}, Dec={dec_deg}", res["verdict"], res)
            return res

        return {"verdict": "ERROR", "error": "IAU MPC MPChecker unreachable; enter a candidate designation for JPL Horizons O-C check."}
    except Exception as exc:
        return {"verdict": "ERROR", "error": str(exc)}
