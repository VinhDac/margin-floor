"""Build the note, report/note.pdf, from results.json and the counts checks.py and mutations.py leave.

Every figure in the note's text is a macro written here from those files (\\val{name}) or one of the
study's own settings or a paragraph of the supervisory statement (\\given{...}, checked against GIVEN).
The text is searched for any other digit: a number typed by hand stops the build. The sentences that
compare numbers are checked against the results first (claims), and the note must be two pages or fewer.

Run: python build_report.py   (needs pdflatex)
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "report")
PDF_COPY = os.path.join(os.path.dirname(HERE), "Dac-Vinh-Nguyen-Margin-Floor.pdf")
PAGES = 2
REPO = "github.com/VinhDac/margin-floor"
PAGE = "vinhdac.github.io/notes/margin-floor"
SS = "https://www.bankofengland.co.uk/paper/2026/ss/near-final-supervisory-statement-on-ccp-margin"
MONTHS = "January February March April May June July August September October November December".split()
# The study's settings and the statement's paragraphs and dates, the only digits the text may type.
GIVEN = {"1", "5", "7", "10", "20", "25", "60", "99", "250", "500", "0.94", "0.97", "0.99", "1000", "2007", "2008",
         "2010", "2017", "2018", "2019", "2020", "2026", "2", "16", "19", "30", "3.5", "3.8", "3.10", "3.15", "3.17", "3.18"}
OPTIONS = ("none", "buffer", "stress", "floor", "full")
NAMES = {"none": "no tool", "buffer": "(a) \\given{25}\\% buffer", "stress": "(b) \\given{25}\\% stress weight",
         "floor": "(c) ten-year floor", "full": "floor on the whole history"}
FACTORS = {"SPY": "US equities", "EFA": "equities ex US", "TLT": "long Treasuries", "IEF": "\\given{7}-\\given{10}y Treasuries",
           "GLD": "gold", "USO": "oil", "FXE": "euro"}
SENS = (("lam 0.94", "EWMA decay \\given{0.94}"), ("lam 0.99", "decay \\given{0.99}"),
        ("window 250", "z window \\given{250} days"), ("window 1000", "\\given{1000} days"))


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def pct(x, d=2):
    return f"{100 * x:.{d}f}\\%"


def times(x):
    return f"{x:.2f}"


def day(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


class Numbers:
    def __init__(self):
        self.values = {}

    def __setitem__(self, name, text):
        assert re.fullmatch(r"[a-z0-9-]+", name), f"bad macro name {name}"
        assert name not in self.values, f"{name} twice"
        self.values[name] = str(text)

    def tex(self):
        lines = ["% written by build_report.py from the results: do not edit"]
        lines += [f"\\expandafter\\def\\csname val@{k}\\endcsname{{{v}}}" for k, v in self.values.items()]
        return "\n".join(lines) + "\n"


def claims(r, checks, faults):
    """The note's sentences that compare numbers, checked before anything is written."""
    s = r["SPY"]
    fp = s["floor_path"]
    assert fp["2020-02-19"] < 0.75 * fp["2017-12-29"], "the ten-year volatility no longer fell a quarter"
    assert s["full_path"]["2020-02-19"] > fp["2020-02-19"], "the whole history no longer remembers more"
    assert r["leaves"]["2008-10-15"].startswith("2018-"), "2008 no longer leaves in 2018"
    assert r["leaves"]["2020-03-16"].startswith("2030-"), "2020 no longer leaves in 2030"
    assert s["floor_binds_2020"], "the floor no longer binds on 19 February 2020"
    # the floor halves peak over trough but hardly touches the 5-day rise
    assert s["floor"]["peak_trough"] < 0.6 * s["none"]["peak_trough"], "the floor no longer halves peak over trough"
    assert s["floor"]["up5"] > 0.85 * s["none"]["up5"], "the floor now cuts the 5-day rise"
    assert s["full"]["ep_2020"] < s["floor"]["ep_2020"] and s["full"]["cost"] > s["floor"]["cost"]
    assert s["full"]["up5"] < s["floor"]["up5"]
    assert s["stress"]["up5"] == min(s[o]["up5"] for o in OPTIONS), "stress is no longer the calmest on SPY"
    assert s["stress"]["cost"] == max(s[o]["cost"] for o in OPTIONS), "stress is no longer the dearest on SPY"
    sc = s["same_cost"]
    assert sc["full"]["breach_rate"] > sc["floor"]["breach_rate"] and sc["stress"]["breach_rate"] > sc["floor"]["breach_rate"]
    t = r["TLT"]
    assert t["buffer"]["up5"] < min(t[o]["up5"] for o in ("stress", "floor", "full")), "TLT: the buffer is no longer best at 5 days"
    assert abs(t["full"]["ep_2020"] / t["floor"]["ep_2020"] - 1) < 0.05, "TLT: the whole history now helps"
    f = r["FXE"]
    assert f["floor"]["up5"] < 0.75 * f["none"]["up5"], "FXE: the floor no longer cuts the 5-day rise"
    for name, _ in SENS:
        v = r["sensitivity"][name]["SPY"]
        assert v["full"]["ep_2020"] < v["floor"]["ep_2020"], f"{name}: the whole history no longer beats the floor"
    early = r["sensitivity"]["buffer used at +10% in 10 days"]
    assert early["SPY"]["buffer"]["ep_2020"] > s["buffer"]["ep_2020"], "an early trigger no longer worsens SPY's 2020"
    assert r["TLT"]["buffer"]["up5"] + 0.15 < early["TLT"]["buffer"]["up5"] < r["TLT"]["stress"]["up5"], "TLT's buffer edge no longer narrows"
    assert r["EFA"]["floor"]["up5"] > 0.85 * r["EFA"]["none"]["up5"], "EFA: the floor now cuts the 5-day rise"
    st = r["sensitivity"]["stress set from 2010"]["SPY"]["stress"]
    assert st["ep_2020"] > s["floor"]["ep_2020"] and st["up5"] > s["stress"]["up5"], "the stress set from 2010 no longer forgets"
    assert all(r[k]["none"]["breach_rate"] > 0.0105 for k in FACTORS), "the base no longer breaches over 1%"
    assert r["SPY"]["first_day"].startswith("2007") and r["SPY"]["last_day"] >= "2026-11"
    assert checks["held"] == checks["of"] and faults["caught"] == faults["of"], "a check fails or a fault is missed"


