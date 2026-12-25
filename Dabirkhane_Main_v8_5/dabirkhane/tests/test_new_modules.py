import unittest
from dabirkhane.domain import residents as R
from dabirkhane.domain import finance as F
from dabirkhane.domain import assets as A
from dabirkhane.domain.letters import apply_template
from dabirkhane.importers import parse_resident_import
from dabirkhane.domain.dbmodel import fix_db
from dabirkhane.store import filter_for

class NewModulesTests(unittest.TestCase):
    def test_resident_gender_and_relation(self):
        r=R.make(nid='123',name='مریم',family='رضایی',household_no='10',relation='همسر',gender='زن')
        self.assertEqual(r['gender'],'زن'); self.assertEqual(r['relation'],'همسر')
        vals=R.to_values(r); self.assertEqual(vals['عنوان شخص'],'خانم')
    def test_finance_balance(self):
        # نسخه ۸٫۳ (بخش ۹ سند الزامات): برگشت وجه به خزانه موجودی تنخواه را کم می‌کند (اصول حسابداری)
        rows=[F.new_tx('fund','1000000','شارژ','1405/01/01'),F.new_tx('expense','250000','خرید','1405/01/02'),F.new_tx('return','50000','برگشت','1405/01/03')]
        self.assertEqual(F.balance(rows),700000)
        self.assertEqual(F.totals(rows)['expense'],250000)
    def test_asset_loan_return(self):
        asset=A.new_asset('دریل','A-1')
        loan=A.new_loan(asset['id'],'علی','1405/01/01','1405/01/05')
        self.assertEqual(len(A.outstanding([loan])),1)
        A.mark_return(loan,'1405/01/04','سالم')
        self.assertTrue(loan['returned']); self.assertEqual(A.outstanding([loan]),[])
    def test_import_relation_and_gender(self):
        rows=parse_resident_import('نام,نام خانوادگی,نسبت با سرپرست,جنسیت\nمریم,رضایی,همسر,زن'.encode('utf-8'))
        self.assertEqual(rows[0]['relation'],'همسر')
        self.assertEqual(rows[0]['gender'],'زن')
    def test_new_lists_are_migrated_and_preserved_for_clerk(self):
        db,changed=fix_db({'cfg':{},'H':[]})
        self.assertIn('T',db); self.assertIn('A',db); self.assertIn('AM',db)
        self.assertIn('T',filter_for('clerk',db))
    def test_gender_replaces_two_way_title(self):
        tpl={'who':'آقای/خانم {{نام ساکن}}','sub':'گواهی','txt':'آقای/خانم {{نام ساکن}}'}
        who,sub,body=apply_template(tpl,{'نام ساکن':'مریم','جنسیت':'زن'})
        self.assertEqual(who,'خانم مریم'); self.assertEqual(body,'خانم مریم')

