"""Read shapes and connects from one page part."""
from dataclasses import dataclass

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


def parse_page(root, masters):
    """Return (shapes, connects). Scan one level of group nesting."""
    shapes = []

    def add(el, parent):
        sid = el.get("ID")
        if sid is None:
            return
        is_group = el.get("Type") == "Group"
        kind = kind_from_master(masters.get(el.get("Master"), ""))
        shapes.append(Shape(sid, shape_text(el), kind, is_group, parent))
        inner = find_child(el, "Shapes")
        if is_group and parent is None and inner is not None:
            for child in children(inner, "Shape"):
                add(child, sid)

    top = find_child(root, "Shapes")
    for el in [] if top is None else children(top, "Shape"):
        add(el, None)
    connects = []
    box = find_child(root, "Connects")
    for c in [] if box is None else children(box, "Connect"):
        connects.append(
            Connect(c.get("FromSheet"), c.get("FromCell"), c.get("ToSheet"), c.get("ToCell"))
        )
    return shapes, connects
