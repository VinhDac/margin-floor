"""Rules the study depends on. Each must hold before any number is used. Writes checks.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

import study as S

HERE = os.path.dirname(os.path.abspath(__file__))
TOL = 1e-9


def fake(n=3200, seed=1, vol=0.01):
    rng = np.random.default_rng(seed)
    r = rng.standard_t(5, n) * vol / np.sqrt(5 / 3)
    r[2000:2060] *= 4                                  # a stress spell
    return r, pd.bdate_range("2010-01-04", periods=n)


def c_past():
    """Every option's margin for a day reads only the days before it: changing that day and later moves nothing earlier."""
    r, d = fake()
    t = 2700
    q = r.copy()
    q[t:] = q[t:] * 5 + 0.03
    a, _ = S.options(r, d)
    b, _ = S.options(q, d)
    return all(np.allclose(a[o][:t + 1], b[o][:t + 1], equal_nan=True) for o in S.OPTIONS) and \
        all(not np.isclose(a[o][t + 1], b[o][t + 1]) for o in S.OPTIONS)


def c_ewma():
    """Moves of a constant size give that size as volatility, once the decay has started."""
    v = S.ewma(np.where(np.arange(400) % 2, 0.02, -0.02))
    return np.allclose(v[1:], 0.02)


def c_ewma_decay():
    """One large move lifts tomorrow's variance by (1 - lambda) times its square, and that share decays by lambda a day."""
    r = np.full(300, 0.01)
    r[200] = 0.05
    v = S.ewma(r) ** 2
    return abs(v[201] - (S.LAM * 0.01 ** 2 + (1 - S.LAM) * 0.05 ** 2)) < 1e-12 and \
        abs((v[202] - 0.01 ** 2) / (v[201] - 0.01 ** 2) - S.LAM) < 1e-9 and abs(v[200] - 0.01 ** 2) < 1e-12


def c_quantile():
    """The base margin's z quantile is the 99% of the last WINDOW absolute standardised moves, day t excluded."""
    r, d = fake()
    im, z = S.base(r)
    s = S.ewma(r)
    t = 2500
    want = s[t] * np.quantile(np.abs(r[t - S.WINDOW:t]) / s[t - S.WINDOW:t], S.Q)
    return abs(im[t] - want) < 1e-12 and np.isnan(im[S.WINDOW - 1])


def c_coverage():
    """On steady returns the base margin is breached about 1.2% of the time, not 1%: a new move beats the 99% quantile of
    500 past ones (pandas' linear rule, at rank 494.01) with chance (500 - 494.01) / 501, 1.20%."""
    rng = np.random.default_rng(7)
    r = rng.normal(0, 0.01, 40000)
    im, _ = S.base(r)
    k = ~np.isnan(im)
    rate = (np.abs(r[k]) > im[k]).mean()
    return abs(rate - (500 - 494.01) / 501) < 0.0015


def c_ten():
    """The floor's volatility is the plain standard deviation of the last 2,520 returns, day t excluded."""
    r, d = fake()
    _, z = S.base(r)
    fl = S.floor_margin(r, z)
    t = 3000
    zq = pd.Series(z).rolling(S.WINDOW).quantile(S.Q).shift(1).iloc[t]
    return abs(fl[t] - np.std(r[t - S.TEN:t], ddof=1) * zq) < 1e-12 and S.TEN == 2520


def c_five_years():
    """Under five years of returns there is no floor; at five years there is one, read off all of them."""
    r, d = fake()
    _, z = S.base(r)
    fl = S.floor_margin(r, z)
    zq = pd.Series(z).rolling(S.WINDOW).quantile(S.Q).shift(1).iloc[1260]
    return np.isnan(fl[1259]) and abs(fl[1260] - np.std(r[:1260], ddof=1) * zq) < 1e-12


def c_full():
    """The full-history floor reads every return before day t, however many."""
    r, d = fake()
    _, z = S.base(r)
    al = S.floor_margin(r, z, n=len(r))
    t = 3100
    zq = pd.Series(z).rolling(S.WINDOW).quantile(S.Q).shift(1).iloc[t]
    return abs(al[t] - np.std(r[:t], ddof=1) * zq) < 1e-12


