import json
import os
import tempfile
import unittest

from dabirkhane.domain.vector_map import convert_dxf, load_vector


class VectorMapTests(unittest.TestCase):
    def test_import_real_amidabad_dxf_if_available(self):
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'dabirkhane', 'data', 'maps', 'amidabad_vector.json')
        if not os.path.isfile(path):
            self.skipTest('bundled village map not present')
        data = load_vector(path)
        self.assertEqual(data['format'], 'dabir-vector-map-v1')
        self.assertEqual(data['units'], 'meter')
        self.assertGreater(data['stats']['rendered_paths'], 4000)
        self.assertEqual(data['stats']['texts'], 311)
        self.assertGreater(len(data['groups']), 10)
        self.assertLess(os.path.getsize(path), 5 * 1024 * 1024)

    def test_convert_simple_dxf(self):
        try:
            import ezdxf
        except ImportError:
            self.skipTest('ezdxf not installed')
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, 'test.dxf')
            out = os.path.join(td, 'test.json')
            doc = ezdxf.new('R2013')
            msp = doc.modelspace()
            msp.add_lwpolyline([(100, 200), (110, 200), (110, 210), (100, 210)], close=True)
            msp.add_text('parcel', dxfattribs={'insert': (105, 205), 'height': 1.5})
            doc.saveas(src)
            result = convert_dxf(src, out, flatten_tolerance=0.05)
            loaded = load_vector(out)
            self.assertEqual(result['stats']['source_entities'], 2)
            self.assertEqual(loaded['stats']['texts'], 1)
            self.assertTrue(loaded['groups'][0]['paths'][0]['c'])
            self.assertEqual(loaded['groups'][0]['paths'][0]['p'][0], [100.0, -200.0])


if __name__ == '__main__':
    unittest.main()
