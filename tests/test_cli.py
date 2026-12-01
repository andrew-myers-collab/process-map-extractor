import contextlib
import io
import json
import unittest

from helpers import make_samples
from process_map_extractor.cli import main


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.dir = make_samples()
        cls.good = cls.dir / "good_flow.vsdx"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_exit_codes(self):
        code, out, _ = run("check", self.good)
        self.assertEqual((code, out), (0, "0 findings\n"))
        code, out, _ = run("check", self.dir / "flawed_flow.vsdx")
        self.assertEqual(code, 1)
        self.assertTrue(out.endswith("7 findings\n"))
        code, _, err = run("check", self.dir / "bad.vsdx")
        self.assertEqual(code, 2)
        self.assertIn("VSDX001", err)
        self.assertEqual(run("extract", self.dir / "missing.vsdx")[0], 2)

    def test_page_selector_by_name_and_index(self):
        _, out, _ = run("extract", self.good, "--page", "Ship")
        pages = json.loads(out)["pages"]
        self.assertEqual([(p["name"], p["index"]) for p in pages], [("Ship", 2)])
        code, out, _ = run("mermaid", self.good, "--page", "2")
        self.assertEqual(code, 0)
        self.assertIn("Pack order", out)
        self.assertEqual(run("extract", self.good, "--page", "ship")[0], 2)  # case sensitive

    def test_unknown_page_exit_2_lists_names(self):
        code, out, err = run("mermaid", self.good, "--page", "Nope")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("Receive Order, Ship", err)
        self.assertEqual(run("mermaid", self.good, "--page", "3")[0], 2)

    def test_extract_all_pages_and_out_file(self):
        target = self.dir / "graph.json"
        code, out, _ = run("extract", self.good, "--out", target)
        self.assertEqual((code, out), (0, ""))
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(data["file"], "good_flow.vsdx")
        self.assertEqual([len(p["nodes"]) for p in data["pages"]], [7, 3])


if __name__ == "__main__":
    unittest.main()
