import json
import unittest

import importlib

# Not a plain import: test_samples lists the local modules it allows.
_h2 = importlib.import_module("helpers2")
GEN, OFFPAGE, PAGE2, S2, TERM, TempVsdx, run, sample_graph = _h2.GEN, _h2.OFFPAGE, _h2.PAGE2, _h2.S2, _h2.TERM, _h2.TempVsdx, _h2.run, _h2.sample_graph
from process_map_extractor.checks import check_graph
from process_map_extractor.graph import Options, load_graph
from process_map_extractor.mermaid import render
from helpers import ROOT


def link(sub):
    return GEN.sec_link([("", sub, "")])


def pages(*offpages):
    """One page per entry. Each entry is a list of (text, SubAddress) off-page shapes."""
    out = []
    for n, shapes in enumerate(offpages, 1):
        xml = S2("1", TERM, "Start") + "".join(
            S2(str(10 + i), OFFPAGE, text, link(sub) if sub else "")
            for i, (text, sub) in enumerate(shapes))
        edges = [(str(30 + i), "1", str(10 + i), None) for i in range(len(shapes))]
        out.append((f"Page{n}", PAGE2(xml, edges)))
    return out


class LinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = TempVsdx()

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def graph(self, *offpages):
        return self.t.graph(pages(*offpages), links=True)

    def test_pair_by_subaddress(self):
        g = self.graph([("Go", "Page2")], [("Other words", "")])
        self.assertEqual(g["links"], [{"from_page": "Page1", "from_id": "10",
                                       "to_page": "Page2", "to_id": "10", "text": "Go"}])
        self.assertEqual(check_graph(g, links=True), [])

    def test_pair_by_text_ignores_case_and_spaces(self):
        g = self.graph([("To  Packing", "")], [("to packing", "")])
        self.assertEqual([(x["from_page"], x["to_page"]) for x in g["links"]], [("Page1", "Page2")])
        self.assertEqual(check_graph(g, links=True), [])

    def test_no_partner_gives_map008(self):
        g = self.graph([("Alone", "")], [("Different", "")])
        self.assertEqual(g["links"], [])
        found = [f for f in check_graph(g, links=True) if "MAP008" in f.message]
        self.assertEqual([(f.page, f.id) for f in found], [("Page1", "10"), ("Page2", "10")])
        self.assertIn("no partner", found[0].message)
        self.assertFalse(any("MAP008" in f.message for f in check_graph(g)))  # needs the flag

    def test_two_partners_give_map008(self):
        g = self.graph([("Shared", "")], [("Shared", "")], [("Shared", "")])
        found = [f for f in check_graph(g, links=True) if "MAP008" in f.message]
        self.assertEqual(len(found), 3)
        self.assertTrue(all("2 partners" in f.message for f in found))
        self.assertEqual(len(g["links"]), 3)

    def test_mermaid_circle_shape(self):
        g = self.graph([("Go", "Page2")], [("Back", "")])
        out = render(g["pages"][0])
        self.assertIn('    n10(("Go"))\n', out)

    def test_old_json_without_flag(self):
        plain = self.t.graph(pages([("Go", "Page2")], [("Back", "")]))
        self.assertNotIn("links", plain)
        self.assertEqual({n["kind"] for p in plain["pages"] for n in p["nodes"]},
                         {"terminator", "process"})

    def test_linked_offpage_has_no_map005(self):
        xml = [("A", PAGE2(S2("1", OFFPAGE, "Jump", link("B")), [])),
               ("B", PAGE2(S2("1", OFFPAGE, "Land", link("A")), []))]
        path = self.t.make(xml)
        with_links = check_graph(load_graph(path, Options(links=True)), links=True)
        self.assertFalse(any("MAP005" in f.message for f in with_links))
        without = check_graph(load_graph(path))
        self.assertTrue(any("MAP005" in f.message for f in without))

    def test_sample_and_cli(self):
        sample = ROOT / "samples" / "linked_flow.vsdx"
        g = sample_graph("linked_flow.vsdx", links=True)
        self.assertEqual([(x["from_page"], x["from_id"], x["to_page"], x["to_id"]) for x in g["links"]],
                         [("Intake", "3", "Review", "1"), ("Review", "5", "Archive", "1")])
        self.assertEqual(run("check", sample, "--links")[1:], ("0 findings\n", ""))
        code, out, _ = run("extract", sample, "--links")
        self.assertEqual(len(json.loads(out)["links"]), 2)
        self.assertNotIn("links", json.loads(run("extract", sample)[1]))
        self.assertIn('(("', run("mermaid", sample, "--links", "--page", "2")[1])

    def test_check_without_flag_has_no_map008(self):
        out = run("check", ROOT / "samples" / "linked_flow.vsdx")[1]
        self.assertNotIn("MAP008", out)


if __name__ == "__main__":
    unittest.main()