def c_forgets():
    """Ten years after a stress spell the ten-year floor drops it; the full-history floor keeps it."""
    r = np.full(6000, 0.01) * np.where(np.arange(6000) % 2, 1, -1)
    r[100:160] *= 5
    _, z = S.base(r)
    fl, al = S.floor_margin(r, z), S.floor_margin(r, z, n=len(r))
    return fl[100 + S.TEN + 100] < fl[1500] * 0.9 and al[100 + S.TEN + 100] > al[5900] * 0.999 and al[5900] > fl[5900] * 1.01


def c_stress():
    """The stress margin is the largest 99% quantile of absolute moves over any 250 days so far, never falling, even
    when the spell is more than ten years back."""
    r, d = fake()
    r[100:160] *= 6
    st = S.stressed(r, d)
    q = pd.Series(np.abs(r)).rolling(S.STRESS).quantile(S.Q)
    t = 3150
    return abs(st[t] - q.iloc[:t].max()) < 1e-15 and q.iloc[2700:t].max() < 0.9 * q.iloc[:t].max() and bool((np.diff(st[S.STRESS:]) >= 0).all()) and np.isnan(st[S.STRESS - 1])


def c_stress_from():
    """A stress set from a date ignores every span that starts before it, so an earlier spell is not in it."""
    r, d = fake()
    keep = S.STRESS_FROM
    try:
        S.STRESS_FROM = str(d[2100].date())
        st = S.stressed(r, d)
    finally:
        S.STRESS_FROM = keep
    q = pd.Series(np.abs(r)).rolling(S.STRESS).quantile(S.Q)
    first = 2100 + S.STRESS - 1
    return np.isnan(st[first]) and abs(st[first + 1] - q.iloc[first]) < 1e-15 and abs(st[3199] - q.iloc[first:3199].max()) < 1e-15


def c_buffer_quiet():
    """With margin steady the buffer is all there: margin is 25% over."""
    m = S.buffered(np.full(200, 2.0))
    return np.allclose(m, 2.5)


def c_buffer_spent():
    """A jump of half in the margin spends the buffer before the call rises; slow rises do not touch it; it refills over 60 days."""
    im = np.r_[np.full(100, 1.0), np.full(200, 1.5)]
    m = S.buffered(im)
    slow = S.buffered(np.r_[np.full(100, 1.0), np.full(200, 1.2)])
    back = 100 + S.SPAN + S.REPLENISH
    return abs(m[99] - 1.25) < TOL and abs(m[100] - 1.5) < TOL and abs(m[100 + S.SPAN - 1] - 1.5) < TOL and \
        abs(m[back - 2] - 1.875) > 1e-6 and abs(m[back] - 1.875) < TOL and abs(slow[150] - 1.5) < TOL


def c_options():
    """Stress weighs the stressed margin a quarter; the floors never cut the margin; the buffered one is never under the base."""
    r, d = fake()
    o, fl = S.options(r, d)
    im, st = o["none"], S.stressed(r, d)
    k = ~np.isnan(o["stress"]) & ~np.isnan(o["full"]) & ~np.isnan(o["buffer"])
    stress = 0.75 * im + 0.25 * np.maximum(st, im)
    return np.allclose(o["stress"][k], stress[k]) and bool((o["floor"][k] >= im[k] - TOL).all()) and \
        bool((o["full"][k] >= im[k] - TOL).all()) and bool((o["buffer"][k] >= im[k] - TOL).all()) and \
        np.allclose(o["floor"][k], np.maximum(im, fl)[k]) and         np.allclose(o["full"][k], np.maximum(im, S.floor_margin(r, S.base(r)[1], n=len(r)))[k]) and         not np.allclose(o["full"][k], o["floor"][k])


def c_judge():
    """Breaches, cost, 5-day rise, peak over trough and an episode's rise, on numbers worked by hand."""
    dates = pd.bdate_range("2019-12-02", periods=60)
    m = np.ones(60)
    m[35], m[45:49], m[49:] = 0.5, 2.0, 4.0
    r = np.zeros(60)
    r[30], r[31], r[50] = 1.5, -0.5, -4.5
    keep = S.JUDGE, S.EPISODES
    try:
        S.JUDGE = "2019-12-02"
        S.EPISODES = {"x": (str(dates[30].date()), str(dates[59].date()))}
        j = S.judge(m, r, dates)
    finally:
        S.JUDGE, S.EPISODES = keep
    return j["breaches"] == 2 and abs(j["cost"] - 96.5 / 60) < TOL and abs(j["up5"] - 3.0) < TOL and         abs(j["peak_trough"] - 8.0) < TOL and abs(j["ep_x"] - 4.0) < TOL and j["up5_day"] == str(dates[49].date())


