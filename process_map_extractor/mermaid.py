"""Render one page graph as a Mermaid flowchart."""
from .graph import sort_key

# kind -> (open, close) around the quoted text
SHAPES = {
    "process": ('["', '"]'),
    "decision": ('{"', '"}'),
    "terminator": ('(["', '"])'),
    "document": ('>"', '"]'),
    "data": ('[/"', '"/]'),
    "subprocess": ('[["', '"]]'),
    "offpage": ('(("', '"))'),
}


def escape(text):
    return text.replace('"', "#quot;").replace("\n", "<br/>")


def node_line(node):
    left, right = SHAPES.get(node["kind"], SHAPES["process"])
    return f'n{node["id"]}{left}{escape(node["text"])}{right}'


def edge_line(edge):
    a, b = f'n{edge["from"]}', f'n{edge["to"]}'
    if edge["label"]:
        return f'{a} -->|"{escape(edge["label"])}"| {b}'
    return f"{a} --> {b}"


def render(page, direction="TD"):
    """Return a fenced mermaid block. Skip edges with a missing end."""
    ids = {n["id"] for n in page["nodes"]}
    nodes = sorted(page["nodes"], key=lambda n: sort_key(n["id"]))
    edges = sorted(page["edges"], key=lambda e: sort_key(e["id"]))
    lines = ["```mermaid", f"flowchart {direction}"]
    lines += ["    " + node_line(n) for n in nodes]
    lines += [
        "    " + edge_line(e) for e in edges if e["from"] in ids and e["to"] in ids
    ]
    lines.append("```")
    return "\n".join(lines) + "\n"
