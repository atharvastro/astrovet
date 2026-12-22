export interface Band { id: string; label: string; lam: number; zp: number; sys: 'Gaia' | '2MASS' | 'WISE'; }

/** Effective wavelength (µm) and Vega zero-point flux density (Jy). */
export const BANDS: Band[] = [
  { id: 'BP', label: 'BP', lam: 0.5110, zp: 3552.01, sys: 'Gaia' },
  { id: 'G', label: 'G', lam: 0.6218, zp: 3228.75, sys: 'Gaia' },
  { id: 'RP', label: 'RP', lam: 0.7769, zp: 2554.95, sys: 'Gaia' },
  { id: 'J', label: 'J', lam: 1.235, zp: 1594, sys: '2MASS' },
  { id: 'H', label: 'H', lam: 1.662, zp: 1024, sys: '2MASS' },
  { id: 'Ks', label: 'Ks', lam: 2.159, zp: 666.7, sys: '2MASS' },
  { id: 'W1', label: 'W1', lam: 3.3526, zp: 309.540, sys: 'WISE' },
  { id: 'W2', label: 'W2', lam: 4.6028, zp: 171.787, sys: 'WISE' },
  { id: 'W3', label: 'W3', lam: 11.5608, zp: 31.674, sys: 'WISE' },
  { id: 'W4', label: 'W4', lam: 22.0883, zp: 8.363, sys: 'WISE' },
];

export type MagTable = Record<string, number | null | undefined>;
export interface SedPoint { band: Band; mag: number; lamFlam: number; }

const C_UM_PER_S = 2.99792458e14;

export function sedPoints(m: MagTable): SedPoint[] {
  const out: SedPoint[] = [];
  for (const band of BANDS) {
    const mag = m[band.id];
    if (typeof mag !== 'number' || !Number.isFinite(mag)) continue;
    const fnuCgs = band.zp * Math.pow(10, -0.4 * mag) * 1e-23;   // erg s^-1 cm^-2 Hz^-1
    out.push({ band, mag, lamFlam: (C_UM_PER_S / band.lam) * fnuCgs });
  }
  return out;
}

const W = 360, H = 250, ML = 54, MR = 10, MT = 10, MB = 42;
const SLATE = '#0F172A', COBALT = '#1D4ED8', GRID = '#E2E8F0', AXIS = '#94A3B8';

export function renderSed(points: SedPoint[]): string {
  const x0 = Math.log10(0.4), x1 = Math.log10(30);
  const px = (lam: number) => ML + ((Math.log10(lam) - x0) / (x1 - x0)) * (W - ML - MR);
  let ymin = -14, ymax = -10;
  if (points.length) {
    const ys = points.map((p) => Math.log10(p.lamFlam));
    ymin = Math.floor(Math.min(...ys)); ymax = Math.ceil(Math.max(...ys));
    if (ymax - ymin < 2) { ymin -= 1; ymax += 1; }
  }
  const py = (v: number) => MT + (1 - (Math.log10(v) - ymin) / (ymax - ymin)) * (H - MT - MB);
  const pyLog = (l: number) => MT + (1 - (l - ymin) / (ymax - ymin)) * (H - MT - MB);

  let g = '';
  for (let d = ymin; d <= ymax; d++) {
    const y = pyLog(d).toFixed(1);
    g += `<line x1="${ML}" x2="${W - MR}" y1="${y}" y2="${y}" stroke="${GRID}"/>`
       + `<text x="${ML - 6}" y="${Number(y) + 3.5}" text-anchor="end" class="t">1e${d}</text>`;
  }
  for (const t of [0.5, 1, 2, 5, 10, 20]) {
    const x = px(t).toFixed(1);
    g += `<line y1="${MT}" y2="${H - MB}" x1="${x}" x2="${x}" stroke="${GRID}"/>`
       + `<text x="${x}" y="${H - MB + 13}" text-anchor="middle" class="t">${t}</text>`;
  }
  g += `<rect x="${ML}" y="${MT}" width="${W - ML - MR}" height="${H - MT - MB}" fill="none" stroke="${AXIS}"/>`;
  g += `<text x="${(ML + W - MR) / 2}" y="${H - 14}" text-anchor="middle" class="l">λ (µm)</text>`;
  g += `<text transform="translate(12 ${(MT + H - MB) / 2}) rotate(-90)" text-anchor="middle" class="l">λFλ (erg s⁻¹ cm⁻²)</text>`;

  if (!points.length) {
    g += `<text x="${(ML + W - MR) / 2}" y="${(MT + H - MB) / 2}" text-anchor="middle" class="l">No photometry loaded</text>`;
  } else {
    const sorted = [...points].sort((a, b) => a.band.lam - b.band.lam);
    g += `<polyline fill="none" stroke="${AXIS}" stroke-width="1" points="${sorted.map((p) => `${px(p.band.lam).toFixed(1)},${py(p.lamFlam).toFixed(1)}`).join(' ')}"/>`;
    for (const p of sorted) {
      const x = px(p.band.lam), y = py(p.lamFlam);
      if (p.band.sys === 'Gaia') g += `<circle cx="${x}" cy="${y}" r="3.4" fill="${COBALT}"/>`;
      else if (p.band.sys === '2MASS') g += `<rect x="${x - 3.2}" y="${y - 3.2}" width="6.4" height="6.4" fill="${SLATE}"/>`;
      else g += `<path d="M${x},${y - 4} L${x + 4},${y + 3} L${x - 4},${y + 3} Z" fill="#fff" stroke="${COBALT}" stroke-width="1.4"/>`;
      g += `<title>${p.band.sys} ${p.band.label}: ${p.mag.toFixed(3)} mag, λFλ = ${p.lamFlam.toExponential(2)}</title>`;
    }
  }
  // legend
  const lg = (x: number, shape: string, label: string) => `${shape}<text x="${x + 9}" y="${H - 2}" class="t">${label}</text>`;
  g += lg(ML, `<circle cx="${ML}" cy="${H - 5}" r="3" fill="${COBALT}"/>`, 'Gaia')
     + lg(ML + 54, `<rect x="${ML + 50}" y="${H - 8}" width="6" height="6" fill="${SLATE}"/>`, '2MASS')
     + lg(ML + 120, `<path d="M${ML + 120},${H - 8} l3.5,6 h-7 z" fill="#fff" stroke="${COBALT}" stroke-width="1.2"/>`, 'AllWISE');

  return `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Observed spectral energy distribution">
<style>.t{font:10px Consolas,"JetBrains Mono",monospace;fill:#475569}.l{font:11px -apple-system,"Segoe UI",Arial,sans-serif;fill:#0F172A}</style>${g}</svg>`;
}
