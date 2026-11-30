"""Generate every analysis number in the study README from computed results.

Written so no number in the write-up is typed by hand. Every figure quoted in
the prose is read from output/ (plus a row count from data/nba_rosters.csv),
which means the narrative cannot drift away from the analysis when the data is
refreshed. Ownership covers the Findings section plus three marked regions
elsewhere in the README (<!-- gen:headline -->, <!-- gen:limitations -->,
<!-- gen:explorer -->).

The generator writes plain text; hover tooltips are re-applied afterwards by
the family glossary tool (../basketball-analysis-tools/glossary.py --sync).

Run:    python python/05_findings.py            rewrite the owned regions
        python python/05_findings.py --check    fail if the committed README
                                                (abbr tags stripped) differs
                                                from what a rewrite would say
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
DATA = ROOT / "data"
README = ROOT / "README.md"
MARKER = "## Findings"
ABBR = re.compile(r'<abbr title="[^"]*">([^<]*)</abbr>')


def strip_abbr(text: str) -> str:
    return ABBR.sub(r"\1", text)


def fmt_season(year: int) -> str:
    return f"{year}-{str(year + 1)[-2:]}"


def series(results: pl.DataFrame, metric: str) -> pl.DataFrame:
    return results.filter(pl.col("metric") == metric).drop_nulls("value").sort("season_start")


STEP_PAIR = 2018   # pair_start of the 2018-19 -> 2019-20 offseason (the rule change)


def ci_txt(row: dict, fmt: str = "+.2f", unit: str = "") -> str:
    return f"95% CI [{row['ci_lo']:{fmt}}{unit}, {row['ci_hi']:{fmt}}{unit}]"


def pct_ci(row: dict) -> str:
    return f"95% CI {row['ci_lo']:.0%} to {row['ci_hi']:.0%}"


def frozen_pairs(listing: pl.DataFrame) -> pl.DataFrame:
    """The leading run of season pairs in which no returning player's listed
    height or weight changed: the archive's one-value-per-player era."""
    rows = []
    for r in listing.sort("pair_start").iter_rows(named=True):
        if r["share_height_changed"] == 0 and r["share_weight_changed"] == 0:
            rows.append(r)
        else:
            break
    return pl.DataFrame(rows, schema=listing.schema)


def wave_sentence(waves: pl.DataFrame) -> str:
    """Where the two largest non-rule churn years sit relative to the rule,
    worded from the data, never from a fixed phrase."""
    parts = []
    for r in waves.iter_rows(named=True):
        k = int(r["pair_start"]) - STEP_PAIR
        where = (f"{k} offseason{'s' if k != 1 else ''} after the rule change" if k > 0
                 else f"{-k} offseason{'s' if k != -1 else ''} before it")
        parts.append(
            f"{fmt_season(int(r['pair_start']))} → {fmt_season(int(r['pair_start']) + 1)} "
            f"({where}): {r['share_changed']:.0%} of returning players re-listed, "
            f"net {r['mean_delta']:+.2f} in")
    return "; ".join(parts)


def decomposition() -> dict:
    """Everything the headline, limitations, and Finding 1 say about the
    2019-20 step, read from output/ so the three cannot disagree."""
    results = pl.read_csv(OUT / "results_python.csv")
    height = series(results, "mean_height_in")
    by_year = dict(zip(height["season_start"].to_list(), height["value"].to_list()))
    share = pl.read_csv(OUT / "step_share_python.csv").sort("end_season")
    boot = {r["quantity"]: r for r in
            pl.read_csv(OUT / "decomposition_bootstrap_python.csv").iter_rows(named=True)}
    lo_row = share.sort("step_share").row(0, named=True)
    hi_row = share.sort("step_share", descending=True).row(0, named=True)
    peak = int(share["peak_season"][0])
    return {
        "by_year": by_year, "peak": peak, "share": share, "boot": boot,
        "drift": by_year[STEP_PAIR] - by_year[peak], "drift_seasons": STEP_PAIR - peak,
        "share_lo": lo_row, "share_hi": hi_row,
        "first_end": int(share["end_season"][0]), "last_end": int(share["end_season"][-1]),
    }


