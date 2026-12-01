import unittest
import xml.etree.ElementTree as ET

from helpers import page_xml
from process_map_extractor.graph import build_page
from process_map_extractor.pages import parse_page

MASTERS = {"1": "Process", "2": "Dynamic connector"}


def build(shapes, connects):
    return build_page(*parse_page(ET.fromstring(page_xml(shapes, connects)), MASTERS))


def conn(edge, cell, to):
    return f'<Connect FromSheet="{edge}" FromCell="{cell}" ToSheet="{to}" ToCell="PinX"/>'


NODES = ('<Shape ID="1" Master="1"><Text>A</Text></Shape>'
         '<Shape ID="2" Master="1"><Text>B</Text></Shape>')


class GraphTests(unittest.TestCase):
    def test_edge_direction_uses_beginx_and_endx(self):
        # The EndX row comes first in the file. Direction must not change.
        nodes, edges = build(NODES + '<Shape ID="9" Master="2"/>',
                             conn(9, "EndX", 2) + conn(9, "BeginX", 1))
        self.assertEqual(len(nodes), 2)
        self.assertEqual((edges[0]["from"], edges[0]["to"]), ("1", "2"))

    def test_group_child_remaps_to_group_id(self):
        shapes = ('<Shape ID="1" Master="1"><Text>A</Text></Shape>'
                  '<Shape ID="5" Type="Group"><Text>Grp</Text><Shapes>'
                  '<Shape ID="6" Master="1"/></Shapes></Shape>'
                  '<Shape ID="9" Master="2"/>')
        nodes, edges = build(shapes, conn(9, "BeginX", 1) + conn(9, "EndX", 6))
        self.assertEqual(edges[0]["to"], "5")
        self.assertIn("5", [n["id"] for n in nodes])

    def test_dangling_edge(self):
        _, edges = build(NODES + '<Shape ID="9" Master="2"/>', conn(9, "EndX", 2))
        self.assertEqual((edges[0]["from"], edges[0]["to"]), (None, "2"))

    def test_edge_label_and_connect_makes_edge(self):
        # Shape 9 has a process master, but a Connect row makes it an edge.
        shapes = NODES + '<Shape ID="9" Master="1"><Text>Yes</Text></Shape>'
        nodes, edges = build(shapes, conn(9, "BeginX", 1) + conn(9, "EndX", 2))
        self.assertEqual([n["id"] for n in nodes], ["1", "2"])
        self.assertEqual(edges, [{"id": "9", "from": "1", "to": "2", "label": "Yes"}])


if __name__ == "__main__":
    unittest.main()
