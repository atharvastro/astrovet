from datetime import datetime, timezone
from pathlib import Path
import ast
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from astropy.coordinates import SkyCoord
import astropy.units as u

from astrovet_core.config import AUDIT_CSV
from astrovet_core.disk_vet import vet_disk_detective
from astrovet_core.asteroid_vet import vet_active_asteroid
from astrovet_core.neo_vet import vet_daily_minor_planet
from astrovet_core.astrophysics_plots import (
    check_simbad_12arcsec,
    fetch_hips_cutout_with_meta,
    render_annotated_cutout,
    build_sed_dataframe,
    render_sed_plot,
    render_hr_diagram,
)

st.set_page_config(
    page_title="AstroVet | Observatory Vetting Console",
    page_icon="🔭",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(ttl=3600, show_spinner=False)
def cached_cutout_meta(hips_id: str, ra: float, dec: float):
    return fetch_hips_cutout_with_meta(hips_id, ra, dec)


def parse_coords(raw: str):
    cleaned = raw.strip().replace(",", " ").replace("+-", " -")
    parts = [p for p in cleaned.split() if p]
    if len(parts) == 2:
        try:
            ra, dec = float(parts[0]), float(parts[1])
            sc = SkyCoord(ra=ra * u.deg, dec=dec * u.deg, frame="icrs")
            return sc.ra.deg, sc.dec.deg, sc
        except ValueError:
            pass
    sc = SkyCoord(raw.strip(), unit=(u.hourangle, u.deg), frame="icrs")
    return sc.ra.deg, sc.dec.deg, sc


def interpret_tj_regime(tj: float | None) -> str:
    if tj is None:
        return "UNKNOWN_ORBITAL_REGIME"
    if tj <= 2.0:
        return "HALLEY_TYPE_OR_ISOTROPIC_COMET_LIKE (T_J <= 2.0)"
    if tj < 3.0:
        return "JUPITER_FAMILY_COMET_LIKE (2.0 < T_J < 3.0)"
    return "ASTEROIDAL_LIKE_REGIME (T_J >= 3.0; requires a/e/i check, not auto-MBA)"


with st.sidebar:
    st.title("🛰️ AstroVet Console")
    st.caption("Multi-Mission Citizen Science Vetting Workstation")
    st.divider()

    st.subheader("🌟 Stellar Vetting Criteria")
    st.markdown("- **Gaia Inner Search (`0\"–5.0\"`):** `1 target + 0 extra inner`")
    st.markdown("- **Gaia Outer Annulus (`5.0\"–15.0\"`):** `0 neighbors`")
    st.markdown("- **Well-Behaved Astrometry:** `RUWE < 1.40` *(does not rule out binarity)*")
    st.markdown("- **Borderline Astrometry:** `1.40 <= RUWE <= 2.00`")
    st.markdown("- **Possible Astrometric Anomaly:** `RUWE > 2.00` *(alone cannot prove binarity)*")
    st.markdown("- **Parallax Selection:** `Plx > 0.50 mas` *(distance cut only; not Galactic proof)*")
    st.divider()

    st.subheader("☄️ Solar-System Criteria")
    st.markdown("- **`T_J <= 2.0`:** Halley-type / isotropic comet-like")
    st.markdown("- **`2.0 < T_J < 3.0`:** Jupiter-family comet-like")
    st.markdown("- **`T_J >= 3.0`:** Asteroidal-like *(not auto-MBA)*")
    st.markdown("- **NEO Residual Cut:** `<= 15.0\"` vs MPC/JPL ephemeris at epoch")
    st.divider()

    st.subheader("🔗 Observatory Archives")
    simbad_home = "".join(["https://", "simbad.cfa.", "harvard.edu/simbad/sim-fcoo"])
    gaia_home = "".join(["https://", "gea.esac.", "esa.int/archive/"])
    tygo_home = "".join(["https://", "docs.google.", "com/forms/d/e/1FAIpQLSe1xwc977uVTzya_V4bEiGOjsjjLsQ1sYsn78UykIyuWgGEEQ/viewform"])
    st.markdown(f"- [SIMBAD Coordinate Search]({simbad_home})")
    st.markdown(f"- [ESA Gaia DR3 Archive]({gaia_home})")
    st.markdown(f"- [NASA Disk Detective TYGO Form]({tygo_home})")

st.title("🔭 AstroVet — Multi-Mission Astrophysics Vetting Console")
st.caption("Independent Stellar (Gaia DR3, SIMBAD, VizieR SED) & Solar-System (JPL Horizons/SBDB, MPC) Vetting Workflows")

tab1, tab2, tab3, tab4 = st.tabs([
    "🌟 Stellar: Disk Detective (Gaia + SED + Sky)",
    "☄️ Solar System: Active Asteroids (JPL)",
    "🪨 Solar System: Daily Minor Planet (MPC / NEO)",
    "📊 Audit Log & Scientific Analytics",
])

# TAB 1: STELLAR WORKFLOW (DISK DETECTIVE)
with tab1:
    c_in, c_wise, c_rel, c_btn = st.columns([2.6, 1.8, 1.6, 1.2])
    with c_in:
        coord_str = st.text_input(
            "ICRS Coordinates (Decimal, `+-`, or Sexagesimal)",
            value="",
            placeholder="e.g. 349.0510995 +67.8220509",
        )
    with c_wise:
        wise_id = st.text_input(
            "WISE ID (Optional)",
            value="",
            placeholder="e.g. J231612.26+674919.3",
        )
    with c_rel:
        release_choice = st.selectbox(
            "Gaia Release",
            options=["Gaia DR4 (Primary)", "Gaia DR3 (Legacy)"],
            index=0,
        )
        prefer_dr4 = release_choice.startswith("Gaia DR4")
    with c_btn:
        st.write("")
        st.write("")
        run_dd = st.button("🚀 Run Stellar Vetting", type="primary", use_container_width=True)

    if run_dd:
        if not coord_str.strip():
            st.warning("Please enter ICRS coordinates first.")
            st.stop()

        try:
            ra, dec, sc = parse_coords(coord_str)
            gal = sc.galactic
            active_label = "Gaia DR4" if prefer_dr4 else "Gaia DR3"
            with st.spinner(f"Querying {active_label} (15\" Cone), SIMBAD (12\"), VizieR SED & HiPS Surveys..."):
                res = vet_disk_detective(ra, dec, prefer_dr4=prefer_dr4)
                simbad_status = check_simbad_12arcsec(ra, dec)
                sed_df = build_sed_dataframe(ra, dec, res)

            catalog_used = res.get("catalog_used", active_label)
            provenance_note = res.get("provenance_note", f"Direct ADQL cone query via {catalog_used}")
            verdict = res.get("verdict", "UNKNOWN")
            ruwe = res.get("ruwe")
            plx = res.get("parallax")
            e_plx = res.get("parallax_error")
            raw_snr = res.get("parallax_snr")
            est_dist = res.get("est_distance_pc")
            gal_prob_pct = res.get("gal_prob_pct")
            n_inner = res.get("n_sources_in_5arcsec", 0)
            n_extra_inner = res.get("n_extra_inner", 0)
            n_outer = res.get("n_sources_5_to_15arcsec", 0)
            outer_neighbors = res.get("outer_neighbors", [])
            t_ra = res.get("target_ra", ra)
            t_dec = res.get("target_dec", dec)

            passed_checks = list(res.get("passed_checks", []))
            failed_checks = list(res.get("failed_checks", []))
            missing_checks = list(res.get("missing_checks", []))

            if "No SIMBAD match found" in simbad_status:
                passed_checks.append("No SIMBAD match found within 12.0 arcsec (manual literature check still recommended)")
            elif "SIMBAD match found" in simbad_status:
                failed_checks.append(simbad_status)
            else:
                missing_checks.append("Automated SIMBAD 12.0 arcsec cross-match unavailable")

            if verdict in ("PRELIMINARY_CANDIDATE", "POSSIBLE_ASTROMETRIC_ANOMALY") and ruwe is not None:
                if ruwe > 2.0:
                    st.error(f"🚩 POSSIBLE ASTROMETRIC ANOMALY (RUWE = {ruwe:.2f} > 2.0) — Additional Review Required (RUWE alone cannot prove or reject binarity).")
                    tag_str = "#astrometric_anomaly #needs_review"
                elif ruwe >= 1.4:
                    st.warning(f"⚠️ BORDERLINE ASTROMETRY (RUWE = {ruwe:.2f} in 1.4–2.0) — Additional Review Required.")
                    tag_str = "#borderline_ruwe #needs_review"
                else:
                    st.info(f"🟡 PRELIMINARY CANDIDATE — Additional Review Required (Astrometrically well-behaved: RUWE = {ruwe:.2f} < 1.40; manual unWISE & SED review pending).")
                    tag_str = "#preliminary_candidate #needs_visual_review"
            elif verdict == "INNER_CIRCLE_CONTAMINATION":
                st.error(f"🟠 INNER CIRCLE CONTAMINATION — Target + {n_extra_inner} extra Gaia source(s) within 5.0\" (#multiple).")
                tag_str = "#multiple #contamination"
            elif verdict == "OUTER_CIRCLE_CONTAMINATION":
                st.warning(f"🟠 OUTER CIRCLE CONTAMINATION — {n_outer} Gaia neighbor(s) in 5.0\"–15.0\" outer annulus (#multiple_outer).")
                tag_str = "#multiple_outer #contamination"
            elif verdict == "EXTRAGALACTIC_CANDIDATE":
                st.warning("🟠 EXTRAGALACTIC CANDIDATE — Elevated Gaia DSC galaxy classifier output (#notround).")
                tag_str = "#galaxy #notround"
            else:
                st.info(f"ℹ️ Preliminary Vetting Status: {verdict} — Additional Review Required")
                tag_str = "#needs_review"

            if est_dist is not None and plx and e_plx and plx > 0:
                dist_err = est_dist * (e_plx / plx)
                dist_pc = f"~{est_dist:.0f} ± {dist_err:.0f} pc"
            elif est_dist is not None:
                dist_pc = f"~{est_dist:.0f} pc"
            else:
                dist_pc = "Unavailable"

            snr_str = f"Raw Plx/e_Plx: {raw_snr:.1f}σ" if raw_snr is not None else "SNR unavailable"
            dsc_str = f"DSC GalProb: {gal_prob_pct:.2f}%" if gal_prob_pct is not None else "DSC GalProb: Missing"

            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric(
                "Target + Inner / Outer (5–15\")",
                f"1+{n_extra_inner} / {n_outer}" if n_inner > 0 else f"0 / {n_outer}",
                f"Gal b: {gal.b.deg:+.1f}° | {dsc_str}",
            )
            m2.metric("Parallax (Plx)", f"{plx:.4f} mas" if plx is not None else "Unavailable", "Cut > 0.50 mas")
            m3.metric("Parallax Error (e_Plx)", f"± {e_plx:.4f} mas" if e_plx is not None else "Unavailable")
            m4.metric("Gaia RUWE", f"{ruwe:.2f}" if ruwe is not None else "Unavailable", "Well-behaved < 1.40")
            m5.metric("Estimated Distance (1/Plx)", dist_pc, snr_str)

            st.caption(
                "Caveats: 1/Plx distance is a reciprocal-parallax approximation (subject to Lutz-Kelker bias & zero-point offsets); "
                "Plx > 0.50 mas is a distance-selection cut (not proof of Galactic membership); "
                "Inner count includes the primary Gaia target; DSC GalProb is a classifier output, not proof of stellar nature."
            )

            with st.expander(
                "📋 Astrometric & Vetting Check Breakdown (Passed / Failed / Missing)",
                expanded=True,
            ):
                chk1, chk2, chk3 = st.columns(3)
                with chk1:
                    st.markdown("**✅ Passed Automated Checks**")
                    for item in passed_checks or ["None"]:
                        st.markdown(f"- {item}")
                with chk2:
                    st.markdown("**❌ Failed Automated Checks**")
                    for item in failed_checks or ["None"]:
                        st.markdown(f"- {item}")
                with chk3:
                    st.markdown("**⏳ Missing / Manual Checks Required**")
                    for item in missing_checks or ["None"]:
                        st.markdown(f"- {item}")

            detected_sources = res.get("detected_sources", [])
            if detected_sources:
                with st.expander(
                    f"🔎 {catalog_used} Source Evidence Table ({len(detected_sources)} Detected Object(s) in 15.0\" Cone)",
                    expanded=True,
                ):
                    st.dataframe(
                        pd.DataFrame(detected_sources),
                        use_container_width=True,
                        hide_index=True,
                    )
                    st.caption(
                        f"Provenance: {provenance_note}. Use these exact Source IDs to cross-verify in the ESA Gaia Archive."
                    )

            st.info(f"📚 **SIMBAD 12.0\" Cross-Match:** {simbad_status}")

            st.divider()

            st.subheader("🌌 Annotated Multi-Wavelength Survey Cutouts (1.8' × 1.8' FOV)")
            st.caption(
                f"Center: RA={ra:.6f}°, Dec={dec:+.6f}° | Scale: 0.386\"/px | "
                f"Markers: Cyan '+' = {catalog_used} Target, Solid Circle = 5.0\" Inner, Dashed Circle = 15.0\" Outer, Orange '◆' = 5\"–15\" Neighbors. "
                "Note: Lower-resolution WISE W3 brightness alone does not confirm infrared excess without calibrated SED photometry."
            )
            surveys = [
                ("CDS/P/DSS2/color", "1. Optical DSS2 (~0.4–0.9 μm)"),
                ("CDS/P/2MASS/color", "2. Near-IR 2MASS JHK (1.2–2.2 μm)"),
                ("CDS/P/allWISE/W1", "3. Mid-IR WISE W1 (3.4 μm)"),
                ("CDS/P/allWISE/W3", "4. Mid-IR WISE W3 (12 μm)"),
            ]
            img_cols = st.columns(4)
            for idx, (hips_id, label) in enumerate(surveys):
                c_meta = cached_cutout_meta(hips_id, ra, dec)
                ann_png = render_annotated_cutout(c_meta, label, t_ra, t_dec, outer_neighbors) if c_meta else None
                if ann_png is not None:
                    img_cols[idx].image(
                        ann_png,
                        caption=f"Retrieved: {c_meta['retrieved_utc']} | FOV: {c_meta['fov_arcmin']:.1f}'",
                        use_container_width=True,
                    )
                else:
                    img_cols[idx].warning(f"{label}: Unavailable")

            st.divider()

            st.subheader(f"📈 Observed Spectral Energy Distribution (SED) & {catalog_used} CMD")
            p_col1, p_col2 = st.columns([1.15, 1])
            target_lbl = wise_id.strip() if wise_id.strip() else f"{ra:.4f}, {dec:+.4f}"

            with p_col1:
                sed_png = render_sed_plot(sed_df, target_lbl)
                if sed_png:
                    st.image(sed_png, use_container_width=True)
                    with st.expander("View Measured Photometry Table (Gaia + 2MASS + AllWISE)"):
                        st.dataframe(sed_df, use_container_width=True)
                else:
                    st.info("Calibrated VizieR SED photometry unavailable for these coordinates.")

            with p_col2:
                hr_png = render_hr_diagram(res, target_lbl)
                if hr_png:
                    st.image(hr_png, use_container_width=True)
                else:
                    st.info("Insufficient Gaia G/BP/RP or positive parallax for CMD.")

            st.divider()

            c_atlas, c_talk = st.columns([1.15, 1])
            with c_atlas:
                st.subheader("🛰️ Interactive Sky Browsers (Full-Sky)")
                atlas_tab1, atlas_tab2 = st.tabs(["PanSTARRS DR1 / Optical", "unWISE W1/W2 Infrared"])
                with atlas_tab1:
                    ps_survey = "P%2FPanSTARRS%2FDR1%2Fcolor-z-zg-g" if dec > -30.0 else "P%2FDSS2%2Fcolor"
                    aladin_opt = "".join(["https://", "aladin.cds.", "unistra.fr", f"/AladinLite/?target={ra}%20{dec}&fov=0.03&survey={ps_survey}"])
                    components.iframe(aladin_opt, height=370)
                with atlas_tab2:
                    aladin_ir = "".join(["https://", "aladin.cds.", "unistra.fr", f"/AladinLite/?target={ra}%20{dec}&fov=0.03&survey=P%2FunWISE%2Fcolor-W2-W1W2-W1"])
                    components.iframe(aladin_ir, height=370)

            with c_talk:
                st.subheader("📋 Zooniverse Talk & Preliminary Vetting Note")
                plx_line = f"{plx:.4f} ± {e_plx:.4f} mas (est. {dist_pc})" if (plx is not None and e_plx is not None) else "Unavailable"
                ruwe_line = f"{ruwe:.2f}" if ruwe is not None else "Unavailable"
                header_id = f"WISE ID: {wise_id.strip()} | " if wise_id.strip() else ""
                talk_note = (
                    f"{header_id}Coords: {ra:.7f}, {dec:+.7f}\n"
                    f"- Automated Status: {verdict} (Additional manual review required)\n"
                    f"- SIMBAD (12\"): {simbad_status}\n"
                    f"- {catalog_used}: Plx = {plx_line} | RUWE = {ruwe_line} | Detections: 1 target + {n_extra_inner} inner (5\"), {n_outer} outer (5–15\")\n"
                    f"- Data Loaded: Automated DSS2/2MASS/WISE cutouts & observed SED retrieved (manual visual review pending). {tag_str}"
                )
                st.code(talk_note, language="markdown")

                sim_direct = "".join(["https://", "simbad.cfa.", "harvard.edu", f"/simbad/sim-coo?Coord={ra}+{dec}&Radius=12&Radius.unit=arcsec"])
                st.markdown(f"🔍 [Verify in SIMBAD Web]({sim_direct})  |  📝 [Open TYGO Submission Form]({tygo_home})")
                st.warning("Complete all manual visual checks (unWISE1–3 outer-circle bleed, PanSTARRS/SkyMapper morphology, and calibrated IR excess) before TYGO submission.")

        except Exception as e:
            st.error(f"Stellar Vetting Error: {e}")
# TAB 2: SOLAR-SYSTEM WORKFLOW — ACTIVE ASTEROIDS
with tab2:
    st.caption("Solar-System Dynamical Workflow — Uses NASA JPL Horizons / SBDB osculating orbital elements (independent of stellar Gaia/SIMBAD rules).")
    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        desig = st.text_input("Asteroid Designation / Name", value="", placeholder="e.g. 133P or 2019 LD2")
    with c2:
        epoch_aa = st.text_input("Observation Epoch UTC (optional)", value="", placeholder="YYYY-MM-DD HH:MM:SS")
    with c3:
        st.write("")
        st.write("")
        run_aa = st.button("☄️ Vet Orbit", type="primary", use_container_width=True)

    if run_aa:
        if not desig.strip():
            st.warning("Please enter an asteroid designation first.")
            st.stop()

        with st.spinner(f"Querying NASA JPL Horizons / SBDB for {desig}..."):
            res_aa = vet_active_asteroid(desig.strip(), epoch_aa.strip() or None)

        if res_aa.get("verdict") == "ERROR":
            st.error(f"JPL Query Failed: {res_aa.get('error')}")
        else:
            tj = res_aa.get("tisserand")
            peri = res_aa.get("near_perihelion")
            regime = interpret_tj_regime(tj)
            s_ra = res_aa.get("sky_ra")
            s_dec = res_aa.get("sky_dec")
            vmag_aa = res_aa.get("v_mag")

            st.info(f"**Orbital Regime (T_J):** {regime} | **Near Perihelion:** {peri}")

            a1, a2, a3, a4, a5 = st.columns(5)
            a1.metric("Perihelion q (AU)", f"{res_aa['r_au']:.3f}" if res_aa.get("r_au") is not None else "Unavailable")
            a2.metric("Eccentricity (e)", f"{res_aa['eccentricity']:.3f}" if res_aa.get("eccentricity") is not None else "Unavailable")
            a3.metric("Inclination (deg)", f"{res_aa['inclination_deg']:.2f}" if res_aa.get("inclination_deg") is not None else "Unavailable")
            a4.metric("Tisserand (T_J)", f"{tj:.3f}" if tj is not None else "Unavailable")
            a5.metric("Predicted V-Mag", f"{vmag_aa:.2f}" if vmag_aa is not None else "Unavailable")

            if s_ra is not None and s_dec is not None:
                st.divider()
                st.subheader(f"🌌 Target Sky Field Reference at {res_aa.get('epoch_utc')} UTC (RA={s_ra:.4f}°, Dec={s_dec:+.4f}°)")
                aa_col1, aa_col2 = st.columns([1, 1.2])
                with aa_col1:
                    c_meta_aa = cached_cutout_meta("CDS/P/DSS2/color", s_ra, s_dec)
                    if c_meta_aa:
                        st.image(
                            c_meta_aa["raw_bytes"],
                            caption=f"Background Sky Field (DSS2 Optical, 1.8' FOV) | Retrieved: {c_meta_aa['retrieved_utc']}",
                            use_container_width=True,
                        )
                with aa_col2:
                    aladin_aa = "".join(["https://", "aladin.cds.", "unistra.fr", f"/AladinLite/?target={s_ra}%20{s_dec}&fov=0.05&survey=P%2FDSS2%2Fcolor"])
                    components.iframe(aladin_aa, height=340)

            q_val = f"{res_aa['r_au']:.3f}" if res_aa.get("r_au") is not None else "N/A"
            e_val = f"{res_aa['eccentricity']:.3f}" if res_aa.get("eccentricity") is not None else "N/A"
            i_val = f"{res_aa['inclination_deg']:.2f}" if res_aa.get("inclination_deg") is not None else "N/A"
            tj_val = f"{tj:.3f}" if tj is not None else "N/A"
            aa_note = (
                f"Target: {desig} | Dynamical Regime: {regime} (T_J = {tj_val})\n"
                f"- JPL Elements: q = {q_val} AU, e = {e_val}, i = {i_val} deg | Near Perihelion: {peri}\n"
                f"- Sky Position ({res_aa.get('epoch_utc')} UTC): RA={s_ra:.5f}, Dec={s_dec:+.5f} #activeasteroid #jpl_vetted"
            )
            st.code(aa_note, language="markdown")
            st.warning(
                "Caution: Archival sky surveys (DSS2/PanSTARRS) show static background stars at the target's sky coordinates—not the moving asteroid itself. "
                "Inspect original DECam/ZTF/PanSTARRS time-series exposures for true coma/tail morphology before submitting."
            )

# TAB 3: SOLAR-SYSTEM WORKFLOW — DAILY MINOR PLANET / NEO
with tab3:
    st.caption("Solar-System Astrometric Ephemeris Check — Compares measured subject position against predicted MPC / JPL Horizons ephemeris at the exact UTC observation epoch (15.0 arcsec residual threshold).")
    n1, n2, n3, n4 = st.columns([2, 2, 2, 1])
    now_str = datetime.now(timezone.utc).isoformat()[:19].replace("T", " ")
    with n1:
        neo_coords = st.text_input("Subject Coordinates (RA Dec)", value="", placeholder="e.g. 180.0000 +15.0000")
    with n2:
        neo_epoch = st.text_input("Observation Epoch (UTC)", value=now_str)
    with n3:
        neo_desig = st.text_input("Candidate Designation (optional)", value="", placeholder="e.g. 433 Eros or 2024 AA")
    with n4:
        st.write("")
        st.write("")
        run_neo = st.button("🪨 Check NEO", type="primary", use_container_width=True)

    if run_neo:
        if not neo_coords.strip():
            st.warning("Please enter NEO subject coordinates first.")
            st.stop()
        try:
            n_ra, n_dec, _ = parse_coords(neo_coords)
            with st.spinner("Cross-matching against IAU MPC / JPL Horizons Ephemerides at Observation Epoch..."):
                res_neo = vet_daily_minor_planet(n_ra, n_dec, neo_epoch.strip(), neo_desig.strip() or None)

            sep = res_neo.get("match_separation_arcsec")
            vmag = res_neo.get("predicted_v_mag")
            rate = res_neo.get("sky_motion_arcsec_per_min")
            v_neo = res_neo.get("verdict", "UNVERIFIED_MISSING_DATA")

            if v_neo == "ERROR":
                st.warning(f"🟡 UNVERIFIED_MISSING_DATA — {res_neo.get('error')}")
            elif sep is not None and neo_desig.strip():
                if sep <= 15.0:
                    st.info(f"✅ EPHEMERIS MATCH ({sep:.2f}\" <= 15.0\" cutoff vs {res_neo.get('reference_source')} at {neo_epoch.strip()} UTC) — {v_neo}")
                else:
                    st.warning(f"⚠️ RESIDUAL EXCEEDS 15.0\" CUTOFF ({sep:.2f}\" > 15.0\" vs {res_neo.get('reference_source')} at {neo_epoch.strip()} UTC) — {v_neo}")
            else:
                st.info(f"ℹ️ {v_neo} (Reference: {res_neo.get('reference_source')} at {neo_epoch.strip()} UTC)")

            k1, k2, k3 = st.columns(3)
            k1.metric("O-C Residual (arcsec)", f"{sep:.2f}" if sep is not None else "Blind Search", "Cutoff <= 15.0\"")
            k2.metric("Predicted V-Mag", f"{vmag:.2f}" if vmag is not None else "Unavailable")
            k3.metric("Sky Motion Rate", f"{rate:.2f} \"/min" if rate is not None else "Unavailable")

            st.divider()
            st.subheader(f"🌌 Subject Star-Field Background Reference (RA={n_ra:.4f}°, Dec={n_dec:+.4f}°)")
            neo_col1, neo_col2 = st.columns([1, 1.2])
            with neo_col1:
                c_meta_neo = cached_cutout_meta("CDS/P/DSS2/color", n_ra, n_dec)
                if c_meta_neo:
                    st.image(
                        c_meta_neo["raw_bytes"],
                        caption=f"Static Star-Field Reference (DSS2 Optical, 1.8' FOV) | Retrieved: {c_meta_neo['retrieved_utc']}",
                        use_container_width=True,
                    )
            with neo_col2:
                aladin_neo = "".join(["https://", "aladin.cds.", "unistra.fr", f"/AladinLite/?target={n_ra}%20{n_dec}&fov=0.05&survey=P%2FDSS2%2Fcolor"])
                components.iframe(aladin_neo, height=340)

            st.warning(
                "Caution: Static survey cutouts (DSS2/PanSTARRS) are used solely to rule out stationary background stars/galaxies at the detection coordinates. "
                "Always verify tracklet linearity across all four blinking frames and confirm observation epoch UTC before reporting to MPC."
            )
        except Exception as e:
            st.error(f"Input Error: {e}")


# TAB 4: AUDIT LOG & SCIENTIFIC ANALYTICS
with tab4:
    st.subheader("📊 Reproducible Audit Trail & Astrometric Distribution")
    if Path(AUDIT_CSV).exists():
        df = pd.read_csv(AUDIT_CSV)
        c_left, c_right = st.columns([3, 1])
        c_left.write(f"Total Logged Observations: {len(df)}")
        c_right.download_button(
            "⬇️ Download Full CSV Audit Log",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="astrovet_audit.csv",
            mime="text/csv",
            use_container_width=True,
        )
        dd_rows = []
        for _, r in df[df["module"] == "disk_vet"].iterrows():
            try:
                d = ast.literal_eval(str(r["details_json"]))
                if d.get("parallax") is not None and d.get("ruwe") is not None:
                    dd_rows.append({
                        "Parallax (mas)": float(d["parallax"]),
                        "Gaia RUWE": float(d["ruwe"]),
                        "Verdict": r["verdict"],
                    })
            except Exception:
                pass
        if dd_rows:
            st.markdown("#### 📈 Live Gaia DR3 Parallax vs. RUWE Diagnostic Plot")
            plot_df = pd.DataFrame(dd_rows)
            st.scatter_chart(plot_df, x="Parallax (mas)", y="Gaia RUWE", color="Verdict")
        st.dataframe(df.iloc[::-1], use_container_width=True, height=340)
    else:
        st.info("No vetting runs logged yet. Run a check in Tab 1, 2, or 3 to generate logs/astrovet_audit.csv.")

# ABOUT & FEEDBACK FOOTER
CREATOR_NAME = "Atharva Hegdekar"
ZOONIVERSE_ID = "@atharva_hegdekar"
CREATOR_EMAIL = "hegdekaratharva049@gmail.com"
GITHUB_URL = "".join(["https://", "github.com", "/atharvastro/astrovet"])
FORMSPREE_URL = "".join(["https://", "formspree.io", "/f/xpprlypz"])

st.divider()
with st.expander("ℹ️ About AstroVet & Creator / Researcher Feedback", expanded=True):
    ab_col, fb_col = st.columns([1.2, 1])
    with ab_col:
        st.markdown("### 👨‍🚀 About the Creator & Mission")
        st.markdown(
            f"AstroVet is an independent, open-source astrophysics vetting console built by {CREATOR_NAME} "
            "to support preliminary candidate screening for citizen science projects—including "
            "Disk Detective, Active Asteroids, and The Daily Minor Planet."
        )
        st.markdown(
            f"- Creator: {CREATOR_NAME}\n"
            f"- Zooniverse Handle: {ZOONIVERSE_ID}\n"
            f"- Direct Contact: {CREATOR_EMAIL} | GitHub Repository\n"
            "- Data Acknowledgments: Uses public open-access archives from ESA Gaia DR3, CDS SIMBAD, VizieR, HiPS2FITS, Aladin Lite, NASA JPL Horizons/SBDB, and the IAU Minor Planet Center.\n"
            "- Disclaimer: AstroVet is an independent community tool and is not officially affiliated with or endorsed by NASA, ESA, or Zooniverse."
        )
    with fb_col:
        st.markdown("### 💬 Report Issue / Message the Creator")
        with st.form("astrovet_feedback_form", clear_on_submit=True):
            fb_name = st.text_input("Your Name / Zooniverse Handle", placeholder="e.g. @researcher")
            fb_reply = st.text_input("Your Email (Optional, for reply)", placeholder="e.g. scientist@institute.org")
            fb_cat = st.selectbox(
                "Message Category",
                [
                    "Bug Report",
                    "Scientific / Vetting Suggestion",
                    "Feature Request",
                    "Collaboration / General Message",
                ],
            )
            fb_msg = st.text_area(
                "Message",
                placeholder="Write your report, target coordinates, or suggestion...",
                height=95,
            )
            fb_send = st.form_submit_button("📩 Send Directly to Creator", use_container_width=True)
            if fb_send:
                if not fb_msg.strip():
                    st.warning("Please write a message before submitting.")
                else:
                    payload = {
                        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                        "sender": fb_name.strip() or "Anonymous",
                        "reply_to": fb_reply.strip() or "N/A",
                        "category": fb_cat,
                        "message": fb_msg.strip(),
                    }
                    fb_file = Path("logs/user_feedback.csv")
                    fb_file.parent.mkdir(parents=True, exist_ok=True)
                    pd.DataFrame([payload]).to_csv(
                        fb_file,
                        mode="a",
                        header=not fb_file.exists(),
                        index=False,
                    )
                    sent_online = False
                    try:
                        import requests
                        r = requests.post(
                            FORMSPREE_URL,
                            json=payload,
                            headers={"Accept": "application/json"},
                            timeout=10,
                        )
                        sent_online = r.ok
                    except Exception:
                        sent_online = False
                    if sent_online:
                        st.success(f"✅ Message delivered directly to {CREATOR_NAME}'s inbox!")
                    else:
                        st.success(
                            f"✅ Logged locally (logs/user_feedback.csv). You can also email {CREATOR_EMAIL} directly."
                        )