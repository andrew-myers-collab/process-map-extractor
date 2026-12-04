# process-map-extractor

[![ci](https://github.com/andrew-myers-collab/process-map-extractor/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/process-map-extractor/actions/workflows/ci.yml)

Process maps drawn in Visio are locked inside files that nobody can query or diff. This tool opens a `.vsdx` file (a zip of XML parts), reads the shapes and connectors, and exports the graph as JSON and as a Mermaid flowchart. It also checks the drawing for common mistakes: dangling connectors, orphan shapes, and decisions with one exit. It uses only the Python standard library.

## Quick start

Python 3.12 or later. No install step.

```
python tools/gen_samples.py                                   # rebuild the sample files (optional)
python -m process_map_extractor mermaid samples/good_flow.vsdx
python -m process_map_extractor check samples/flawed_flow.vsdx
python -m process_map_extractor extract samples/good_flow.vsdx --page Ship --out graph.json
python -m unittest discover -s tests
```

| Command | Result | Exit code |
|---|---|---|
| `extract FILE [--page NAME\|INDEX] [--out graph.json]` | Graph as JSON (stdout without `--out`) | 0 |
| `mermaid FILE [--page NAME\|INDEX] [--direction TD\|LR] [--out map.md]` | Fenced `mermaid` block. First page by default | 0 |
| `check FILE` | `PAGE ID message` lines, then `N findings` | 0 none, 1 findings, 2 unreadable file |

A page selector is an exact, case-sensitive page name, or a 1-based number. An unknown page gives exit 2 and the list of page names. Error text for a bad file starts with `VSDX001` (bad zip or no `[Content_Types].xml`), `VSDX002` (a required part is missing) or `VSDX003` (XML does not parse).

## What is inside a .vsdx

The tool follows relationships. It never assumes a part name such as `page1.xml`.

| Part | Use |
|---|---|
| `[Content_Types].xml` | Must exist. Confirms the zip is an OPC package |
| `_rels/.rels` | Points to the document part |
| `visio/_rels/document.xml.rels` | Points to `pages.xml` and `masters.xml` |
| `visio/pages/pages.xml` | `Page` elements (name, order) with a `Rel r:id` to each page file |
| `visio/pages/_rels/pages.xml.rels` | Resolves each `r:id` to a page file |
| `visio/pages/pageN.xml` | `Shape` elements (text, master) and `Connect` rows |
| `visio/masters/masters.xml` | Master names. They decide the node kind |

The tool matches element names by local name, so the 2012 and 2006 Visio namespaces both work.

## Sample output

`python -m process_map_extractor mermaid samples/good_flow.vsdx`

```mermaid
flowchart TD
    n1(["Start"])
    n2["Enter order"]
    n3{"Stock ok?"}
    n4["Pick items"]
    n5(["End"])
    n6["Back order"]
    n7(["End 2"])
    n1 --> n2
    n2 --> n3
    n3 -->|"Yes"| n4
    n4 --> n5
    n3 -->|"No"| n6
    n6 --> n7
```

Rendered, this is a top-to-bottom flow. Start and End are rounded terminators. "Stock ok?" is a diamond with a Yes branch and a No branch.

`python -m process_map_extractor check samples/flawed_flow.vsdx` (exit code 1)

```
Flawed 7 MAP001 node has empty text
Flawed 18 MAP002 connector has no source
Flawed 4 MAP003 nodes 4, 5 have the same text: 'Review'
Flawed 6 MAP004 decision has 1 exit(s), needs 2 or more
Flawed 9 MAP005 node has no connectors
Flawed 13 MAP007 exit of decision 3 has no label
No ends - MAP006 page has no terminator node
7 findings
```

JSON shape (`extract`): `{"file": ..., "pages": [{"name", "index", "nodes": [{"id", "text", "kind"}], "edges": [{"id", "from", "to", "label"}]}]}`. Ids are the Visio shape IDs as strings. `file` is the file name only.

## Rules

| ID | Fires when |
|---|---|
| MAP001 | A node has empty text (a connected shape without text) |
| MAP002 | A connector has no source or no target |
| MAP003 | Two nodes on one page have the same text, ignoring case and spaces. One finding per group |
| MAP004 | A decision has fewer than 2 outgoing edges |
| MAP005 | A node that is not a terminator has no edges |
| MAP006 | A page has no terminator, or every node has both an incoming and an outgoing edge (no start and no end). The page finding uses ID `-` |
| MAP007 | An edge that leaves a decision with 2 or more exits has an empty label |

Node kind comes from the master name (lower case, substring match): `decision`; `terminator`, `start`, `end`; `document`; `data`; `subprocess`, `predefined`; `connector` (an edge). No master, or any other name, gives `process`.

## Design notes

- Direction comes only from `Connect` rows: source is the `ToSheet` of `BeginX`, target is the `ToSheet` of `EndX`. The tool never reads arrow cells or coordinates.
- A shape is an edge when its master says connector, or when it is the `FromSheet` of a `BeginX` or `EndX` row.
- A connector that attaches to a child of a group is remapped to the group ID. Groups are scanned one level deep.
- Shape text keeps line breaks as `\n`. Mermaid output writes them as `<br/>`. Quotes become `#quot;`.
- Output is sorted by numeric shape ID, so diffs stay stable. The sample generator writes fixed zip timestamps for the same reason.
- Each part is read with a 64 MB limit. The tool opens files read-only and never writes a `.vsdx`.
- Any bad part stops the run (exit 2), even when the page you selected is fine.

## Limits

- `.vsdx` only. No `.vsd` (binary) and no `.vssx` stencils.
- No cross-page connectors, layout, coordinates, images, hyperlinks or layers.
- Shape kinds depend on master names. A shape from a custom stencil with an unusual master name reads as `process`.
- A connector attached to a child inside a group points to the group. If the group has no text, MAP001 fires. Attach to the group shape instead.
- Only one level of group nesting is scanned.
- The tool reads drawings. It does not judge whether a process is correct.

## Sample files

The sample files were written by script (`tools/gen_samples.py`), not drawn in Visio, so real files may differ. All data is synthetic.

## References

- ECMA-376 / ISO/IEC 29500-2, Open Packaging Conventions.
- Microsoft [MS-VSDX], Visio file format structure.
- Mermaid flowchart syntax documentation.

MIT licensed. See `LICENSE`.

## License

MIT. See [LICENSE](LICENSE).
