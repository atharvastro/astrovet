🔭 AstroVet
![Live App](https://img.shields.io/badge/Live%20App-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Astropy | Astroquery](https://img.shields.io/badge/Astropy%20%7C%20Astroquery-powered-orange)
AstroVet is a Python toolkit and Streamlit dashboard for vetting candidates from three Zooniverse projects: Disk Detective, Active Asteroids, and The Daily Minor Planet.
Live app: astrovet-jn4gehkcp7rh4a7pbxcmdp.streamlit.app
---
Overview & motivation
I built AstroVet while classifying on Zooniverse. Checking a single candidate meant querying Gaia, looking the object up in SIMBAD, pulling orbital elements from JPL, and comparing against the Minor Planet Center, all on different sites. I wanted one place that does these checks the same way every time.
Projects like these need quick, repeatable checks against several catalogs before anyone spends telescope time on a candidate. AstroVet collects those checks in one interface. It keeps automated catalog measurements and archival cutouts separate from human-verified conclusions. The tool screens candidates; deciding what they mean is still up to the person looking at them.
---
Core workflows
1. Stellar: Disk Detective (Gaia DR3 + SIMBAD + VizieR SED + HiPS)
Dual-radius Gaia DR3 cone screening (0″–5.0″ and 5.0″–15.0″). Separates the primary target from inner-circle companions (`#multiple`) and outer-annulus neighbors (`#multiple_outer`), to flag the risk of WISE PSF blending.
Astrometric quality and distance bounds. Evaluates RUWE (< 1.40 well-behaved, ≥ 1.40 possible astrometric anomaly; RUWE alone can neither prove nor reject binarity). Computes a reciprocal-parallax distance (1/ϖ with first-order error propagation, and the usual Lutz-Kelker caveats) and applies a distance-selection cut of Plx > 0.50 mas.
Annotated 4-band cutouts (1.8′ × 1.8′ field of view). Fetches live DSS2 optical, 2MASS JHK, WISE W1 (3.4 μm), and WISE W3 (12 μm) cutouts through CDS HiPS2FITS. They are overlaid with the Gaia target crosshair (+), 5″ and 15″ circles, outer-neighbor markers (◆), pixel scale (0.386″/px), and a UTC timestamp.
Observed SED and Gaia DR3 CMD. Plots multi-band flux densities (Vega to mJy) with 1σ error bars, plus an observed $G_{BP} - G_{RP}$ vs. uncorrected $M_G$ diagram, labeled $A_V = 0$ / uncorrected.
SIMBAD 12.0″ cross-match and sky atlases. Queries the Harvard CfA SIMBAD endpoint and embeds full-sky Pan-STARRS DR1 and unWISE W1/W2 Aladin Lite viewers next to a Passed / Failed / Missing checklist.
2. Solar system: Active Asteroids (NASA JPL Horizons / SBDB)
Osculating elements and Tisserand regimes. Retrieves heliocentric osculating elements (a, q, e, i) at the requested UTC epoch and classifies the Tisserand parameter $T_J$ with respect to Jupiter:
$T_J \le 2.0$: Halley-type / nearly isotropic comet-like regime
$2.0 < T_J < 3.0$: Jupiter-family comet-like regime
$T_J \ge 3.0$: asteroidal-like regime (needs full a, e, i verification; never automatically called main-belt)
Epoch sky position and field reference. Computes geocentric (α, δ) and predicted V magnitude at the observation epoch, with a static DSS2 / Aladin background field for checking.
3. Solar system: The Daily Minor Planet (IAU MPC and JPL Horizons)
O–C astrometric residual check (≤ 15.0″ cutoff). Computes the angular separation between the measured coordinates and the JPL Horizons predicted ephemeris at the UTC observation epoch.
Blind-field cross-match (IAU MPC MPChecker). Screens uncataloged detections against known minor planets within a 5′ radius at the exact fractional UTC date.
4. Audit trail and feedback
Every vetting run is logged with a UTC timestamp to `logs/astrovet_audit.csv`, which you can preview and download from the app sidebar.
A built-in feedback and bug-report channel goes straight to me.
---
Scientific criteria & caveats
These are screening cuts, not proofs. Please read the last column.
Domain	Metric	Threshold	Interpretation & caveats
Stellar	Gaia inner search	0″–5.0″ (1 target + 0 extra)	Checks for resolved inner companions. Does not rule out sub-arcsecond binaries.
Stellar	Gaia outer annulus	5.0″–15.0″ (0 neighbors)	Flags possible WISE W1–W4 PSF light bleed (`#multiple_outer`).
Stellar	Gaia RUWE	< 1.40 (well-behaved)	Values ≥ 1.40 suggest an astrometric anomaly. RUWE alone cannot prove binarity, and a low RUWE does not prove a single star.
Stellar	Parallax selection	Plx > 0.50 mas	A distance cut only. Not proof of Galactic membership.
Stellar	Estimated distance	$d \approx 1000 / \varpi$ pc	Reciprocal-parallax estimate, subject to Lutz-Kelker bias and zero-point offsets.
Stellar	SED / CMD extinction	$A_V = 0$	No extinction correction, so reddened sources look redder and fainter than they are.
Solar	Tisserand $T_J$	≤ 2.0, 2.0–3.0, ≥ 3.0	Separates Halley-type, JFC-like, and asteroidal-like regimes. $T_J \ge 3.0$ is asteroidal-like, not automatically main-belt.
Solar	NEO O–C residual	≤ 15.0″	Evaluated against the JPL Horizons / MPC reference ephemeris at the UTC epoch.
---
Quickstart
```bash
# 1. Clone the repository
git clone https://github.com/atharvastro/astrovet.git
cd astrovet

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the scientific unit tests
python -m unittest tests/test_astrovet_science.py

# 5. Launch the app
streamlit run app.py
```
Requires Python 3.11+ and an internet connection, since all queries go to Gaia, SIMBAD, VizieR, JPL, and MPC services. If a server is slow or down, the app shows an error message instead of crashing. Just try again later.
---
Repository structure
<img width="770" height="336" alt="diagram" src="https://github.com/user-attachments/assets/6ef1b5d9-738a-4eb9-ac11-f812de72c69b" />
---
Author & Acknowledgments
Built by Atharva Hegdekar (`@atharva_hegdekar`, `hegdekaratharva049@gmail.com`) using open-source Python astronomy libraries, with coding and debugging assistance from Google Gemini.
Data and services: this project uses public, open-access services from ESA Gaia DR3, CDS Strasbourg (SIMBAD, VizieR, HiPS2FITS, Aladin Lite), NASA JPL Horizons / SBDB, and the IAU Minor Planet Center (MPC). Thanks also to the volunteers and science teams behind Disk Detective, Active Asteroids, and The Daily Minor Planet.
Disclaimer: AstroVet is an independent community tool built to support citizen-science vetting. It is not officially affiliated with or endorsed by NASA, ESA, or Zooniverse.
---
License
Released under the MIT License.
