"""Write synthetic .vsdx sample files by hand. No Visio needed.

Usage: python tools/gen_samples.py [OUTDIR]
       python tools/gen_samples.py --demo-v2 [OUTDIR]   (also run the v2 demo commands)
"""
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

NS = "http://schemas.microsoft.com/office/visio/2012/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
VISIO_REL = "http://schemas.microsoft.com/visio/2010/relationships"
CT = "application/vnd.ms-visio.drawing.main+xml"

# Master ids used by the samples.
PROCESS, DECISION, TERM, CONN = "2", "3", "4", "5"
MASTERS = [(PROCESS, "Process"), (DECISION, "Decision"), (TERM, "Terminator"),
           (CONN, "Dynamic connector")]


def shape_xml(sid, master, text, inner=""):
    body = f'<Text><cp IX="0"/>{escape(text)}</Text>' if text else ""
    return (f'<Shape ID="{sid}" NameU="Sheet.{sid}" Type="Shape" Master="{master}">'
            f"{body}{inner}</Shape>")


def connects_xml(edge_id, src, dst):
    out = ""
    if src:
        out += (f'<Connect FromSheet="{edge_id}" FromCell="BeginX" FromPart="9" '
                f'ToSheet="{src}" ToCell="PinX" ToPart="3"/>')
    if dst:
        out += (f'<Connect FromSheet="{edge_id}" FromCell="EndX" FromPart="12" '
                f'ToSheet="{dst}" ToCell="PinX" ToPart="3"/>')
    return out


def page_xml(nodes, edges, group=None):
    """nodes: (id, master, text). edges: (id, src, dst, label).

    group: (group id, edge id) wraps one connector in a group shape.
    """
    shapes = "".join(shape_xml(i, m, t) for i, m, t in nodes)
    connects = ""
    for eid, src, dst, label in edges:
        edge = shape_xml(eid, CONN, label)
        if group and group[1] == eid:
            edge = (f'<Shape ID="{group[0]}" NameU="Sheet.{group[0]}" Type="Group">'
                    f"<Shapes>{edge}</Shapes></Shape>")
        shapes += edge
        connects += connects_xml(eid, src, dst)
    return (f'<?xml version="1.0" encoding="utf-8"?>'
            f'<PageContents xmlns="{NS}" xmlns:r="{R}"><Shapes>{shapes}</Shapes>'
            f"<Connects>{connects}</Connects></PageContents>")


def rels_xml(items):
    rows = "".join(f'<Relationship Id="{i}" Type="{t}" Target="{g}"/>' for i, t, g in items)
    return f'<?xml version="1.0" encoding="utf-8"?><Relationships xmlns="{PKG_RELS}">{rows}</Relationships>'


def build_vsdx(path, pages, masters=None):
    """pages: list of (name, page xml). Write a zip with every part."""
    masters = masters or MASTERS
    n = len(pages)
    parts = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/visio/document.xml" ContentType="{CT}"/></Types>'),
        "_rels/.rels": rels_xml([("rId1", f"{VISIO_REL}/document", "visio/document.xml")]),
        "visio/document.xml": f'<?xml version="1.0" encoding="utf-8"?><VisioDocument xmlns="{NS}"/>',
        "visio/_rels/document.xml.rels": rels_xml([
            ("rId1", f"{VISIO_REL}/pages", "pages/pages.xml"),
            ("rId2", f"{VISIO_REL}/masters", "masters/masters.xml")]),
        "visio/masters/masters.xml": (
            f'<?xml version="1.0" encoding="utf-8"?><Masters xmlns="{NS}">'
            + "".join(f'<Master ID="{i}" NameU="{m}" Name="{m}"/>' for i, m in masters)
            + "</Masters>"),
        "visio/pages/pages.xml": (
            f'<?xml version="1.0" encoding="utf-8"?><Pages xmlns="{NS}" xmlns:r="{R}">'
            + "".join(f'<Page ID="{i}" Name="{escape(name)}" NameU="{escape(name)}">'
                      f'<Rel r:id="rId{i}"/></Page>'
                      for i, (name, _) in enumerate(pages, 1))
            + "</Pages>"),
        "visio/pages/_rels/pages.xml.rels": rels_xml(
            [(f"rId{i}", f"{VISIO_REL}/page", f"page{i}.xml") for i in range(1, n + 1)]),
    }
    for i, (_, xml) in enumerate(pages, 1):
        parts[f"visio/pages/page{i}.xml"] = xml
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in parts.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))  # fixed time
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)


