"""Read shapes and connects from one page part."""
from dataclasses import dataclass, field

from .package import children, find_child

# Order matters: the first rule that matches wins.
KIND_RULES = (
    (("decision",), "decision"),
    (("terminator", "start", "end"), "terminator"),
    (("document",), "document"),
    (("data",), "data"),
    (("subprocess", "predefined"), "subprocess"),
    (("connector",), "edge"),  # also covers "dynamic connector"
)


@dataclass
class Shape:
    id: str
    text: str
    kind: str
    is_group: bool = False
    parent: str = None  # group id when the shape is a group child
    data: dict = field(default_factory=dict)  # own Property rows: name -> value
    hyperlinks: list = field(default_factory=list)  # own Hyperlink rows


@dataclass
class Connect:
    from_sheet: str
    from_cell: str
    to_sheet: str
    to_cell: str


def kind_from_master(master_name):
    name = (master_name or "").lower()
    for words, kind in KIND_RULES:
        if any(w in name for w in words):
            return kind
    return "process"


def clean_text(text):
    """Collapse spaces in each line. Keep line breaks as newlines."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join(" ".join(x.split()) for x in lines if x.strip())


def shape_text(el):
    text = find_child(el, "Text")
    # cp, pp and tp markers are empty elements, so itertext skips them.
    return "" if text is None else clean_text("".join(text.itertext()))


def section_rows(el, section):
    """Return (row name, {cell name: V}) for each row of a named Section of a shape."""
    out = []
    for sec in children(el, "Section"):
        if sec.get("N") != section:
            continue
        for row in children(sec, "Row"):
            cells = {c.get("N"): c.get("V", "") for c in children(row, "Cell") if c.get("N")}
            out.append((row.get("N") or row.get("IX") or "", cells))
    return out


def shape_data(el):
    """Read Property rows. The key is the Label cell when set, else the row name."""
    data = {}
    for name, cells in section_rows(el, "Property"):
        key = cells.get("Label") or name
        if key in data:
            key = name  # two labels are equal: fall back to the row name
        data[key] = cells.get("Value", "")
    return dict(sorted(data.items()))


def shape_links(el):
    return [
        {
            "address": cells.get("Address", ""),
            "subaddress": cells.get("SubAddress", ""),
            "description": cells.get("Description", ""),
        }
        for _, cells in section_rows(el, "Hyperlink")
    ]


def parse_page(root, masters, kinds=None, depth=1):
    """Return (shapes, connects). Scan groups down to `depth` levels.

    kinds: an optional KindResolver. Without it, the built-in table applies.
    """
    shapes = []

    def add(el, parent, level):
        sid = el.get("ID")
        if sid is None:
            return
        is_group = el.get("Type") == "Group"
        if kinds is None:
            kind = kind_from_master(masters.get(el.get("Master"), ""))
        else:
            kind = kinds.kind(el.get("Master"))
        shapes.append(
            Shape(sid, shape_text(el), kind, is_group, parent, shape_data(el), shape_links(el))
        )
        inner = find_child(el, "Shapes")
        if is_group and level < depth and inner is not None:
            for child in children(inner, "Shape"):
                add(child, sid, level + 1)

    top = find_child(root, "Shapes")
    for el in [] if top is None else children(top, "Shape"):
        add(el, None, 0)
    connects = []
    box = find_child(root, "Connects")
    for c in [] if box is None else children(box, "Connect"):
        connects.append(
            Connect(c.get("FromSheet"), c.get("FromCell"), c.get("ToSheet"), c.get("ToCell"))
        )
    return shapes, connects
