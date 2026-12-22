"""Module 2: Active Asteroids orbital & sky-position vetting via NASA JPL Horizons."""
import math
from typing import Any, Dict
from astropy.time import Time
from astroquery.jplhorizons import Horizons
from astrovet_core.utils.logging_utils import log_audit

A_JUPITER_AU = 5.2044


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


def compute_tisserand(a_au: float, e: float, inc_deg: float) -> float:
    inc_rad = math.radians(inc_deg)
    term1 = A_JUPITER_AU / a_au
    term2 = 2.0 * math.cos(inc_rad) * math.sqrt(max(0.0, (a_au / A_JUPITER_AU) * (1.0 - e * e)))
    return term1 + term2


def is_near_perihelion(
    r_helio_au: float | None, q_au: float | None, a_au: float | None, e: float | None
) -> tuple[bool, str]:
    """Evaluate if current heliocentric distance r is within inner 25% of radial span [q, Q]."""
    if r_helio_au is None or q_au is None or e is None:
        return False, "Unknown (insufficient ephemeris range)"
    if e >= 1.0:
        near = r_helio_au <= q_au * 1.25
        tag = "Yes" if near else "No"
        return near, f"{tag} (Hyperbolic/Parabolic e={e:.3f}; r={r_helio_au:.3f} AU vs q={q_au:.3f} AU)"
    if a_au is None:
        return False, "Unknown (missing semi-major axis)"
    aphelion_q = a_au * (1.0 + e)
    span = aphelion_q - q_au
    if span <= 0:
        return True, f"Circular orbit (r = {r_helio_au:.3f} AU)"
    frac = (r_helio_au - q_au) / span
    near = frac <= 0.25
    status = (
        f"Yes (r={r_helio_au:.3f} AU; {frac*100:.0f}% from q={q_au:.3f} to Q={aphelion_q:.3f} AU)"
        if near
        else f"No (r={r_helio_au:.3f} AU; {frac*100:.0f}% from q={q_au:.3f} to Q={aphelion_q:.3f} AU)"
    )
    return near, status


def vet_active_asteroid(designation: str, epoch_utc: str | None = None) -> Dict[str, Any]:
    """Query NASA JPL Horizons for osculating elements + current heliocentric distance at epoch."""
    try:
        t = Time(epoch_utc) if epoch_utc else Time.now()
        jd = t.jd
        obj = Horizons(id=designation.strip(), location="500@10", epochs=jd)
        row = obj.elements()[0]

        a_au = _to_float(row["a"])
        q_au = _to_float(row["q"])
        e = _to_float(row["e"])
        inc_deg = _to_float(row["incl"])

        if a_au is None or e is None or inc_deg is None:
            return {"verdict": "ERROR", "error": "Missing osculating orbital elements from JPL Horizons."}

        eph_obj = Horizons(id=designation.strip(), location="500", epochs=jd)
        eph = eph_obj.ephemerides()[0]
        sky_ra = _to_float(eph["RA"])
        sky_dec = _to_float(eph["DEC"])
        vmag = _to_float(eph["V"])
        r_helio_au = _to_float(eph["r"])

        tj = compute_tisserand(a_au, e, inc_deg)
        _, peri_status = is_near_perihelion(r_helio_au, q_au, a_au, e)

        if e >= 1.0:
            regime = "HYPERBOLIC_OR_INTERSTELLAR_ORBIT"
        elif tj <= 2.0:
            regime = "HALLEY_TYPE_OR_ISOTROPIC_COMET_LIKE"
        elif tj < 3.0:
            regime = "JUPITER_FAMILY_COMET_LIKE"
        else:
            regime = "ASTEROIDAL_OR_MBC_REGIME"

        res = {
            "designation": designation.strip(),
            "epoch_utc": t.iso[:19],
            "epoch_jd": jd,
            "a_au": a_au,
            "r_au": q_au,
            "r_helio_au": r_helio_au,
            "eccentricity": e,
            "inclination_deg": inc_deg,
            "tisserand": tj,
            "sky_ra": sky_ra,
            "sky_dec": sky_dec,
            "v_mag": vmag,
            "near_perihelion": peri_status,
            "verdict": regime,
        }
        log_audit("asteroid_vet", f"Desig={designation}", regime, res)
        return res
    except Exception as exc:
        return {"verdict": "ERROR", "error": str(exc)}
