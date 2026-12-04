"""Turn shapes and Connect rows into nodes and edges."""
from dataclasses import dataclass

from .kinds import KindResolver
from .links import find_links
from .package import open_package
from .pages import parse_page


@dataclass
class Options:
    """Reader options. The defaults give the original output."""

    kind_rules: tuple = ()
    group_depth: int = 1
    attach: str = "outer"  # outer or nearest-text
    links: bool = False
    data: bool = False


def sort_key(shape_id):
    return (0, int(shape_id), "") if shape_id.isdigit() else (1, 0, shape_id)


def build_page(shapes, connects, attach="outer", data=False):
    """Return (nodes, edges) as lists of dicts, sorted by numeric id.

    attach: where a connector to a group child points. "outer" is the top-level
    group. "nearest-text" is the nearest shape with text, else the top-level group.
    """
    by_id = {s.id: s for s in shapes}

    def top(sheet_id):
        seen = set()
        while sheet_id in by_id and by_id[sheet_id].parent and sheet_id not in seen:
            seen.add(sheet_id)
            sheet_id = by_id[sheet_id].parent
        return sheet_id

    def remap(sheet_id):
        if attach == "nearest-text":
            cur, seen = sheet_id, set()
            while cur in by_id and cur not in seen:
                seen.add(cur)
                if by_id[cur].text:
                    return cur
                cur = by_id[cur].parent
        return top(sheet_id)

    edge_ids = {s.id for s in shapes if s.kind == "edge"}
    edge_ids |= {c.from_sheet for c in connects if c.from_cell in ("BeginX", "EndX")}
    connected = {remap(c.to_sheet) for c in connects}
    nodes = [
        {"id": s.id, "text": s.text, "kind": s.kind}
        for s in shapes
        if s.id not in edge_ids and (s.text or s.id in connected)
    ]
    if data:
        own = {s.id: s for s in shapes}
        for n in nodes:
            n["data"] = dict(own[n["id"]].data)
            n["hyperlinks"] = [dict(h) for h in own[n["id"]].hyperlinks]
    node_ids = {n["id"] for n in nodes}

    def end(edge_id, cell):
        for c in connects:
            if c.from_sheet == edge_id and c.from_cell == cell:
                target = remap(c.to_sheet)
                return target if target in node_ids else None
        return None

    edges = [
        {"id": s.id, "from": end(s.id, "BeginX"), "to": end(s.id, "EndX"), "label": s.text}
        for s in shapes
        if s.id in edge_ids
    ]
    nodes.sort(key=lambda n: sort_key(n["id"]))
    edges.sort(key=lambda e: sort_key(e["id"]))
    return nodes, edges


def load_graph(path, options=None):
    """Read a .vsdx file and return the graph dict."""
    opt = options or Options()
    pkg = open_package(path)
    kinds = None
    if opt.kind_rules or opt.links:
        kinds = KindResolver(pkg.masters, pkg.master_names, opt.kind_rules, opt.links)
    pages, shape_lists = [], []
    for page in pkg.pages:
        shapes, connects = parse_page(page.root, pkg.masters, kinds, opt.group_depth)
        nodes, edges = build_page(shapes, connects, opt.attach, opt.data)
        pages.append({"name": page.name, "index": page.index, "nodes": nodes, "edges": edges})
        shape_lists.append(shapes)
    graph = {"file": pkg.file, "pages": pages}
    if opt.links:
        graph["links"] = find_links(pages, shape_lists)
    return graph
