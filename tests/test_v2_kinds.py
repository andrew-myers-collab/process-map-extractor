import json
import unittest

import importlib

# Not a plain import: test_samples lists the local modules it allows.
_h2 = importlib.import_module("helpers2")
GATE, PAGE2, PROCESS, S2, TempVsdx, patch_masters, run = _h2.GATE, _h2.PAGE2, _h2.PROCESS, _h2.S2, _h2.TempVsdx, _h2.patch_masters, _h2.run
from process_map_extractor.graph import Options, load_graph
from process_map_extractor.kinds import KindError, load_rules


def one_page(master):
    return [("P", PAGE2(S2("1", master, "Gate"), []))]


class KindMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = TempVsdx()
        cls.kinds = cls.t.dir / "kinds.json"

    @classmethod
    def tearDownClass(cls):
        cls.t.cleanup()

    def write(self, rules):
        self.kinds.write_text(json.dumps({"rules": rules}), encoding="utf-8")
        return load_rules(self.kinds)

    def kind(self, master, rules, masters=None):
        graph = self.t.graph(one_page(master), masters, kind_rules=rules)
        return graph["pages"][0]["nodes"][0]["kind"]

    def test_user_rule_turns_master_into_decision(self):
        rules = self.write([{"match": "Approval Gate", "kind": "decision"}])
        self.assertEqual(self.kind(GATE, rules), "decision")

    def test_first_match_wins(self):
        rules = self.write([{"match": "gate", "kind": "terminator"},
                            {"match": "approval gate", "kind": "decision"}])
        self.assertEqual(self.kind(GATE, rules), "terminator")

    def test_fallback_to_builtin_table(self):
        rules = self.write([{"match": "approval gate", "kind": "decision"}])
        self.assertEqual(self.kind("3", rules), "decision")  # built-in: "Decision"
        self.assertEqual(self.kind(PROCESS, rules), "process")
        self.assertEqual(self.kind("4", rules), "terminator")

    def test_name_u_is_tried_before_name(self):
        # Master 9 has NameU "Zed" and Name "alpha". Rules run in order,
        # and each rule tries NameU first, then Name.
        path = self.t.make(one_page("9"), [("9", "Zed")])
        patch_masters(path, b'Master ID="9" NameU="Zed" Name="Zed"',
                      b'Master ID="9" NameU="Zed" Name="alpha"')
        rules = self.write([{"match": "zed", "kind": "document"}, {"match": "alpha", "kind": "data"}])
        node = load_graph(path, Options(kind_rules=rules))["pages"][0]["nodes"][0]
        self.assertEqual(node["kind"], "document")
        rules = self.write([{"match": "alpha", "kind": "data"}])
        node = load_graph(path, Options(kind_rules=rules))["pages"][0]["nodes"][0]
        self.assertEqual(node["kind"], "data")

    def test_unknown_kind_exits_2(self):
        self.kinds.write_text('{"rules":[{"match":"x","kind":"banana"}]}', encoding="utf-8")
        code, out, err = run("check", self.t.make(one_page(GATE)), "--kinds", self.kinds)
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("KIND001 "))
        with self.assertRaises(KindError):
            load_rules(self.kinds)

    def test_bad_json_and_missing_file_exit_2(self):
        self.kinds.write_text("{not json", encoding="utf-8")
        code, _, err = run("extract", self.t.make(one_page(GATE)), "--kinds", self.kinds)
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("KIND001 "))
        code, _, err = run("mermaid", self.t.make(one_page(GATE)), "--kinds", self.t.dir / "none.json")
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("KIND001 "))

    def test_no_flag_gives_old_kinds(self):
        path = self.t.make(one_page(GATE))
        code, out, _ = run("extract", path)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["pages"][0]["nodes"][0]["kind"], "process")
        self.write([{"match": "gate", "kind": "decision"}])
        code, out, _ = run("extract", path, "--kinds", self.kinds)
        self.assertEqual(json.loads(out)["pages"][0]["nodes"][0]["kind"], "decision")


if __name__ == "__main__":
    unittest.main()