def numbers(r, checks, faults):
    n = Numbers()
    n["date"] = day(dt.date.today().isoformat())
    n["repo"], n["repo-url"] = REPO, "https://" + REPO
    n["page"], n["page-url"] = PAGE, "https://" + PAGE
    s = r["SPY"]
    n["first"], n["last"] = day(s["first_day"]), day(s["last_day"])
    n["days"] = f"{s['none']['days']:,d}".replace(",", "{,}")
    n["vol17"], n["vol20"] = pct(s["floor_path"]["2017-12-29"]), pct(s["floor_path"]["2020-02-19"])
    n["full20"] = pct(s["full_path"]["2020-02-19"])
    n["leave08"], n["leave20"] = day(r["leaves"]["2008-10-15"]), day(r["leaves"]["2020-03-16"])
    for o in OPTIONS:
        x = s[o]
        n[f"{o}-cost"], n[f"{o}-breach"] = pct(x["cost"]), pct(x["breach_rate"])
        n[f"{o}-up5"], n[f"{o}-pt"] = pct(x["up5"], 0), f"{x['peak_trough']:.1f}"
        n[f"{o}-ep"], n[f"{o}-same"] = times(x["ep_2020"]), pct(s["same_cost"][o]["breach_rate"])
    n["t1-rows"] = "\n".join(
        f"{NAMES[o]} & \\val{{{o}-cost}} & \\val{{{o}-breach}} & \\val{{{o}-same}} & \\val{{{o}-up5}} & "
        f"\\val{{{o}-pt}} & \\val{{{o}-ep}} \\\\" for o in OPTIONS)
    rows = []
    for k, name in FACTORS.items():
        x = r[k]
        best = min(OPTIONS[1:], key=lambda o: x[o]["ep_2020"])
        cells = [(f"\\textbf{{{times(x[o]['ep_2020'])}}}" if o == best else times(x[o]["ep_2020"])) +
                 f" / {pct(x[o]['up5'], 0)}" for o in OPTIONS]
        rows.append(f"{k}, {name} & " + " & ".join(cells) + " \\\\")
    n["t2-rows"] = "\n".join(rows)
    t, f = r["TLT"], r["FXE"]
    n["tlt-buffer-up5"], n["tlt-stress-up5"] = pct(t["buffer"]["up5"], 0), pct(t["stress"]["up5"], 0)
    n["tlt-floor-ep"], n["tlt-full-ep"] = times(t["floor"]["ep_2020"]), times(t["full"]["ep_2020"])
    n["fxe-none-up5"], n["fxe-floor-up5"] = pct(f["none"]["up5"], 0), pct(f["floor"]["up5"], 0)
    sens = []
    for name, label in SENS:
        v = r["sensitivity"][name]["SPY"]
        sens.append(f"{label}: {times(v['full']['ep_2020'])} against {times(v['floor']['ep_2020'])}")
    n["sens"] = "; ".join(sens)
    st = r["sensitivity"]["stress set from 2010"]["SPY"]["stress"]
    n["st10-ep"], n["st10-up5"] = times(st["ep_2020"]), pct(st["up5"], 0)
    early = r["sensitivity"]["buffer used at +10% in 10 days"]
    n["early-spy-ep"], n["early-tlt-up5"] = times(early["SPY"]["buffer"]["ep_2020"]), pct(early["TLT"]["buffer"]["up5"], 0)
    n["base-lo"] = pct(min(r[k]["none"]["breach_rate"] for k in FACTORS))
    n["base-hi"] = pct(max(r[k]["none"]["breach_rate"] for k in FACTORS))
    n["binds"] = pct(s["floor_binds"], 0)
    n["checks"] = f"{checks['held']} of {checks['of']}"
    n["faults"] = f"{faults['caught']} of {faults['of']}"
    return n


