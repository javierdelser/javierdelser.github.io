#!/usr/bin/env python3
"""Build assets/pdf/Javier_Del_Ser_CVA.pdf: the abbreviated CV (CVA) in the format of the template of the Spanish State
Research Agency (AEI, Ministry of Science, Innovation and Universities), from _data/cva.yml.

The layout follows the official template: ministry and AEI logos in the page header, the "ABBREVIATED CURRICULUM VITAE
(CVA)" title box, the completion date box, the Part A tables, the Part B summary, the Part C numbered lists and the
"Page X of Y" footer. The header logos are taken from the official Word template and live in bin/cva/.

Usage (from the repository root):
    python3 bin/make_cva_pdf.py            # writes the HTML and prints it to PDF with headless Chrome
    python3 bin/make_cva_pdf.py --html-only
    python3 bin/make_cva_pdf.py --private  # private copy with the personal data of bin/cva/private.yml

The public PDF never contains the ID number, birth date or phone ("Available on request"). With --private, the fields of
bin/cva/private.yml (git-ignored; keys of the "personal" and "current_position" sections, e.g. birth_date, id_number,
phone) replace them, and the PDF is written to bin/cva/private/ (git-ignored, outside the website) for submission to calls.

Checks the template limits: Part B at most 5,000 characters (including spaces) and the CVA at most 4 pages.
Requires PyYAML and Google Chrome / Chromium (version 131 or later, for the page header and footer) on PATH.
"""
import base64
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "_data", "cva.yml")
LOGOS = os.path.join(ROOT, "bin", "cva")
OUT_PDF = os.path.join(ROOT, "assets", "pdf", "Javier_Del_Ser_CVA.pdf")
PRIVATE_DATA = os.path.join(LOGOS, "private.yml")
PRIVATE_PDF = os.path.join(LOGOS, "private", "Javier_Del_Ser_CVA_private.pdf")
MAX_SUMMARY_CHARS = 5000
MAX_PAGES = 4


def esc(s):
    return html.escape(str(s)) if s is not None else ""


def md(s):
    """Very small markdown subset: **bold**, _italic_ and [text](url)."""
    s = esc(s)
    s = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w/])_(.+?)_(?![\w])", r"<i>\1</i>", s)
    return s


def plain(s):
    """Text as printed (markup removed), to count the characters of Part B."""
    s = re.sub(r"\[(.+?)\]\((.+?)\)", r"\1", str(s))
    return re.sub(r"\*\*|(?<![\w/])_|_(?![\w])", "", s)


