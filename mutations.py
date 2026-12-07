"""Break each rule on a copy of this folder, and see a check fail.

A check nobody has seen fail proves little. Run: python mutations.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import data

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))

MUTATIONS = [
    ('volatility reads today', 'study.py',
     'LAM * v[i - 1] + (1 - LAM) * r[i - 1] ** 2', 'LAM * v[i - 1] + (1 - LAM) * r[i] ** 2'),
    ('decay weights swapped', 'study.py',
     'LAM * v[i - 1] + (1 - LAM) * r[i - 1] ** 2', '(1 - LAM) * v[i - 1] + LAM * r[i - 1] ** 2'),
    ('the z quantile reads today', 'study.py',
     'return (s * z.rolling(WINDOW).quantile(Q).shift(1).to_numpy()), z', 'return (s * z.rolling(WINDOW).quantile(Q).to_numpy()), z'),
    ('a 95% margin', 'study.py',
     'WINDOW, TEN = 0.99,', 'WINDOW, TEN = 0.95,'),
    ('the floor reads today', 'study.py',
     'vol = pd.Series(r).rolling(n, min_periods=1260).std().shift(1)', 'vol = pd.Series(r).rolling(n, min_periods=1260).std()'),
    ('a nine-year floor', 'study.py',
     'WINDOW, TEN = 0.99, 0.97, 60, 500, 2520', 'WINDOW, TEN = 0.99, 0.97, 60, 500, 2268'),
    ('a floor from one year of returns', 'study.py',
     'rolling(n, min_periods=1260)', 'rolling(n, min_periods=252)'),
    ('the full floor is the ten-year one', 'study.py',
     'floor_margin(r, z, n=len(r))', 'floor_margin(r, z)'),
    ('the floor with its own z', 'study.py',
     'return (vol * z.rolling(WINDOW).quantile(Q).shift(1)).to_numpy()', 'return (vol * 2.33).to_numpy()'),
    ('the stress set forgets', 'study.py',
     'return q.cummax().shift(1).to_numpy()', 'return q.rolling(2520, min_periods=1).max().shift(1).to_numpy()'),
    ('the stress set reads today', 'study.py',
     'return q.cummax().shift(1).to_numpy()', 'return q.cummax().to_numpy()'),
    ('stress from a date keeps earlier spans', 'study.py',
     "q[~(start >= pd.Timestamp(STRESS_FROM)).to_numpy()] = np.nan", "pass"),
    ('a stress weight of half', 'study.py',
     'STRESS = 0.25, 0.25, 1.25, 20, 250', 'STRESS = 0.25, 0.5, 1.25, 20, 250'),
    ('the stress margin may cut the base', 'study.py',
     'WEIGHT * np.maximum(st, im)', 'WEIGHT * st'),
    ('the buffer is never spent', 'study.py',
     '        if rising and not np.isnan(prev):', '        if False:'),
    ('the buffer is never refilled', 'study.py',
     'level = min(BUFFER, level + BUFFER / REPLENISH)', 'level = level'),
    ('the buffer refills at once', 'study.py',
     'level = min(BUFFER, level + BUFFER / REPLENISH)', 'level = BUFFER'),
    ('a 10% buffer', 'study.py',
     'SPAN, STRESS = 0.25,', 'SPAN, STRESS = 0.10,'),
    ('the floor may cut the margin', 'study.py',
     '"floor": np.maximum(im, fl)', '"floor": fl'),
    ('breaches counted one way', 'study.py',
     'm, a, d = pd.Series(m[k], dates[k]), np.abs(r[k]), dates[k]', 'm, a, d = pd.Series(m[k], dates[k]), r[k], dates[k]'),
    ('the 5-day rise over 4 days', 'study.py',
     'up5 = (m / m.shift(5) - 1)', 'up5 = (m / m.shift(4) - 1)'),
    ('an episode measured from its trough', 'study.py',
     'out["ep_" + e] = float(w.max() / w.iloc[0])', 'out["ep_" + e] = float(w.max() / w.min())'),
    ('judged from 2017', 'study.py',
     'JUDGE = "2018-01-02"', 'JUDGE = "2017-01-03"'),
    ('same cost on every day', 'study.py',
     'c = cost / np.nanmean(m[k])', 'c = cost / np.nanmean(m)'),
    ('the projection counts calendar days', 'study.py',
     'CustomBusinessDay(n, calendar=USFederalHolidayCalendar())', 'pd.Timedelta(days=n)'),
    ('the projection ignores holidays', 'study.py',
     'CustomBusinessDay(n, calendar=USFederalHolidayCalendar())', 'CustomBusinessDay(n)'),
    ('sensitivity leaves its last setting', 'study.py',
     '    finally:\n        globals().update(keep)\n    return out', '    finally:\n        pass\n    return out'),
    ('the picture reads today', 'study.py',
     'ten = x.rolling(TEN, min_periods=1260).std().shift(1)\n', 'ten = x.rolling(TEN, min_periods=1260).std()\n'),
    ("the picture keeps a week's first move", 'study.py',
     'a = x.abs().resample("W-FRI").max().dropna()', 'a = x.abs().resample("W-FRI").first().dropna()'),
    ("the picture's history is ten years", 'study.py',
     'allh = x.rolling(len(x), min_periods=1260).std().shift(1)\n    last', 'allh = x.rolling(TEN, min_periods=1260).std().shift(1)\n    last'),
]


def run(item):
    name, fname, old, new = item
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        copy = os.path.join(tmp, "study")
        shutil.copytree(HERE, copy, ignore=shutil.ignore_patterns("__pycache__", ".git", "site", "checks.json", "report", "page", "send"))
        path = os.path.join(copy, fname)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if text.count(old) != 1:
            return False, f"NOT APPLIED  {name} ({text.count(old)} matches)"
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(old, new))
        env = dict(os.environ, MARGIN_FLOOR_CACHE=os.path.abspath(data.CACHE))
        done = subprocess.run([sys.executable, "-X", "utf8", "checks.py"], cwd=copy, capture_output=True, text=True, encoding="utf-8", env=env)
        failed = [line.split()[1].rstrip(":") for line in done.stdout.splitlines() if line.startswith("FAIL")]
        if done.returncode == 0:
            return False, f"MISSED  {name}"
        return True, f"caught  {name}: " + (", ".join(failed) if failed else "checks crashed")


def main():
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run, MUTATIONS))
    for _, line in results:
        print(line)
    caught = sum(ok for ok, _ in results)
    print(f"{caught} of {len(MUTATIONS)} planted faults caught")
    with open(os.path.join(HERE, "mutations.json"), "w", encoding="utf-8") as f:
        json.dump({"caught": caught, "of": len(MUTATIONS), "faults": [line for _, line in results]}, f, indent=1)
    sys.exit(0 if caught == len(MUTATIONS) else 1)


if __name__ == "__main__":
    main()
