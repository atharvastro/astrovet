import './styles.css';
import { FALLBACK, INNER_ARCSEC, OUTER_ARCSEC, RELEASES, archiveLinks, type ReleaseId } from './config';
import { formatSexagesimal, galacticB, parseCoord, type Coord } from './coords';
import { coneSearch, fetchDscGalaxy, fetchSurveyMags, type GaiaSource } from './gaia';
import { buildTiles, loadCutouts, refreshOverlays } from './cutouts';
import { BANDS, renderSed, sedPoints, type MagTable } from './sed';
import { buildNote, type VetState } from './note';

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const form = $('query') as HTMLFormElement;
const coordInput = $('coord') as HTMLInputElement;
const runBtn = $('run') as HTMLButtonElement;
const statusEl = $('status');
const summary = $('summary');
const caveats = $('caveats');
const cutoutsEl = $('cutouts');
const fovSel = $('fov') as HTMLSelectElement;
const sedEl = $('sed');
const noteEl = $('note') as HTMLTextAreaElement;

let release: ReleaseId = 'dr4';
let runId = 0;
let last: { coord: Coord; sources: GaiaSource[] } | null = null;

const stamp = () => new Date().toISOString().slice(11, 19);
const log: string[] = [];
function say(msg: string, err = false): void {
  log.push(`[${stamp()}] ${msg}`);
  statusEl.textContent = log.slice(-3).join('\n');
  statusEl.classList.toggle('err', err);
}

const fmt = (n: number | null | undefined, d: number) => (n === null || n === undefined ? '—' : n.toFixed(d));

interface Row { label: string; value: string; flag?: boolean; sub?: string; }

function renderSummary(rows: Row[]): void {
  summary.innerHTML = rows.map((r) => `
    <tr class="${r.flag ? 'flag' : ''}"><th scope="row">${r.label}</th>
    <td>${r.value}${r.sub ? `<small class="sub">${r.sub}</small>` : ''}</td></tr>`).join('');
}

const EMPTY_ROWS: Row[] = [
  { label: 'Target Source ID', value: '—' }, { label: 'Target position (ICRS)', value: '—' },
  { label: `Inner 0–${INNER_ARCSEC}″ count`, value: '—' }, { label: `Outer ${INNER_ARCSEC}–${OUTER_ARCSEC}″ count`, value: '—' },
  { label: 'Parallax', value: '—' }, { label: 'Distance (1/ϖ)', value: '—' }, { label: 'RUWE', value: '—' },
  { label: 'Galactic latitude b', value: '—' }, { label: 'DSC GalProb', value: '—' },
];

caveats.innerHTML = `<strong>Caveats</strong><ol>
<li>Counts are Gaia detections at the catalogue epoch; blends closer than about 0.5″ are usually unresolved, and crowded fields are incomplete. The inner count includes the target.</li>
<li>Distance is naive 1/parallax with no zero-point correction. It is only meaningful for parallax_over_error ≳ 5–10; use a Bayesian estimate otherwise.</li>
<li>RUWE &gt; 1.4 indicates a poor single-star astrometric fit (unresolved companion, extended or contaminated source). It is a flag, not a rejection.</li>
<li>DSC GalProb is the DSC-Combmod galaxy probability. It is prior-dominated and has low purity for faint sources; treat it as a hint.</li>
<li>2MASS and AllWISE magnitudes are the nearest match within 4″ with upper limits removed. Proper motion can shift matches for nearby stars.</li></ol>`;

function setLinks(c?: Coord): void {
  $('archive-links').innerHTML = archiveLinks(c?.ra, c?.dec)
    .map((l) => `<a href="${l.href}" target="_blank" rel="noopener noreferrer">${l.label}</a>`).join('');
}

function markRelease(): void {
  document.querySelectorAll<HTMLButtonElement>('[data-release]').forEach((b) =>
    b.setAttribute('aria-checked', String(b.dataset.release === release)));
}

async function queryWithFallback(c: Coord, id: ReleaseId): Promise<{ id: ReleaseId; sources: GaiaSource[] }> {
  try {
    const rel = RELEASES[id];
    say(`${rel.label} cone search r=${OUTER_ARCSEC}″ at ${c.ra.toFixed(6)} ${c.dec.toFixed(6)} …`);
    return { id, sources: await coneSearch(rel, c.ra, c.dec, OUTER_ARCSEC) };
  } catch (e) {
    const fb = FALLBACK[id];
    if (!fb) throw e;
    say(`${RELEASES[id].label} failed: ${(e as Error).message}. Falling back to ${RELEASES[fb].label}.`, true);
    return { id: fb, sources: await coneSearch(RELEASES[fb], c.ra, c.dec, OUTER_ARCSEC) };
  }
}

