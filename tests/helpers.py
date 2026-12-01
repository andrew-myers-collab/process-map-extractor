"""Shared test helpers: build small .vsdx files and load the sample generator."""
import importlib.util
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = "http://schemas.microsoft.com/office/visio/2012/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
V = "http://schemas.microsoft.com/visio/2010/relationships"


def load_generator():
    spec = importlib.util.spec_from_file_location("gen_samples", ROOT / "tools" / "gen_samples.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_samples():
    """Generate the samples in a temp folder. Return (TemporaryDirectory, Path)."""
    tmp = tempfile.TemporaryDirectory()
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        load_generator().main(tmp.name)
    return tmp, Path(tmp.name)


def page_xml(shapes="", connects="", ns=NS):
    return (f'<PageContents xmlns="{ns}" xmlns:r="{R}"><Shapes>{shapes}</Shapes>'
            f"<Connects>{connects}</Connects></PageContents>")


def rels(items):
    rows = "".join(f'<Relationship Id="{i}" Type="{t}" Target="{g}"/>' for i, t, g in items)
    return f'<Relationships xmlns="{PKG}">{rows}</Relationships>'


def build_parts(pages, doc_part="visio/main.xml", pages_dir="visio/pgs"):
    """Return a dict of parts. Odd names prove nothing is hard-coded.

    pages: list of (name, xml). The rIds run backward, so page order
    comes from the Page elements and not from the rels order.
    """
    n = len(pages)
    doc_dir = doc_part.rsplit("/", 1)[0]
    pages_part = f"{pages_dir}/index.xml"
    rel_to_pages = pages_part[len(doc_dir) + 1:]
    parts = {
        "[Content_Types].xml": "<Types/>",
        "_rels/.rels": rels([("a", f"{V}/document", doc_part)]),
        doc_part: "<VisioDocument/>",
        f"{doc_dir}/_rels/{doc_part.rsplit('/', 1)[1]}.rels": rels([("b", f"{V}/pages", rel_to_pages)]),
        pages_part: (f'<Pages xmlns="{NS}" xmlns:r="{R}">' + "".join(
            f'<Page ID="{i}" Name="{name}"><Rel r:id="rId{n - i + 1}"/></Page>'
            for i, (name, _) in enumerate(pages, 1)) + "</Pages>"),
        f"{pages_dir}/_rels/index.xml.rels": rels(
            [(f"rId{n - i + 1}", f"{V}/page", f"zz_{i}.xml") for i in range(1, n + 1)]),
    }
    for i, (_, xml) in enumerate(pages, 1):
        parts[f"{pages_dir}/zz_{i}.xml"] = xml
    return parts


def write_zip(path, parts):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in parts.items():
            zf.writestr(name, data)
    return path
