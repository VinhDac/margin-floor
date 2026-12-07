"""Build the page, site/index.html, and README.md from the same results as the note: every number on
them is read from results.json and the checks' counts, and the claims build_report.py checks are
checked again before anything is written.

Run: python build_page.py   (writes site/index.html, a copy of the PDF beside it, and README.md)
"""
import json
import os
import re
import shutil
import sys

import build_report as rep

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "site")
PDF_NAME = os.path.basename(rep.PDF_COPY)
PDF_URL = f"https://{rep.PAGE}/{PDF_NAME}"


def plain(tex):
    """A value written for the note, made fit for HTML: LaTeX's thousands brace, minus, percent, dashes."""
    s = tex.replace("{,}", ",").replace("$-$", "\u2212").replace("\\%", "%").replace("--", "\u2013")
    s = s.replace("$\\lambda$", "&lambda;").replace("\\given{", "{")
    s = re.sub(r"\\textbf\{([^}]*)\}", r"<b>\1</b>", s)
    s = re.sub(r"\{([0-9.,]+)\}", r"\1", s)
    s = s.replace("\\val{", "{{").replace("}", "}}") if "\\val{" in s else s
    assert "$" not in s and "\\" not in s, f"LaTeX left in {s!r}"
    return s


def rows(tex_rows, values):
    """The note's table rows, as HTML rows, with each \\val{} filled in."""
    out = []
    for line in tex_rows.split("\n"):
        line = re.sub(r"\\val\{([a-z0-9-]+)\}", lambda m: values[m.group(1)], line.strip())
        cells = [plain(c.strip()) for c in line.rstrip("\\").rstrip().rstrip("\\").split("&")]
        out.append("<tr>" + "".join(f"<td>{c}</td>" if i == 0 else f'<td class="num">{c}</td>'
                                    for i, c in enumerate(cells)) + "</tr>")
    return "\n".join(out)


def data(r):
    """What the drawing needs: SPY by week, its largest move and the two volatilities, and the day 2008 leaves."""
    p = r["picture"]
    return {"weeks": p["weeks"], "move": p["move"], "ten": p["ten"], "full": p["full"], "leaves": r["leaves"]["2008-10-15"]}


def fill(text, v, what):
    missing = sorted(set(re.findall(r"\{\{(\w+)\}\}", text)) - set(v))
    assert not missing, f"the {what} asks for {missing}"
    return re.sub(r"\{\{(\w+)\}\}", lambda m: v[m.group(1)], text)


def main():
    r, checks, faults = rep.load("results.json"), rep.load("checks.json"), rep.load("mutations.json")
    rep.claims(r, checks, faults)
    n = rep.numbers(r, checks, faults)
    raw = n.values
    v = {k.replace("-", "_"): plain(x) for k, x in raw.items() if k not in ("t1-rows", "t2-rows", "sens")}
    v["t1_rows"], v["t2_rows"] = rows(raw["t1-rows"], raw), rows(raw["t2-rows"], raw)
    v["sens"] = plain(raw["sens"])
    v["pdf_url"], v["page_url"] = PDF_URL, "https://" + rep.PAGE
    v["data_json"] = json.dumps(data(r), separators=(",", ":"))
    with open(os.path.join(HERE, "page", "note.js"), encoding="utf-8") as f:
        v["script"] = f.read()
    with open(os.path.join(HERE, "page", "note.tpl.html"), encoding="utf-8") as f:
        page = fill(f.read(), v, "page")
    with open(os.path.join(HERE, "page", "README.tpl.md"), encoding="utf-8") as f:
        readme = fill(f.read(), {k: x.replace("&lambda;", "\u03bb") for k, x in v.items()}, "README")
    for text in (page, readme):
        assert "\u2014" not in text, "a long dash"
        assert "??" not in text
    os.makedirs(SITE, exist_ok=True)
    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    shutil.copy(rep.PDF_COPY, os.path.join(SITE, PDF_NAME))
    with open(os.path.join(HERE, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)
    print(f"site/index.html: {len(page):,} bytes; README.md written")


if __name__ == "__main__":
    main()
