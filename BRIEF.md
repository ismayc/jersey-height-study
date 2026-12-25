# One finding, three audiences: jersey numbers & heights

The same result told three ways, because analysis that other groups depend on
has to survive translation. Numbers below come from `output/` (see README
Findings for the generated originals).

---

## For the front office (one minute, no statistics background)

**Are NBA players really getting shorter?** You'll hear that they are: average
listed height peaked in 2002-03 and is down almost an inch since.

**Not as much as it looks.** In 2019 the league changed the rule for how heights are
reported: measured, without shoes. That one change accounts for about
**75%** of the net "decline" since 2002-03, though that share moves with the
season you stop at and carries wide uncertainty. It isn't about who's in the
league: we tracked the *same 388 players* across that one offseason, and
**55% of them "got shorter" on paper**. In a typical offseason from 1993-94
to 2017-18 about 3% of continuing players' listed heights change at all, and
no other offseason since 1980 comes close. Same players, new tape measure.
(Smaller re-listing waves followed, in 2021-22 to 2022-23 and again in
2024-25 to 2025-26, so the listings were still being revised years later.)

**What's left after removing the rule change:** a drift of about a third of
an inch down over 16 seasons (95% interval −0.79 to +0.08 in, players
resampled), then a small rise; neither can be told apart from zero. Worth
knowing next time a "players are shrinking" chart makes the rounds.

**One more thing to trust the data on:** when the NBA retired #6 league-wide
for Bill Russell, our data shows exactly the expected pattern: a decline to
just 2 wearers by 2024-25 as grandfathered players aged out. The pipeline
reproduces league history it was never told about.

## For analytics peers (methods in one paragraph)

46 seasons of `CommonTeamRoster` (18,947 roster rows), cleaned with
documented rules, implemented independently in R/tidyverse and Python/polars
with a reconciliation gate (1e-9 on metrics, 1e-6 on coefficients, non-zero
exit on mismatch). Height trend modeled two ways: the descriptive piecewise
fit, and a regime-aware model (knots 1990/2002 + level shift at 2019) that
estimates the measurement break directly at **−0.62 in [−0.79, −0.46]** with
R² 0.84 vs 0.33 for the single-knot version; the knots were chosen after
viewing the series, so that interval is too narrow. The primary estimate is
within-player (composition-free): −0.57 in per returning player
[−0.64, −0.49], resampling players. Jersey/height correlation fell
+0.44 → +0.17; the first-five vs last-five season change is −0.30
[−0.40, −0.20], resampling players rather than player-seasons.
Known limitations: listed ≠ measured heights pre-2019, current franchises
only, roster presence not minutes, association ≠ mechanism.

## For the executive summary (three bullets)

- The one-season 2019-20 step, which coincides with the measured-heights
  rule, equals about 75% of the net post-2002 decline (95% interval 42% to
  169%; 51% to 75% by end season). Before it, heights drifted about a third
  of an inch down over 16 seasons; since it, they rose slightly; neither
  change can be told apart from zero.
- The link between jersey numbers and player size has largely dissolved since
  the 1980s (correlation +0.44 → +0.17).
- Every number comes from the pipeline's committed outputs, verified by two
  independent implementations that must agree before publication.