class MapGeoTests(unittest.TestCase):
    def test_affine_round_trip_and_error(self):
        from dabirkhane.domain.mapgeo import fit_affine, apply_affine, inverse_affine, calibration_error
        pts = [
            {'px': 0, 'py': 0, 'lon': 45.0, 'lat': 36.0},
            {'px': 1000, 'py': 0, 'lon': 45.01, 'lat': 36.0},
            {'px': 0, 'py': 1000, 'lon': 45.0, 'lat': 35.99},
            {'px': 1000, 'py': 1000, 'lon': 45.01, 'lat': 35.99},
        ]
        model = fit_affine(pts)
        lon = apply_affine(model, 420, 630, 'lon')
        lat = apply_affine(model, 420, 630, 'lat')
        x, y = inverse_affine(model, lon, lat)
        self.assertAlmostEqual(x, 420, places=5)
        self.assertAlmostEqual(y, 630, places=5)
        self.assertLess(calibration_error(pts, model), 0.01)


    def test_projected_xy_affine_round_trip(self):
        from dabirkhane.domain.mapgeo import fit_affine, apply_affine, inverse_affine
        pts = [
            {'px': 0, 'py': 0, 'x': 365142, 'y': 425214},
            {'px': 1000, 'py': 0, 'x': 366142, 'y': 425214},
            {'px': 0, 'py': 1000, 'x': 365142, 'y': 424214},
            {'px': 1000, 'py': 1000, 'x': 366142, 'y': 424214},
        ]
        model = fit_affine(pts, target_keys=('x', 'y'))
        x = apply_affine(model, 420, 630, 'x')
        y = apply_affine(model, 420, 630, 'y')
        px, py = inverse_affine(model, x, y, target_keys=('x', 'y'))
        self.assertAlmostEqual(px, 420, places=5)
        self.assertAlmostEqual(py, 630, places=5)

    def test_coordinate_field_names_include_location_point(self):
        from dabirkhane.domain.variables import COORD_RE, COORD_POINTS
        self.assertIn('نقطه موقعیت ملک', COORD_POINTS)
        self.assertIsNotNone(COORD_RE.match('X نقطه موقعیت ملک'))
        self.assertIsNotNone(COORD_RE.match('Y نقطه موقعیت ملک'))

    def test_export_uses_separate_sketch_for_inquiry_and_permit(self):
        from dabirkhane.domain.dbmodel import fix_db
        from dabirkhane.domain.permit import new_permit, export_spec
        db, _ = fix_db(None)
        db['tpl'] = [
            {'id': 11, 'n': 'فرم ۱ استعلام بنیاد', 'cat': 'permit', 'txt': '@sf[{{عکس کروکی}},7200] تصویر', 'lh': 1},
            {'id': 12, 'n': 'پروانه ساختمان', 'cat': 'permit', 'txt': '@sketch[{{عکس کروکی}},5600] تصویر', 'lh': 1},
        ]
        permit = new_permit(db)
        permit['tids'] = ['t11', 't12']
        permit['croq1'], permit['croq'] = 111, 222
        _, spec = export_spec(permit, db)
        inquiry, draft = [doc['form']['txt'] for doc in spec['docs']]
        self.assertIn('@sf[111,7200] تصویر', inquiry)
        self.assertIn('@sketch[222,5600] تصویر', draft)
        self.assertNotIn('\u0001', inquiry)
        self.assertEqual(spec['docs'][0]['form']['lhid'], 0)

    def test_inquiry_coordinates_are_in_a_small_table(self):
        from dabirkhane.domain.seeds import permit_templates
        inquiry = next(x for x in permit_templates() if x.get('id') == 101)
        self.assertIn('@G[1,1,1] نقطه | X | Y', inquiry['txt'])
        self.assertIn('@g نقطه ۴ | {{X تقریبی نقطه ۴}} | {{Y تقریبی نقطه ۴}}', inquiry['txt'])

    def test_inquiry_table_migration_preserves_custom_template_text(self):
        from dabirkhane.domain.dbmodel import fix_db
        from dabirkhane.domain.seeds import permit_templates
        templates = permit_templates()
        inquiry = next(x for x in templates if x.get('id') == 101)
        inquiry['txt'] = inquiry['txt'].replace(
            '@G[1,1,1] نقطه | X | Y\n@g نقطه ۱ | {{X تقریبی نقطه ۱}} | {{Y تقریبی نقطه ۱}}\n@g نقطه ۲ | {{X تقریبی نقطه ۲}} | {{Y تقریبی نقطه ۲}}\n@g نقطه ۳ | {{X تقریبی نقطه ۳}} | {{Y تقریبی نقطه ۳}}\n@g نقطه ۴ | {{X تقریبی نقطه ۴}} | {{Y تقریبی نقطه ۴}}',
            '@r نقطه ۱: X {{X تقریبی نقطه ۱}} | Y {{Y تقریبی نقطه ۱}}\n@r نقطه ۲: X {{X تقریبی نقطه ۲}} | Y {{Y تقریبی نقطه ۲}}\n@r نقطه ۳: X {{X تقریبی نقطه ۳}} | Y {{Y تقریبی نقطه ۳}}\n@r نقطه ۴: X {{X تقریبی نقطه ۴}} | Y {{Y تقریبی نقطه ۴}}'
        )
        inquiry['txt'] += '\nیادداشت سفارشی دهیاری'
        db = {'cfg': {'font': 'B Nazanin'}, 'tpl': templates, 'P': [], 'dt': [], 'R': [], 'E': [], 'H': [], 'T': [], 'A': [], 'AM': [], 'seedP': 9}
        migrated, changed = fix_db(db)
        result = next(x for x in migrated['tpl'] if x.get('id') == 101)
        self.assertTrue(changed)
        self.assertIn('@G[1,1,1] نقطه | X | Y', result['txt'])
        self.assertIn('یادداشت سفارشی دهیاری', result['txt'])

    def test_map_sketch_is_embedded_in_word_document(self):
        import base64
        import os
        import tempfile
        import zipfile
        import io
        from unittest.mock import patch
        from dabirkhane.docx import permit_forms
        from dabirkhane.docx.lh_permit_data import LH_PERMIT_B64
        with tempfile.TemporaryDirectory() as td:
            for image_id in (111, 222):
                with open(os.path.join(td, '%s.jpg' % image_id), 'wb') as f:
                    f.write(b'\xff\xd8fake-jpeg-data')
            txt = '@pb\n@t کروکی ملک آزمایش\n@sf[111,7200] کروکی تقریبی\n@sketch[222,5600] کروکی دقیق'
            with patch.object(permit_forms, 'IMGDIR', td), patch.object(permit_forms, 'jpeg_size', return_value=(640, 480)):
                docx = permit_forms.inject_form(base64.b64decode(LH_PERMIT_B64), txt, {})
            with zipfile.ZipFile(io.BytesIO(docx)) as z:
                self.assertIn('word/media/rIdMapImg1.jpeg', z.namelist())
                self.assertIn('word/media/rIdMapImg2.jpeg', z.namelist())
                xml = z.read('word/document.xml').decode('utf-8')
                self.assertIn('r:embed="rIdMapImg1"', xml)
                self.assertIn('r:embed="rIdMapImg2"', xml)

    def test_permit_values_use_fifth_point_as_location_not_centroid(self):
        from dabirkhane.domain.dbmodel import fix_db
        from dabirkhane.domain.permit import new_permit, build_values
        db, _ = fix_db(None)
        permit = new_permit(db)
        permit['map'] = {'exact': [
            {'lon': 45.1, 'lat': 36.1}, {'lon': 45.2, 'lat': 36.1},
            {'lon': 45.2, 'lat': 36.2}, {'lon': 45.1, 'lat': 36.2},
            {'lon': 45.17, 'lat': 36.14},
        ]}
        values = build_values(permit, db)
        self.assertEqual(values['X نقطه موقعیت ملک'], '۴۵.۱۷')
        self.assertEqual(values['Y نقطه موقعیت ملک'], '۳۶.۱۴')
        self.assertEqual(values['X مرکز زمین'], '۴۵.۱۷')

    def test_inquiry_template_has_a4_sketch_page(self):
        from dabirkhane.domain.seeds import permit_templates
        inquiry = next(x for x in permit_templates() if x.get('id') == 101)
        self.assertIn('@pb', inquiry['txt'])
        self.assertIn('@sf[{{عکس کروکی تقریبی}},7200]', inquiry['txt'])
        self.assertIn('کروکی ملک {{نام مالک}}', inquiry['txt'])

    def test_transform_xy_same_crs(self):
        from dabirkhane.domain.mapgeo import transform_xy
        self.assertEqual(transform_xy(365142, 425214, 'EPSG:XXXX', 'EPSG:XXXX'), (365142.0, 425214.0))

    def test_transform_xy_between_crs(self):
        from dabirkhane.domain.mapgeo import transform_xy
        x, y = transform_xy(51.0, 36.0, 'EPSG:4326', 'EPSG:32639')
        lon, lat = transform_xy(x, y, 'EPSG:32639', 'EPSG:4326')
        self.assertAlmostEqual(lon, 51.0, places=5)
        self.assertAlmostEqual(lat, 36.0, places=5)

    def test_collinear_control_points_rejected(self):
        from dabirkhane.domain.mapgeo import fit_affine
        pts = [
            {'px': 0, 'py': 0, 'lon': 1, 'lat': 2},
            {'px': 1, 'py': 1, 'lon': 2, 'lat': 3},
            {'px': 2, 'py': 2, 'lon': 3, 'lat': 4},
        ]
        with self.assertRaises(ValueError):
            fit_affine(pts)


if __name__ == '__main__':
    unittest.main()
