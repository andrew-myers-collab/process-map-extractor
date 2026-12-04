import unittest

import importlib

# Not a plain import: test_samples lists the local modules it allows.
_h2 = importlib.import_module("helpers2")
PAGE2, PROCESS, S2, GROUP2, TempVsdx, run, sample_graph = _h2.PAGE2, _h2.PROCESS, _h2.S2, _h2.GROUP2, _h2.TempVsdx, _h2.run, _h2.sample_graph
from process_map_extractor.checks import check_graph
from process_map_extractor.graph import load_graph, Options
from helpers import ROOT


def nested(leaf_text, top_text=""):
    """Group 20 holds group 21 holds shape 22. Shapes 1 and 2 are top-level."""
    top = (f'<Shape ID="20" Type="Group">'
           + (f"<Text>{top_text}</Text>" if top_text else "") + "<Shapes>"
           + GROUP2("21", S2("22", PROCESS, leaf_text)) + "</Shapes></Shape>")
    shapes = S2("1", PROCESS, "Before") + top + S2("2", PROCESS, "After")
    return [("P", PAGE2(shapes, [("10", "1", "22", None), ("11", "22", "2", None)]))]


def ids(graph):
    return [n["id"] for n in graph["pages"][0]["nodes"]]


class NestedGroupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = TempVsdx()

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def test_depth_2_finds_grandchild(self):
        pages = nested("Deep")
        self.assertNotIn("22", ids(self.t.graph(pages)))
        self.assertIn("22", ids(self.t.graph(pages, group_depth=2)))

    def test_depth_1_equals_today_on_good_flow(self):
        today = load_graph(ROOT / "samples" / "good_flow.vsdx")
        same = sample_graph("good_flow.vsdx", group_depth=1, attach="outer")
        self.assertEqual(today, same)
        self.assertEqual(today, sample_graph("good_flow.vsdx", group_depth=1, attach="nearest-text"))

    def test_nearest_text_keeps_the_labeled_child(self):
        pages = nested("Deep")
        outer = self.t.graph(pages, group_depth=2)["pages"][0]["edges"]
        near = self.t.graph(pages, group_depth=2, attach="nearest-text")["pages"][0]["edges"]
        self.assertEqual((outer[0]["to"], outer[1]["from"]), ("20", "20"))
        self.assertEqual((near[0]["to"], near[1]["from"]), ("22", "22"))

    def test_no_text_anywhere_falls_back_to_the_group(self):
        graph = self.t.graph(nested(""), group_depth=2, attach="nearest-text")
        edge = graph["pages"][0]["edges"][0]
        self.assertEqual(edge["to"], "20")
        self.assertIn("20", ids(graph))

    def test_depth_17_exits_2(self):
        path = self.t.make(nested("Deep"))
        code, out, err = run("extract", path, "--group-depth", "17")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("1 to 16", err)
        self.assertEqual(run("extract", path, "--group-depth", "0")[0], 2)
        self.assertEqual(run("extract", path, "--group-depth", "16")[0], 0)

    def test_no_map001_for_empty_group_with_nearest_text(self):
        pages = nested("Deep")
        outer = check_graph(self.t.graph(pages, group_depth=2))
        near = check_graph(self.t.graph(pages, group_depth=2, attach="nearest-text"))
        self.assertTrue(any("MAP001" in f.message and f.id == "20" for f in outer))
        self.assertFalse(any("MAP001" in f.message for f in near))

    def test_cli_flags_on_sample(self):
        sample = ROOT / "samples" / "good_flow_v2.vsdx"
        self.assertEqual(run("check", sample)[0], 1)  # depth 1 cannot see shape 22
        code, out, _ = run("check", sample, "--group-depth", "2", "--attach", "nearest-text")
        self.assertEqual((code, out), (0, "0 findings\n"))


if __name__ == "__main__":
    unittest.main()
