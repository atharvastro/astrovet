🌌 Overview & Scientific Motivation

Citizen science platforms such as Disk Detective, Active Asteroids, and The Daily Minor Planet require rapid, reproducible verification of candidates against heterogeneous astronomical catalogs before researchers commit telescope follow-up time.
AstroVet unifies stellar astrophysics and solar-system dynamical vetting into a single, scientifically responsible workstation—strictly distinguishing automated catalog measurements and archival cutouts from human-verified scientific conclusions.

🏗️ System Architecture


🔭 Core Mission Workflows


1. 🌟 Stellar Workflow: Disk Detective (Gaia DR3 + SIMBAD + VizieR SED + HiPS)

• Dual-Radius Gaia DR3 Cone Screening (0"–5.0" & 5.0"–15.0"): Separates primary target detections from inner-circle companions (#multiple) and outer-annulus neighbors (#multiple_outer) to flag WISE PSF blending risks.
• Astrometric Quality & Distance Bounds: Evaluates RUWE (< 1.40 well-behaved vs. >= 1.40 possible astrometric anomaly, noting RUWE alone cannot prove or reject binarity), computes reciprocal-parallax distance estimates (1/Plx with first-order error propagation and Lutz-Kelker caveats), and applies a distance-selection cut (Plx > 0.50 mas).
• Annotated 4-Band Survey Cutouts (1.8' × 1.8' FOV): Fetches live DSS2 Optical, 2MASS JHK, WISE W1 (3.4 μm), and WISE W3 (12 μm) cutouts via CDS HiPS2FITS with overlaid Gaia target crosshairs (+), 5"/15" circles, outer-neighbor markers (◆), pixel scale (0.386"/px), and UTC timestamps.
• Calibrated Observed SED & Gaia DR3 CMD: Plots multi-band Vega-to-mJy flux densities with 1σ error bars and observed \(G_{\text{BP}} - G_{\text{RP}}\) vs. uncorrected \(M_{G}\) diagrams (explicitly labeled \(A_V = 0\) / uncorrected).
• SIMBAD 12.0" Cross-Match & Interactive Sky Atlases: Queries Harvard CfA SIMBAD endpoints and embeds full-sky PanSTARRS DR1 and unWISE W1/W2 Aladin Lite browsers alongside an auditable Passed / Failed / Missing checklist.

2. ☄️ Solar-System Workflow: Active Asteroids (NASA JPL Horizons / SBDB)

• Osculating Orbital Elements & Tisserand Regimes (\(T_{J}\)): Retrieves heliocentric/osculating elements (a, q, e, i) at the requested UTC epoch and classifies dynamical regimes:
	• \(T_J \le 2.0\): Halley-type / nearly isotropic comet-like regime
	• \(2.0 < T_J < 3.0\): Jupiter-family comet-like regime
	• \(T_J \ge 3.0\): Asteroidal-like regime (requires full a, e, i verification; never auto-claimed as MBA)
• Epoch Sky Position & Field Reference: Computes geocentric (α, δ) and predicted V-magnitude at the observation epoch with static DSS2/Aladin background field verification.

3. 🪨 Solar-System Workflow: Daily Minor Planet (IAU MPC & JPL Horizons)

• O–C Astrometric Residual Check (<= 15.0" Cutoff): Computes exact angular separation between measured subject coordinates and predicted NASA JPL Horizons ephemerides at the UTC observation epoch.
• Blind Field Cross-Match (IAU MPC MPChecker): Screens uncataloged detections against known minor planets within a 5' radius at the exact fractional UTC date.

4. 📊 Reproducible Audit Trail & Researcher Feedback

• Automatically logs every vetting run with UTC timestamps to logs/astrovet_audit.csv for export and diagnostic plotting.
• Includes an integrated Researcher Feedback & Bug Report channel connected directly to the creator.

📐 Scientific Criteria & Caveats


Domain	Parameter / Metric	Threshold / Formula	Scientific Interpretation & Caveats
Stellar
	Gaia Inner Search	0"–5.0" (1 target + 0 extra)	Checks resolved inner companions; does not rule out sub-arcsec binaries.
Stellar
	Gaia Outer Annulus	5.0"–15.0" (0 neighbors)	Flags potential WISE W1–W4 PSF light bleed (#multiple_outer).
Stellar
	Gaia RUWE	< 1.40 (Well-behaved)	Values >= 1.40 indicate astrometric anomaly; alone cannot prove binarity.
Stellar
	Parallax Selection	Plx > 0.50 mas	Distance-selection cut only; not proof of Galactic membership.
Stellar
	Estimated Distance	\(d \approx 1000 / \varpi\text{ [pc]}\)	Reciprocal-parallax estimate subject to Lutz-Kelker bias & zero-point offsets.
Solar
	Tisserand (\(T_{J}\))	≤ 2.0 | 2.0–3.0 | ≥ 3.0	Separates Halley-type, JFC-like, and asteroidal-like dynamical regimes.
Solar
	NEO O–C Residual	<= 15.0 arcsec	Evaluated against JPL Horizons / MPC reference ephemeris at UTC epoch.


🚀 Quickstart & Local Installation

bash
# 1. Clone the repository
git clone https://github.com/atharvastro/astrovet.git
cd astrovet

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # On Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run scientific unit tests
python -m unittest tests/test_astrovet_science.py

# 5. Launch the AstroVet console
streamlit run app.py
Use code with caution.

📂 Repository Structure

<img width="1265" height="704" alt="diagram (1)" src="https://github.com/user-attachments/assets/7cd0cf97-ffa5-4ccd-9b75-e951876f8786" />

👨‍🚀 Creator & Data Acknowledgments

• Creator: Atharva Hegdekar (Zooniverse: @atharva_hegdekar)
• Contact: hegdekaratharva049@gmail.com
• Archive Acknowledgments: This independent, open-source research console makes use of public open-access data services from ESA Gaia DR3, CDS Strasbourg (SIMBAD, VizieR, HiPS2FITS, Aladin Lite), NASA JPL Horizons / SBDB, and the IAU Minor Planet Center (MPC).
• Disclaimer: AstroVet is an independent community tool developed to support citizen science vetting workflows and is not officially affiliated with or endorsed by NASA, ESA, or Zooniverse.
