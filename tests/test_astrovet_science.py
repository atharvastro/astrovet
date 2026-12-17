import math
import unittest

from astrovet_core.disk_vet import classify_disk_astrometry
from astrovet_core.astrophysics_plots import mag_to_flux_mjy, compute_gaia_hr_coords
from app import interpret_tj_regime


class TestAstroVetScientificAudit(unittest.TestCase):
    def test_preliminary_candidate_not_auto_tygo_ready(self):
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

    def test_outer_circle_contamination_flagged(self):
        res = classify_disk_astrometry(
            n_inner=1,
            n_outer=3,
            parallax=1.5625,
            parallax_error=0.0218,
            ruwe=1.07,
            gal_prob=0.001,
        )
        self.assertEqual(res["verdict"], "OUTER_CIRCLE_CONTAMINATION")

    def test_elevated_ruwe_flagged_as_possible_anomaly(self):
        res = classify_disk_astrometry(
            n_inner=1,
            n_outer=0,
            parallax=1.5102,
            parallax_error=0.04,
            ruwe=9.86,
            gal_prob=0.0,
        )
        self.assertEqual(res["verdict"], "POSSIBLE_ASTROMETRIC_ANOMALY")

    def test_tisserand_regimes(self):
        self.assertIn("HALLEY_TYPE", interpret_tj_regime(1.5))
        self.assertIn("JUPITER_FAMILY_COMET_LIKE", interpret_tj_regime(2.6))
        self.assertIn("ASTEROIDAL_LIKE_REGIME", interpret_tj_regime(3.4))
        self.assertNotIn("MAIN_BELT", interpret_tj_regime(3.4))

    def test_sed_flux_and_hr_math(self):
        flux_mjy, flux_err = mag_to_flux_mjy(mag=10.0, mag_err=0.05, zp_jy=3229.0)
        self.assertAlmostEqual(flux_mjy, 322.9, places=1)
        self.assertIsNotNone(flux_err)
        self.assertGreater(flux_err, 0.0)

        bp_rp, abs_g = compute_gaia_hr_coords(gmag=12.0, bpmag=12.5, rpmag=11.3, plx_mas=1.5625)
        self.assertAlmostEqual(bp_rp, 1.2, places=4)
        expected_abs_g = 12.0 - 5.0 * math.log10(1000.0 / 1.5625) + 5.0
        self.assertAlmostEqual(abs_g, expected_abs_g, places=4)


if __name__ == "__main__":
    unittest.main()
