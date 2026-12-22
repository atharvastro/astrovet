import type { GaiaSource } from './gaia';

export interface VetState {
  releaseLabel: string;
  ra: number; dec: number;
  target: GaiaSource | null;
  nInner: number; nOuter: number;
  b: number;
  distancePc: number | null;
  plxOverErr: number | null;
  dscGalaxy: number | null;
  bandsFound: string[];
  nBands: number;
}

export function flags(s: VetState): string[] {
  const f: string[] = [];
  if (!s.target) return ['no Gaia source within 5"'];
  if (s.target.ruwe !== null && s.target.ruwe > 1.4) f.push('RUWE>1.4');
  if (s.nInner > 1) f.push('Gaia neighbour <5"');
  if (s.nOuter > 0) f.push('sources at 5-15"');
  if (s.plxOverErr === null || s.plxOverErr < 5) f.push('parallax S/N<5');
  if (Math.abs(s.b) < 10) f.push('|b|<10 deg');
  if (s.dscGalaxy !== null && s.dscGalaxy > 0.5) f.push('DSC galaxy prob>0.5');
  return f;
}

const f = (n: number | null, d: number) => (n === null ? 'n/a' : n.toFixed(d));

/** Three plain-text lines for pasting into Zooniverse Talk. */
export function buildNote(s: VetState): string {
  const t = s.target;
  const l1 = t
    ? `[AstroVet] ${s.releaseLabel} ${t.sourceId} | ICRS ${t.ra.toFixed(5)} ${t.dec.toFixed(5)} | G=${f(t.g, 2)} | plx=${f(t.parallax, 3)}+/-${f(t.parallaxError, 3)} mas (1/plx=${f(s.distancePc, 0)} pc) | RUWE=${f(t.ruwe, 2)}`
    : `[AstroVet] ${s.releaseLabel} | query ICRS ${s.ra.toFixed(5)} ${s.dec.toFixed(5)} | no Gaia source within 5"`;
  const l2 = `Neighbours: ${s.nInner} within 5" (incl. target), ${s.nOuter} within 5-15" | b=${s.b.toFixed(2)} deg | DSC galaxy prob=${f(s.dscGalaxy, 3)}`;
  const fl = flags(s);
  const l3 = `Flags: ${fl.length ? fl.join(', ') : 'none'} | SED bands: ${s.bandsFound.length ? s.bandsFound.join(',') : 'none'} (${s.bandsFound.length}/${s.nBands}) | Automated screen only; check cutouts.`;
  return [l1, l2, l3].join('\n');
}
