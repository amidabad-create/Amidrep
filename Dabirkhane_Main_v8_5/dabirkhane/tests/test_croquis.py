import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import croquis as C
from dabirkhane.domain.mapgeo import fit_affine

SQ = [(2000, 1500), (2100, 1500), (2100, 1580), (2000, 1580)]


class CroquisTests(unittest.TestCase):
    def test_crop_is_small_and_contains_points(self):
        x, y, w, h = C.crop_rect(SQ, 4500, 3000)
        self.assertLess(w, 1200)                                   # کل نقشه (۴۵۰۰) نیست
        for px, py in SQ:
            self.assertTrue(x <= px <= x + w and y <= py <= y + h)
        self.assertAlmostEqual(w / h, 4 / 3, places=3)

    def test_crop_clamped_to_image_edges(self):
        pts = [(5, 5), (60, 5), (60, 50), (5, 50)]
        x, y, w, h = C.crop_rect(pts, 4500, 3000)
        self.assertGreaterEqual(x, 0); self.assertGreaterEqual(y, 0)
        self.assertLessEqual(x + w, 4500); self.assertLessEqual(y + h, 3000)
        for px, py in pts:
            self.assertTrue(x <= px <= x + w and y <= py <= y + h)

    def test_tiny_property_gets_minimum_view(self):
        pts = [(100, 100), (101, 100), (101, 101), (100, 101)]
        _, _, w, h = C.crop_rect(pts, 4500, 3000)
        self.assertGreater(w, 100)

    def test_points_outside_map_rejected_with_clear_message(self):
        bad = [(9000, 9000), (9100, 9000), (9100, 9100), (9000, 9100)]
        with self.assertRaises(C.CroquisError) as cm:
            C.validate_points(bad, 4500, 3000)
        self.assertIn('خارج از محدوده', str(cm.exception))

    def test_bowtie_and_degenerate_rejected(self):
        with self.assertRaises(C.CroquisError):
            C.validate_points([(10, 10), (100, 100), (100, 10), (10, 100)], 500, 500)
        with self.assertRaises(C.CroquisError):
            C.validate_points([(10, 10), (20, 10), (30, 10), (40, 10)], 500, 500)

    def test_build_has_five_labels_without_overlap(self):
        pts = SQ + [(2050, 1540)]
        lay = C.build(pts, (4500, 3000), mpp=0.5, north=(0, -1))
        kinds = [p[0] for p in lay['prims']]
        self.assertEqual(kinds.count('label'), 5)
        self.assertIn('north', kinds); self.assertIn('scalebar', kinds)
        texts = [p[3] for p in lay['prims'] if p[0] == 'label']
        self.assertIn('موقعیت ملک', texts)
        boxes = [(p[1] - 12, p[2] - 17, 24, 34) for p in lay['prims'] if p[0] == 'label']
        w, h = lay['size']
        for b in boxes:
            self.assertTrue(-5 <= b[0] and b[0] + b[2] <= w + 5, b)

    def test_looks_blank(self):
        self.assertTrue(C.looks_blank([255] * 500))
        self.assertFalse(C.looks_blank([255, 0] * 250))

    def test_scale_bar_nice(self):
        m, px = C.scale_bar(0.5, 1000)
        self.assertIn(m, (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000))
        self.assertAlmostEqual(px, m / 0.5)
        self.assertIsNone(C.scale_bar(None, 1000))

    def test_north_and_scale_from_affine(self):
        # نقشه‌ی بالاسو: x با px رشد می‌کند و y با کاهش py
        pts = [{'px': 0, 'py': 0, 'x': 1000, 'y': 2000}, {'px': 100, 'py': 0, 'x': 1050, 'y': 2000}, {'px': 0, 'py': 100, 'x': 1000, 'y': 1950}]
        m = fit_affine(pts, target_keys=('x', 'y'))
        nx, ny = C.north_vector(m)
        self.assertAlmostEqual(nx, 0, places=6); self.assertLess(ny, 0)   # شمال بالای تصویر (py کاهشی)
        self.assertAlmostEqual(C.meters_per_pixel(m), 0.5)


if __name__ == '__main__':
    unittest.main()


class ApproxCoords(unittest.TestCase):
    def cfg(self):
        # پیکسل (px,py) → X = 1000 + 0.5*px ، Y = 5000 - 0.5*py  (نقاط کنترل سازگار)
        pts = [{'px': 0, 'py': 0, 'x': 1000, 'y': 5000}, {'px': 100, 'py': 0, 'x': 1050, 'y': 5000},
               {'px': 0, 'py': 100, 'x': 1000, 'y': 4950}, {'px': 100, 'py': 100, 'x': 1050, 'y': 4950}]
        return {'map_control_points': pts, 'map_crs': 'EPSG:32639', 'foundation_crs': 'epsg:32639'}

    def test_coords_and_fill(self):
        from dabirkhane.domain import croq_geo
        c = croq_geo.approx_coords(self.cfg(), [(0, 0), (200, 0), (200, 200), (0, 200)])
        self.assertAlmostEqual(c[1][0], 1100, 4)
        self.assertAlmostEqual(c[2][1], 4900, 4)
        v = {}
        ch = croq_geo.fill_vals(v, c)
        self.assertEqual(v['X نقطه ۱'], '1000.00')
        self.assertEqual(v['Y نقطه ۳'], '4900.00')
        self.assertEqual(v['X نقطه موقعیت ملک'], '1050.00')
        self.assertEqual(len(ch), 10)
        v['X نقطه موقعیت ملک'] = '7'
        croq_geo.fill_vals(v, c)
        self.assertEqual(v['X نقطه موقعیت ملک'], '7')
        croq_geo.fill_vals(v, c, overwrite_center=True)
        self.assertEqual(v['X نقطه موقعیت ملک'], '1050.00')

    def test_needs_calibration(self):
        from dabirkhane.domain import croq_geo, croquis as CQ
        with self.assertRaises(CQ.CroquisError):
            croq_geo.approx_coords({}, [(0, 0)] * 4)
