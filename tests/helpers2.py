"""Helpers for the v2 tests. They build small .vsdx files with the sample generator."""
import contextlib
import io
import tempfile
import zipfile
from pathlib import Path

from helpers import ROOT, load_generator
from process_map_extractor.cli import main
from process_map_extractor.graph import Options, load_graph

GEN = load_generator()
PROCESS, DECISION, TERM, CONN, OFFPAGE, GATE = "2", "3", "4", "5", "6", "7"
S2, PAGE2, GROUP2 = GEN.shape2, GEN.page2, GEN.group2


def run(*argv):
    """Run the command line. Return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()


class TempVsdx:
    """A temp folder that holds .vsdx files built from page xml."""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def cleanup(self):
        self._tmp.cleanup()

    def make(self, pages, masters=None, name="t.vsdx"):
        """pages: list of (page name, page xml). masters: extra (id, name) pairs."""
        path = self.dir / name
        GEN.build_vsdx(path, pages, masters or GEN.MASTERS_V2)
        return path

    def graph(self, pages, masters=None, **options):
        return load_graph(self.make(pages, masters), Options(**options))


def patch_masters(path, old, new):
    """Replace bytes in the masters part of a .vsdx file."""
    with zipfile.ZipFile(path) as zf:
        parts = {n: zf.read(n) for n in zf.namelist()}
    assert old in parts["visio/masters/masters.xml"]
    parts["visio/masters/masters.xml"] = parts["visio/masters/masters.xml"].replace(old, new)
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in parts.items():
            zf.writestr(name, data)


def sample_graph(name, **options):
    return load_graph(ROOT / "samples" / name, Options(**options))
