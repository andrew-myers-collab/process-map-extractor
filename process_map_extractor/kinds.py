"""User kind map (--kinds) and the kind resolver for one file."""
import json

from .package import MAX_PART_BYTES
from .pages import kind_from_master

KINDS = ("process", "decision", "terminator", "document", "data", "subprocess", "edge")


class KindError(Exception):
    """A bad kind map file. The message starts with KIND001."""

    def __init__(self, reason):
        super().__init__(f"KIND001 {reason}")


def load_rules(path):
    """Read a kind map file. Return a list of (lower case match, kind)."""
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_PART_BYTES + 1)
    except OSError as exc:
        raise KindError(f"cannot read {path}: {exc.strerror or exc}") from None
    if len(raw) > MAX_PART_BYTES:
        raise KindError("kind map file is too large")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise KindError(f"kind map is not valid JSON: {exc}") from None
    rules = data.get("rules") if isinstance(data, dict) else None
    if not isinstance(rules, list):
        raise KindError('kind map needs a "rules" list')
    out = []
    for i, rule in enumerate(rules, 1):
        if not isinstance(rule, dict):
            raise KindError(f"rule {i} is not an object")
        match, kind = rule.get("match"), rule.get("kind")
        if not isinstance(match, str) or not match.strip():
            raise KindError(f'rule {i} needs a non-empty "match" text')
        if kind not in KINDS:
            raise KindError(f"rule {i} has unknown kind {kind!r}. Kinds: {', '.join(KINDS)}")
        out.append((match.lower(), kind))
    return out


class KindResolver:
    """Map a master id to a node kind: user rules first, then the built-in table."""

    def __init__(self, masters, master_names, rules=(), links=False):
        self.masters = masters
        self.master_names = master_names
        self.rules = list(rules)
        self.links = links

    def kind(self, master_id):
        name_u, name = self.master_names.get(master_id, ("", ""))
        for match, kind in self.rules:
            if match in name_u.lower() or match in name.lower():
                return kind
        if self.links and "off-page" in (name_u or name).lower():
            return "offpage"
        return kind_from_master(self.masters.get(master_id, ""))
