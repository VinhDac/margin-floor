"""The three anti-procyclicality options of rule 3.18(1), on one margin model, judged out of sample.

Margin for day t uses returns up to t-1 only. Base: 99% of one-day moves, EWMA volatility times the 99% quantile
of absolute standardised returns over the last 500 days (two-sided: a margin for longs and shorts alike).
Writes results.json.
"""
import json
import os

import numpy as np
import pandas as pd
from scipy import signal

import data

HERE = os.path.dirname(os.path.abspath(__file__))
Q, LAM, WARM, WINDOW, TEN = 0.99, 0.97, 60, 500, 2520
BUFFER, WEIGHT, RISE, SPAN, STRESS = 0.25, 0.25, 1.25, 20, 250
REPLENISH = 60                # days over which a used buffer is refilled
JUDGE = "2018-01-02"
EPISODES = {"2020": ("2020-02-19", "2020-04-30"), "2022": ("2022-01-03", "2022-12-30"), "2025": ("2025-03-26", "2025-05-30")}


def ewma(r):
    """Volatility known at the close of the day before each return."""
    v = np.empty(len(r))
    v[0] = np.mean(r[:WARM] ** 2)
    for i in range(1, len(r)):
        v[i] = LAM * v[i - 1] + (1 - LAM) * r[i - 1] ** 2
    return np.sqrt(v)


def base(r):
    s = ewma(r)
    z = pd.Series(np.abs(r) / s)
    return (s * z.rolling(WINDOW).quantile(Q).shift(1).to_numpy()), z


def floor_margin(r, z, n=TEN):
    """Margin from volatility estimated, unweighted, over the last n days (fewer if fewer exist, never under 5 years)."""
    vol = pd.Series(r).rolling(n, min_periods=1260).std().shift(1)
    return (vol * z.rolling(WINDOW).quantile(Q).shift(1)).to_numpy()


def stressed(r, dates=None):
    """99% of absolute moves in the worst 250 days on record so far (a stress set never dropped). With STRESS_FROM, only
    250-day spans that start on or after that day count (a stress set that never saw 2008)."""
    q = pd.Series(np.abs(r)).rolling(STRESS).quantile(Q)
    if STRESS_FROM is not None:
        start = pd.Series(pd.DatetimeIndex(dates)).shift(STRESS - 1)
        q[~(start >= pd.Timestamp(STRESS_FROM)).to_numpy()] = np.nan
    return q.cummax().shift(1).to_numpy()


def buffered(im):
    """25% on top; while unadjusted margin is up 25% in 20 days the buffer is spent before the call rises, then refilled."""
    m = np.full(len(im), np.nan)
    level = BUFFER
    for i in range(len(im)):
        if np.isnan(im[i]):
            continue
        prev = m[i - 1] if i and not np.isnan(m[i - 1]) else np.nan
        rising = i >= SPAN and not np.isnan(im[i - SPAN]) and im[i] > RISE * im[i - SPAN]
        if rising and not np.isnan(prev):
            level = min(level, max(0.0, prev / im[i] - 1))
        else:
            level = min(BUFFER, level + BUFFER / REPLENISH)
        m[i] = im[i] * (1 + level)
    return m


def options(r, dates=None):
    im, z = base(r)
    fl, st, al = floor_margin(r, z), stressed(r, dates), floor_margin(r, z, n=len(r))
    return {"none": im, "buffer": buffered(im), "stress": np.where(np.isnan(st), np.nan, (1 - WEIGHT) * im + WEIGHT * np.maximum(st, im)),
            "floor": np.maximum(im, fl), "full": np.maximum(im, al)}, fl


def judge(m, r, dates):
    k = dates >= JUDGE
    m, a, d = pd.Series(m[k], dates[k]), np.abs(r[k]), dates[k]
    up5 = (m / m.shift(5) - 1)
    out = {"days": int(len(m)), "breaches": int((a > m.to_numpy()).sum()), "cost": float(m.mean()),
           "breach_rate": float((a > m.to_numpy()).mean()), "up5": float(up5.max()), "up5_day": str(up5.idxmax().date()),
           "peak_trough": float(m.max() / m.min())}
    for e, (s, t) in EPISODES.items():
        w = m[s:t]
        out["ep_" + e] = float(w.max() / w.iloc[0])
    return out


def at_cost(m, r, dates, cost):
    """The same option scaled by one constant so its mean margin over the judged days is `cost`: ratios (up5, peak over
    trough, episodes) do not move, only coverage does. The constant is chosen after the fact; it is a way to compare, not a model."""
    k = dates >= JUDGE
    c = cost / np.nanmean(m[k])
    return judge(m * c, r, dates), float(c)


def leaves(day="2020-03-16", n=TEN):
    """The day a stress day leaves an n-day window, counted in weekdays less US federal holidays: a projection."""
    from pandas.tseries.holiday import USFederalHolidayCalendar
    from pandas.tseries.offsets import CustomBusinessDay
    return str((pd.Timestamp(day) + CustomBusinessDay(n, calendar=USFederalHolidayCalendar())).date())


