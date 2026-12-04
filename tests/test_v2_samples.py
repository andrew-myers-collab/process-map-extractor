import unittest
import zipfile

from helpers import ROOT
import importlib

# Not a plain import: test_samples lists the local modules it allows.
_h2 = importlib.import_module("helpers2")
GEN, run = _h2.GEN, _h2.run
import contextlib
import io
import tempfile
from pathlib import Path

NEW = ("good_flow_v2.vsdx", "linked_flow.vsdx")


class V2SampleTests(unittest.TestCase):
    def test_committed_new_samples_match_generator(self):
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()):
                GEN.main(tmp)
            for name in NEW:
                with zipfile.ZipFile(ROOT / "samples" / name) as a, zipfile.ZipFile(Path(tmp) / name) as b:
                    self.assertEqual(a.namelist(), b.namelist(), name)
                    for member in a.namelist():
                        self.assertEqual(a.read(member), b.read(member), f"{name}:{member}")

    def test_demo_v2_runs_and_exits_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = GEN.main(tmp, demo=True)
            self.assertEqual(code, 0)
            self.assertIn("0 findings", out.getvalue())
            self.assertNotIn("demo failed", out.getvalue())

    def test_no_absolute_local_path_in_demo_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                GEN.main(tmp, demo=True)
            self.assertNotIn(tmp, out.getvalue())

    def test_old_commands_unchanged_on_new_samples(self):
        for name in NEW:
            code, out, err = run("extract", ROOT / "samples" / name)
            self.assertEqual((code, err), (0, ""))
            self.assertNotIn('"links"', out)
            self.assertNotIn('"data"', out)


if __name__ == "__main__":
    unittest.main()
