import io
import math
from datetime import datetime, timezone
import requests
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from PIL import Image
from astropy.coordinates import SkyCoord
import astropy.units as u
from astroquery.vizier import Vizier

HEADERS = {"User-Agent": "Mozilla/5.0 (AstroVet-Research-Console/1.0)"}


def check_simbad_12arcsec(ra: float, dec: float) -> str:
    """Query SIMBAD within 12 arcsec with 3 distinct states: Match Found, No Match, or Unavailable."""
    cfa_url = "".join(["https://", "simbad.cfa.", "harvard.edu", "/simbad/sim-coo"])
    params = {
        "Coord": f"{ra} {dec}",
        "Radius": "12",
        "Radius.unit": "arcsec",
        "output.format": "ASCII",
    }
    try:
        r = requests.get(cfa_url, params=params, headers=HEADERS, timeout=15)
        if not r.ok:
            return f"SIMBAD query unavailable (HTTP {r.status_code}) — manual verification required via direct link"
        txt = r.text
        if "No astronomical object found" in txt or "Number of rows: 0" in txt:
            return "Query completed: No SIMBAD match found within 12.0 arcsec (does not prove object is undiscovered)"
        for line in txt.splitlines():
            if line.strip().startswith("1 |"):
                parts = [p.strip() for p in line.split("|")]
                obj_id = parts[1] if len(parts) > 1 else "Cataloged Source"
                obj_type = parts[2] if len(parts) > 2 else ""
                suffix = f" ({obj_type})" if obj_type else ""
                return f"SIMBAD match found: {obj_id}{suffix} (does not confirm object nature)"
        return "SIMBAD query unavailable (unrecognized response format) — manual verification required via direct link"
    except Exception as exc:
        return f"SIMBAD query unavailable ({type(exc).__name__}) — manual verification required via direct link"




def fetch_hips_cutout_with_meta(hips_id: str, ra: float, dec: float, fov_deg: float = 0.03) -> dict | None:
    """Fetch JPEG sky cutout bytes + metadata (FOV, pixel scale, UTC retrieval timestamp)."""
    url = "".join(["https://", "alasky.cds.", "unistra.fr", "/hips-image-services/hips2fits"])
    width_px = 280
    params = {
        "hips": hips_id,
        "width": width_px,
        "height": width_px,
        "fov": fov_deg,
        "projection": "TAN",
        "coordsys": "icrs",
        "ra": ra,
        "dec": dec,
        "format": "jpg",
    }
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
        if resp.ok and len(resp.content) > 500:
            fov_arcmin = fov_deg * 60.0
            pix_scale = (fov_deg * 3600.0) / width_px
            ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            return {
                "raw_bytes": resp.content,
                "fov_arcmin": fov_arcmin,
                "fov_arcsec": fov_deg * 3600.0,
                "pix_scale_arcsec": pix_scale,
                "retrieved_utc": ts_utc,
                "center_ra": ra,
                "center_dec": dec,
            }
    except Exception:
        return None
    return None


def render_annotated_cutout(
    cutout_meta: dict,
    survey_title: str,
    target_ra: float,
    target_dec: float,
    outer_neighbors: list[dict] | None = None,
) -> bytes | None:
    """Overlay Gaia target crosshair, 5\"/15\" circles, and outer-annulus neighbor markers."""
    if not cutout_meta or not cutout_meta.get("raw_bytes"):
        return None

    img = Image.open(io.BytesIO(cutout_meta["raw_bytes"])).convert("RGB")
    half_fov = cutout_meta["fov_arcsec"] / 2.0

    fig, ax = plt.subplots(figsize=(3.4, 3.6), dpi=140)
    fig.patch.set_facecolor("#0e1117")
    ax.imshow(img, extent=[half_fov, -half_fov, -half_fov, half_fov], origin="upper")

    cos_dec = math.cos(math.radians(cutout_meta["center_dec"]))
    t_dx = (target_ra - cutout_meta["center_ra"]) * cos_dec * 3600.0
    t_dy = (target_dec - cutout_meta["center_dec"]) * 3600.0

    c_in = Circle((t_dx, t_dy), 5.0, fill=False, edgecolor="#38bdf8", linewidth=1.1, linestyle="-")
    c_out = Circle((t_dx, t_dy), 15.0, fill=False, edgecolor="#f59e0b", linewidth=1.0, linestyle="--")
    ax.add_patch(c_in)
    ax.add_patch(c_out)

    ax.scatter([t_dx], [t_dy], marker="+", s=85, color="#22d3ee", linewidths=1.3, zorder=5, label="Gaia Target")

    if outer_neighbors:
        nx = [(n["ra"] - cutout_meta["center_ra"]) * cos_dec * 3600.0 for n in outer_neighbors]
        ny = [(n["dec"] - cutout_meta["center_dec"]) * 3600.0 for n in outer_neighbors]
        ax.scatter(
            nx,
            ny,
            marker="D",
            s=38,
            facecolors="none",
            edgecolors="#fb923c",
            linewidths=1.3,
            zorder=6,
            label="5\"–15\" Neighbor",
        )

    ax.set_xlim(half_fov, -half_fov)
    ax.set_ylim(-half_fov, half_fov)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(survey_title, color="#f8fafc", fontsize=8.5, pad=5)
    ax.legend(
        loc="lower right",
        fontsize=6.2,
        facecolor="#0f172a",
        edgecolor="#334155",
        labelcolor="#f8fafc",
        framealpha=0.82,
    )

    buf = io.BytesIO()
    plt.tight_layout(pad=0.3)
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def mag_to_flux_mjy(mag: float, mag_err: float | None, zp_jy: float) -> tuple[float, float | None]:
    """Convert Vega magnitude and uncertainty to flux density (mJy)."""
    flux_mjy = zp_jy * (10.0 ** (-0.4 * mag)) * 1000.0
    if mag_err is not None and mag_err > 0:
        flux_err_mjy = flux_mjy * 0.921034 * mag_err
    else:
        flux_err_mjy = None
    return flux_mjy, flux_err_mjy


