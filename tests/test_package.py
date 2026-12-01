import tempfile
import unittest
from pathlib import Path

from helpers import build_parts, page_xml, write_zip
from process_map_extractor.package import VsdxError, open_package

SHAPE = '<Shape ID="{0}" Type="Shape"><Text>t{0}</Text></Shape>'


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "t.vsdx"

    def tearDown(self):
        self.tmp.cleanup()

    def open(self, parts):
        write_zip(self.path, parts)
        return open_package(self.path)

    def pages(self):
        return [("One", page_xml(SHAPE.format(11))), ("Two", page_xml(SHAPE.format(22)))]

    def test_document_part_found_through_rels(self):
        pkg = self.open(build_parts(self.pages(), doc_part="visio/main.xml"))
        self.assertEqual(pkg.document_part, "visio/main.xml")

    def test_pages_found_through_relationships(self):
        pkg = self.open(build_parts(self.pages(), pages_dir="visio/pgs"))
        self.assertEqual(pkg.pages_part, "visio/pgs/index.xml")
        self.assertEqual(pkg.pages[0].part, "visio/pgs/zz_1.xml")

    def test_page_order_follows_page_elements(self):
        pkg = self.open(build_parts(self.pages()))
        self.assertEqual([p.name for p in pkg.pages], ["One", "Two"])
        self.assertEqual([p.index for p in pkg.pages], [1, 2])

    def test_rid_resolution(self):
        pkg = self.open(build_parts(self.pages()))
        ids = [s.get("ID") for s in pkg.pages[1].root.iter() if s.tag.endswith("Shape")]
        self.assertEqual(ids, ["22"])

    def test_vsdx001_bad_zip_and_missing_content_types(self):
        self.path.write_text("not a zip", encoding="utf-8")
        with self.assertRaises(VsdxError) as ctx:
            open_package(self.path)
        self.assertEqual(ctx.exception.code, "VSDX001")
        parts = build_parts(self.pages())
        del parts["[Content_Types].xml"]
        with self.assertRaises(VsdxError) as ctx:
            self.open(parts)
        self.assertEqual(ctx.exception.code, "VSDX001")

    def test_vsdx002_missing_page_part(self):
        parts = build_parts(self.pages())
        del parts["visio/pgs/zz_2.xml"]
        with self.assertRaises(VsdxError) as ctx:
            self.open(parts)
        self.assertEqual(ctx.exception.code, "VSDX002")

    def test_vsdx003_xml_does_not_parse(self):
        parts = build_parts(self.pages())
        parts["visio/pgs/zz_1.xml"] = "<PageContents><Shapes></PageContents>"
        with self.assertRaises(VsdxError) as ctx:
            self.open(parts)
        self.assertEqual(ctx.exception.code, "VSDX003")


if __name__ == "__main__":
    unittest.main()
