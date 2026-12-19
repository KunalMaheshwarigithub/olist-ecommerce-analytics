"""Check every Entity/Property referenced by report visuals exists in the TMDL model."""
import json
import re
import sys
from pathlib import Path

d = Path(sys.argv[1])
names = {}
for f in (d / "olist_dashboard.SemanticModel/definition/tables").glob("*.tmdl"):
    t = f.read_text(encoding="utf-8")
    tbl = re.search(r"^table (.+)$", t, re.M).group(1).strip().strip("'")
    names[tbl] = {m.strip().strip("'") for m in re.findall(r"^\t(?:measure|column) (.+?)(?: =.*)?$", t, re.M)}


def walk(o, bad):
    if isinstance(o, dict):
        for kind in ("Measure", "Column"):
            if kind in o and "SourceRef" in o[kind].get("Expression", {}):
                ent = o[kind]["Expression"]["SourceRef"].get("Entity")
                if ent and o[kind]["Property"] not in names.get(ent, ()):
                    bad.add((ent, o[kind]["Property"]))
        for v in o.values():
            walk(v, bad)
    elif isinstance(o, list):
        for v in o:
            walk(v, bad)


bad = set()
files = list((d / "olist_dashboard.Report/definition/pages").rglob("visual.json"))
for v in files:
    walk(json.loads(v.read_text()), bad)
print(f"{len(files)} visuals checked; missing refs:", sorted(bad) or "none")