def build_sed_dataframe(ra: float, dec: float, gaia_res: dict) -> pd.DataFrame:
    """Combine measured Gaia DR3, 2MASS & AllWISE photometry with formal uncertainties."""
    sed_points = []

    for mag_k, err_k, label, wl, zp in [
        ("bp_mag", "bp_mag_err", "Gaia BP", 0.505, 3552.0),
        ("g_mag", "g_mag_err", "Gaia G", 0.623, 3229.0),
        ("rp_mag", "rp_mag_err", "Gaia RP", 0.773, 2555.0),
    ]:
        val = gaia_res.get(mag_k)
        err = gaia_res.get(err_k)
        if val is not None:
            f_mjy, f_err = mag_to_flux_mjy(float(val), err, zp)
            sed_points.append({
                "Band": label,
                "Wavelength_um": wl,
                "Mag": round(float(val), 4),
                "Mag_err": round(float(err), 4) if err is not None else None,
                "Flux_mJy": f_mjy,
                "Flux_err_mJy": f_err,
            })

    try:
        sc = SkyCoord(ra=ra * u.deg, dec=dec * u.deg, frame="icrs")
        v = Vizier(columns=["*"], row_limit=1)
        v.TIMEOUT = 25

        m_res = v.query_region(sc, radius=6 * u.arcsec, catalog="II/246/out")
        if m_res and len(m_res) > 0:
            row = m_res[0][0]
            for col, ecol, label, wl, zp in [
                ("Jmag", "e_Jmag", "2MASS J", 1.235, 1594.0),
                ("Hmag", "e_Hmag", "2MASS H", 1.662, 1024.0),
                ("Kmag", "e_Kmag", "2MASS Ks", 2.159, 666.7),
            ]:
                if col in row.colnames and pd.notna(row[col]):
                    mag = float(row[col])
                    m_err = float(row[ecol]) if (ecol in row.colnames and pd.notna(row[ecol])) else None
                    f_mjy, f_err = mag_to_flux_mjy(mag, m_err, zp)
                    sed_points.append({
                        "Band": label,
                        "Wavelength_um": wl,
                        "Mag": round(mag, 4),
                        "Mag_err": round(m_err, 4) if m_err is not None else None,
                        "Flux_mJy": f_mjy,
                        "Flux_err_mJy": f_err,
                    })

        w_res = v.query_region(sc, radius=6 * u.arcsec, catalog="II/328/allwise")
        if w_res and len(w_res) > 0:
            row = w_res[0][0]
            for col, ecol, label, wl, zp in [
                ("W1mag", "e_W1mag", "WISE W1", 3.35, 309.54),
                ("W2mag", "e_W2mag", "WISE W2", 4.60, 171.787),
                ("W3mag", "e_W3mag", "WISE W3", 11.56, 31.674),
                ("W4mag", "e_W4mag", "WISE W4", 22.09, 8.363),
            ]:
                if col in row.colnames and pd.notna(row[col]):
                    mag = float(row[col])
                    m_err = float(row[ecol]) if (ecol in row.colnames and pd.notna(row[ecol])) else None
                    f_mjy, f_err = mag_to_flux_mjy(mag, m_err, zp)
                    sed_points.append({
                        "Band": label,
                        "Wavelength_um": wl,
                        "Mag": round(mag, 4),
                        "Mag_err": round(m_err, 4) if m_err is not None else None,
                        "Flux_mJy": f_mjy,
                        "Flux_err_mJy": f_err,
                    })
    except Exception:
        pass

    return pd.DataFrame(sed_points)