def good_flow():
    receive = page_xml(
        [("1", TERM, "Start"), ("2", PROCESS, "Enter order"), ("3", DECISION, "Stock ok?"),
         ("4", PROCESS, "Pick items"), ("5", TERM, "End"), ("6", PROCESS, "Back order"),
         ("7", TERM, "End 2")],
        [("8", "1", "2", None), ("9", "2", "3", None), ("10", "3", "4", "Yes"),
         ("11", "4", "5", None), ("12", "3", "6", "No"), ("13", "6", "7", None)],
        group=("14", "11"))
    ship = page_xml(
        [("1", TERM, "Begin shipping"), ("2", PROCESS, "Pack order"), ("3", TERM, "Done shipping")],
        [("4", "1", "2", None), ("5", "2", "3", None)])
    return [("Receive Order", receive), ("Ship", ship)]


def flawed_flow():
    flawed = page_xml(
        [("1", TERM, "Begin"), ("2", PROCESS, "Prepare"), ("3", DECISION, "Approved?"),
         ("4", PROCESS, "Review"), ("5", PROCESS, "Review"),  # MAP003
         ("6", DECISION, "Rework?"),  # MAP004: one exit
         ("7", PROCESS, None),  # MAP001: empty text
         ("8", TERM, "Finish"),
         ("9", PROCESS, "Island")],  # MAP005: no connector
        [("10", "1", "2", None), ("11", "2", "3", None),
         ("12", "3", "4", "Yes"), ("13", "3", "5", None),  # MAP007: empty label
         ("14", "4", "6", None), ("15", "5", "6", None),
         ("16", "6", "7", "Yes"), ("17", "7", "8", None),
         ("18", None, "8", None)])  # MAP002: only EndX
    loop = page_xml(
        [("1", PROCESS, "Step A"), ("2", PROCESS, "Step B"), ("3", PROCESS, "Step C")],
        [("4", "1", "2", None), ("5", "2", "3", None), ("6", "3", "1", None)])  # MAP006
    return [("Flawed", flawed), ("No ends", loop)]


# Masters for the v2 samples. Master 6 and 7 are new.
OFFPAGE, GATE = "6", "7"
MASTERS_V2 = MASTERS + [(OFFPAGE, "Off-page reference"), (GATE, "Approval gate")]


def sec_prop(rows):
    """rows: (row name, value, label). A Property section."""
    body = "".join(
        f'<Row N="{n}"><Cell N="Value" V="{escape(v)}"/><Cell N="Label" V="{escape(lab)}"/></Row>'
        for n, v, lab in rows)
    return f'<Section N="Property">{body}</Section>'


def sec_link(rows):
    """rows: (address, subaddress, description). A Hyperlink section."""
    body = "".join(
        f'<Row N="Hyperlink{i}"><Cell N="Address" V="{escape(a)}"/>'
        f'<Cell N="SubAddress" V="{escape(sa)}"/><Cell N="Description" V="{escape(d)}"/></Row>'
        for i, (a, sa, d) in enumerate(rows, 1))
    return f'<Section N="Hyperlink">{body}</Section>'


def shape2(sid, master, text, cells="", inner=""):
    """A shape with cell sections first (as Visio writes them), then text."""
    body = f'<Text><cp IX="0"/>{escape(text)}</Text>' if text else ""
    return (f'<Shape ID="{sid}" NameU="Sheet.{sid}" Type="Shape" Master="{master}">'
            f"{cells}{body}{inner}</Shape>")


def page2(shapes, edges):
    """shapes: xml text. edges: (id, src, dst, label)."""
    connects = ""
    for eid, src, dst, label in edges:
        shapes += shape2(eid, CONN, label)
        connects += connects_xml(eid, src, dst)
    return (f'<?xml version="1.0" encoding="utf-8"?>'
            f'<PageContents xmlns="{NS}" xmlns:r="{R}"><Shapes>{shapes}</Shapes>'
            f"<Connects>{connects}</Connects></PageContents>")


def group2(gid, inner):
    return (f'<Shape ID="{gid}" NameU="Sheet.{gid}" Type="Group">'
            f"<Shapes>{inner}</Shapes></Shape>")