def c_judged_days():
    """Only days from 2 January 2018 are judged."""
    dates = pd.bdate_range("2017-12-20", periods=20)
    r = np.zeros(20)
    r[0] = 5.0
    keep = S.EPISODES
    try:
        S.EPISODES = {}
        j = S.judge(np.ones(20), r, dates)
    finally:
        S.EPISODES = keep
    return j["breaches"] == 0 and j["days"] == int((dates >= S.JUDGE).sum())


def c_at_cost():
    """Scaled to a cost, an option costs that and keeps its shape."""
    r, d = fake()
    o, _ = S.options(r, d)
    keep = S.JUDGE, S.EPISODES
    try:
        S.JUDGE = str(d[2600].date())
        S.EPISODES = {}
        a = S.judge(o["floor"], r, d)
        b, c = S.at_cost(o["floor"], r, d, 0.05)
    finally:
        S.JUDGE, S.EPISODES = keep
    return abs(b["cost"] - 0.05) < 1e-12 and abs(b["up5"] - a["up5"]) < 1e-9 and abs(b["peak_trough"] - a["peak_trough"]) < 1e-9 and \
        abs(c - 0.05 / a["cost"]) < 1e-12


def c_leaves():
    """A day leaves an n-day window n business days later, skipping US federal holidays."""
    return S.leaves("2020-03-16", 5) == "2020-03-23" and S.leaves("2020-12-23", 2) == "2020-12-28"


def c_restore():
    """The sensitivity runs put every setting back."""
    keep = (S.LAM, S.WINDOW, S.RISE, S.SPAN, S.REPLENISH, S.STRESS_FROM)
    S.sensitivity()
    return keep == (S.LAM, S.WINDOW, S.RISE, S.SPAN, S.REPLENISH, S.STRESS_FROM)


def c_picture():
    """The drawing's weeks: each a week's last trading day, its largest one-day move, and the ten-year and whole-history
    volatility of the returns before that day, counted here by hand."""
    x = S.data.returns("SPY")
    p = S.picture("SPY")
    ok = len(p["weeks"]) == len(p["move"]) == len(p["ten"]) == len(p["full"])
    for w in ("2018-11-02", "2020-02-21", "2026-11-13"):
        i = p["weeks"].index(w)
        before = x[x.index < w].to_numpy()
        week = x[(x.index > pd.Timestamp(w) - pd.Timedelta(days=7)) & (x.index <= w)].to_numpy()
        ok &= abs(p["move"][i] - np.abs(week).max()) < 1e-5
        ok &= abs(p["ten"][i] - before[-S.TEN:].std(ddof=1)) < 1e-6
        ok &= abs(p["full"][i] - before.std(ddof=1)) < 1e-6
    return ok and p["ten"][0] is None


def c_results():
    """The results on disk are what this code gives now (one factor rerun)."""
    with open(os.path.join(HERE, "results.json"), encoding="utf-8") as f:
        R = json.load(f)
    x = S.data.returns("SPY")
    r, d = x.to_numpy(), x.index
    o, _ = S.options(r, d)
    return all(abs(S.judge(o[k], r, d)["cost"] - R["SPY"][k]["cost"]) < 1e-12 and
               abs(S.judge(o[k], r, d)["ep_2020"] - R["SPY"][k]["ep_2020"]) < 1e-12 for k in S.OPTIONS)


CHECKS = [c_past, c_ewma, c_ewma_decay, c_quantile, c_coverage, c_ten, c_five_years, c_full, c_forgets, c_stress,
          c_stress_from, c_buffer_quiet, c_buffer_spent, c_options, c_judge, c_judged_days, c_at_cost, c_leaves,
          c_restore, c_picture, c_results]


def run():
    res = {}
    for c in CHECKS:
        try:
            res[c.__name__] = bool(c())
        except Exception as e:  # a check that cannot run has failed
            res[c.__name__] = False
            print(c.__name__, "error", e)
    return res


if __name__ == "__main__":
    res = run()
    held = sum(res.values())
    with open(os.path.join(HERE, "checks.json"), "w", encoding="utf-8") as f:
        json.dump({"held": held, "of": len(res), "checks": res}, f, indent=1)
    for k, v in res.items():
        print("ok  " if v else "FAIL", k)
    print(f"{held}/{len(res)}")
    sys.exit(0 if held == len(res) else 1)
