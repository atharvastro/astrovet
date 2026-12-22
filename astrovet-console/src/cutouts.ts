import { ENDPOINTS, INNER_ARCSEC, OUTER_ARCSEC, SURVEYS } from './config';
import { offsetArcsec } from './coords';
import type { GaiaSource } from './gaia';

const PX = 400;

export function buildTiles(root: HTMLElement): void {
  root.innerHTML = SURVEYS.map((s) => `
    <figure class="tile" data-id="${s.id}">
      <div class="frame"><div class="msg">No image</div><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"></svg></div>
      <figcaption><b>${s.label}</b><span title="HiPS ${s.hips}">${s.hips}</span></figcaption>
    </figure>`).join('');
}

function url(hips: string, ra: number, dec: number, fovArcsec: number): string {
  const q = new URLSearchParams({
    hips, width: String(PX), height: String(PX), fov: String(fovArcsec / 3600),
    projection: 'TAN', coordsys: 'icrs', rotation_angle: '0.0', ra: String(ra), dec: String(dec),
    format: 'jpg', stretch: 'asinh', cmap: 'Greys_r', min_cut: '1', max_cut: '99.8',
  });
  return `${ENDPOINTS.hips2fits}?${q}`;
}

/** Crisp vector overlay: solid 5″ ring, dashed 15″ ring, crosshair ticks, Gaia source markers. */
export function overlay(fovArcsec: number, ra: number, dec: number, sources: GaiaSource[]): string {
  const k = 100 / fovArcsec, r5 = INNER_ARCSEC * k, r15 = OUTER_ARCSEC * k, c = 50;
  const halo = 'fill="none" stroke="#0F172A" stroke-opacity=".6" stroke-width="3.2" vector-effect="non-scaling-stroke"';
  const line = 'fill="none" stroke="#fff" stroke-width="1.2" vector-effect="non-scaling-stroke"';
  const both = (el: (a: string, extra?: string) => string, extra = '') => el(halo, extra) + el(line, extra);
  const circle = (r: number) => (a: string, extra = '') => `<circle cx="${c}" cy="${c}" r="${r}" ${a} ${extra}/>`;
  const gap = 1.2;
  const cross = (a: string) =>
    `<path d="M${c - r5},${c} H${c - gap} M${c + gap},${c} H${c + r5} M${c},${c - r5} V${c - gap} M${c},${c + gap} V${c + r5}" ${a}/>`;
  let out = both(circle(r5)) + both(circle(r15), 'stroke-dasharray="3 3"') + both(cross);
  out += `<text x="${c + r5 * 0.72}" y="${c - r5 * 0.72 - 0.8}" font-size="3.4" fill="#fff" stroke="#0F172A" stroke-width=".7" paint-order="stroke" font-family="Consolas,monospace">5″</text>`;
  out += `<text x="${c + r15 * 0.72}" y="${c - r15 * 0.72 - 0.8}" font-size="3.4" fill="#fff" stroke="#0F172A" stroke-width=".7" paint-order="stroke" font-family="Consolas,monospace">15″</text>`;
  for (const s of sources) {
    const o = offsetArcsec(s.ra, s.dec, ra, dec);
    const x = c - o.x * k, y = c - o.y * k;       // east is left
    if (x < 1 || x > 99 || y < 1 || y > 99) continue;
    const h = 1.6;
    const sq = (a: string) => `<rect x="${x - h}" y="${y - h}" width="${2 * h}" height="${2 * h}" ${a}/>`;
    out += sq('fill="none" stroke="#0F172A" stroke-opacity=".6" stroke-width="3" vector-effect="non-scaling-stroke"')
         + sq('fill="none" stroke="#7DA2FF" stroke-width="1.2" vector-effect="non-scaling-stroke"');
  }
  return out;
}

export function loadCutouts(root: HTMLElement, ra: number, dec: number, fovArcsec: number, sources: GaiaSource[]): void {
  for (const s of SURVEYS) {
    const tile = root.querySelector<HTMLElement>(`[data-id="${s.id}"]`);
    if (!tile) continue;
    const frame = tile.querySelector<HTMLElement>('.frame')!;
    frame.querySelector('img')?.remove();
    const msg = frame.querySelector<HTMLElement>('.msg')!;
    msg.textContent = 'Loading…'; msg.style.display = 'flex';
    const img = new Image();
    img.alt = `${s.label} cutout`;
    img.onload = () => { msg.style.display = 'none'; };
    img.onerror = () => { msg.textContent = `Cutout unavailable (${s.hips}). Check the HiPS id or open IRSA Finder Chart.`; img.remove(); };
    img.src = url(s.hips, ra, dec, fovArcsec);
    frame.insertBefore(img, frame.querySelector('svg'));
    frame.querySelector('svg')!.innerHTML = overlay(fovArcsec, ra, dec, sources);
  }
}

export function refreshOverlays(root: HTMLElement, ra: number, dec: number, fovArcsec: number, sources: GaiaSource[]): void {
  root.querySelectorAll('svg').forEach((svg) => { svg.innerHTML = overlay(fovArcsec, ra, dec, sources); });
}
