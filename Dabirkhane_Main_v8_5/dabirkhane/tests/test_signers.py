import io, os, sys, unittest, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.docx import sigimg
from dabirkhane.docx.letter import build_docx
from dabirkhane.domain import signers as SG


def jpeg(w=200, h=80):
    from PIL import Image
    b = io.BytesIO()
    Image.new('RGB', (w, h), 'white').save(b, 'JPEG')
    return b.getvalue()


class Signers(unittest.TestCase):
    def test_default_and_crud(self):
        db = {'cfg': {}}
        a = SG.upsert(db, {'name': 'الف', 'title': 'دهیار'})
        self.assertTrue(a['default'])
        b = SG.upsert(db, {'name': 'ب', 'default': True})
        self.assertEqual(SG.get(db)['id'], b['id'])
        self.assertEqual(SG.get(db, a['id'])['name'], 'الف')
        self.assertEqual(SG.get(db, 'zzz')['id'], b['id'])
        SG.upsert(db, {'id': b['id'], 'name': 'ب2', 'sig': '5', 'stamp': '6'})
        self.assertEqual(SG.delete(db, b['id']), ['5', '6'])
        self.assertTrue(SG.get(db)['default'])
        with self.assertRaises(ValueError):
            SG.upsert(db, {'name': ' '})

    def test_embed(self):
        t = sigimg.TOKENS
        data = build_docx([{'p': 'متن'}, {'p': 'قبل ' + t['sig'] + ' ' + t['stamp'] + ' بعد'}], '0', {})
        out = sigimg.embed(data, {'sig': jpeg(), 'stamp': jpeg(60, 60)})
        z = zipfile.ZipFile(io.BytesIO(out))
        xml = z.read('word/document.xml').decode()
        self.assertEqual(xml.count('<w:drawing>'), 2)
        self.assertNotIn(t['sig'], xml)
        self.assertIn('rIdSig1', z.read('word/_rels/document.xml.rels').decode())
        self.assertIn('word/media/rIdSig2.jpeg', z.namelist())
        self.assertIn('jpeg', z.read('[Content_Types].xml').decode())
        from xml.dom import minidom
        minidom.parseString(xml.encode())   # XML معتبر
        # بدون تصویر: نشانه پاک می‌شود
        out2 = sigimg.embed(data, {})
        x2 = zipfile.ZipFile(io.BytesIO(out2)).read('word/document.xml').decode()
        self.assertNotIn(t['stamp'], x2)
        self.assertNotIn('<w:drawing>', x2)
        # بدون نشانه: بدون تغییر
        plain = build_docx([{'p': 'x'}], '0', {})
        self.assertEqual(sigimg.embed(plain, {'sig': jpeg()}), plain)


if __name__ == '__main__':
    unittest.main()