def build() -> str:
    results = pl.read_csv(OUT / "results_python.csv")
    models = pl.read_csv(OUT / "models_python.csv")

    height = series(results, "mean_height_in")
    above55 = series(results, "share_above_55")
    zero = series(results, "share_zero")
    cor = series(results, "jersey_height_cor")
    num6 = series(results, "num6_count")

    first_season = int(height["season_start"][0])
    last_season = int(height["season_start"][-1])

    peak_row = height.sort("value", descending=True).row(0, named=True)
    h_first, h_last = float(height["value"][0]), float(height["value"][-1])
    peak_season, peak_val = int(peak_row["season_start"]), float(peak_row["value"])
    n_seasons = height.height

    # Decompose the post-peak decline to separate the 2019-20 measurement-rule
    # change from any genuine drift.
    by_year = dict(zip(height["season_start"].to_list(), height["value"].to_list()))
    d2002, d2018 = by_year[peak_season], by_year[2018]
    d2019, d2024 = by_year[2019], by_year[last_season]

    # Largest single-season drops, so the 2019 step can be put in context.
    years = sorted(by_year)
    drops = sorted(((y, by_year[y] - by_year[p]) for p, y in zip(years, years[1:])),
                   key=lambda t: t[1])
    second_year, second_drop = next((y, v) for y, v in drops if y != 2019)

    hm = models.filter(pl.col("model") == "height_piecewise")
    slope_pre = float(hm.filter(pl.col("term") == "season_start")["estimate"][0])
    post = hm.filter(pl.col("term") == "post")
    slope_post_delta = float(post["estimate"][0]) if post.height else float("nan")
    slope_post = slope_pre + slope_post_delta

    # Regime-aware model: the 2019 measurement step as a fitted level shift.
    rm = models.filter(pl.col("model") == "height_regime")
    shift = rm.filter(pl.col("term") == "shift2019").row(0, named=True)

    # Within-player check on the same step: continuing players only, so roster
    # composition cannot explain it.
    wp = (pl.read_csv(OUT / "within_player_python.csv").sort("pair_start")
          .with_columns(share_changed=pl.col("share_shrunk") + pl.col("share_grew")))
    wp2018 = wp.filter(pl.col("pair_start") == 2018).row(0, named=True)
    wp_other = wp.filter(pl.col("pair_start") != STEP_PAIR)
    # The archive stores one height and weight per player for the earliest
    # pairs; those are not real offseasons, so the baseline starts after them.
    listing = pl.read_csv(OUT / "listing_changes_python.csv")
    frozen = frozen_pairs(listing)
    base_from = (int(frozen["pair_start"].max()) + 1) if frozen.height else int(wp["pair_start"].min())
    baseline = wp.filter(pl.col("pair_start").is_between(base_from, STEP_PAIR - 1))
    typical_shrunk = float(baseline["share_shrunk"].median())
    if frozen.height:
        frozen_txt = (
            f"**Data note.** In every season pair from {fmt_season(int(frozen['pair_start'].min()))} → "
            f"{fmt_season(int(frozen['pair_start'].min()) + 1)} through "
            f"{fmt_season(int(frozen['pair_start'].max()))} → {fmt_season(int(frozen['pair_start'].max()) + 1)} "
            f"({frozen.height} pairs), no returning player's listed height or listed weight "
            f"changed (`output/listing_changes_python.csv`). Real season listings do not hold "
            f"every weight fixed, so the roster archive most likely stores one value per player "
            f"for those seasons (a hypothesis, not checked against period rosters). Those pairs "
            f"are left out of the typical-offseason baseline, and heights before "
            f"{fmt_season(int(frozen['pair_start'].max()) + 1)} are whatever single value the "
            f"archive kept.")
    else:
        frozen_txt = ""
    # Secondary re-listing waves: the largest churn years besides the rule pair.
    ranked = wp_other.sort("share_changed", descending=True)
    waves = ranked.head(2).sort("pair_start")
    wave_txt = wave_sentence(waves)
    rest_max = float(ranked["share_changed"][2])
    last_pair = int(wp["pair_start"].max())

    dc = decomposition()
    db = dc["boot"]
    since_row = db["since_rule"]
    since_zero = since_row["ci_lo"] <= 0 <= since_row["ci_hi"]
    since_txt = (
        f"Mean listed height has moved **{since_row['estimate']:+.3f} in** since "
        f"{fmt_season(STEP_PAIR + 1)} ({ci_txt(since_row, '+.2f')}, players resampled"
        + ("; not distinguishable from zero in this data" if since_zero else "")
        + "). That change mixes re-listings of returning players (the waves below) with "
          "changes in who is rostered, and this study does not separate the two.")
    within_of_step = wp2018["mean_delta"] / (d2019 - d2018)
    drift_row = db["pre_rule_drift"]
    drift_zero = drift_row["ci_lo"] <= 0 <= drift_row["ci_hi"]
    drift_txt = (
        f"drifted {'down' if drift_row['estimate'] < 0 else 'up'} through the 2010s "
        f"({drift_row['estimate']:+.3f} in over {dc['drift_seasons']} seasons, "
        f"{ci_txt(drift_row, '+.2f', ' in')}, players resampled"
        + ("; not distinguishable from zero" if drift_zero else "") + ")")

    cm = models.filter(pl.col("model") == "jersey_height_cor_trend")
    cor_slope = float(cm.filter(pl.col("term") == "season_start")["estimate"][0])
    cor_p = float(cm.filter(pl.col("term") == "season_start")["p.value"][0])
    # Never print "p = 0.0000"; it reads as exactly zero, which it never is.
    p_text = "p < 0.0001" if cor_p < 1e-4 else f"p = {cor_p:.4f}"

    a55_first, a55_last = float(above55["value"][0]), float(above55["value"][-1])
    z_first, z_last = float(zero["value"][0]), float(zero["value"][-1])
    cor_first, cor_last = float(cor["value"][0]), float(cor["value"][-1])

    boot_path = OUT / "bootstrap_python.csv"
    boot_line = ""
    if boot_path.exists():
        b = pl.read_csv(boot_path).row(0, named=True)
        boot_line = (
            f"That p-value treats the {cor.height} season values as independent, which "
            f"they are not, so it overstates the evidence. The better guide is the change "
            f"between the first five and last five seasons, **{b['estimate']:+.3f}** "
            f"(95% CI [{b['ci_lo']:+.3f}, {b['ci_hi']:+.3f}], {int(b['reps']):,} bootstrap "
            f"resamples of players, {int(b['players_first'])} and {int(b['players_last'])} "
            f"players, each player's seasons kept together). "
            + ("The interval excludes zero, so the weakening is larger than sampling noise "
               "in these rosters."
               if b["ci_hi"] < 0 or b["ci_lo"] > 0 else
               "The interval includes zero, so the change is not distinguishable from zero "
               "in this data.")
        )

    # Validation check: number 6 was retired league-wide ahead of 2022-23. Existing
    # wearers were grandfathered, so the expected signature is a decline starting
    # that season rather than a single-season cliff.
    recent6 = num6.filter(pl.col("season_start") >= 2018)
    if recent6.height and int(recent6["season_start"][-1]) >= 2023:
        counts = " → ".join(
            f"**{int(v)}** ({fmt_season(int(s))})"
            for s, v in zip(recent6["season_start"], recent6["value"])
        )
        # Compare like with like: the four seasons immediately before the rule,
        # not the 45-season average, which is dragged down by smaller early rosters.
        pre6 = num6.filter(pl.col("season_start").is_between(2018, 2021))["value"].mean()
        post = num6.filter(pl.col("season_start") >= 2023)
        post6 = post["value"].mean()
        n_post = post.height
        words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
        post_span = (f"{fmt_season(int(post['season_start'][0]))} to "
                     f"{fmt_season(int(post['season_start'][-1]))}")
        v6 = (f"Players wearing number 6, by season: {counts}.\n\n"
              f"The count averaged **{pre6:.1f}** per season across the four seasons before "
              f"the rule (2018-19 to 2021-22) and **{post6:.1f}** in the "
              f"{words.get(n_post, str(n_post))} season{'s' if n_post != 1 else ''} since it "
              f"took full effect ({post_span}). That is the expected signature: the NBA retired number 6 "
              f"league-wide for Bill Russell ahead of 2022-23 but grandfathered existing "
              f"wearers, so the decline is an attrition curve rather than a cliff.\n\n"
              f"The pipeline was never told about this rule. Reproducing a known external "
              f"fact from the data is the cheapest evidence available that the harvest, "
              f"de-duplication, and number parsing are behaving.")
    else:
        v6 = "Number 6 validation check needs seasons on both sides of 2022-23."

    return f"""{MARKER}

Covering {fmt_season(first_season)} through {fmt_season(last_season)}. Every number
below is generated by `python/05_findings.py` from `output/`, not typed by hand.

### 1. Height rose, peaked, and then the measuring tape changed

Mean listed height went from **{h_first:.2f} in** in {fmt_season(first_season)} to
**{h_last:.2f} in** in {fmt_season(last_season)}, peaking at **{peak_val:.2f} in** in
{fmt_season(peak_season)}. The piecewise fit puts the pre-1990 trend at
**{slope_pre:+.4f} in/season** and the post-1990 trend at **{slope_post:+.4f} in/season**.

**The obvious read of that is wrong, and this is the most important result here.**
Decomposing the {d2002 - d2024:.3f} in decline from {fmt_season(peak_season)} to
{fmt_season(last_season)}:

| Period | Change | Note |
|---|---|---|
| {fmt_season(peak_season)} → {fmt_season(2018)} | **{d2018 - d2002:+.3f} in** | gradual, over {dc['drift_seasons']} seasons |
| {fmt_season(2018)} → {fmt_season(2019)} | **{d2019 - d2018:+.3f} in** | **one season** |
| {fmt_season(2019)} → {fmt_season(last_season)} | **{d2024 - d2019:+.3f} in** | net change since the rule; re-listings and roster turnover mixed |

That single {fmt_season(2019)} step equals **{abs(d2019 - d2018) / abs(d2024 - d2002):.0%} of the
net decline** from {fmt_season(peak_season)} to {fmt_season(last_season)} ({pct_ci(db['step_share'])},
players resampled; above 100% would mean the step exceeds the net decline). The
interval is wide because the net decline itself is uncertain
({ci_txt(db['net_change'], '+.2f', ' in')}). The share also moves with the end season:
for end seasons {fmt_season(dc['first_end'])} through {fmt_season(dc['last_end'])} it runs from
{dc['share_lo']['step_share']:.0%} ({fmt_season(int(dc['share_lo']['end_season']))}) to
{dc['share_hi']['step_share']:.0%} ({fmt_season(int(dc['share_hi']['end_season']))})
(`output/step_share_python.csv`). In the observed means, the step is larger than the whole
{dc['drift_seasons']}-season drift before it, and it is the largest year-over-year move in all
{n_seasons} seasons, {abs(d2019 - d2018) / abs(second_drop):.1f}× the next-largest drop
({second_drop:+.3f} in, {fmt_season(second_year)}).

{fmt_season(2019)} is when the NBA began requiring heights measured without shoes
(league reporting at the time; this repo commits no source for the rule). The
within-player check below shows the step happened inside the same players, so it
was a change in listings, not in who plays; tying it to that rule rests on the
timing. {since_txt}

Two further checks:

- **Within the same players (the primary estimate of the step).** Among the
  **{wp2018['n_matched']}** players rostered in both {fmt_season(2018)} and {fmt_season(2019)},
  **{wp2018['share_shrunk']:.0%}** were listed shorter, with a mean change of
  **{wp2018['mean_delta']:+.2f} in** per player ({ci_txt(db['within_mean'], '+.2f')}, players
  resampled). That is {db['within_share']['estimate']:.0%} of the net decline
  ({pct_ci(db['within_share'])}), and {within_of_step:.0%} of the aggregate step if new
  entrants carry the same offset as returning players (an assumption, not tested here).
  In a typical offseason ({fmt_season(base_from)} → {fmt_season(base_from + 1)} through
  {fmt_season(STEP_PAIR - 1)} → {fmt_season(STEP_PAIR)}), the median share of returning
  players listed shorter is **{typical_shrunk:.1%}**.
- **Regime model (a cross-check).** A piecewise trend with knots at 1990 and 2002,
  plus a level-shift term at 2019, estimates the step at **{shift['estimate']:+.3f} in**
  (95% CI [{shift['conf.low']:+.3f}, {shift['conf.high']:+.3f}]). The knots were chosen after
  looking at the series, the model holds the post-2002 slope fixed through
  {fmt_season(last_season)}, and season-to-season residuals are correlated; the interval
  reflects none of these, so read it as too narrow. A knot-grid and placebo-year
  sensitivity check is not yet in this repo.
- **Re-listing waves after the rule.** The next-largest within-player churn years are
  {wave_txt}. No other offseason since {fmt_season(int(wp['pair_start'].min()))} exceeds
  {rest_max:.0%}. Re-listing continued through {fmt_season(last_pair)} →
  {fmt_season(last_pair + 1)}, so a within-player comparison that spans
  {fmt_season(STEP_PAIR + 1)} to {fmt_season(last_season)} crosses these waves.

{frozen_txt}

The defensible claim is narrow: heights rose into the early 2000s, {drift_txt}, stepped
down at the {fmt_season(2019)} listing change, and have moved {d2024 - d2019:+.3f} in since, a
change this study does not split into re-listing and roster turnover. Anyone quoting the
raw peak-to-today number as a basketball trend is quoting, in large part, a measurement change.

### 2. Number conventions loosened

Numbers above 55 went from **{a55_first:.1%}** of numbered players to **{a55_last:.1%}**.
Players wearing 0 or 00 went from **{z_first:.1%}** to **{z_last:.1%}**.

### 3. The jersey/height link has weakened

The per-season correlation between jersey number and listed height moved from
**{cor_first:+.3f}** in {fmt_season(first_season)} to **{cor_last:+.3f}** in {fmt_season(last_season)},
trending **{cor_slope:+.5f} per season** ({p_text}). {boot_line}

Interpretation, with the caveat from limitation 5: the old convention of big men in
the 50s and guards in single digits has decayed. Whether that is looser number
rules, positional convergence, or both, this analysis cannot separate.

### 4. Validation: the Bill Russell check

{v6}
"""