async function run(): Promise<void> {
  const me = ++runId;
  let coord: Coord;
  try {
    coord = parseCoord(coordInput.value);
    coordInput.removeAttribute('aria-invalid');
  } catch (e) {
    coordInput.setAttribute('aria-invalid', 'true');
    say((e as Error).message, true);
    return;
  }
  runBtn.disabled = true;
  setLinks(coord);
  renderSummary(EMPTY_ROWS);
  sedEl.innerHTML = renderSed([]);
  noteEl.value = '';
  last = { coord, sources: [] };
  loadCutouts(cutoutsEl, coord.ra, coord.dec, Number(fovSel.value), []);

  try {
    const { id, sources } = await queryWithFallback(coord, release);
    if (me !== runId) return;
    const rel = RELEASES[id];
    last = { coord, sources };
    refreshOverlays(cutoutsEl, coord.ra, coord.dec, Number(fovSel.value), sources);

    const inner = sources.filter((s) => s.sep <= INNER_ARCSEC);
    const outer = sources.filter((s) => s.sep > INNER_ARCSEC && s.sep <= OUTER_ARCSEC);
    const target = inner[0] ?? null;
    const b = galacticB(coord.ra, coord.dec);
    const poe = target && target.parallax !== null && target.parallaxError ? target.parallax / target.parallaxError : null;
    const dist = target && target.parallax !== null && target.parallax > 0 ? 1000 / target.parallax : null;
    say(`${rel.label}: ${sources.length} source(s) within ${OUTER_ARCSEC}″; target ${target ? target.sourceId : 'not found'}.`);

    const baseRows = (dsc: number | null): Row[] => [
      { label: 'Target Source ID', value: target?.sourceId ?? '—', sub: rel.label },
      { label: 'Target position (ICRS)', value: target ? `${target.ra.toFixed(6)}<br>${target.dec.toFixed(6)}` : '—', sub: target ? formatSexagesimal(target) : undefined },
      { label: `Inner 0–${INNER_ARCSEC}″ count`, value: String(inner.length), flag: inner.length > 1, sub: 'incl. target' },
      { label: `Outer ${INNER_ARCSEC}–${OUTER_ARCSEC}″ count`, value: String(outer.length), flag: outer.length > 0 },
      { label: 'Parallax', value: target ? `${fmt(target.parallax, 3)} <span class="unit">± ${fmt(target.parallaxError, 3)} mas</span>` : '—', flag: poe !== null && poe < 5, sub: poe !== null ? `ϖ/σ = ${poe.toFixed(1)}` : undefined },
      { label: 'Distance (1/ϖ)', value: dist !== null ? `${dist.toFixed(dist < 100 ? 1 : 0)} <span class="unit">pc</span>` : '—', sub: poe !== null && poe < 5 ? 'unreliable at low ϖ/σ' : undefined },
      { label: 'RUWE', value: fmt(target?.ruwe, 2), flag: target?.ruwe != null && target.ruwe > 1.4, sub: 'flag threshold 1.4' },
      { label: 'Galactic latitude b', value: `${b.toFixed(2)} <span class="unit">deg</span>`, flag: Math.abs(b) < 10 },
      { label: 'DSC GalProb', value: dsc === null ? '…' : dsc.toFixed(3), flag: dsc !== null && dsc > 0.5 },
    ];
    renderSummary(baseRows(null));

    const mags: MagTable = target ? { G: target.g, BP: target.bp, RP: target.rp } : {};
    const draw = (): VetState => {
      const pts = sedPoints(mags);
      sedEl.innerHTML = renderSed(pts);
      return { releaseLabel: rel.label, ra: coord.ra, dec: coord.dec, target, nInner: inner.length, nOuter: outer.length, b,
        distancePc: dist, plxOverErr: poe, dscGalaxy: dscVal, bandsFound: pts.map((p) => p.band.label), nBands: BANDS.length };
    };
    let dscVal: number | null = null;
    noteEl.value = buildNote(draw());

    if (target) {
      const [dsc, phot] = await Promise.allSettled([fetchDscGalaxy(rel, target.sourceId), fetchSurveyMags(target.ra, target.dec)]);
      if (me !== runId) return;
      if (dsc.status === 'fulfilled') dscVal = dsc.value;
      else say(`DSC lookup failed: ${(dsc.reason as Error).message}`, true);
      if (phot.status === 'fulfilled') {
        Object.assign(mags, phot.value.mags);
        phot.value.notes.forEach((n) => say(n, true));
      } else say(`Photometry lookup failed: ${(phot.reason as Error).message}`, true);
    }
    renderSummary(baseRows(dscVal));
    noteEl.value = buildNote(draw());
    say('Done.');
  } catch (e) {
    if (me === runId) say(`Query failed: ${(e as Error).message}`, true);
  } finally {
    if (me === runId) runBtn.disabled = false;
  }
}

form.addEventListener('submit', (ev) => { ev.preventDefault(); void run(); });
document.querySelectorAll<HTMLButtonElement>('[data-release]').forEach((b) =>
  b.addEventListener('click', () => { release = b.dataset.release as ReleaseId; markRelease(); }));
fovSel.addEventListener('change', () => {
  if (last) loadCutouts(cutoutsEl, last.coord.ra, last.coord.dec, Number(fovSel.value), last.sources);
});
$('copy').addEventListener('click', async () => {
  if (!noteEl.value) return;
  try { await navigator.clipboard.writeText(noteEl.value); say('Note copied to clipboard.'); }
  catch { noteEl.select(); document.execCommand('copy'); say('Note copied (fallback).'); }
});

buildTiles(cutoutsEl);
setLinks();
renderSummary(EMPTY_ROWS);
sedEl.innerHTML = renderSed([]);
markRelease();
