import math
import unittest
from unittest.mock import patch, MagicMock

from astrovet_core.disk_vet import classify_disk_astrometry
from astrovet_core.asteroid_vet import compute_tisserand, is_near_perihelion
from astrovet_core.astrophysics_plots import (
    check_simbad_12arcsec,
    mag_to_flux_mjy,
    compute_gaia_hr_coords,
)

class TestAstroVetScientificSuite(unittest.TestCase):
    def test_preliminary_candidate_and_missing_checks(self):
        res = classify_disk_astrometry(
            n_inner=1,
            n_outer=0,
            parallax=1.5625,
            parallax_error=0.0218,
            ruwe=1.07,
            gal_prob=0.001,
        )
        self.assertEqual(res["verdict"], "PRELIMINARY_CANDIDATE")
        self.assertTrue(len(res["missing_checks"]) >= 4)

    def test_inner_and_outer_contamination(self):
        inner_res = classify_disk_astrometry(2, 0, 1.5, 0.02, 1.05, 0.0)
        self.assertEqual(inner_res["verdict"], "INNER_CIRCLE_CONTAMINATION")

        outer_res = classify_disk_astrometry(1, 3, 1.5625, 0.0218, 1.07, 0.001)
        self.assertEqual(outer_res["verdict"], "OUTER_CIRCLE_CONTAMINATION")

    def test_ruwe_boundary_and_anomaly(self):
        # Boundary RUWE == 1.40 must trigger anomaly/borderline review
        res_bound = classify_disk_astrometry(1, 0, 1.5, 0.02, 1.40, 0.0)
        self.assertEqual(res_bound["verdict"], "POSSIBLE_ASTROMETRIC_ANOMALY")

        res_high = classify_disk_astrometry(1, 0, 1.5102, 0.1015, 9.86, 0.0)
        self.assertEqual(res_high["verdict"], "POSSIBLE_ASTROMETRIC_ANOMALY")

    def test_zero_negative_and_missing_parallax(self):
        res_zero = classify_disk_astrometry(1, 0, 0.0, 0.05, 1.02, 0.0)
        self.assertEqual(res_zero["verdict"], "INCONCLUSIVE_ASTROMETRY")

        res_neg = classify_disk_astrometry(1, 0, -0.35, 0.04, 1.05, 0.0)
        self.assertEqual(res_neg["verdict"], "INCONCLUSIVE_ASTROMETRY")

        res_none = classify_disk_astrometry(1, 0, None, None, None, None)
        self.assertEqual(res_none["verdict"], "INCONCLUSIVE_ASTROMETRY")
        self.assertTrue(any("unavailable" in m.lower() for m in res_none["missing_checks"]))

    def test_tisserand_and_near_perihelion_physics(self):
        # Halley-type vs JFC vs Asteroidal-like
        self.assertLessEqual(compute_tisserand(a_au=17.8, e=0.967, inc_deg=162.3), 2.0)
        tj_jfc = compute_tisserand(a_au=3.5, e=0.55, inc_deg=10.0)
        self.assertTrue(2.0 < tj_jfc < 3.0)
        tj_ast = compute_tisserand(a_au=3.15, e=0.155, inc_deg=1.39)
        self.assertGreaterEqual(tj_ast, 3.0)

        # Near-perihelion: q = a(1-e) = 2.662, Q = a(1+e) = 3.638
        near_true, _ = is_near_perihelion(r_helio_au=2.70, q_au=2.662, a_au=3.15, e=0.155)
        self.assertTrue(near_true)

        near_false, _ = is_near_perihelion(r_helio_au=3.55, q_au=2.662, a_au=3.15, e=0.155)
        self.assertFalse(near_false)

    def test_sed_flux_and_hr_math(self):
        flux_mjy, flux_err = mag_to_flux_mjy(mag=10.0, mag_err=0.05, zp_jy=3229.0)
        self.assertAlmostEqual(flux_mjy, 322.9, places=1)
        self.assertIsNotNone(flux_err)
        self.assertGreater(flux_err, 0.0)

        bp_rp, abs_g = compute_gaia_hr_coords(gmag=12.0, bpmag=12.5, rpmag=11.3, plx_mas=1.5625)
        self.assertAlmostEqual(bp_rp, 1.2, places=4)
        expected_abs_g = 12.0 - 5.0 * math.log10(1000.0 / 1.5625) + 5.0
        self.assertAlmostEqual(abs_g, expected_abs_g, places=4)

    @patch("astrovet_core.astrophysics_plots.requests.get")
    def test_simbad_three_distinct_states(self, mock_get):
        # 1. Network timeout -> Unavailable (NOT "No SIMBAD match found")
        mock_get.side_effect = TimeoutError("Simulated timeout")
        res_err = check_simbad_12arcsec(316.79762, 55.2749335)
        self.assertIn("SIMBAD query unavailable", res_err)
        self.assertNotIn("No SIMBAD match found", res_err)

        # 2. Clean negative result -> Query completed: No SIMBAD match found
        mock_resp_empty = MagicMock(ok=True, text="Number of rows: 0\nNo astronomical object found")
        mock_get.side_effect = None
        mock_get.return_value = mock_resp_empty
        res_none = check_simbad_12arcsec(316.79762, 55.2749335)
        self.assertIn("Query completed: No SIMBAD match found", res_none)

        # 3. Positive match -> SIMBAD match found
        mock_resp_hit = MagicMock(ok=True, text="1 | HD 202214 | **")
        mock_get.return_value = mock_resp_hit
        res_hit = check_simbad_12arcsec(316.79762, 55.2749335)
        self.assertIn("SIMBAD match found: HD 202214", res_hit)

if __name__ == "__main__":
    unittest.main()
