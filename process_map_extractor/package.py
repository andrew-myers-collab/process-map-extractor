"""Open a .vsdx zip and follow its relationships to the page parts."""
import posixpath
import xml.etree.ElementTree as ET
import zipfile
import zlib
from dataclasses import dataclass, field

R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
DOC_SUFFIXES = ("/relationships/document", "/visio/2010/relationships/document")
PAGES_TYPE = "http://schemas.microsoft.com/visio/2010/relationships/pages"
MASTERS_TYPE = "http://schemas.microsoft.com/visio/2010/relationships/masters"
MAX_PART_BYTES = 64 * 1024 * 1024  # refuse zip bombs


class VsdxError(Exception):
    """A file problem. The code is VSDX001, VSDX002 or VSDX003."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass
class PageRef:
    id: str
    name: str
    index: int
    part: str
    root: ET.Element


@dataclass
class Package:
    file: str
    document_part: str
    pages_part: str
    masters: dict = field(default_factory=dict)  # master id -> name
    master_names: dict = field(default_factory=dict)  # master id -> (NameU, Name)
    pages: list = field(default_factory=list)


def local(tag):
    """Return the tag name without its namespace."""
    return tag.rsplit("}", 1)[-1]


def children(el, name):
    return [c for c in el if isinstance(c.tag, str) and local(c.tag) == name]


def find_child(el, name):
    found = children(el, name)
    return found[0] if found else None


def rels_name(part):
    folder, base = posixpath.split(part)
    return posixpath.join(folder, "_rels", base + ".rels")


def resolve(source_part, target):
    """Turn a relationship target into a zip part name."""
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join(posixpath.dirname(source_part), target))


def read_part(zf, name):
    """Return the bytes of one part. Raise VSDX002 if it is missing."""
    try:
        with zf.open(name) as f:
            data = f.read(MAX_PART_BYTES + 1)
    except KeyError:
        raise VsdxError("VSDX002", f"required part is missing: {name}") from None
    except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError) as exc:
        raise VsdxError("VSDX001", f"cannot read part {name}: {exc}") from None
    if len(data) > MAX_PART_BYTES:
        raise VsdxError("VSDX001", f"part is too large: {name}")
    return data


def read_xml(zf, name):
    data = read_part(zf, name)
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise VsdxError("VSDX003", f"XML in {name} does not parse: {exc}") from None


def read_rels(zf, source_part):
    """Return a list of (id, type, target part) for one source part."""
    root = read_xml(zf, "_rels/.rels" if source_part == "" else rels_name(source_part))
    return [
        (r.get("Id"), r.get("Type", ""), resolve(source_part, r.get("Target", "")))
        for r in children(root, "Relationship")
    ]


def _require(zf, part):
    if part not in zf.namelist():
        raise VsdxError("VSDX002", f"required part is missing: {part}")


def open_package(path):
    """Read the document, masters and all page parts of a .vsdx file."""
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise VsdxError("VSDX001", f"not a readable zip file: {exc}") from None
    with zf:
        if "[Content_Types].xml" not in zf.namelist():
            raise VsdxError("VSDX001", "[Content_Types].xml is missing")
        doc = next(
            (t for _, typ, t in read_rels(zf, "") if typ.endswith(DOC_SUFFIXES)), None
        )
        if doc is None:
            raise VsdxError("VSDX002", "no document relationship in _rels/.rels")
        _require(zf, doc)
        doc_rels = read_rels(zf, doc)
        pages_part = next((t for _, typ, t in doc_rels if typ == PAGES_TYPE), None)
        if pages_part is None:
            raise VsdxError("VSDX002", "no pages relationship in the document")
        masters_part = next((t for _, typ, t in doc_rels if typ == MASTERS_TYPE), None)
        pkg = Package(path_name(path), doc, pages_part)
        if masters_part and masters_part in zf.namelist():
            masters_root = read_xml(zf, masters_part)
            pkg.masters = read_masters(masters_root)
            pkg.master_names = read_master_names(masters_root)
        pkg.pages = read_pages(zf, pages_part)
    return pkg


def path_name(path):
    return posixpath.basename(str(path).replace("\\", "/"))


def read_masters(root):
    out = {}
    for m in children(root, "Master"):
        name = m.get("NameU") or m.get("Name") or ""
        if m.get("ID") is not None:
            out[m.get("ID")] = name
    return out


def read_master_names(root):
    """Return master id -> (NameU, Name). Both are kept for user kind rules."""
    return {
        m.get("ID"): (m.get("NameU") or "", m.get("Name") or "")
        for m in children(root, "Master")
        if m.get("ID") is not None
    }


def read_pages(zf, pages_part):
    root = read_xml(zf, pages_part)
    rels = {i: t for i, _, t in read_rels(zf, pages_part)}
    pages = []
    for el in children(root, "Page"):
        rel = find_child(el, "Rel")
        rid = None if rel is None else rel.get(R_ID)
        if rid is None:
            for key, value in (rel.attrib.items() if rel is not None else []):
                if local(key) == "id":
                    rid = value
        if rid not in rels:
            raise VsdxError("VSDX002", f"page {el.get('Name')} has no page file")
        part = rels[rid]
        name = el.get("Name") or el.get("NameU") or ""
        pages.append(PageRef(el.get("ID", ""), name, len(pages) + 1, part, read_xml(zf, part)))
    if not pages:
        raise VsdxError("VSDX002", f"no pages in {pages_part}")
    return pages
