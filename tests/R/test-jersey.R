# Unit tests for jersey-height-study/R/functions.R

source(file.path(REPO, "R", "functions.R"))

test_that("parse_height_in handles the feed's formats", {
  expect_equal(parse_height_in(c("6-9", "7-0", "5-11")), c(81, 84, 71))
  expect_true(all(is.na(parse_height_in(c("", "junk", NA)))))
})

test_that("within_player_changes matches by player and classifies deltas", {
  players <- tibble::tibble(
    PLAYER_ID = c("A", "B", "C", "A", "B"),
    season_start = c(2000, 2000, 2000, 2001, 2001),
    height_in = c(80, 75, 82, 79, 75)
  )
  wp <- within_player_changes(players)
  expect_equal(nrow(wp), 1)
  expect_equal(wp$n_matched, 2)          # C only in season 1: excluded
  expect_equal(wp$share_shrunk, 0.5)
  expect_equal(wp$share_same, 0.5)
  expect_equal(wp$share_grew, 0)
  expect_equal(wp$mean_delta, -0.5)
})

test_that("cor_from_sums on player sums equals the row correlation", {
  rows <- tibble::tibble(
    PLAYER_ID = c("A", "A", "B", "C", "C", "C"),
    jersey_num = c(1, 1, 33, 50, 50, 12),
    height_in = c(74, 75, 82, 84, 84, 79)
  )
  s <- player_sums(rows)
  expect_equal(nrow(s), 3)
  expect_equal(cor_from_sums(colSums(s)), cor(rows$jersey_num, rows$height_in),
               tolerance = 1e-12)
  # Drawing player C twice equals duplicating C's rows.
  dup <- dplyr::bind_rows(rows[1:2, ], rows[4:6, ], rows[4:6, ])
  expect_equal(cor_from_sums(colSums(s * c(1, 0, 2))),
               cor(dup$jersey_num, dup$height_in), tolerance = 1e-12)
})

test_that("listing_changes flags height and weight changes", {
  players <- tibble::tibble(
    PLAYER_ID = c("A", "B", "A", "B"), season_start = c(2000, 2000, 2001, 2001),
    height_in = c(80, 75, 80, 74), weight_lb = c(220, 190, 225, 190)
  )
  r <- listing_changes(players)
  expect_equal(r$share_height_changed, 0.5)
  expect_equal(r$share_weight_changed, 0.5)
})