def render_sed_plot(sed_df: pd.DataFrame, target_label: str) -> bytes | None:
    """Create dark-mode scientific SED plot with 1-sigma flux error bars."""
    if sed_df is None or sed_df.empty:
        return None

    fig, ax = plt.subplots(figsize=(6.2, 3.9), dpi=140)
    fig.patch.set_facecolor("#0e1117")
    ax.set_facecolor("#111827")

    ax.plot(sed_df["Wavelength_um"], sed_df["Flux_mJy"], color="#38bdf8", linewidth=1.6, alpha=0.8, zorder=2)

    yerr = sed_df["Flux_err_mJy"].fillna(0.0).values if "Flux_err_mJy" in sed_df.columns else None
    ax.errorbar(
        sed_df["Wavelength_um"],
        sed_df["Flux_mJy"],
        yerr=yerr,
        fmt="o",
        color="#f59e0b",
        ecolor="#fbbf24",
        elinewidth=1.1,
        capsize=3,
        markersize=6,
        zorder=3,
    )

    for _, r in sed_df.iterrows():
        ax.annotate(
            r["Band"].replace("Gaia ", "").replace("2MASS ", "").replace("WISE ", ""),
            (r["Wavelength_um"], r["Flux_mJy"]),
            textcoords="offset points",
            xytext=(0, 8),
            ha="center",
            fontsize=7.5,
            color="#e2e8f0",
        )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Effective Wavelength λ [μm]", color="#cbd5e1", fontsize=9)
    ax.set_ylabel("Observed Flux Density F_ν [mJy] (Uncorrected for A_V)", color="#cbd5e1", fontsize=8.5)
    ax.set_title(f"Observed SED (No Extinction Correction) — {target_label}", color="#f8fafc", fontsize=9.5, pad=10)
    ax.tick_params(colors="#94a3b8", labelsize=8)
    ax.grid(True, which="both", linestyle="--", linewidth=0.4, color="#334155")

    buf = io.BytesIO()
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def compute_gaia_hr_coords(gmag: float, bpmag: float, rpmag: float, plx_mas: float) -> tuple[float, float]:
    """Compute observed Gaia color (BP - RP) and uncorrected absolute magnitude M_G."""
    bp_rp = bpmag - rpmag
    dist_pc = 1000.0 / plx_mas
    abs_g = gmag - 5.0 * math.log10(dist_pc) + 5.0
    return bp_rp, abs_g


def render_hr_diagram(gaia_res: dict, target_label: str) -> bytes | None:
    """Plot Gaia DR3 Color-Magnitude Diagram (observed BP - RP vs uncorrected M_G)."""
    gmag = gaia_res.get("g_mag")
    bpmag = gaia_res.get("bp_mag")
    rpmag = gaia_res.get("rp_mag")
    plx = gaia_res.get("parallax")

    if gmag is None or bpmag is None or rpmag is None or plx is None or plx <= 0:
        return None

    bp_rp, abs_g = compute_gaia_hr_coords(gmag, bpmag, rpmag, plx)

    ms_x = [-0.2, 0.2, 0.6, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]
    ms_y = [0.5, 2.2, 4.2, 6.0, 8.0, 9.8, 11.4, 13.0, 14.5]

    fig, ax = plt.subplots(figsize=(5.5, 3.9), dpi=140)
    fig.patch.set_facecolor("#0e1117")
    ax.set_facecolor("#111827")

    ax.plot(
        ms_x,
        ms_y,
        color="#64748b",
        linestyle="--",
        linewidth=2.0,
        label="Empirical Main Sequence (A_V=0)",
    )
    ax.scatter(
        [bp_rp],
        [abs_g],
        color="#10b981",
        s=115,
        marker="*",
        zorder=4,
        edgecolors="white",
        linewidth=0.8,
        label=f"{target_label} (Observed)",
    )

    ax.invert_yaxis()
    ax.set_xlabel("Observed Gaia Color (G_BP - G_RP) [mag]", color="#cbd5e1", fontsize=9)
    ax.set_ylabel("Uncorrected Absolute Magnitude M_G [mag]", color="#cbd5e1", fontsize=8.5)
    ax.set_title("Gaia DR3 CMD (No Interstellar Extinction Applied)", color="#f8fafc", fontsize=9.5, pad=10)
    ax.tick_params(colors="#94a3b8", labelsize=8)
    ax.grid(True, linestyle="--", linewidth=0.4, color="#334155")
    ax.legend(facecolor="#1e293b", edgecolor="#334155", labelcolor="#f8fafc", fontsize=7.5)

    buf = io.BytesIO()
    plt.tight_layout()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()