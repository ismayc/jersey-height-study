# Pure functions for the jersey/height analysis, extracted so both the
# pipeline script (03_analysis.R) and the test suite (../../tests/R) can
# source them without side effects. Package-style separation of logic from
# script.

#' "6-9" -> 81 inches; anything unparseable -> NA.
parse_height_in <- function(x) {
  parts <- stringr::str_split_fixed(x, "-", 2)
  feet <- suppressWarnings(as.numeric(parts[, 1]))
  inches <- suppressWarnings(as.numeric(parts[, 2]))
  ifelse(is.na(feet) | is.na(inches), NA_real_, feet * 12 + inches)
}

#' Year-over-year listed-height change for players present in both seasons.
#' The composition-free check on the 2019-20 measurement step. The typical
#' offseason and the later re-listing waves are read from this table by
#' python/05_findings.py, so no share is fixed in this comment.
within_player_changes <- function(players) {
  seasons_sorted <- sort(unique(players$season_start))
  purrr::map_dfr(
    seq_len(length(seasons_sorted) - 1),
    function(i) {
      s0 <- seasons_sorted[i]; s1 <- seasons_sorted[i + 1]
      a <- players[players$season_start == s0, c("PLAYER_ID", "height_in")]
      b <- players[players$season_start == s1, c("PLAYER_ID", "height_in")]
      names(a)[2] <- "h0"; names(b)[2] <- "h1"
      j <- dplyr::inner_join(a, b, by = "PLAYER_ID")
      if (nrow(j) == 0) return(NULL)
      delta <- j$h1 - j$h0
      tibble::tibble(
        pair_start = s0,
        n_matched = nrow(j),
        mean_delta = mean(delta),
        share_shrunk = mean(delta < 0),
        share_same = mean(delta == 0),
        share_grew = mean(delta > 0)
      )
    }
  )
}

#' Share of returning players whose listed height, and listed weight, changed
#' between consecutive seasons. A pair where neither changed for anyone is
#' where the roster archive stores one value per player, not a real offseason.
listing_changes <- function(players) {
  seasons_sorted <- sort(unique(players$season_start))
  purrr::map_dfr(
    seq_len(length(seasons_sorted) - 1),
    function(i) {
      s0 <- seasons_sorted[i]; s1 <- seasons_sorted[i + 1]
      a <- dplyr::filter(players, season_start == s0) |>
        dplyr::select(PLAYER_ID, h0 = height_in, w0 = weight_lb)
      b <- dplyr::filter(players, season_start == s1) |>
        dplyr::select(PLAYER_ID, h1 = height_in, w1 = weight_lb)
      j <- dplyr::inner_join(a, b, by = "PLAYER_ID")
      if (nrow(j) == 0) return(NULL)
      jw <- dplyr::filter(j, !is.na(w0), !is.na(w1))
      tibble::tibble(
        pair_start = s0,
        n_matched = nrow(j),
        share_height_changed = mean(j$h1 != j$h0),
        n_weight = nrow(jw),
        share_weight_changed = if (nrow(jw) > 0) mean(jw$w1 != jw$w0) else NA_real_
      )
    }
  )
}

#' Pearson r from column sums n, x, y, xx, yy, xy (a named numeric vector).
cor_from_sums <- function(s) {
  sxy <- s[["xy"]] - s[["x"]] * s[["y"]] / s[["n"]]
  sxx <- s[["xx"]] - s[["x"]]^2 / s[["n"]]
  syy <- s[["yy"]] - s[["y"]]^2 / s[["n"]]
  sxy / sqrt(sxx * syy)
}

#' One row per player: the sums cor_from_sums needs, x = jersey number,
#' y = listed height. Returned as a matrix (players x 6).
player_sums <- function(rows) {
  rows |>
    dplyr::group_by(PLAYER_ID) |>
    dplyr::summarise(n = dplyr::n(), x = sum(jersey_num), y = sum(height_in),
                     xx = sum(jersey_num^2), yy = sum(height_in^2),
                     xy = sum(jersey_num * height_in), .groups = "drop") |>
    dplyr::arrange(PLAYER_ID) |>
    dplyr::select(n, x, y, xx, yy, xy) |>
    as.matrix()
}

#' Change in jersey/height correlation between two windows of seasons, with
#' a bootstrap that resamples PLAYERS (all of a player's seasons in a window
#' together), each window on its own. Point estimate = observed change.
cluster_cor_change <- function(numbered, first_seasons, last_seasons, reps, seed) {
  a_rows <- dplyr::filter(numbered, season_start %in% first_seasons)
  b_rows <- dplyr::filter(numbered, season_start %in% last_seasons)
  a <- player_sums(a_rows); b <- player_sums(b_rows)
  cor_a <- cor_from_sums(colSums(a)); cor_b <- cor_from_sums(colSums(b))
  set.seed(seed)
  diffs <- purrr::map_dbl(seq_len(reps), function(i) {
    wa <- tabulate(sample.int(nrow(a), replace = TRUE), nbins = nrow(a))
    wb <- tabulate(sample.int(nrow(b), replace = TRUE), nbins = nrow(b))
    cor_from_sums(colSums(b * wb)) - cor_from_sums(colSums(a * wa))
  })
  ci <- stats::quantile(diffs, c(0.025, 0.975), names = FALSE)
  tibble::tibble(
    unit = "player",
    first_lo = min(first_seasons), first_hi = max(first_seasons),
    last_lo = min(last_seasons), last_hi = max(last_seasons),
    cor_first5 = cor_a, cor_last5 = cor_b,
    estimate = cor_b - cor_a, boot_mean = mean(diffs),
    ci_lo = ci[1], ci_hi = ci[2], reps = reps,
    n_first = nrow(a_rows), n_last = nrow(b_rows),
    players_first = nrow(a), players_last = nrow(b)
  )
}

#' Decomposition quantities from a players x 4 height matrix (NA = absent;
#' columns peak, pre-rule, rule, last season) and per-player draw counts w.
decomposition_stats <- function(h, w) {
  present <- !is.na(h)
  hz <- ifelse(present, h, 0)
  m <- colSums(hz * w) / colSums(present * w)
  both <- present[, 2] & present[, 3]
  delta <- ifelse(both, hz[, 3] - hz[, 2], 0)
  within <- sum(w * delta) / sum(w * both)
  step <- m[[3]] - m[[2]]; net <- m[[4]] - m[[1]]
  c(step_aggregate = step, net_change = net, since_rule = m[[4]] - m[[3]],
    step_share = step / net, within_mean = within, within_share = within / net,
    pre_rule_drift = m[[2]] - m[[1]])
}