def png_uri(name):
    with open(os.path.join(LOGOS, name), "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def numbered(values):
    """'1) a<br>2) b' for fields that hold one value per current position, as in the template."""
    if len(values) == 1:
        return esc(values[0])
    return "<br>".join(f"{i}) {esc(v)}" for i, v in enumerate(values, 1))


def cell(text, span, cls=""):
    cls = f' class="{cls}"' if cls else ""
    return f'<td colspan="{span}"{cls}>{text}</td>'


def row(*cells):
    return "<tr>" + "".join(cell(*c) for c in cells) + "</tr>"


# Part A tables are drawn on a grid of 20 columns (5% each) so that every row can reproduce the cell widths of the template.
GRID = '<colgroup>' + '<col style="width:5%">' * 20 + "</colgroup>"


def part_a(cv):
    p, cur = cv["personal"], cv["current_position"]
    pos = cur["positions"]
    links = "<br>".join(f'<a href="{esc(u)}">{esc(u)}</a>' for u in p.get("web", []))
    personal = [
        row(("First name", 4), (esc(p["first_name"]), 16)),
        row(("Family name", 4), (esc(p["family_name"]), 16)),
        row(("Gender", 4), (esc(p["gender"]), 7), ("Birth date (dd/mm/yyyy)", 6), (esc(p["birth_date"]), 3, "small")),
        row(("Social Security, Passport or ID number", 10), (esc(p["id_number"]), 10)),
        row(("Email", 4), ("<br>".join(esc(e) for e in p["emails"]), 6), ("Web URL", 3, "c"), (links, 7)),
        row(("Open Researcher and Contributor ID (ORCID)", 12), (esc(p["orcid"]), 8)),
    ]
    a1 = [
        row(("Position", 5), (numbered([x["position"] for x in pos]), 15, "c")),
        row(("Start date", 5), (numbered([x["start_date"] for x in pos]), 15, "c")),
        row(("Institution", 5), (numbered([x["institution"] for x in pos]), 15, "c")),
    ]
    if len(pos) == 2:
        a1.append(row(("Department/Center", 5), ("1) " + esc(pos[0]["department"]), 7, "c"), ("2) " + esc(pos[1]["department"]), 8)))
    else:
        a1.append(row(("Department/Center", 5), (numbered([x["department"] for x in pos]), 15, "c")))
    a1 += [
        row(("Country", 5), (esc(cur["country"]), 7, "c"), ("Phone number", 4), (esc(cur["phone"]), 4, "c small")),
        row(("Keywords", 5), (esc(cur["keywords"]), 15, "c")),
    ]
    a2 = "".join(row((esc(x["period"]), 4), (md(x["text"]), 16)) for x in cv["previous_positions"])
    a3 = "".join(row((md(x["degree"]), 9), (md(x["university"]), 9), (esc(x["year"]), 2, "c")) for x in cv["education"])
    return f"""
<h2>Part A<sup>1</sup>. PERSONAL INFORMATION</h2>
<table class="grid">{GRID}{''.join(personal)}</table>
<h3>A.1. Current position</h3>
<table class="grid">{GRID}{''.join(a1)}</table>
<h3>A.2. Previous positions (include any research activity interruptions and the total number of months)</h3>
<table class="grid">{GRID}{row(("Period", 4, "c"), ("Position/Institution/Country/Reason for interruption", 16, "c"))}{a2}</table>
<h3>A.3. Education</h3>
<table class="grid">{GRID}{row(("PhD, Master’s, Bachelor’s", 9, "c"), ("University/Country", 9, "c"), ("Year", 2, "c"))}{a3}</table>
"""


def items(lst):
    return '<ol class="items">' + "".join(f"<li>{md(x)}</li>" for x in lst) + "</ol>"


def note(section):
    return f'<p class="note">{md(section["note"])}</p>' if section.get("note") else ""


def build_html(cv):
    summary = "".join(f'<p class="summary"><b>{md(x["heading"])}</b> {md(x["text"])}</p>' for x in cv["summary"])
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Abbreviated CV (CVA) - Javier Del Ser</title>
<style>
  @page {{
    size: A4;
    margin: 8mm 21mm 20mm 17mm;
    @bottom-right {{ content: "Page " counter(page) " of " counter(pages); font: bold 10pt Arial, sans-serif; color: #7f7f7f; }}
  }}
  @page :first {{
    @bottom-left {{
      content: "\\00B9  All fields in Part A are mandatory, except for the \\2018Web URL\\2019 field.";
      font: 8pt Calibri, Carlito, Arial, sans-serif; color: #000; vertical-align: top; padding-top: 1.5mm;
      border-top: 0.6pt solid #000; width: 60mm; margin-left: 8mm; white-space: nowrap;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: Arial, 'Liberation Sans', Helvetica, sans-serif; font-size: 10.5pt; color: #000; line-height: 1.15; margin: 0; }}
  a {{ color: #0563c1; }}
  /* The logos sit in a table header, which Chrome repeats at the top of every printed page. */
  table.page {{ width: 100%; border-collapse: collapse; }}
  table.page > thead > tr > td {{ padding: 0; }}
  table.page > tbody > tr > td {{ padding: 0 0 0 8mm; }}
  .pagehead {{ position: relative; height: 22mm; }}
  .pagehead img {{ position: absolute; top: 3.5mm; }}
  .pagehead .miciu {{ left: 0; width: 34mm; }}
  .pagehead .aei {{ right: 0; width: 15.5mm; top: 2.5mm; }}
  .small {{ font-size: 9.5pt !important; }}
  .title {{ width: 86mm; margin: 0 auto; border: 0.8pt solid #000; padding: 4.5mm 0; text-align: center; font-weight: bold;
            font-size: 12pt; box-shadow: 1.2pt 1.2pt 0 #7f7f7f; }}
  .completion {{ border-collapse: collapse; margin: 6mm 0 6mm auto; width: 82mm; margin-right: 6mm; }}
  .completion td {{ border: 0.6pt solid #000; padding: 0.5mm 1.5mm; font-size: 10.5pt; }}
  .completion td:first-child {{ font-weight: bold; width: 36mm; white-space: nowrap; }}
  h2 {{ font-size: 10.5pt; margin: 0 0 0.5mm; font-weight: bold; }}
  h2 sup {{ font-size: 6.5pt; }}
  h3 {{ font-size: 10.5pt; margin: 4mm 0 0.5mm; font-weight: bold; }}
  table.grid {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
  table.grid td, table.grid th {{ border: 0.6pt solid #000; padding: 0.2mm 1.3mm; vertical-align: middle; font-size: 10.5pt;
                                   font-weight: normal; }}
  table.grid th {{ text-align: center; }}
  table.grid .c {{ text-align: center; }}
  .partb {{ margin-top: 4mm; }}
  .partb h2 i {{ font-weight: bold; }}
  p.summary {{ text-align: justify; margin: 0 0 2.2mm; }}
  p.note {{ font-style: italic; margin: 0 0 0.5mm; }}
  ol.items {{ margin: 0; padding-left: 7mm; }}
  ol.items li {{ margin: 0; padding-left: 1mm; }}
  h3.c-section {{ margin-top: 3mm; }}
</style></head><body>
<table class="page"><thead><tr><td><div class="pagehead"><img class="miciu" src="{png_uri('logo_miciu.png')}" alt="Ministerio de Ciencia, Innovación y Universidades"><img class="aei" src="{png_uri('logo_aei.png')}" alt="Agencia Estatal de Investigación"></div></td></tr></thead><tbody><tr><td>
<div class="title">ABBREVIATED CURRICULUM VITAE (CVA)</div>
<table class="completion"><tr><td>Completion date</td><td>{esc(cv["completion_date"])}</td></tr></table>
{part_a(cv)}
<div class="partb">
<h2>Part B. CV SUMMARY <i>(see guidelines)</i> <span style="font-weight:normal">(max. 5000 characters, including spaces)</span></h2>
{summary}
</div>
<h2 style="margin-top:3mm">Part C. LIST OF MORE RELEVANT CONTRIBUTIONS</h2>
<h3 style="margin-top:0">C.1. Most important publications in peer-reviewed journals, books, and conference proceedings</h3>
{note(cv["publications"])}{items(cv["publications"]["items"])}
<h3 class="c-section">C.2. Conferences</h3>
{note(cv["conferences"])}{items(cv["conferences"]["items"])}
<h3 class="c-section">C.3. Research projects or lines of research in which you have participated</h3>
{note(cv["projects"])}{items(cv["projects"]["items"])}
<h3 class="c-section">C.4. Participation in technology/knowledge transfer activities and the exploitation of research results</h3>
{note(cv["transfer"])}{items(cv["transfer"]["items"])}
</td></tr></tbody></table>
</body></html>
"""


def page_count(pdf):
    try:
        out = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True, check=True).stdout
        return int(re.search(r"^Pages:\s+(\d+)", out, flags=re.M).group(1))
    except (OSError, subprocess.CalledProcessError, AttributeError):
        return None


def main():
    with open(DATA, encoding="utf-8") as f:
        cv = yaml.safe_load(f)
    out_pdf = OUT_PDF
    if "--private" in sys.argv:
        if not os.path.exists(PRIVATE_DATA):
            sys.exit(f"{PRIVATE_DATA} not found")
        with open(PRIVATE_DATA, encoding="utf-8") as f:
            private = yaml.safe_load(f) or {}
        for section in ("personal", "current_position"):
            cv[section].update({k: str(v) for k, v in (private.get(section) or {}).items()})
        out_pdf = PRIVATE_PDF
        os.makedirs(os.path.dirname(out_pdf), exist_ok=True)

    chars = sum(len(plain(x["heading"])) + 1 + len(plain(x["text"])) for x in cv["summary"]) + len(cv["summary"]) - 1
    flag = "  WARNING: over the limit of the template" if chars > MAX_SUMMARY_CHARS else ""
    print(f"Part B: {chars} characters including spaces (max. {MAX_SUMMARY_CHARS}){flag}")

    tmp = tempfile.mkdtemp()
    page = os.path.join(tmp, "cva.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(build_html(cv))
    if "--html-only" in sys.argv:
        print(page)
        return

    chrome = next((c for c in ("google-chrome", "chromium", "chromium-browser") if shutil.which(c)), None)
    if not chrome:
        sys.exit("Google Chrome / Chromium not found on PATH")
    subprocess.run(
        [chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={out_pdf}", "file://" + page],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    shutil.rmtree(tmp, ignore_errors=True)
    pages = page_count(out_pdf)
    flag = "  WARNING: over the limit of the template" if pages and pages > MAX_PAGES else ""
    print(f"Wrote {out_pdf} ({pages if pages else '?'} pages, max. {MAX_PAGES}){flag}")


if __name__ == "__main__":
    main()
