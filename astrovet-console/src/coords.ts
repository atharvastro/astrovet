export interface Coord { ra: number; dec: number; }

/** Parse "ra dec" in decimal degrees, or sexagesimal (RA hours, Dec degrees). Throws on bad input. */
export function parseCoord(input: string): Coord {
  const raw = input.trim();
  if (!raw) throw new Error('Enter an ICRS position.');
  const hasH = /h/i.test(raw);
  const tokens = raw.replace(/[,;]/g, ' ').replace(/[hdms°′″'":]/gi, ' ').trim().split(/\s+/);
  const nums = tokens.map(Number);
  if (nums.some((n) => !Number.isFinite(n))) throw new Error('Could not read the position; check the number format.');

  let ra: number, dec: number;
  if (tokens.length === 2) {
    ra = nums[0]; dec = nums[1];
    if (hasH) ra *= 15;
  } else if (tokens.length === 6) {
    ra = (nums[0] + nums[1] / 60 + nums[2] / 3600) * 15;
    const neg = tokens[3].startsWith('-');
    dec = (neg ? -1 : 1) * (Math.abs(nums[3]) + nums[4] / 60 + nums[5] / 3600);
  } else {
    throw new Error('Expected "RA Dec" (2 values) or "hh mm ss ±dd mm ss" (6 values).');
  }
  if (ra < 0 || ra >= 360) throw new Error('RA out of range (0–360°, or 0–24 h in sexagesimal).');
  if (dec < -90 || dec > 90) throw new Error('Dec out of range (−90° to +90°).');
  return { ra, dec };
}

export function formatSexagesimal({ ra, dec }: Coord): string {
  const h = ra / 15, hh = Math.floor(h), hm = Math.floor((h - hh) * 60), hs = ((h - hh) * 60 - hm) * 60;
  const s = Math.sign(dec) < 0 ? '-' : '+', a = Math.abs(dec);
  const dd = Math.floor(a), dm = Math.floor((a - dd) * 60), ds = ((a - dd) * 60 - dm) * 60;
  const p = (n: number, w = 2) => String(n).padStart(w, '0');
  return `${p(hh)} ${p(hm)} ${hs.toFixed(2).padStart(5, '0')}  ${s}${p(dd)} ${p(dm)} ${ds.toFixed(1).padStart(4, '0')}`;
}

/** Galactic latitude b (deg) from ICRS, using the J2000 north galactic pole. */
export function galacticB(ra: number, dec: number): number {
  const d2r = Math.PI / 180;
  const raG = 192.85948 * d2r, decG = 27.12825 * d2r;
  const sinB = Math.sin(dec * d2r) * Math.sin(decG) + Math.cos(dec * d2r) * Math.cos(decG) * Math.cos(ra * d2r - raG);
  return Math.asin(sinB) / d2r;
}

/** Tangent-plane offset (arcsec) of (ra, dec) from a centre: x east, y north. */
export function offsetArcsec(ra: number, dec: number, ra0: number, dec0: number): { x: number; y: number } {
  const d2r = Math.PI / 180;
  let dra = ra - ra0;
  if (dra > 180) dra -= 360;
  if (dra < -180) dra += 360;
  return { x: dra * Math.cos(dec0 * d2r) * 3600, y: (dec - dec0) * 3600 };
}
