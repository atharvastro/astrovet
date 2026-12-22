import { ENDPOINTS, type Release } from './config';

export interface GaiaSource {
  sourceId: string;
  ra: number; dec: number;
  parallax: number | null; parallaxError: number | null;
  pmra: number | null; pmdec: number | null;
  ruwe: number | null;
  g: number | null; bp: number | null; rp: number | null;
  sep: number; // arcsec from the query position
}

/** Minimal RFC-4180 CSV parser. Source IDs stay strings, avoiding 64-bit float loss. */
export function parseCsv(text: string): Record<string, string>[] {
  const rows: string[][] = [];
  let row: string[] = [], field = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else q = false; }
      else field += c;
    } else if (c === '"') q = true;
    else if (c === ',') { row.push(field); field = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++;
      row.push(field); field = '';
      if (row.length > 1 || row[0] !== '') rows.push(row);
      row = [];
    } else field += c;
  }
  if (field !== '' || row.length) { row.push(field); rows.push(row); }
  const head = rows.shift() ?? [];
  return rows.map((r) => Object.fromEntries(head.map((h, i) => [h, r[i] ?? ''])));
}

async function tap(endpoint: string, adql: string, timeoutMs = 30000): Promise<Record<string, string>[]> {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ REQUEST: 'doQuery', LANG: 'ADQL', FORMAT: 'csv', QUERY: adql }),
      signal: ctl.signal,
    });
    const body = await res.text();
    if (!res.ok) throw new Error(`TAP HTTP ${res.status}: ${body.replace(/<[^>]+>/g, ' ').trim().slice(0, 160)}`);
    return parseCsv(body);
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw new Error('TAP request timed out');
    throw e;
  } finally {
    clearTimeout(timer);
  }
}

const num = (s: string | undefined): number | null => {
  if (s === undefined || s === '' || s.toLowerCase() === 'null' || s.toLowerCase() === 'nan') return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
};

export async function coneSearch(rel: Release, ra: number, dec: number, radiusArcsec: number): Promise<GaiaSource[]> {
  const adql = `SELECT TOP 500 source_id, ra, dec, parallax, parallax_error, pmra, pmdec, ruwe,
  phot_g_mean_mag, phot_bp_mean_mag, phot_rp_mean_mag,
  3600*DISTANCE(POINT('ICRS',ra,dec), POINT('ICRS',${ra},${dec})) AS sep_arcsec
FROM ${rel.sourceTable}
WHERE 1=CONTAINS(POINT('ICRS',ra,dec), CIRCLE('ICRS',${ra},${dec},${radiusArcsec / 3600}))
ORDER BY sep_arcsec ASC`;
  const rows = await tap(ENDPOINTS.gaiaTap, adql);
  return rows.map((r) => ({
    sourceId: r.source_id, ra: Number(r.ra), dec: Number(r.dec),
    parallax: num(r.parallax), parallaxError: num(r.parallax_error),
    pmra: num(r.pmra), pmdec: num(r.pmdec), ruwe: num(r.ruwe),
    g: num(r.phot_g_mean_mag), bp: num(r.phot_bp_mean_mag), rp: num(r.phot_rp_mean_mag),
    sep: Number(r.sep_arcsec),
  }));
}

/** DSC-Combmod galaxy probability for one source; null if unavailable. */
export async function fetchDscGalaxy(rel: Release, sourceId: string): Promise<number | null> {
  if (!/^\d+$/.test(sourceId)) return null;
  const rows = await tap(ENDPOINTS.gaiaTap,
    `SELECT TOP 1 classprob_dsc_combmod_galaxy FROM ${rel.classTable} WHERE source_id = ${sourceId}`);
  return rows.length ? num(rows[0].classprob_dsc_combmod_galaxy) : null;
}

export interface SurveyMags { J: number | null; H: number | null; Ks: number | null; W1: number | null; W2: number | null; W3: number | null; W4: number | null; }
const GOOD_2MASS = /[A-F]/, GOOD_WISE = /[ABC]/;

/** Nearest 2MASS PSC and AllWISE match within 4″ (VizieR), upper limits removed via quality flags. */
export async function fetchSurveyMags(ra: number, dec: number): Promise<{ mags: SurveyMags; notes: string[] }> {
  const r = 4 / 3600, notes: string[] = [];
  const mags: SurveyMags = { J: null, H: null, Ks: null, W1: null, W2: null, W3: null, W4: null };
  const where = `1=CONTAINS(POINT('ICRS',"RAJ2000","DEJ2000"), CIRCLE('ICRS',${ra},${dec},${r}))`;
  const [tm, wi] = await Promise.allSettled([
    tap(ENDPOINTS.vizierTap, `SELECT TOP 1 "Jmag","Hmag","Kmag","Qflg" FROM "II/246/out" WHERE ${where}
ORDER BY DISTANCE(POINT('ICRS',"RAJ2000","DEJ2000"), POINT('ICRS',${ra},${dec}))`),
    tap(ENDPOINTS.vizierTap, `SELECT TOP 1 "W1mag","W2mag","W3mag","W4mag","qph" FROM "II/328/allwise" WHERE ${where}
ORDER BY DISTANCE(POINT('ICRS',"RAJ2000","DEJ2000"), POINT('ICRS',${ra},${dec}))`),
  ]);
  if (tm.status === 'fulfilled' && tm.value[0]) {
    const x = tm.value[0], q = x.Qflg ?? '';
    (['J', 'H', 'Ks'] as const).forEach((b, i) => {
      const v = num(x[['Jmag', 'Hmag', 'Kmag'][i]]);
      if (v !== null && GOOD_2MASS.test(q[i] ?? 'A')) mags[b] = v;
    });
  } else if (tm.status === 'rejected') notes.push(`2MASS: ${(tm.reason as Error).message}`);
  if (wi.status === 'fulfilled' && wi.value[0]) {
    const x = wi.value[0], q = x.qph ?? '';
    (['W1', 'W2', 'W3', 'W4'] as const).forEach((b, i) => {
      const v = num(x[`${b}mag`]);
      if (v !== null && GOOD_WISE.test(q[i] ?? 'A')) mags[b] = v;
    });
  } else if (wi.status === 'rejected') notes.push(`AllWISE: ${(wi.reason as Error).message}`);
  return { mags, notes };
}
