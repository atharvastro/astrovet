<div align="center">

# 🔭 AstroVet

**One workspace for vetting Zooniverse candidates against Gaia, SIMBAD, JPL and the Minor Planet Center.**

[![Live App](https://img.shields.io/badge/Live%20App-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://astrovet-jn4gehkcp7rh4a7pbxcmdp.streamlit.app/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Astropy | Astroquery](https://img.shields.io/badge/Astropy%20%7C%20Astroquery-powered-orange)](https://www.astropy.org/)

[**Open the live app**](https://astrovet-jn4gehkcp7rh4a7pbxcmdp.streamlit.app/) · [Quickstart](#quickstart) · [Scientific caveats](#scientific-criteria--caveats) · [Report an issue](https://github.com/atharvastro/astrovet/issues)

</div>

---

## Why this exists

I started AstroVet while classifying on Zooniverse. Checking one candidate meant querying Gaia, looking the object up in SIMBAD, pulling orbital elements from JPL, and comparing against the Minor Planet Center, each on a different site. After a few dozen of those I wanted the same checks, run the same way, in one place.

AstroVet does that for three projects: **Disk Detective**, **Active Asteroids**, and **The Daily Minor Planet**. It keeps automated catalog measurements and archival cutouts clearly separate from human-verified conclusions. It screens candidates and shows its numbers, and the decision stays with whoever is looking at the target.

---

## At a glance

| 💿 Disk Detective | ☄️ Active Asteroids | 🪐 The Daily Minor Planet |
|---|---|---|
| Gaia DR3 dual-radius screening, RUWE and parallax cuts, SIMBAD cross-match, SED / CMD, four-band survey cutouts | Osculating elements from JPL Horizons / SBDB, Tisserand parameter $T_J$, epoch sky position | O–C residual against the JPL ephemeris, blind-field MPChecker cross-match |
| Verdict banner plus a copyable Talk comment | Regime classification plus a copyable Talk note | Known-object match or uncataloged-detection verdict |

Every run is logged to `logs/astrovet_audit.csv`, which you can preview and download from the app sidebar.

---

## Workflows

<details open>
<summary><b>💿 1. Stellar: Disk Detective</b> (Gaia DR3 + SIMBAD + VizieR SED + HiPS)</summary>

<br>

- **Dual-radius Gaia DR3 cone screening (0″–5.0″ and 5.0″–15.0″).** Separates the primary target from inner-circle companions (`#multiple`) and outer-annulus neighbors (`#multiple_outer`), to flag the risk of WISE PSF blending.
- **Astrometric quality and distance bounds.** RUWE below 1.40 is treated as well-behaved, and 1.40 or above as a possible astrometric anomaly. Reciprocal-parallax distance comes with first-order error propagation and the usual Lutz-Kelker caveats, and a distance-selection cut of Plx > 0.50 mas is applied.
- **Annotated 4-band cutouts (1.8′ × 1.8′).** Live DSS2 optical, 2MASS JHK, WISE W1 (3.4 μm) and WISE W3 (12 μm) images through CDS HiPS2FITS. Each has the Gaia target crosshair, 5″ and 15″ circles, outer-neighbor markers, pixel scale (0.386″/px) and a UTC timestamp.
- **Observed SED and Gaia DR3 CMD.** Multi-band flux densities (Vega to mJy) with 1σ error bars, and an observed $G_{BP} - G_{RP}$ vs. uncorrected $M_G$ diagram, labeled $A_V = 0$.
- **SIMBAD 12.0″ cross-match and sky atlases.** Queries the Harvard CfA SIMBAD endpoint and embeds Pan-STARRS DR1 and unWISE W1/W2 Aladin Lite viewers beside a Passed / Failed / Missing checklist.

</details>

<details open>
<summary><b>☄️ 2. Solar system: Active Asteroids</b> (NASA JPL Horizons / SBDB)</summary>

<br>

- **Osculating elements and Tisserand regimes.** Retrieves heliocentric elements (a, q, e, i) at the requested UTC epoch and classifies $T_J$:
  - $T_J \le 2.0$: Halley-type / nearly isotropic comet-like
  - $2.0 < T_J < 3.0$: Jupiter-family comet-like
  - $T_J \ge 3.0$: asteroidal-like (needs full a, e, i verification, never automatically called main-belt)
- **Epoch sky position.** Geocentric (α, δ) and predicted V magnitude at the observation epoch, with a static DSS2 / Aladin background field for checking.

</details>

<details open>
<summary><b>🪐 3. Solar system: The Daily Minor Planet</b> (IAU MPC + JPL Horizons)</summary>

<br>

- **O–C residual check (≤ 15.0″).** Angular separation between the measured coordinates and the JPL Horizons predicted position at the UTC observation epoch.
- **Blind-field cross-match (MPChecker).** Screens uncataloged detections against known minor planets within 5′ at the exact fractional UTC date.

</details>

---

## Scientific criteria & caveats

These are screening cuts, not proofs. The last column matters as much as the threshold.

| Domain | Metric | Threshold | Interpretation & caveats |
|---|---|---|---|
| Stellar | Gaia inner search | 0″–5.0″ (1 target + 0 extra) | Finds resolved inner companions. Does not rule out sub-arcsecond binaries. |
| Stellar | Gaia outer annulus | 5.0″–15.0″ (0 neighbors) | Flags possible WISE W1–W4 PSF light bleed (`#multiple_outer`). |
| Stellar | Gaia RUWE | < 1.40 | ≥ 1.40 suggests an astrometric anomaly. RUWE alone cannot prove binarity, and a low RUWE does not prove a single star. |
| Stellar | Parallax | Plx > 0.50 mas | A distance cut only. Not proof of Galactic membership. |
| Stellar | Distance | $d \approx 1000 / \varpi$ pc | Reciprocal-parallax estimate, subject to Lutz-Kelker bias and zero-point offsets. |
| Stellar | SED / CMD | $A_V = 0$ | No extinction correction. Reddened sources look redder and fainter than they are. |
| Solar | Tisserand $T_J$ | ≤ 2.0, 2.0–3.0, ≥ 3.0 | Halley-type, JFC-like, asteroidal-like. $T_J \ge 3.0$ is asteroidal-like, not automatically main-belt. |
| Solar | NEO O–C residual | ≤ 15.0″ | Compared with the JPL Horizons / MPC reference ephemeris at the UTC epoch. |

---

## Quickstart

```bash
git clone https://github.com/atharvastro/astrovet.git
cd astrovet

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt

python -m unittest tests/test_astrovet_science.py   # run the science tests
streamlit run app.py                                # launch the app
```

Requires **Python 3.11+** and an internet connection, since every query goes to Gaia, SIMBAD, VizieR, JPL or MPC. If a server is slow or down, the app shows an error message instead of crashing.

### Using the backend directly

The three vetting functions in `astrovet_core/` return plain dictionaries, so you can script them without the UI:

```python
from astrovet_core.disk_vet import vet_disk_detective
from astrovet_core.asteroid_vet import vet_active_asteroid
from astrovet_core.neo_vet import vet_daily_minor_planet

dd = vet_disk_detective(349.0510995, 67.8220509)
print(dd["verdict"], dd["parallax"], dd["ruwe"])

aa = vet_active_asteroid("133P")                      # epoch_utc is optional
print(aa["verdict"], aa["tisserand"])

neo = vet_daily_minor_planet(349.05, 67.82, "2026-12-16 03:30:00")
print(neo["verdict"], neo["match_separation_arcsec"])
```

---

## Repository structure

<img width="770" height="336" alt="diagram" src="https://github.com/user-attachments/assets/6ef1b5d9-738a-4eb9-ac11-f812de72c69b" />

---

## Contributing

Bug reports and corrections are welcome, especially on the science. If a cut or a caveat looks wrong to you, please [open an issue](https://github.com/atharvastro/astrovet/issues).

## Author & Acknowledgments

Built by Atharva Hegdekar (`@atharva_hegdekar`, `hegdekaratharva049@gmail.com`) using open-source Python astronomy libraries, with coding and debugging assistance from Google Gemini.

**Data and services:** ESA Gaia DR3, CDS Strasbourg (SIMBAD, VizieR, HiPS2FITS, Aladin Lite), NASA JPL Horizons / SBDB, and the IAU Minor Planet Center. Thanks also to the volunteers and science teams behind Disk Detective, Active Asteroids, and The Daily Minor Planet.

**Disclaimer:** AstroVet is an independent community tool built to support citizen-science vetting. It is not officially affiliated with or endorsed by NASA, ESA, or Zooniverse.

## License

Released under the [MIT License](LICENSE).
