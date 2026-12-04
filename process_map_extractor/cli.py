"""Command line: extract, mermaid, check."""
import argparse
import json
import sys

from .checks import check_graph
from .graph import Options, load_graph
from .kinds import KindError, load_rules
from .mermaid import render
from .package import VsdxError


class PageNotFound(Exception):
    pass


def pick_page(pages, selector):
    """Select a page by exact name, else by 1-based index."""
    if selector is None:
        return pages[0]
    for page in pages:
        if page["name"] == selector:
            return page
    if selector.isdigit() and 1 <= int(selector) <= len(pages):
        return pages[int(selector) - 1]
    names = ", ".join(p["name"] for p in pages)
    raise PageNotFound(f"page {selector!r} not found. Pages: {names}")


def write_out(text, out):
    if out:
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    else:
        sys.stdout.write(text)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="process_map_extractor", description="Read Visio .vsdx process maps."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    ext = sub.add_parser("extract", help="write the graph as JSON")
    mer = sub.add_parser("mermaid", help="write a Mermaid flowchart")
    chk = sub.add_parser("check", help="check for drawing mistakes")
    for p in (ext, mer, chk):
        p.add_argument("file")
        p.add_argument("--kinds", metavar="FILE.json", help="user map from master name to node kind")
        p.add_argument("--group-depth", type=int, default=1, metavar="N",
                       help="scan groups down to N levels (1 to 16, default 1)")
        p.add_argument("--attach", choices=["outer", "nearest-text"], default="outer",
                       help="where a connector to a group child points (default outer)")
        p.add_argument("--links", action="store_true",
                       help="pair off-page references across pages")
    ext.add_argument("--data", action="store_true",
                     help="add shape data and hyperlinks to each node")
    for p in (ext, mer):
        p.add_argument("--page", help="page name or 1-based index")
        p.add_argument("--out", help="output file (default: stdout)")
    mer.add_argument("--direction", choices=["TD", "LR"], default="TD")
    return parser


def run_check(graph, links=False):
    findings = check_graph(graph, links)
    for f in findings:
        print(f"{f.page} {f.id} {f.message}")
    print(f"{len(findings)} findings")
    return 1 if findings else 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    if not 1 <= args.group_depth <= 16:
        print("group depth must be from 1 to 16", file=sys.stderr)
        return 2
    try:
        rules = load_rules(args.kinds) if args.kinds else ()
        options = Options(rules, args.group_depth, args.attach, args.links,
                          getattr(args, "data", False))
        graph = load_graph(args.file, options)
        if args.cmd == "check":
            return run_check(graph, args.links)
        if args.cmd == "extract":
            if args.page is not None:
                graph["pages"] = [pick_page(graph["pages"], args.page)]
            write_out(json.dumps(graph, indent=2) + "\n", args.out)
        else:
            page = pick_page(graph["pages"], args.page)
            write_out(render(page, args.direction), args.out)
    except (VsdxError, PageNotFound, KindError) as exc:
        print(exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"cannot write output: {exc}", file=sys.stderr)
        return 2
    return 0