SENS = {"base": {}, "lam 0.94": {"LAM": 0.94}, "lam 0.99": {"LAM": 0.99}, "window 250": {"WINDOW": 250},
        "window 1000": {"WINDOW": 1000}, "buffer used at +10% in 10 days": {"RISE": 1.10, "SPAN": 10},
        "buffer refilled over 20 days": {"REPLENISH": 20}, "stress set from 2010": {"STRESS_FROM": "2010-01-01"}}
STRESS_FROM = None


def sensitivity():
    out, keep = {}, {k: globals()[k] for k in ("LAM", "WINDOW", "RISE", "SPAN", "REPLENISH", "STRESS_FROM")}
    try:
        for name, kw in SENS.items():
            globals().update(keep)
            globals().update(kw)
            out[name] = {}
            for s in ("SPY", "TLT"):
                x = data.returns(s)
                r, dates = x.to_numpy(), x.index
                opt, _ = options(r, dates)
                out[name][s] = {o: judge(m, r, dates) for o, m in opt.items()}
    finally:
        globals().update(keep)
    return out


OPTIONS = ("none", "buffer", "stress", "floor", "full")
PATH_DAYS = ("2017-12-29", "2018-12-31", "2019-12-31", "2020-02-19", "2020-06-30", "2026-11-18")


def picture(symbol="SPY"):
    """What the drawing needs, by week (each week's last trading day): the largest one-day move that week, the
    ten-year volatility and the whole-history volatility known that day."""
    x = data.returns(symbol)
    a = x.abs().resample("W-FRI").max().dropna()
    ten = x.rolling(TEN, min_periods=1260).std().shift(1)
    allh = x.rolling(len(x), min_periods=1260).std().shift(1)
    last = x.groupby(x.index.to_period("W-FRI")).apply(lambda g: g.index[-1])
    return {"weeks": [str(d.date()) for d in last], "move": [round(float(v), 5) for v in a.to_numpy()],
            "ten": [None if np.isnan(ten[d]) else round(float(ten[d]), 6) for d in last],
            "full": [None if np.isnan(allh[d]) else round(float(allh[d]), 6) for d in last]}


def main():
    res = {"leaves": {"2008-10-15": leaves("2008-10-15"), "2020-03-16": leaves("2020-03-16")}}
    for s in data.FACTORS:
        x = data.returns(s)
        r, dates = x.to_numpy(), x.index
        opt, fl = options(r, dates)
        res[s] = {o: judge(opt[o], r, dates) for o in OPTIONS}
        cost = res[s]["floor"]["cost"]
        res[s]["same_cost"] = {}
        for o in OPTIONS:
            j, c = at_cost(opt[o], r, dates, cost)
            res[s]["same_cost"][o] = {"scale": c, "breach_rate": j["breach_rate"], "cost": j["cost"]}
        f = pd.Series(fl, dates)
        im = pd.Series(opt["none"], dates)
        ser = pd.Series(r, dates)
        ten = ser.rolling(TEN, min_periods=1260).std().shift(1)
        allh = ser.rolling(len(r), min_periods=1260).std().shift(1)
        res[s]["floor_path"] = {d: float(ten.asof(pd.Timestamp(d))) for d in PATH_DAYS}
        res[s]["full_path"] = {d: float(allh.asof(pd.Timestamp(d))) for d in PATH_DAYS}
        res[s]["floor_binds"] = float((f[JUDGE:] > im[JUDGE:]).mean())
        res[s]["floor_binds_2020"] = bool(f.asof(pd.Timestamp("2020-02-19")) > im.asof(pd.Timestamp("2020-02-19")))
        res[s]["first_day"] = str(dates[0].date())
        res[s]["last_day"] = str(dates[-1].date())
    res["sensitivity"] = sensitivity()
    res["picture"] = picture()
    with open(os.path.join(HERE, "results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    return res


if __name__ == "__main__":
    R = main()
    print("leaves", R["leaves"])
    for s in data.FACTORS:
        v = R[s]
        print(s, "floor binds %.0f%%" % (100 * v["floor_binds"]), v["floor_binds_2020"], {k: round(100 * x, 3) for k, x in v["floor_path"].items()},
              "full", {k: round(100 * x, 3) for k, x in v["full_path"].items()})
        for o in OPTIONS:
            j, q = v[o], v["same_cost"][o]
            print("  %-7s cost %.2f%% breach %.2f%% up5 %3.0f%% %s p/t %.1f  20: %.2f 22: %.2f 25: %.2f | at floor's cost x%.3f breach %.2f%%" % (
                o, 100 * j["cost"], 100 * j["breach_rate"], 100 * j["up5"], j["up5_day"], j["peak_trough"], j["ep_2020"], j["ep_2022"], j["ep_2025"],
                q["scale"], 100 * q["breach_rate"]))
    for name, v in R["sensitivity"].items():
        for s, w in v.items():
            print("%-32s %s " % (name, s) + " ".join("%s %.2f%%/%.0f%%/%.2f" % (o, 100 * w[o]["cost"], 100 * w[o]["up5"], w[o]["ep_2020"]) for o in OPTIONS))
