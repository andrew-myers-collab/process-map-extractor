import json
import unittest

from helpers import ROOT

import importlib

# Not a plain import: test_samples lists the local modules it allows.
_h2 = importlib.import_module("helpers2")
GEN, PAGE2, PROCESS, S2, TempVsdx, run, sample_graph = _h2.GEN, _h2.PAGE2, _h2.PROCESS, _h2.S2, _h2.TempVsdx, _h2.run, _h2.sample_graph


def prop(rows):
    return GEN.sec_prop(rows)


class ShapeDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = TempVsdx()

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def node(self, cells, **options):
        pages = [("P", PAGE2(S2("1", PROCESS, "Box", cells), []))]
        return self.t.graph(pages, data=True, **options)["pages"][0]["nodes"][0]

    def test_one_property(self):
        node = self.node(prop([("Owner", "Planning", "")]))
        self.assertEqual(node["data"], {"Owner": "Planning"})

    def test_label_is_used_as_key(self):
        node = self.node(prop([("Owner", "Planning", "Owning team")]))
        self.assertEqual(node["data"], {"Owning team": "Planning"})

    def test_empty_section_gives_empty_dict(self):
        self.assertEqual(self.node("")["data"], {})
        self.assertEqual(self.node('<Section N="Property"/>')["data"], {})
        self.assertEqual(self.node("")["hyperlinks"], [])

    def test_hyperlink_fields(self):
        cells = GEN.sec_link([("https://example.com/a", "Page2", "Docs"), ("", "", "")])
        node = self.node(cells)
        self.assertEqual(node["hyperlinks"], [
            {"address": "https://example.com/a", "subaddress": "Page2", "description": "Docs"},
            {"address": "", "subaddress": "", "description": ""}])

    def test_keys_are_sorted(self):
        node = self.node(prop([("Zeta", "1", ""), ("Alpha", "2", ""), ("Mid", "3", "")]))
        self.assertEqual(list(node["data"]), ["Alpha", "Mid", "Zeta"])

    def test_no_flag_gives_old_node_keys(self):
        pages = [("P", PAGE2(S2("1", PROCESS, "Box", prop([("Owner", "x", "")])), []))]
        node = self.t.graph(pages)["pages"][0]["nodes"][0]
        self.assertEqual(list(node), ["id", "text", "kind"])

    def test_formula_is_not_evaluated_and_duplicate_labels_fall_back(self):
        cells = ('<Section N="Property"><Row N="A"><Cell N="Value" V="1+1" F="1+1"/>'
                 '<Cell N="Label" V="Same"/></Row><Row N="B"><Cell N="Value" V="2"/>'
                 '<Cell N="Label" V="Same"/></Row></Section>')
        self.assertEqual(self.node(cells)["data"], {"B": "2", "Same": "1+1"})

    def test_sample_through_cli(self):
        sample = ROOT / "samples" / "good_flow_v2.vsdx"
        code, out, _ = run("extract", sample, "--data")
        self.assertEqual(code, 0)
        node = json.loads(out)["pages"][0]["nodes"][1]
        self.assertEqual(node["data"], {"Cost": "120", "Owning team": "Planning"})
        self.assertEqual(node["hyperlinks"][0]["description"], "Work instruction")
        self.assertNotIn("data", sample_graph("good_flow_v2.vsdx")["pages"][0]["nodes"][1])


if __name__ == "__main__":
    unittest.main()
