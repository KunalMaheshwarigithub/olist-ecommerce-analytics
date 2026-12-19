"""Add calculated table 'Complaint Theme' + measure 'Theme Mention %' so complaint themes plot as one bar series."""
import sys
import uuid
from pathlib import Path

DEF = Path(sys.argv[1])  # ...SemanticModel/definition
THEMES = [("Not received", "Not received %"), ("Late delivery", "Late delivery %"),
          ("Missing / partial", "Missing / partial %"), ("Damaged / defect", "Damaged / defect %"),
          ("Quality", "Quality %"), ("Wrong item", "Wrong item %"), ("Service", "Service %"),
          ("Refund / return", "Refund / return %")]
NL = "\r\n"

rows = ", ".join('{"%s"}' % t for t, _ in THEMES)
table = [
    "table 'Complaint Theme'",
    f"\tlineageTag: {uuid.uuid4()}",
    "",
    "\tcolumn Theme",
    "\t\tdataType: string",
    f"\t\tlineageTag: {uuid.uuid4()}",
    "\t\tsummarizeBy: none",
    "\t\tisNameInferred",
    "\t\tsourceColumn: [Theme]",
    "",
    "\tpartition 'Complaint Theme' = calculated",
    "\t\tmode: import",
    f'\t\tsource = DATATABLE("Theme", STRING, {{{rows}}})',
    "",
]
(DEF / "tables" / "Complaint Theme.tmdl").write_text(NL.join(table), encoding="utf-8", newline="")

model = (DEF / "model.tmdl").read_text(encoding="utf-8")
if "ref table 'Complaint Theme'" not in model:
    model = model.replace("ref table 'olist_bi seller_360'", "ref table 'olist_bi seller_360'" + NL + "ref table 'Complaint Theme'")
    (DEF / "model.tmdl").write_text(model, encoding="utf-8", newline="")

rev = DEF / "tables" / "olist_bi reviews.tmdl"
txt = rev.read_text(encoding="utf-8")
if "measure 'Theme Mention %'" not in txt:
    cases = ", ".join(f'"{t}", [{m}]' for t, m in THEMES)
    block = [f"\tmeasure 'Theme Mention %' = SWITCH(SELECTEDVALUE('Complaint Theme'[Theme]), {cases})",
             "\t\tformatString: 0.0%", "\t\tdisplayFolder: Complaint themes", ""]
    anchor = "\tmeasure 'Not received %'"
    txt = txt.replace(anchor, NL.join(block) + NL + anchor, 1)
    rev.write_text(txt, encoding="utf-8", newline="")
print("ok")
