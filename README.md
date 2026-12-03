# Footy Sweep Bot

A planned local tool for choosing a weekly football pick in a last-man-standing sweepstake. The aim is to maximise the estimated chance of being the last entrant with a life left.

## Competition rules

- The field currently has 48 entrants. Each starts with three lives.
- Each entrant picks one team from the organiser’s qualifying Friday–Monday Premier League and Championship fixtures.
- A win keeps the entrant’s lives intact. A draw or loss costs one life. Each entrant can use each team once.
- Entrants see opponents’ remaining lives and previous picks in the weekly spreadsheet. Current picks are hidden.
- If everyone remaining would be eliminated in the same round, the competition rolls over.

## Planned weekly table

Use the organiser’s sheet to identify the round, eligible fixtures, entrant lives and used teams. Store original sheets locally under the Git-ignored directory `data/`.

Rank available picks using bookmaker odds, recent form, head-to-head results and home or away advantage. Assess whether each factor improves forecasts on historical matches. Estimate competition win chances by simulating future rounds with shared match results, remaining team choices and plausible rival picks.

Show the team, opponent, venue, estimated match win chance, estimated competition win chance, fixture status and last refresh time. Recalculate when odds or fixture status change. Keep the entrant’s submitted pick visible separately from the current recommendation.

## Awaiting the organiser’s details

The first spreadsheet will establish the import layout and how to identify the entrant. Confirm the pick deadline, postponement and replacement rules, and whether a rollover consumes that round’s picks. Continuation into the next season is provisional, including how lives and used teams carry over.

The local CLI below prepares fixture forecasts, odds, historical results and image review drafts. Predictions and organiser-confirmed imports are pending.

## Production delivery plan

1. **Import the organiser’s WhatsApp JPG locally.** Save the original under `data/`. Extract rows with Tesseract, match both clubs and home/away order against the schedule, and display the source image beside the proposed fixtures. Flag missing, ambiguous and duplicate rows. Confirm or correct a round before using it for picks. Importing the same image twice must produce one round. A revised image must preserve any submitted pick and flag changes affecting it.
2. **Forecast qualifying weekends.** In Python, group league fixtures by their Friday–Monday window in Europe/London. Include a window when both leagues have scheduled matches. Mark forecast rounds provisional. Once the organiser confirms a list, use that list for eligibility. Track rescheduled matches and show differences for review.
3. **Validate both data feeds.** Trial football-data.org for fixtures and results and The Odds API for UK decimal home/draw/away prices across both leagues. Check historical depth, team identities, quota and odds availability before selecting a subscription. Cache timestamped responses locally. Normalise each bookmaker’s three implied probabilities to remove its margin before combining prices. Show the source and age of every forecast.
4. **Plan picks across the season.** Estimate distant matches from team strength and venue while prices are unavailable. Derive recent form and head-to-head records from dated results and test their incremental value. Produce a provisional pick and alternatives for each qualifying weekend, respecting used clubs across the whole plan. Simulate the remaining field under several rival-pick assumptions. Refresh after fixture changes, updated odds or confirmed picks.
5. **Verify before relying on recommendations.** Replay historical rounds using only inputs available before each deadline. Compare calibration and survival against taking the strongest available favourite. Track forecast versus organiser-confirmed fixtures each week. Run one weekend alongside manual scoring and reconcile fixtures, picks and lives. Resolve the organiser’s treatment of double fixtures before scoring those picks.

Provider references: [fixture coverage](https://www.football-data.org/coverage), [Premier League odds](https://the-odds-api.com/sports-odds-data/epl-odds.html), [Championship odds](https://the-odds-api.com/sports/efl-championship-odds.html).

## Local CLI

Run from this workspace with Python 3.11 or later. Outputs go under ignored `data/`. The commands below refresh the preliminary data independently.

    python footy.py fixtures 2026-12-04 2027-05-03
    python footy.py history 2526
    python footy.py history 2627
    python footy.py form Arsenal Chelsea --before 2026-12-04
    python footy.py odds
    python footy.py odds --live
    python footy.py import-jpg "/path/to/standings.jpg" --layout standings
    python footy.py import-jpg "/path/to/qualifiers.jpg" --layout fixtures
    python -B -m unittest test_footy

The calendar reads the official Premier League Fantasy schedule and Championship matches from the EFL Match Centre. A date range selects whole overlapping weekends in the published season. Output records are provisional and grouped by Friday. Soccer schedules change, so refresh before preparing a pick.

The history command downloads completed league matches, goals and available shots from Football-Data.co.uk. Form shows the last five previous matches per club and their last five meetings across downloaded seasons. Supply team names exactly as recorded in those result files. Odds downloads the publisher’s latest fixtures CSV. Check the fixture dates and available bookmakers before using it. For upcoming UK bookmaker quotes across both competitions, set ODDS_API_KEY and use the live option. A subscription or available prices depend on the provider.

JPG imports save the original by content hash and produce a review draft. Standings are read as independent left and right halves. Fixture sheets retain the full page until a sample establishes their layout. OCR requires ImageMagick, Tesseract and the local English model in data/tessdata. Review text against the original before assigning names, colours or eligibility.
