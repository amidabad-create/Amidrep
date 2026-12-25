import base64, io, os, sys, tempfile, unittest, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DABIR_DATA'] = tempfile.mkdtemp()
from PIL import Image
from dabirkhane.config import IMGDIR, ensure_dirs
ensure_dirs()
from dabirkhane.docx.permit_forms import inject_form
from dabirkhane.docx.lh_permit_data import LH_PERMIT_B64


class DocxImageTests(unittest.TestCase):
    def _jpeg(self, color):
        bio = io.BytesIO()
        Image.new('RGB', (800, 600), color).save(bio, 'JPEG')
        return bio.getvalue()

    def test_sf_and_sketch_embed_real_image(self):
        iid = 123456789
        data = self._jpeg((30, 90, 160))
        with open(os.path.join(IMGDIR, '%d.jpg' % iid), 'wb') as f:
            f.write(data)
        txt = '@t کروکی\n@sf[%d,13500] کروکی ملک\n@sketch[%d,5600] عنوان // توضیح' % (iid, iid)
        out = inject_form(base64.b64decode(LH_PERMIT_B64), txt, {})
        z = zipfile.ZipFile(io.BytesIO(out))
        media = [n for n in z.namelist() if n.startswith('word/media/rIdMapImg')]
        self.assertEqual(len(media), 2)
        for n in media:
            self.assertEqual(z.read(n), data)          # همان بایت‌ها، نه تصویر سفید
        doc = z.read('word/document.xml').decode()
        self.assertEqual(doc.count('<a:blip '), 2)
        rels = z.read('word/_rels/document.xml.rels').decode()
        self.assertIn('rIdMapImg1', rels); self.assertIn('rIdMapImg2', rels)

    def test_missing_image_does_not_crash(self):
        out = inject_form(base64.b64decode(LH_PERMIT_B64), '@sf[0,13500] کروکی', {})
        self.assertTrue(zipfile.ZipFile(io.BytesIO(out)).namelist())


if __name__ == '__main__':
    unittest.main()


class HtmlFormTests(unittest.TestCase):
    def test_render_html_structure_and_images(self):
        from dabirkhane.docx.html_form import render_html
        txt = ('@sz 20\n@t عنوان\n@r a: \u0001علی\u0002 | b: x\n@G[1,2] ستون۱ | ستون۲\n@g ۱ | ۲\n@[\n@h سرتیتر\nمتن < & >\n@]\n'
               '@sketch[7,5600] کروکی // یک // دو\n@pb\n@s امضا | مهر')
        html, imgs = render_html(txt, image_loader=lambda i: b'JPEGDATA' if i == 7 else None)
        self.assertIn('dir="rtl"', html)
        self.assertIn('<b>علی</b>', html)
        self.assertIn('&lt; &amp; &gt;', html)
        self.assertEqual(list(imgs), ['img1'])
        self.assertIn('src="img1"', html)
        self.assertIn('page-break-after:always', html)
        self.assertEqual(html.count('<table'), 5)

    def test_missing_image_is_skipped(self):
        from dabirkhane.docx.html_form import render_html
        html, imgs = render_html('@sf[0,13500] کروکی', image_loader=lambda i: None)
        self.assertEqual(imgs, {})
        self.assertNotIn('<img', html)
