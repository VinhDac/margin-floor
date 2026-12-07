# Margin floor

The Bank of England's three anti-procyclicality options for CCP margin (near-final supervisory statement, 16 November 2026), run on one margin model for seven ETFs, {{first}} to {{last}}, judged out of sample from 2018.

- The ten-year floor forgets: on 19 February 2020, SPY's ten-year volatility was {{vol20}} a day, down from {{vol17}} at the end of 2017, because 2008 left the window around {{leave08}}. March 2020 leaves it around {{leave20}}.
- So it calms the long run and hardly the sharp call: peak over trough of SPY margin falls from {{none_pt}} to {{floor_pt}}; the largest 5-day rise only from {{none_up5}} to {{floor_up5}}.
- Keep 2008 and 2020 is gentler: a floor on the whole history lifted SPY margin {{full_ep}} times in 2020 instead of {{floor_ep}}, for a mean margin of {{full_cost}} instead of {{floor_cost}}.
- It is bought with coverage, and not everywhere: at the floor's cost the whole history breaches {{full_same}} of days against {{floor_same}}; on long Treasuries it barely helps ({{tlt_full_ep}} against {{tlt_floor_ep}}).

The note: [the page]({{page_url}}) and [the PDF]({{pdf_url}}).

## Run it

Python 3 with numpy, scipy, pandas and matplotlib (and pdflatex for the PDF).

```
python study.py          # the study: writes results.json (reads the daily closes the muninn study cached; set MARGIN_FLOOR_CACHE to point elsewhere)
python checks.py         # the study's checks; exit code 1 if one fails
python mutations.py      # plants faults in the study's code, one at a time on a copy, and expects a check to catch each
python build_report.py   # the PDF, every number read from the results
python build_page.py     # the page, the same way
```

{{checks}} checks hold, and {{faults}} planted faults are caught.

## What is assumed

- ETFs stand in for cleared contracts, with one day of cover; no gilt repo, no netting.
- Base margin: EWMA volatility (decay 0.97) times the 99% quantile of absolute standardised returns over 500 days. It breaches {{base_lo}} to {{base_hi}} of days, not 1%; every option shares it.
- The buffer's trigger (a 25% rise in 20 days), its refill (60 days) and the stress set (the worst 250 days on record) are this study's choices.
