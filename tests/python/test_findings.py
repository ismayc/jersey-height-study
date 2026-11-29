"""Generated prose must name only the seasons the generator selected.

Review finding JH-1 (November 28, 2026): a fixed phrase ("both immediately
after the rule change", "the 2021-22 wave", "spanning 2019-2023") sat beside
data-selected years and went false once the data reached 2025-26. These tests
fail if a fixed phrase names years again.
"""
from __future__ import annotations

import re

import polars as pl
import pytest

from conftest import REPO, load_script


@pytest.fixture(scope="module")
def findings():
    return load_script("python/05_findings.py", "jersey_findings")


PAIR = re.compile(r"(\d{4}-\d{2}) → (\d{4}-\d{2})")


def _bullet(text: str, lead: str) -> str:
    start = text.index(lead)
    end = text.find("\n- **", start + 1)
    end = text.find("\n\n", start) if end == -1 else min(end, text.find("\n\n", start))
    return text[start:end]


def test_wave_bullet_names_only_selected_pairs(findings):
    text = findings.build()
    wp = (pl.read_csv(REPO / "output" / "within_player_python.csv")
          .with_columns(changed=pl.col("share_shrunk") + pl.col("share_grew"))
          .filter(pl.col("pair_start") != findings.STEP_PAIR)
          .sort("changed", descending=True))
    chosen = {findings.fmt_season(int(y)) for y in wp["pair_start"].head(2)}
    last = findings.fmt_season(int(wp["pair_start"].max()))
    bullet = _bullet(text, "- **Re-listing waves")
    named = {a for a, _ in PAIR.findall(bullet)}
    assert named == chosen | {last}, (named, chosen, last)


@pytest.mark.parametrize("phrase", [
    "immediately after", "2021-22 wave", "2019-2023", "slightly taller",
    "have been\nstable since", "stable since"])
def test_no_fixed_year_phrases(findings, phrase):
    text = findings.build() + "".join(findings.build_regions().values())
    assert phrase not in text


def test_wave_sentence_counts_offseasons(findings):
    waves = pl.DataFrame({"pair_start": [2017, 2019, 2023],
                          "share_changed": [0.1, 0.2, 0.3],
                          "mean_delta": [0.0, 0.1, -0.1]})
    s = findings.wave_sentence(waves)
    assert "(1 offseason before it)" in s
    assert "(1 offseason after the rule change)" in s
    assert "(5 offseasons after the rule change)" in s


def test_frozen_pairs_is_the_leading_run_only(findings):
    listing = pl.DataFrame({
        "pair_start": [1980, 1981, 1982, 1983],
        "n_matched": [10, 10, 10, 10],
        "share_height_changed": [0.0, 0.0, 0.1, 0.0],
        "n_weight": [10, 10, 10, 10],
        "share_weight_changed": [0.0, 0.0, 0.2, 0.0],
    })
    assert findings.frozen_pairs(listing)["pair_start"].to_list() == [1980, 1981]
