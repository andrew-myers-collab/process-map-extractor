"""Checks for common drawing mistakes (MAP001 to MAP008)."""
from collections import defaultdict, namedtuple

from .graph import sort_key
from .links import partner_counts

Finding = namedtuple("Finding", "page id message")


def check_page(page, partners=None):
    """partners: page name and shape id -> partner count. Set only with --links."""
    nodes, edges, name = page["nodes"], page["edges"], page["name"]
    found = []

    def add(code, item_id, text):
        found.append(Finding(name, item_id, f"{code} {text}"))

    outgoing = defaultdict(list)
    has_in, has_out = set(), set()
    for e in edges:
        if e["from"] is not None:
            outgoing[e["from"]].append(e)
            has_out.add(e["from"])
        if e["to"] is not None:
            has_in.add(e["to"])

    for n in nodes:
        if not n["text"].strip():
            add("MAP001", n["id"], "node has empty text")
    for e in edges:
        if e["from"] is None or e["to"] is None:
            side = "source" if e["from"] is None else "target"
            if e["from"] is None and e["to"] is None:
                side = "source and target"
            add("MAP002", e["id"], f"connector has no {side}")
    same = defaultdict(list)
    for n in nodes:
        key = "".join(n["text"].split()).lower()
        if key:
            same[key].append(n)
    for group in same.values():
        if len(group) > 1:
            ids = ", ".join(n["id"] for n in group)
            add("MAP003", group[0]["id"], f"nodes {ids} have the same text: {group[0]['text']!r}")
    for n in nodes:
        if n["kind"] == "decision" and len(outgoing[n["id"]]) < 2:
            add("MAP004", n["id"], f"decision has {len(outgoing[n['id']])} exit(s), needs 2 or more")
    def linked(n):
        return partners is not None and partners[(name, n["id"])] > 0

    for n in nodes:
        if n["kind"] != "terminator" and n["id"] not in has_in | has_out and not linked(n):
            add("MAP005", n["id"], "node has no connectors")
    ids = [n["id"] for n in nodes]
    if not any(n["kind"] == "terminator" for n in nodes):
        add("MAP006", "-", "page has no terminator node")
    elif all(i in has_in for i in ids) and all(i in has_out for i in ids):
        add("MAP006", "-", "page has no start node and no end node (every node is in a loop)")
    for n in nodes:
        exits = outgoing[n["id"]]
        if n["kind"] == "decision" and len(exits) >= 2:
            for e in exits:
                if not e["label"].strip():
                    add("MAP007", e["id"], f"exit of decision {n['id']} has no label")
    if partners is not None:
        for n in nodes:
            count = partners[(name, n["id"])]
            if n["kind"] == "offpage" and count != 1:
                what = "no partner" if count == 0 else f"{count} partners"
                add("MAP008", n["id"], f"off-page reference has {what}")
    found.sort(key=lambda f: (f.message[:6], sort_key(f.id)))
    return found


def check_graph(graph, links=False):
    """Return a list of findings for all pages, in page order.

    links: also run MAP008. The graph needs a "links" key (load it with links on).
    """
    partners = partner_counts(graph.get("links", [])) if links else None
    out = []
    for page in graph["pages"]:
        out.extend(check_page(page, partners))
    return out
