# Data sources

One row per dataset, then one row per outside fact the study relies on. A
source is quoted from its own page when it was read, or marked "unverified"
with the reason. Sources were read on December 25, 2026, unless a row says
otherwise.

## Datasets

| Dataset | URL | License (quoted) | Commercial use | Redistribution | Retrieved | Local file |
|---|---|---|---|---|---|---|
| `CommonTeamRoster` team-season rosters: NBA 1980-81 to 2025-26 (current franchises), NBA 1946-47 to 1979-80 (league-age comparison), and WNBA 1997 to 2026, through the `nba_api` package | https://stats.nba.com/stats/commonteamroster | NBA.com terms of use, Section 9: "the NBA Statistics may only be used, displayed, or published for legitimate news reporting" (https://www.nba.com/termsofuse, as recorded in availability-study; not re-read for this study: unverified) | no (personal research) | yes, as committed: the raw team-season files and combined tables are in git under `data/`, which these terms may not allow (unverified) | NBA 1980-81 on: first committed July 25, 2026 (`python/01_harvest_rosters.py`); WNBA and early NBA: first committed October 19, 2026 (`python/07_harvest_more_rosters.py`) | `data/raw_rosters/`, `data/raw_rosters_nba_early/`, `data/raw_rosters_wnba/`, and the combined CSVs in `data/` |
| `LeagueDashPlayerStats` player-season rows, NBA 2024-25 only (participation check) | https://stats.nba.com/stats/leaguedashplayerstats | Same NBA.com terms as above: unverified | no | yes, as committed in `data/participation/` (same caveat) | first committed October 19, 2026 | `data/participation/`, written by `python/11_participation_check.py --fetch` |

## Outside facts

| Fact | Where the study uses it | Source (quoted) | Status |
|---|---|---|---|
| From 2019-20, teams had to submit player heights measured without shoes | The 2019-20 height step: story "Not a slope. A cliff.", README Finding 1 and limitation 1, BRIEF | CBS Sports, "NBA teams must submit exact player heights and ages within first week of training camp, per report," September 26, 2019, reporting Marc Stein of The New York Times: "Heights will be measured with shoes off according to Stein, but weight will not be listed due to how often it fluctuates." https://www.cbssports.com/nba/news/nba-teams-must-submit-exact-player-heights-and-ages-within-first-week-of-training-camp-per-report | verified as news reporting; the league memo itself was not found or read |
| The NBA retired number 6 league-wide for Bill Russell on August 11, 2022, and players already wearing it could keep it | The `num6_count` validation check: README Metric definitions and Finding 4, BRIEF | NBC Sports, August 11, 2022: "The NBA is retiring the No. 6 of Bill Russell across the entire league." and "Players currently wearing No. 6, LeBron James among them, can continue to wear it until they retire." https://www.nbcsports.com/nba/news/nba-to-retire-no-6-of-bill-russell-across-entire-league | verified as news reporting (the NBA's own announcement was not read) |
| NCAA basketball permits numbers 0 or 00 through 99 from 2023-24 (digits six through nine were barred before) | The rookie natural experiment: story "College rules and the numbers rookies pick", README Extension | NSGA release, June 9, 2023: "numbers 0 or 00 through 99 will be permitted in NCAA men's and women's basketball" https://nsga.org/?p=6571 | verified for the change; when the old restriction began is not verified and is not used |
| College basketball barred digits above five because a referee shows each digit of a player's number on one hand when reporting a foul | The 55 boundary of `share_above_55`: README Metric definitions | Scripps News, "Why NCAA basketball players can't wear digits 6 through 9" (no date on the page): "When a referee calls a foul, he throws up the offending player's numbers with his fingers." and "Most refs have only five fingers on each hand. So, no digits above 5." https://scrippsnews.com/sports/why-ncaa-basketball-players-can-t-wear-digits-6-through-9 | verified for college basketball; the NBA has no such rule, and no source says how much the college convention shaped NBA number choice |
