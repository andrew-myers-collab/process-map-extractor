"""Turn shapes and Connect rows into nodes and edges."""
from .package import open_package
from .pages import parse_page


def sort_key(shape_id):
    return (0, int(shape_id), "") if shape_id.isdigit() else (1, 0, shape_id)


def build_page(shapes, connects):
    """Return (nodes, edges) as lists of dicts, sorted by numeric id."""
    group_of = {s.id: s.parent for s in shapes if s.parent}

    def remap(sheet_id):
        return group_of.get(sheet_id, sheet_id)

    edge_ids = {s.id for s in shapes if s.kind == "edge"}
    edge_ids |= {c.from_sheet for c in connects if c.from_cell in ("BeginX", "EndX")}
    connected = {remap(c.to_sheet) for c in connects}
    nodes = [
        {"id": s.id, "text": s.text, "kind": s.kind}
        for s in shapes
        if s.id not in edge_ids and (s.text or s.id in connected)
    ]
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


def load_graph(path):
    """Read a .vsdx file and return the graph dict."""
    pkg = open_package(path)
    pages = []
    for page in pkg.pages:
        shapes, connects = parse_page(page.root, pkg.masters)
        nodes, edges = build_page(shapes, connects)
        pages.append({"name": page.name, "index": page.index, "nodes": nodes, "edges": edges})
    return {"file": pkg.file, "pages": pages}
