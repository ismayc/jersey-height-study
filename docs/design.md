# Design notes

This study had no design file before December 25, 2026. Earlier decisions
live in the README (Models, Limitations, and Findings) and in the commit
history.

## Second review fixes (December 25, 2026)

An outside reviewer and a verifier confirmed four findings. Each was
checked against `output/` before any edit.

1. **Hub card said "Most of" the decline is the 2019-20 step (overclaim).**
   Confirmed: `output/step_share_python.csv` gives a share of 51% to 75%
   across end seasons 2019-20 through 2025-26, the within-player share is
   below half for end season 2021-22, and the 95% interval runs from 42%.
   The card lives in `basketball-analysis-tools/report_builder.py`, which
   this fix does not edit; the replacement text ("Much of") was handed back
   for the tools repo. BRIEF.md opened with the same claim ("Mostly, no."),
   so that line now reads "Not as much as it looks." The README and story
   already said "much of".
2. **Story said "Positional convergence is real" (overclaim).** No committed
   table measures position gaps or puts an interval on them, and README
   limitation 4 says position labels drifted. The section heading, its
   paragraph, and the fig2 caption now describe slow movement, say the
   study puts no interval on any convergence, and name relabeling as part
   of any change. No gap numbers were added, because no committed table
   holds them.
3. **Story said the correlation decline "is not a measurement artifact"
   (overclaim).** Confirmed: the 2018-19 and 2019-20 correlations (+0.231
   and +0.228) rule out only the 2019-20 listing change, and
   `output/listing_changes_python.csv` shows no height or weight change for
   any returning player in the pairs from 1980-81 through 1992-93, so the
   first-five window rests on one archived value per player. The sentence
   now says "not an artifact of the 2019-20 listing change" and adds that
   the early seasons use that older convention.
4. **No DATA_SOURCES.md; outside facts uncited (method).** Added
   `DATA_SOURCES.md` with the roster and participation datasets and four
   outside facts, each quoted from a page read on December 25, 2026: the
   2019 shoes-off height rule (CBS Sports, September 26, 2019, reporting
   The New York Times; the memo itself was not found), the league-wide
   retirement of number 6 (NBC Sports, August 11, 2022), the NCAA number
   rule change (NSGA, June 9, 2023), and the referee hand-signal reason for
   the digit limit (Scripps News). The search found that the hand-signal
   limit is a college and high school rule, not an NBA rule, so the README
   Metric definitions no longer say "the NBA's referee hand-signal
   convention"; they now say the NBA has no such rule. The story links the
   2019 and NSGA sources, and the README generator (`python/05_findings.py`)
   and limitation 1 point to `DATA_SOURCES.md` instead of saying no source
   is committed.

Open for Chester: the raw `CommonTeamRoster` files are committed in this
public repo, and the NBA.com terms quoted in `DATA_SOURCES.md` (unverified
for this study) may not allow that redistribution.
