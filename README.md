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
python tools/gen_samples.py --demo-v2                         # run the v2 demo commands
```

| Command | Result | Exit code |
|---|---|---|
| `extract FILE [--page NAME\|INDEX] [--out graph.json] [OPTIONS] [--data]` | Graph as JSON (stdout without `--out`) | 0 |
| `mermaid FILE [--page NAME\|INDEX] [--direction TD\|LR] [--out map.md] [OPTIONS]` | Fenced `mermaid` block. First page by default | 0 |
| `check FILE [OPTIONS]` | `PAGE ID message` lines, then `N findings` | 0 none, 1 findings, 2 unreadable file |

`OPTIONS` are the reader options. All four are off by default, and then the output is the same as before they existed. A bad value gives exit 2.

| Option | Effect |
|---|---|
| `--kinds FILE.json` | User map from master name to node kind. See "Custom kind map" |
| `--group-depth N` | Scan groups down to N levels (1 to 16, default 1) |
| `--attach outer\|nearest-text` | Where a connector to a group child points. Default `outer`. See "Nested groups" |
| `--links` | Pair off-page references across pages. See "Cross-page links" |

`extract --data` adds shape data and hyperlinks to each node. See "Shape data and hyperlinks".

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

## Custom kind map

Shape kinds come from master names. A user map overrides them. Pass `--kinds FILE.json` to `extract`, `mermaid` or `check`:

```json
{"rules": [{"match": "approval gate", "kind": "decision"}]}
```

`kind` is one of `process`, `decision`, `terminator`, `document`, `data`, `subprocess`, `edge`. The tool compares `match` (lower case) as a substring of the master `NameU`, then of the master `Name`. The first rule that matches wins. If no rule matches, the built-in table applies. An unknown `kind`, a missing file, or bad JSON gives exit 2 and `KIND001 <reason>`.

## Nested groups

`--group-depth N` scans groups down to N levels. The default 1 scans the children of a top-level group, as before. `--attach` decides where a connector to a group child points:

- `outer` (default): the top-level group.
- `nearest-text`: the nearest shape that has text, starting at the child and going up through its groups. If no shape has text, the top-level group.

A shape that a connector maps to becomes a node. A group is a node only if it has text or a connector attaches to it, so an empty group does not raise MAP001 with `nearest-text`.

## Cross-page links

With `--links`, a shape whose master name contains `off-page` gets kind `offpage`. Mermaid draws it as a circle: `n10(("text"))`. `extract --links` adds a top-level `"links"` key:

```json
"links": [{"from_page": "Intake", "from_id": "3", "to_page": "Review", "to_id": "1", "text": "To Review"}]
```

Pairing rules for off-page shapes on different pages:

1. A Hyperlink row `SubAddress` that names another page pairs the shape with the off-page shapes on that page. If that page has several, only those that name the first page back count (when there are any).
2. Otherwise, shapes with equal text pair. The tool ignores case and spaces.

`check --links` adds MAP008 and stops MAP005 for a linked off-page shape. Without `--links`, an off-page master reads as `process`.

## Shape data and hyperlinks

`extract --data` adds two keys to each node:

```json
"data": {"Owning team": "Planning"},
"hyperlinks": [{"address": "https://example.com/wi", "subaddress": "", "description": "Work instruction"}]
```

`data` comes from `Section N="Property"`. The key is the cell `Label` when set, else the row name. The value is the `V` attribute of cell `Value`. Keys are sorted. `hyperlinks` comes from `Section N="Hyperlink"` (cells `Address`, `SubAddress`, `Description`), in file order. The tool reads `V` and does not evaluate formulas. A shape gets only its own rows. It does not inherit rows from its master.

### How these features were checked

Nested groups, cross-page links, and shape data read cell and section names from the Microsoft [MS-VSDX] page on learn.microsoft.com (https://learn.microsoft.com/en-us/openspecs/office_file_formats/ms-vsdx/, no revision date given). The sample generator writes those cells by hand. No drawing saved by Visio was available, so each of these three features is verified only against generated samples (`samples/good_flow_v2.vsdx`, `samples/linked_flow.vsdx`). A real Visio file may differ. The custom kind map reads only master names, which the older samples already cover.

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
| MAP008 | With `check --links` only: an off-page reference has no partner, or more than one |

Node kind comes from the master name (lower case, substring match): `decision`; `terminator`, `start`, `end`; `document`; `data`; `subprocess`, `predefined`; `connector` (an edge). No master, or any other name, gives `process`.

## Design notes

- Direction comes only from `Connect` rows: source is the `ToSheet` of `BeginX`, target is the `ToSheet` of `EndX`. The tool never reads arrow cells or coordinates.
- A shape is an edge when its master says connector, or when it is the `FromSheet` of a `BeginX` or `EndX` row.
- A connector that attaches to a child of a group is remapped to the top-level group ID by default. Groups are scanned one level deep by default. See "Nested groups".
- Shape text keeps line breaks as `\n`. Mermaid output writes them as `<br/>`. Quotes become `#quot;`.
- Output is sorted by numeric shape ID, so diffs stay stable. The sample generator writes fixed zip timestamps for the same reason.
- Each part is read with a 64 MB limit. The tool opens files read-only and never writes a `.vsdx`.
- Any bad part stops the run (exit 2), even when the page you selected is fine.

## Limits

- `.vsdx` only. No `.vsd` (binary) and no `.vssx` stencils.
- No layout, coordinates, images or layers.
- Without `--kinds`, a shape from a custom stencil with an unusual master name reads as `process`.
- Off-page pairing needs `--links`. It pairs shapes. It does not read connectors that Visio draws between pages.
- Shape data and hyperlinks are the shape's own rows. Rows a shape inherits from its master are not read.
- Without `--attach nearest-text`, a connector attached to a group child points to the top-level group. If that group has no text, MAP001 fires.
- The tool reads drawings. It does not judge whether a process is correct.

## Sample files

The sample files were written by script (`tools/gen_samples.py`), not drawn in Visio, so real files may differ. `good_flow_v2.vsdx` (custom master, group in a group, shape data, hyperlinks) and `linked_flow.vsdx` (three pages joined by off-page references) are the samples for the reader options. All data is synthetic.

## References

- ECMA-376 / ISO/IEC 29500-2, Open Packaging Conventions.
- Microsoft [MS-VSDX], Visio file format structure.
- Mermaid flowchart syntax documentation.

MIT licensed. See `LICENSE`.

## License

MIT. See [LICENSE](LICENSE).