def figure(r):
    """SPY: each week's largest one-day move, and the ten-year and whole-history volatility known each week."""
    p = r["picture"]
    w = np.array(p["weeks"], dtype="datetime64[D]")
    mv = np.array(p["move"]) * 100
    ten = np.array([np.nan if x is None else x for x in p["ten"]]) * 100
    full = np.array([np.nan if x is None else x for x in p["full"]]) * 100
    fig, ax = plt.subplots(figsize=(6.9, 1.75))
    ax.vlines(w, 0, mv, color="#C9CED6", lw=0.8)
    ax.plot(w, full, color="#B5541C", lw=1.5)
    ax.plot(w, ten, color="#1F6FB2", lw=1.8)
    ax.set_ylim(0, 3.2)
    for lab, ymd in (("2008 leaves", r["leaves"]["2008-10-15"]),):
        x = np.datetime64(ymd)
        ax.axvline(x, color="#1B2430", lw=0.6, ls=(0, (2, 2)))
        ax.text(x, 3.05, " " + lab, fontsize=7, color="#1B2430", va="top")
    ax.text(np.datetime64("2013-01-01"), 1.72, "whole history", fontsize=7.5, color="#B5541C")
    ax.text(np.datetime64("2013-01-01"), 0.55, "ten-year window", fontsize=7.5, color="#1F6FB2")
    ax.set_ylabel("% a day", fontsize=7.5, color="#5B6573")
    ax.tick_params(labelsize=7.5, colors="#5B6573")
    ax.set_xlim(w[0], w[-1])
    for side in ("right", "top"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#C9CED6")
    fig.subplots_adjust(left=0.07, right=0.99, top=0.97, bottom=0.12)
    fig.savefig(os.path.join(OUT, "fig-window.pdf"))
    plt.close(fig)


def no_loose_digits(tex):
    """Every digit in the note's body is inside \\val{}, \\given{}, a name, a colour or a length."""
    body = tex.split("\\begin{document}", 1)[1]
    body = re.sub(r"\\(val|given)\{[^}]*\}", "", body)
    body = re.sub(r"\\multicolumn\{[0-9]+\}", "", body)
    body = re.sub(r"\[[^\]]*\]", "", body)
    body = re.sub(r"\\[a-zA-Z]+\{[0-9.]+(pt|mm|em)\}", "", body)
    body = re.sub(r"-?[0-9.]+(pt|mm|em)", "", body)
    body = body.replace(SS, "")
    loose = re.findall(r"\S*[0-9]\S*", body)
    assert not loose, "a number typed by hand: " + ", ".join(sorted(set(loose)))[:300]
    for g in re.findall(r"\\given\{([^}]*)\}", tex):
        assert g in GIVEN, f"\\given{{{g}}} is not a setting of the study"
    assert "\u2014" not in tex, "a long dash"


def pages(pdf):
    with open(pdf, "rb") as f:
        return len(re.findall(rb"/Type\s*/Page[^s]", f.read()))


def main():
    r, checks, faults = load("results.json"), load("checks.json"), load("mutations.json")
    claims(r, checks, faults)
    with open(os.path.join(OUT, "numbers.tex"), "w", encoding="utf-8", newline="\n") as f:
        f.write(numbers(r, checks, faults).tex())
    figure(r)
    with open(os.path.join(OUT, "note.tex"), encoding="utf-8") as f:
        no_loose_digits(f.read())
    for _ in range(2):
        p = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "note.tex"], cwd=OUT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            print(p.stdout[-3000:])
            sys.exit(1)
    with open(os.path.join(OUT, "note.log"), encoding="utf-8", errors="replace") as f:
        assert "Overfull \\hbox" not in f.read(), "lines run into the margin"
    n = pages(os.path.join(OUT, "note.pdf"))
    assert n <= PAGES, f"{n} pages"
    shutil.copy(os.path.join(OUT, "note.pdf"), PDF_COPY)
    print(f"note.pdf: {n} pages, copied to {PDF_COPY}")


if __name__ == "__main__":
    main()
