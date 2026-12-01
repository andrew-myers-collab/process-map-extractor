import ast
import re
import sys
import unittest
import zipfile

from helpers import ROOT, make_samples
from test_cli import run


class SampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.dir = make_samples()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_generator_writes_valid_zips(self):
        for name in ("good_flow.vsdx", "flawed_flow.vsdx"):
            with zipfile.ZipFile(self.dir / name) as zf:
                self.assertIsNone(zf.testzip())
                self.assertEqual(len([n for n in zf.namelist() if re.fullmatch(r"visio/pages/page\d+\.xml", n)]), 2)

    def test_committed_samples_match_generator(self):
        for name in ("good_flow.vsdx", "flawed_flow.vsdx", "bad.vsdx"):
            old, new = ROOT / "samples" / name, self.dir / name
            if name == "bad.vsdx":
                self.assertEqual(old.read_bytes(), new.read_bytes())
                continue
            # Compare members, not raw bytes: deflate output differs between zlib builds.
            with zipfile.ZipFile(old) as a, zipfile.ZipFile(new) as b:
                self.assertEqual(a.namelist(), b.namelist(), name)
                for member in a.namelist():
                    self.assertEqual(a.read(member), b.read(member), f"{name}:{member}")

    def test_demo_mermaid_counts(self):
        code, out, _ = run("mermaid", self.dir / "good_flow.vsdx")
        lines = out.splitlines()
        self.assertEqual((code, lines[1]), (0, "flowchart TD"))
        self.assertEqual(sum("-->" in l for l in lines), 6)
        self.assertEqual(sum(l.startswith("    n") and "-->" not in l for l in lines), 7)

    def test_every_arrow_joins_defined_nodes(self):
        _, out, _ = run("mermaid", self.dir / "good_flow.vsdx")
        lines = out.splitlines()
        defined = {re.match(r"\s+(n\d+)", l).group(1) for l in lines if l.startswith("    n") and "-->" not in l}
        arrows = [l for l in lines if "-->" in l]
        self.assertEqual(len(arrows), 6)
        for l in arrows:
            a, b = re.match(r"\s+(n\d+) -->(?:\|\"[^\"]*\"\|)? (n\d+)$", l).groups()
            self.assertIn(a, defined)
            self.assertIn(b, defined)

    def test_only_standard_library_imports(self):
        local = {"process_map_extractor", "helpers", "test_cli", "gen_samples"}
        for path in list(ROOT.glob("**/*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                        [node.module] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
                for name in names:
                    top = name.split(".")[0]
                    self.assertTrue(top in sys.stdlib_module_names or top in local, f"{path}: {top}")


if __name__ == "__main__":
    unittest.main()
