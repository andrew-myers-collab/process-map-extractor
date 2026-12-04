"""Pair off-page reference shapes across pages (extract --links)."""
from collections import Counter


def sort_key(shape_id):
    return (0, int(shape_id), "") if shape_id.isdigit() else (1, 0, shape_id)


def norm(text):
    return "".join(text.split()).lower()


def find_links(pages, shape_lists):
    """Return links between off-page nodes on different pages.

    A shape pairs by SubAddress when one of its Hyperlink rows names another
    page that has off-page shapes. If that page has several, only the shapes that
    name this page back count (when there are any). Otherwise it pairs by equal text.
    """
    items = []
    for page, shapes in zip(pages, shape_lists):
        by_id = {s.id: s for s in shapes}
        for n in page["nodes"]:
            if n["kind"] == "offpage":
                subs = {h["subaddress"].strip() for h in by_id[n["id"]].hyperlinks}
                items.append((page["name"], page["index"], n["id"], n["text"], subs))
    by_page = {}
    for item in items:
        by_page.setdefault(item[0], []).append(item)

    def by_address(a):
        out = []
        for name in sorted(s for s in a[4] if s in by_page and s != a[0]):
            narrow = [b for b in by_page[name] if a[0] in b[4]]
            out += narrow or by_page[name]
        return out

    def by_text(a):
        if not norm(a[3]):
            return []
        return [b for b in items if b[0] != a[0] and norm(b[3]) == norm(a[3])]

    pairs = {}
    leftover = []
    for a in items:
        found = by_address(a)
        if not found:
            leftover.append(a)
        for b in found:
            pairs.setdefault(frozenset([(a[0], a[2]), (b[0], b[2])]), (a, b))
    for a in leftover:
        for b in by_text(a):
            pairs.setdefault(frozenset([(a[0], a[2]), (b[0], b[2])]), (a, b))
    out = sorted(
        pairs.values(),
        key=lambda p: (p[0][1], sort_key(p[0][2]), p[1][1], sort_key(p[1][2])),
    )
    return [
        {"from_page": a[0], "from_id": a[2], "to_page": b[0], "to_id": b[2], "text": a[3]}
        for a, b in out
    ]


def partner_counts(links):
    """Return a Counter of (page name, shape id) -> number of partners."""
    count = Counter()
    for link in links:
        count[(link["from_page"], link["from_id"])] += 1
        count[(link["to_page"], link["to_id"])] += 1
    return count
