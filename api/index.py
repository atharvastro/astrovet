import requests
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from astropy.coordinates import SkyCoord
import astropy.units as u

from astrovet_core.disk_vet import vet_disk_detective
from astrovet_core.asteroid_vet import vet_active_asteroid
from astrovet_core.neo_vet import vet_daily_minor_planet

app = FastAPI(title="AstroVet API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def _check_simbad_12arcsec(ra: float, dec: float) -> str:
    cfa_url = "".join(["https://", "simbad.cfa.", "harvard.edu", "/simbad/sim-coo"])
    params = {"Coord": f"{ra} {dec}", "Radius": "12", "Radius.unit": "arcsec", "output.format": "ASCII"}
    try:
        r = requests.get(cfa_url, params=params, headers={"User-Agent": "AstroVet/1.0"}, timeout=15)
        if not r.ok:
            return f"SIMBAD query unavailable (HTTP {r.status_code})"
        if "No astronomical object found" in r.text or "Number of rows: 0" in r.text:
            return "Query completed: No SIMBAD match found within 12.0 arcsec (does not prove object is undiscovered)"
        for line in r.text.splitlines():
            if line.strip().startswith("1 |"):
                parts = [p.strip() for p in line.split("|")]
                return f"SIMBAD match found: {parts[1]} ({parts[2] if len(parts) > 2 else ''})"
        return "Query completed: No SIMBAD match found within 12.0 arcsec"
    except Exception as exc:
        return f"SIMBAD query unavailable ({type(exc).__name__})"

def _parse_ra_dec(coords: str):
    cleaned = coords.strip().replace(",", " ").replace("+-", " -")
    parts = [p for p in cleaned.split() if p]
    if len(parts) == 2:
        try:
            sc = SkyCoord(ra=float(parts[0]) * u.deg, dec=float(parts[1]) * u.deg, frame="icrs")
            return sc.ra.deg, sc.dec.deg
        except ValueError:
            pass
    sc = SkyCoord(coords.strip(), unit=(u.hourangle, u.deg), frame="icrs")
    return sc.ra.deg, sc.dec.deg

@app.get("/api/disk")
def api_disk(coords: str = Query(...)):
    ra, dec = _parse_ra_dec(coords)
    res = vet_disk_detective(ra, dec)
    res["simbad_status"] = _check_simbad_12arcsec(ra, dec)
    return res

@app.get("/api/asteroid")
def api_asteroid(desig: str = Query(...), epoch: str = Query(None)):
    return vet_active_asteroid(desig, epoch or None)

@app.get("/api/neo")
def api_neo(coords: str = Query(...), epoch: str = Query(...), desig: str = Query(None)):
    ra, dec = _parse_ra_dec(coords)
    return vet_daily_minor_planet(ra, dec, epoch, desig or None)
