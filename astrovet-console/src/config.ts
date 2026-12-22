export type ReleaseId = 'dr4' | 'dr3';

export interface Release {
  id: ReleaseId;
  label: string;
  role: 'Primary' | 'Fallback';
  epoch: number;
  sourceTable: string;
  /** Table holding DSC class probabilities (classprob_dsc_combmod_galaxy). */
  classTable: string;
}

export const RELEASES: Record<ReleaseId, Release> = {
  dr4: { id: 'dr4', label: 'Gaia DR4', role: 'Primary', epoch: 2017.5,
         sourceTable: 'gaiadr4.gaia_source', classTable: 'gaiadr4.ap_class' },
  dr3: { id: 'dr3', label: 'Gaia DR3', role: 'Fallback', epoch: 2016.0,
         sourceTable: 'gaiadr3.gaia_source', classTable: 'gaiadr3.astrophysical_parameters' },
};

/** If the selected release errors out, retry with this one. */
export const FALLBACK: Record<ReleaseId, ReleaseId | null> = { dr4: 'dr3', dr3: null };

export const ENDPOINTS = {
  gaiaTap: 'https://gea.esac.esa.int/tap-server/tap/sync',
  vizierTap: 'https://tapvizier.cds.unistra.fr/TAPVizieR/tap/sync',
  hips2fits: 'https://alasky.cds.unistra.fr/hips-image-services/hips2fits',
};

export const INNER_ARCSEC = 5;
export const OUTER_ARCSEC = 15;

export interface Survey { id: string; label: string; hips: string; }
export const SURVEYS: Survey[] = [
  { id: 'dss2r', label: 'DSS2 Red', hips: 'CDS/P/DSS2/red' },
  { id: '2massj', label: '2MASS J', hips: 'CDS/P/2MASS/J' },
  { id: 'unwise1', label: 'unWISE W1', hips: 'CDS/P/unWISE/W1' },
  // No unWISE W3 HiPS id was verified; AllWISE W3 (12 µm) is used. Swap the id here if you have one.
  { id: 'wise3', label: 'WISE W3', hips: 'CDS/P/allWISE/W3' },
];

/** Disk Detective link. Replace with the exact TYGO URL if it differs from the project page. */
export const DISK_DETECTIVE_URL = 'https://www.zooniverse.org/projects/ssilverberg/disk-detective';

export function archiveLinks(ra?: number, dec?: number): { label: string; href: string }[] {
  const pos = ra !== undefined && dec !== undefined ? `${ra.toFixed(6)}${dec < 0 ? '' : '+'}${dec.toFixed(6)}` : '';
  return [
    { label: 'ESA Gaia', href: 'https://gea.esac.esa.int/archive/' },
    { label: 'SIMBAD (CfA)', href: pos
        ? `https://simbad.cfa.harvard.edu/simbad/sim-coo?Coord=${encodeURIComponent(pos)}&CooFrame=ICRS&Radius=1&Radius.unit=arcmin`
        : 'https://simbad.cfa.harvard.edu/simbad/' },
    { label: 'IRSA Finder Chart', href: pos
        ? `https://irsa.ipac.caltech.edu/applications/finderchart/?locstr=${encodeURIComponent(`${ra} ${dec}`)}`
        : 'https://irsa.ipac.caltech.edu/applications/finderchart/' },
    { label: 'Disk Detective TYGO', href: DISK_DETECTIVE_URL },
  ];
}