def good_flow_v2():
    """A custom master, a group inside a group, shape data and hyperlinks."""
    inner = group2("20", group2("21", shape2("22", PROCESS, "Check budget")))
    shapes = (
        shape2("1", TERM, "Start")
        + shape2("2", PROCESS, "Draft request",
                 sec_prop([("Owner", "Planning", "Owning team"), ("Cost", "120", "")])
                 + sec_link([("https://example.com/wi/DEMO-1001", "", "Work instruction")]))
        + shape2("3", GATE, "Approved?")
        + inner
        + shape2("4", PROCESS, "Release")
        + shape2("5", TERM, "End")
        + shape2("6", PROCESS, "Rework")
        + shape2("7", TERM, "End 2"))
    edges = [("10", "1", "2", None), ("11", "2", "3", None), ("12", "3", "22", "Yes"),
             ("13", "22", "4", None), ("14", "4", "5", None), ("15", "3", "6", "No"),
             ("16", "6", "7", None)]
    return [("Approval", page2(shapes, edges))]


def linked_flow():
    """Three pages joined by off-page references (two by SubAddress, one pair by text)."""
    intake = page2(
        shape2("1", TERM, "Start") + shape2("2", PROCESS, "Log request")
        + shape2("3", OFFPAGE, "To Review", sec_link([("", "Review", "")])),
        [("4", "1", "2", None), ("5", "2", "3", None)])
    review = page2(
        shape2("1", OFFPAGE, "From Intake", sec_link([("", "Intake", "")]))
        + shape2("2", PROCESS, "Review request") + shape2("3", DECISION, "Valid?")
        + shape2("4", TERM, "Rejected") + shape2("5", OFFPAGE, "Archive entry"),
        [("6", "1", "2", None), ("7", "2", "3", None), ("8", "3", "4", "No"),
         ("9", "3", "5", "Yes")])
    archive = page2(
        shape2("1", OFFPAGE, "archive  ENTRY") + shape2("2", PROCESS, "Archive record")
        + shape2("3", TERM, "End"),
        [("4", "1", "2", None), ("5", "2", "3", None)])
    return [("Intake", intake), ("Review", review), ("Archive", archive)]


def write_samples(out):
    out.mkdir(parents=True, exist_ok=True)
    build_vsdx(out / "good_flow.vsdx", good_flow())
    build_vsdx(out / "flawed_flow.vsdx", flawed_flow())
    (out / "bad.vsdx").write_bytes(b"This is a text file, not a zip.\n")  # LF on every OS
    build_vsdx(out / "good_flow_v2.vsdx", good_flow_v2(), MASTERS_V2)
    build_vsdx(out / "linked_flow.vsdx", linked_flow(), MASTERS_V2)
    names = ("good_flow.vsdx", "flawed_flow.vsdx", "bad.vsdx", "good_flow_v2.vsdx",
             "linked_flow.vsdx")
    for name in names:
        print("wrote", Path(name))


# The kind map the demo uses: the custom master becomes a decision.
DEMO_KINDS = '{"rules": [{"match": "approval gate", "kind": "decision"}]}\n'

# (arguments, expected exit code). FILE is the sample folder, KINDS the kind map.
DEMO_V2 = [
    (["mermaid", "good_flow_v2.vsdx", "--kinds", "KINDS", "--group-depth", "2",
      "--attach", "nearest-text"], 0),
    (["check", "good_flow_v2.vsdx", "--group-depth", "2", "--attach", "nearest-text",
      "--kinds", "KINDS"], 0),
    (["extract", "linked_flow.vsdx", "--links", "--page", "3"], 0),
    (["check", "linked_flow.vsdx", "--links"], 0),
    (["extract", "good_flow_v2.vsdx", "--data", "--page", "1"], 0),
]


def demo_v2(out):
    """Run the v2 demo commands on the generated samples. Return 0 when all exits match."""
    import tempfile

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from process_map_extractor.cli import main as run

    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        kinds = Path(tmp) / "kinds.json"
        kinds.write_text(DEMO_KINDS, encoding="utf-8")
        for args, want in DEMO_V2:
            args = [str(kinds) if a == "KINDS" else a for a in args]
            args[1] = str(out / args[1])
            print("$ python -m process_map_extractor " + " ".join(
                "kinds.json" if a == str(kinds) else Path(a).name if a.endswith(".vsdx") else a
                for a in args))
            code = run(args)
            if code != want:
                print(f"demo failed: exit {code}, expected {want}")
                bad = 1
    return bad


def main(outdir=None, demo=False):
    out = Path(outdir) if outdir else Path(__file__).resolve().parent.parent / "samples"
    write_samples(out)
    return demo_v2(out) if demo else 0


if __name__ == "__main__":
    argv = sys.argv[1:]
    demo = "--demo-v2" in argv
    argv = [a for a in argv if a != "--demo-v2"]
    sys.exit(main(argv[0] if argv else None, demo))
