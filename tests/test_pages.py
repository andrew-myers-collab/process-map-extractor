import unittest
import xml.etree.ElementTree as ET

from helpers import page_xml
from process_map_extractor.pages import kind_from_master, parse_page

MASTERS = {"1": "Decision", "2": "Start/End", "3": "Document", "4": "Data",
           "5": "Predefined process", "6": "Dynamic connector", "7": "Process"}


def parse(xml, masters=MASTERS):
    return parse_page(ET.fromstring(xml), masters)


class PagesTests(unittest.TestCase):
    def test_text_with_markers_and_whitespace(self):
        xml = page_xml('<Shape ID="5"><Text><cp IX="0"/>Inspect<tp IX="1"/>   part\n'
                       '<pp IX="0"/>  now </Text></Shape>')
        shapes, _ = parse(xml)
        self.assertEqual(shapes[0].text, "Inspect part\nnow")

    def test_group_child_is_scanned_once(self):
        xml = page_xml('<Shape ID="1" Type="Group"><Text>G</Text><Shapes>'
                       '<Shape ID="2"><Text>child</Text></Shape>'
                       '<Shape ID="3" Type="Group"><Shapes><Shape ID="4"/></Shapes></Shape>'
                       "</Shapes></Shape>")
        shapes, _ = parse(xml)
        self.assertEqual([(s.id, s.parent) for s in shapes], [("1", None), ("2", "1"), ("3", "1")])
        self.assertTrue(shapes[0].is_group)

    def test_master_kind_mapping(self):
        expected = {"1": "decision", "2": "terminator", "3": "document", "4": "data",
                    "5": "subprocess", "6": "edge", "7": "process"}
        shapes, _ = parse(page_xml("".join(f'<Shape ID="{m}" Master="{m}"/>' for m in MASTERS)))
        self.assertEqual({s.id: s.kind for s in shapes}, expected)

    def test_unknown_or_missing_master_is_process(self):
        shapes, _ = parse(page_xml('<Shape ID="1"/><Shape ID="2" Master="99"/>'))
        self.assertEqual([s.kind for s in shapes], ["process", "process"])
        self.assertEqual(kind_from_master("Dynamic connector"), "edge")
        self.assertEqual(kind_from_master("Terminator"), "terminator")

    def test_2006_namespace(self):
        ns = "http://schemas.microsoft.com/office/visio/2006/main"
        xml = page_xml('<Shape ID="1" Master="1"><Text>Ok?</Text></Shape>',
                       '<Connect FromSheet="9" FromCell="BeginX" ToSheet="1" ToCell="PinX"/>', ns=ns)
        shapes, connects = parse(xml)
        self.assertEqual((shapes[0].text, shapes[0].kind), ("Ok?", "decision"))
        self.assertEqual((connects[0].from_cell, connects[0].to_sheet), ("BeginX", "1"))

    def test_empty_page(self):
        self.assertEqual(parse("<PageContents/>"), ([], []))


if __name__ == "__main__":
    unittest.main()
