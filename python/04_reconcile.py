"""Verify the R and Python analyses agree.

Two independent implementations of the same metric definitions will disagree
wherever a definition was ambiguous. That disagreement is the signal worth
catching: it usually means a cleaning rule was underspecified, not that one
language is wrong.

Exit code is non-zero when any metric exceeds tolerance, so this can gate a
commit or CI run.

Run:  python python/04_reconcile.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"

# Season-level shares and correlations should agree to floating-point noise.
# Model coefficients get a looser tolerance because the two stacks use different
# linear-algebra backends.
TOL_METRICS = 1e-9
TOL_MODELS = 1e-6
# The bootstraps use different RNGs in each language, so draws cannot match.
# Point estimates are the observed values on the full data and must agree to
# TOL_METRICS. Each interval endpoint must agree within
# max(TOL_BOOT_ABS, TOL_BOOT_REL * |endpoint|): 0.02 in on inch and
# correlation scales, and 5% of the endpoint for the share quantities, whose
# upper tails are long because their denominator can come near zero.
TOL_BOOT_ABS = 0.02
TOL_BOOT_REL = 0.05


def compare_metrics() -> tuple[bool, pl.DataFrame]:
    r = pl.read_csv(OUT / "results_r.csv")
    p = pl.read_csv(OUT / "results_python.csv")

    merged = r.join(p, on=["metric", "season_start"], how="full",
                    suffix="_py", coalesce=True)

    unmatched = merged.filter(pl.col("value").is_null() | pl.col("value_py").is_null())
    # A genuinely null metric (e.g. an undefined correlation) is null in both and
    # is not a mismatch; only one-sided nulls are.
    one_sided = unmatched.filter(
        pl.col("value").is_null() != pl.col("value_py").is_null()
    )
    if one_sided.height:
        print(f"  {one_sided.height} rows present in only one implementation:")
        print(one_sided.select("metric", "season_start", "value", "value_py").head(10))

    both = (merged
            .filter(pl.col("value").is_not_null() & pl.col("value_py").is_not_null())
            .with_columns(
                abs_diff=(pl.col("value") - pl.col("value_py")).abs(),
                n_diff=(pl.col("n") - pl.col("n_py")).abs(),
            ))

    summary = (both.group_by("metric")
               .agg(seasons=pl.len(),
                    max_abs_diff=pl.col("abs_diff").max(),
                    max_n_diff=pl.col("n_diff").max())
               .with_columns(
                   status=pl.when((pl.col("max_abs_diff") <= TOL_METRICS)
                                  & (pl.col("max_n_diff") == 0))
                   .then(pl.lit("PASS")).otherwise(pl.lit("FAIL")))
               .sort("metric"))

    ok = (summary["status"] == "PASS").all() and one_sided.height == 0
    return bool(ok), summary


def compare_within_player() -> tuple[bool, pl.DataFrame]:
    """The within-player season-pair table must agree column-for-column."""
    r = pl.read_csv(OUT / "within_player_r.csv")
    p = pl.read_csv(OUT / "within_player_python.csv")
    value_cols = ["n_matched", "mean_delta", "share_shrunk", "share_same", "share_grew"]
    merged = r.join(p, on="pair_start", how="full", suffix="_py", coalesce=True)
    diffs = merged.with_columns([
        (pl.col(c) - pl.col(f"{c}_py")).abs().alias(f"d_{c}") for c in value_cols
    ])
    worst = diffs.select(pl.max_horizontal([pl.col(f"d_{c}").max() for c in value_cols])).item()
    complete = r.height == p.height == merged.height
    ok = complete and worst is not None and worst <= TOL_METRICS
    summary = pl.DataFrame([{
        "check": "within_player_pairs", "pairs": merged.height,
        "max_abs_diff": worst, "status": "PASS" if ok else "FAIL",
    }])
    return bool(ok), summary


def compare_models() -> tuple[bool, pl.DataFrame]:
    r = pl.read_csv(OUT / "models_r.csv")
    p = pl.read_csv(OUT / "models_python.csv")
    # Guard the inner join: a model fitted in only one implementation must fail
    # loudly here, not silently drop out of the comparison.
    keys_r = set(r.select("model", "term").iter_rows())
    keys_p = set(p.select("model", "term").iter_rows())
    if keys_r != keys_p:
        only = keys_r.symmetric_difference(keys_p)
        print(f"  model terms present in only one implementation: {sorted(only)}")
        return False, pl.DataFrame()
    merged = (r.join(p, on=["model", "term"], how="inner", suffix="_py")
              .with_columns(
                  est_diff=(pl.col("estimate") - pl.col("estimate_py")).abs(),
                  se_diff=(pl.col("std.error") - pl.col("std.error_py")).abs(),
              )
              .with_columns(
                  status=pl.when((pl.col("est_diff") <= TOL_MODELS)
                                 & (pl.col("se_diff") <= TOL_MODELS))
                  .then(pl.lit("PASS")).otherwise(pl.lit("FAIL"))))
    ok = (merged["status"] == "PASS").all()
    return bool(ok), merged.select("model", "term", "estimate", "estimate_py",
                                   "est_diff", "se_diff", "status")


def compare_fit() -> tuple[bool, pl.DataFrame]:
    """Weighted R-squared and seasons per model must agree."""
    r = pl.read_csv(OUT / "models_fit_r.csv")
    p = pl.read_csv(OUT / "models_fit_python.csv")
    if set(r["model"]) != set(p["model"]):
        print(f"  models present in only one implementation: {sorted(set(r['model']) ^ set(p['model']))}")
        return False, pl.DataFrame()
    merged = (r.join(p, on="model", suffix="_py")
              .with_columns(r2_diff=(pl.col("r_squared") - pl.col("r_squared_py")).abs(),
                            n_same=pl.col("n_obs") == pl.col("n_obs_py"))
              .with_columns(status=pl.when((pl.col("r2_diff") <= TOL_MODELS) & pl.col("n_same"))
                            .then(pl.lit("PASS")).otherwise(pl.lit("FAIL"))))
    return bool((merged["status"] == "PASS").all()), merged.select(
        "model", "r_squared", "r_squared_py", "r2_diff", "n_obs", "status")


def compare_table(stem: str, keys: list[str], cols: list[str]) -> tuple[bool, dict]:
    """A deterministic table: same keys in both, every column within TOL_METRICS."""
    r = pl.read_csv(OUT / f"{stem}_r.csv")
    p = pl.read_csv(OUT / f"{stem}_python.csv")
    merged = r.join(p, on=keys, how="full", suffix="_py", coalesce=True)
    worst = 0.0
    nulls_ok = True
    for c in cols:
        nulls_ok &= merged.filter(pl.col(c).is_null() != pl.col(f"{c}_py").is_null()).height == 0
        d = merged.select((pl.col(c).cast(pl.Float64)
                           - pl.col(f"{c}_py").cast(pl.Float64)).abs().max()).item()
        worst = max(worst, d or 0.0)
    complete = r.height == p.height == merged.height and r.height > 0
    ok = complete and nulls_ok and worst <= TOL_METRICS
    return ok, {"check": stem, "rows": merged.height, "max_abs_diff": worst,
                "status": "PASS" if ok else "FAIL"}


def boot_tol(v: float) -> float:
    return max(TOL_BOOT_ABS, TOL_BOOT_REL * abs(v))


def compare_boot_table(stem: str, keys: list[str]) -> bool:
    """Point estimates to TOL_METRICS; interval endpoints within boot_tol."""
    fr, fp = OUT / f"{stem}_r.csv", OUT / f"{stem}_python.csv"
    if not (fr.exists() and fp.exists()):
        print(f"\n{stem}: skipped (not enough seasons in this run)")
        return True
    r, p = pl.read_csv(fr), pl.read_csv(fp)
    m = r.join(p, on=keys, how="full", suffix="_py", coalesce=True)
    ok = r.height == p.height == m.height and r.height > 0
    print(f"\n{stem} (estimate to {TOL_METRICS:g}; endpoints within "
          f"max({TOL_BOOT_ABS:g}, {TOL_BOOT_REL:.0%} of the endpoint)):")
    for row in m.iter_rows(named=True):
        label = " ".join(str(row[k]) for k in keys)
        if any(row[c] is None for c in ("estimate", "estimate_py", "ci_lo", "ci_lo_py",
                                         "ci_hi", "ci_hi_py")):
            print(f"  {label}: missing in one implementation; FAIL")
            ok = False
            continue
        est_ok = abs(row["estimate"] - row["estimate_py"]) <= TOL_METRICS
        lo_ok = abs(row["ci_lo"] - row["ci_lo_py"]) <= boot_tol(row["ci_lo_py"])
        hi_ok = abs(row["ci_hi"] - row["ci_hi_py"]) <= boot_tol(row["ci_hi_py"])
        good = est_ok and lo_ok and hi_ok
        ok = ok and good
        print(f"  {label}: est {row['estimate_py']:+.4f} (|diff| "
              f"{abs(row['estimate'] - row['estimate_py']):.1e})  "
              f"R [{row['ci_lo']:+.4f}, {row['ci_hi']:+.4f}]  "
              f"Python [{row['ci_lo_py']:+.4f}, {row['ci_hi_py']:+.4f}]  "
              f"{'PASS' if good else 'FAIL'}")
    return bool(ok)


def main() -> int:
    print("Reconciling R and Python implementations\n")

    print(f"Season metrics (tolerance {TOL_METRICS:g}):")
    metrics_ok, metrics = compare_metrics()
    print(metrics)

    print(f"\nWithin-player season pairs (tolerance {TOL_METRICS:g}):")
    wp_ok, wp = compare_within_player()
    print(wp)

    print(f"\nModel coefficients (tolerance {TOL_MODELS:g}):")
    models_ok, models = compare_models()
    print(models)

    print(f"\nModel fit (tolerance {TOL_MODELS:g}):")
    fit_ok, fit = compare_fit()
    print(fit)

    print(f"\nDerived tables (tolerance {TOL_METRICS:g}):")
    tables = [
        compare_table("listing_changes", ["pair_start"],
                      ["n_matched", "share_height_changed", "n_weight",
                       "share_weight_changed"]),
        compare_table("step_share", ["peak_season", "end_season"],
                      ["net_change", "step_aggregate", "step_share", "within_mean",
                       "within_share"]),
    ]
    print(pl.DataFrame([row for _, row in tables]))
    tables_ok = all(ok for ok, _ in tables)

    boot_ok = compare_boot_table("bootstrap", ["quantity"])
    decomp_ok = compare_boot_table("decomposition_bootstrap", ["quantity"])

    all_ok = (metrics_ok and wp_ok and models_ok and fit_ok and tables_ok
              and boot_ok and decomp_ok)
    print("\n" + ("ALL CHECKS PASS" if all_ok else "MISMATCHES FOUND"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