def build_regions() -> dict[str, str]:
    """Owned regions outside the Findings section, keyed by marker name.

    Same discipline as build(): prose is fixed here, every number is computed.
    """
    results = pl.read_csv(OUT / "results_python.csv")
    height = series(results, "mean_height_in")
    cor = series(results, "jersey_height_cor")

    last_season = int(height["season_start"][-1])
    n_seasons = height.height
    n_player_seasons = pl.read_csv(
        DATA / "nba_rosters.csv", infer_schema_length=0).height

    cor_first, cor_last = float(cor["value"][0]), float(cor["value"][-1])
    cor_min_row = cor.sort("value").row(0, named=True)
    cor_min = float(cor_min_row["value"])
    cor_min_season = int(cor_min_row["season_start"])

    by_year = dict(zip(height["season_start"].to_list(),
                       height["value"].to_list()))
    peak_season = int(height.sort("value", descending=True)
                      .row(0, named=True)["season_start"])
    step = by_year[2019] - by_year[2018]
    decline = by_year[peak_season] - by_year[last_season]
    step_share = abs(step) / abs(decline)
    years = sorted(by_year)
    drops = sorted(((y, by_year[y] - by_year[p])
                    for p, y in zip(years, years[1:])), key=lambda t: t[1])
    second_drop = next(v for y, v in drops if y != 2019)
    ratio = abs(step) / abs(second_drop)

    nbs = pl.read_csv(OUT / "number_by_season.csv").sort("season_start")
    med_first, med_last = float(nbs["median_number"][0]), float(
        nbs["median_number"][-1])
    nb_first, nb_last = int(nbs["season_start"][0]), int(
        nbs["season_start"][-1])
    peak00 = nbs.sort("share_0_00", descending=True).row(0, named=True)

    dc = decomposition()
    db = dc["boot"]
    wpb = db["within_mean"]
    n_analyzed = int(height["n"].sum())
    n_within = int(pl.read_csv(OUT / "within_player_python.csv")
                   .filter(pl.col("pair_start") == STEP_PAIR)["n_matched"][0])
    headline = f"""
**Headline:** across {n_seasons} seasons and {n_analyzed:,} player-seasons ({n_player_seasons:,}
roster rows before cleaning), the correlation between jersey number and listed height
fell from **{cor_first:+.2f}** in {fmt_season(int(cor['season_start'][0]))} to **{cor_last:+.2f}** in {fmt_season(last_season)}
(its low, {cor_min:+.2f}, was in {fmt_season(cor_min_season)}). Big men no longer monopolize the
high numbers. Mean listed height peaked in {fmt_season(peak_season)} and fell, and much of the
fall is one offseason: the {fmt_season(2019)} step, when the league began listing heights
measured without shoes, was **{step:+.2f} in**, larger than the whole
{dc['drift_seasons']}-season drift before it ({dc['drift']:+.2f} in). Within the same
{n_within} returning players the step was **{wpb['estimate']:+.2f} in** per player
({ci_txt(wpb, '+.2f')}), so it is a change in listings, not in who plays. As a share
of the net decline from {fmt_season(peak_season)} to {fmt_season(last_season)}, the step is
{step_share:.0%} ({db['within_share']['estimate']:.0%} within players); that share moves with the
end season ({dc['share_lo']['step_share']:.0%} to {dc['share_hi']['step_share']:.0%} for end
seasons {fmt_season(dc['first_end'])} to {fmt_season(dc['last_end'])}) and its interval is wide
({pct_ci(db['step_share'])}). Full numbers in *Findings* below.
"""

    limitations = f"""It is **visible in the data as
   a {step:+.2f} in single-season step**, the largest year-over-year move in
   the entire {n_seasons}-season series and {ratio:.1f}× the next-largest drop. It
   equals {step_share:.0%} of the net decline from {fmt_season(peak_season)} to
   {fmt_season(last_season)}, a share that moves with the end season
   ({dc['share_lo']['step_share']:.0%} to {dc['share_hi']['step_share']:.0%}) and has a wide
   interval (see Finding 1)."""

    explorer = f"""
`python/06_number_explorer.py` adds two explorable views (gated, wired
into `run_checks.sh`): the median jersey number by season with quartile
band (`figures/fig5_median_number.html`) and a slider/play histogram
with adjustable bin size (1, 5, or 10 numbers per bar) of
the full number distribution per season
(`figures/fig6_number_histogram.html`). Parsing rules, gated: **0 and 00
are pooled** (noted on every surface that shows it), multi-number season
entries use the first listed number, and blank entries are dropped and
counted. Data note: `CommonTeamRoster` archives END-OF-SEASON rosters,
so a traded player appears once, on his final team (Dončić is LAL-only
in 2024-25); the one exception in {n_seasons} seasons is Spencer Dinwiddie's
2015-16 double listing (CHI and DET), which the wearer list logic
aggregates into a single entry (that bar has too many wearers to display
a list, so the case is moot on screen, and gated in the code). Headline:
the median number nearly halved from {med_first:g} ({fmt_season(nb_first)}) to
{med_last:g} ({fmt_season(nb_last)}); the 0/00 share peaked at
{peak00['share_0_00']:.1%} in {fmt_season(int(peak00['season_start']))}.
"""
    return {"headline": headline, "limitations": limitations,
            "explorer": explorer}


def regenerate(text: str) -> str:
    """The whole README with every owned region rebuilt from output/."""
    for name, body in build_regions().items():
        pattern = re.compile(
            rf"<!-- gen:{name} -->.*?<!-- /gen:{name} -->", re.S)
        if not pattern.search(text):
            raise SystemExit(f"README.md is missing the gen:{name} markers")
        text = pattern.sub(
            lambda _m: f"<!-- gen:{name} -->{body}<!-- /gen:{name} -->",
            text, count=1)
    head = text.split(MARKER)[0].rstrip()
    return head + "\n\n" + build()


def main(argv: list[str]) -> int:
    current = README.read_text()
    if "--check" in argv:
        plain = strip_abbr(current)
        if plain != regenerate(plain):
            print("Committed README analysis numbers differ from what "
                  "output/ supports. Fix: python python/05_findings.py, "
                  "then glossary.py --sync.")
            print("JERSEY-HEIGHT FINDINGS CHECK FAILED")
            return 1
        print("JERSEY-HEIGHT FINDINGS CHECK PASSED (headline, limitations, "
              "explorer, and Findings all regenerate from output/)")
        return 0
    README.write_text(regenerate(current))
    print(f"Updated generated regions + Findings in {README}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
