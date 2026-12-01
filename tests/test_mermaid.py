import unittest

from process_map_extractor.mermaid import render


def page(nodes, edges=()):
    return {"name": "P", "index": 1, "nodes": list(nodes), "edges": list(edges)}


def node(i, kind, text):
    return {"id": i, "kind": kind, "text": text}


class MermaidTests(unittest.TestCase):
    def test_each_node_shape(self):
        expected = {
            "process": 'n1["T"]', "decision": 'n1{"T"}', "terminator": 'n1(["T"])',
            "document": 'n1>"T"]', "data": 'n1[/"T"/]', "subprocess": 'n1[["T"]]',
        }
        for kind, line in expected.items():
            with self.subTest(kind=kind):
                self.assertIn("    " + line + "\n", render(page([node("1", kind, "T")])))

    def test_quote_and_newline_escape(self):
        out = render(page([node("1", "process", 'Say "hi"\nnow')]))
        self.assertIn('n1["Say #quot;hi#quot;<br/>now"]', out)

    def test_edge_with_label_and_without(self):
        nodes = [node("1", "process", "A"), node("2", "process", "B")]
        edges = [{"id": "3", "from": "1", "to": "2", "label": 'Y"es'},
                 {"id": "4", "from": "2", "to": "1", "label": ""}]
        out = render(page(nodes, edges))
        self.assertIn('n1 -->|"Y#quot;es"| n2', out)
        self.assertIn("n2 --> n1", out)

    def test_stable_order_by_numeric_id(self):
        nodes = [node("10", "process", "J"), node("9", "process", "N"), node("2", "process", "B")]
        edges = [{"id": "20", "from": "10", "to": "2", "label": ""},
                 {"id": "3", "from": "9", "to": "2", "label": ""}]
        lines = render(page(nodes, edges)).splitlines()
        self.assertEqual([l.split("[")[0].strip() for l in lines[2:5]], ["n2", "n9", "n10"])
        self.assertEqual(lines[5:7], ["    n9 --> n2", "    n10 --> n2"])

    def test_direction_flag(self):
        self.assertIn("flowchart LR\n", render(page([]), "LR"))
        self.assertIn("flowchart TD\n", render(page([])))

    def test_fenced_block_and_dangling_edge_skipped(self):
        edges = [{"id": "3", "from": None, "to": "1", "label": ""}]
        out = render(page([node("1", "process", "A")], edges))
        self.assertTrue(out.startswith("```mermaid\n") and out.endswith("```\n"))
        self.assertNotIn("-->", out)


if __name__ == "__main__":
    unittest.main()
