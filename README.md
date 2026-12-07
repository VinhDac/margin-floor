# Margin floor

The Bank of England's three anti-procyclicality options for CCP margin (near-final supervisory statement, 16 November 2026), run on one margin model for seven ETFs, 4 January 2007 to 18 November 2026, judged out of sample from 2018.

- The ten-year floor forgets: on 19 February 2020, SPY's ten-year volatility was 0.92% a day, down from 1.28% at the end of 2017, because 2008 left the window around 31 October 2018. March 2020 leaves it around 12 April 2030.
- So it calms the long run and hardly the sharp call: peak over trough of SPY margin falls from 12.5 to 6.3; the largest 5-day rise only from 175% to 159%.
- Keep 2008 and 2020 is gentler: a floor on the whole history lifted SPY margin 4.30 times in 2020 instead of 5.64, for a mean margin of 4.60% instead of 4.23%.
- It is bought with coverage, and not everywhere: at the floor's cost the whole history breaches 0.72% of days against 0.54%; on long Treasuries it barely helps (3.71 against 3.84).

The note: [the page](https://vinhdac.github.io/notes/margin-floor) and [the PDF](https://vinhdac.github.io/notes/margin-floor/Dac-Vinh-Nguyen-Margin-Floor.pdf).

## Run it

Python 3 with numpy, scipy, pandas and matplotlib (and pdflatex for the PDF).

```
python study.py          # the study: writes results.json (reads the daily closes the muninn study cached; set MARGIN_FLOOR_CACHE to point elsewhere)
python checks.py         # the study's checks; exit code 1 if one fails
python mutations.py      # plants faults in the study's code, one at a time on a copy, and expects a check to catch each
python build_report.py   # the PDF, every number read from the results
python build_page.py     # the page, the same way
```

21 of 21 checks hold, and 30 of 30 planted faults are caught.

## What is assumed

- ETFs stand in for cleared contracts, with one day of cover; no gilt repo, no netting.
- Base margin: EWMA volatility (decay 0.97) times the 99% quantile of absolute standardised returns over 500 days. It breaches 1.12% to 1.30% of days, not 1%; every option shares it.
- The buffer's trigger (a 25% rise in 20 days), its refill (60 days) and the stress set (the worst 250 days on record) are this study's choices.
