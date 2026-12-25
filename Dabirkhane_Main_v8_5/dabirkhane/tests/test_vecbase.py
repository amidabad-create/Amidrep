import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import croq_geo, vecbase as VB

DATA = {'format': 'dabir-vector-map-v1', 'bounds': [100, 200, 1100, 1000], 'groups': [{'color': '#000', 'paths': []}], 'texts': []}


class VecBase(unittest.TestCase):
    def cfg(self):
        # مختصات صحنه (y معکوس): x در [100,1100]، y در [-1000,-200]؛ مختصات واقعی: X = 300000 + px ، Y = 4000000 - py
        pts = [(100, -1000), (1100, -1000), (100, -200), (1100, -200)]
        return {'map_control_points': [{'px': x, 'py': y, 'x': 300000 + x, 'y': 4000000 - y} for x, y in pts],
                'map_crs': 'EPSG:32639', 'foundation_crs': 'EPSG:32639', 'map_affine': {'junk': 1}}

    def test_meta_and_view(self):
        m = VB.meta(DATA)
        self.assertEqual(m['origin'], [100.0, -1000.0])
        self.assertEqual(m['units'], [1000.0, 800.0])
        self.assertAlmostEqual(m['scale'], 8.0)
        v = VB.view_cfg(self.cfg(), m)
        self.assertNotIn('map_affine', v)
        p0 = v['map_control_points'][0]
        self.assertEqual((p0['px'], p0['py']), (0.0, 0.0))
        p3 = v['map_control_points'][3]
        self.assertAlmostEqual(p3['px'], 8000.0)
        self.assertAlmostEqual(p3['py'], 6400.0)

    def test_coords_roundtrip_and_layout(self):
        m = VB.meta(DATA)
        v = VB.view_cfg(self.cfg(), m)
        # نقطه‌ی صحنه (400,-500) → پیکسل مجازی ((400-100)*8, (-500+1000)*8)
        px, py = (400 - 100) * 8, (-500 + 1000) * 8
        c = croq_geo.approx_coords(v, [(px, py), (px + 80, py), (px + 80, py + 80), (px, py + 80)])
        self.assertAlmostEqual(c[0][0], 300400.0, 4)
        self.assertAlmostEqual(c[0][1], 4000500.0, 4)      # Y = 4000000 - (-500)
        vals = {}
        croq_geo.fill_vals(vals, c)
        back = croq_geo.exact_points(v, vals)
        self.assertAlmostEqual(back[0][0], px, 3)
        self.assertAlmostEqual(back[0][1], py, 3)
        lay = croq_geo.layout(v, back, 'exact', tuple(m['size']))
        x0, y0, w, h = lay['crop']
        self.assertTrue(0 <= x0 and x0 + w <= m['size'][0] + 1e-6 and 0 <= y0 and y0 + h <= m['size'][1] + 1e-6)
        self.assertGreater(len(lay['prims']), 4)


if __name__ == '__main__':
    unittest.main()
