# P-1 Reliability: log and result

**Status:** done (design B). Protocol: `PROTOCOL.md`. Generated tables: `results.md`,
`results.json` (from `analyse_p1.py` with `pairs.json`).

## What was done

Every study the thesis reports for the three browser simulators was run twice **from the app**
(`ui/`, "experimentation-ui", port 8612, headless browser, seed 1, repeats 1): first with all
checks (pass 1), then with the sidebar switch *Developer: evaluation mode → Checks off*
(pass 2). The switch was set back to on for each page afterwards. 54 configurations, 108 runs.
Each pass-2 run was paired with its pass-1 twin (same study, same configuration).

Checks off means: read-back recorded but not validated; NetLogo stops when an outside poll
(100 ms, normal speed) sees the target tick; traffic plays for the nominal wall-clock time
(Δt / timewarp); En-ROADS is read at once without waiting for a stable readout.

## Studies

| Simulator | Study | Pass 1 (checks on) | Pass 2 (checks off) |
|---|---|---|---|
| NetLogo | B-N breakdown nl-100cows → nl-coop1-stride | 20261127-002243_compare_..._breakdown | 20261127-003429_compare_..._breakdown |
| NetLogo | S1-N share sweep 0–1 | 20261127-002415_sweep1d_E2-on_S1-N | 20261127-003158_sweep1d_E2-off_S1-N |
| NetLogo | S2-N share × starting cows | 20261127-002536_sweep2d_E2-on_S2-N | 20261127-002752_sweep2d_E2-off_S2-N |
| Traffic | B-T on-ramp breakdown | 20261127-004423_compare_..._breakdown | 20261127-004606_compare_..._breakdown |
| Traffic | S1-T desired speed 20/90/160 (ring) | 20261127-003715_sweep1d_E2-on_S1-T | 20261127-004219_sweep1d_E2-off_S1-T |
| Traffic | S2-T speed × obstacle (ring) | 20261127-003857_sweep2d_E2-on_S2-T | 20261127-004040_sweep2d_E2-off_S2-T |
| En-ROADS | B-E breakdown er-coal-max → er-coal-gas-zero | 20261127-004850_compare_..._breakdown | 20261127-004906_compare_..._breakdown |
| En-ROADS | S1-E coal sweep | 20261127-004814_sweep1d_E2-on_S1-E | 20261127-004924_sweep1d_**P1-on**_S1-E (label not updated in the app; every record carries the checks-off note) |
| En-ROADS | S2-E coal × renewables | 20261127-004827_sweep2d_E2-on_S2-E | 20261127-004953_sweep2d_E2-off_S2-E |

All pass-1 results reproduce the thesis's numbers exactly (Tables 1.7, 1.9, A.5, A.7).

## Result

| Simulator | Pairs | Silent errors | Where | Reported numbers affected? |
|---|---|---|---|---|
| NetLogo | 20 | **12** | stop at tick 501–502 instead of 500 | **Yes**: herd sizes off by up to 2.4 %, cooperators by up to 3.7 % |
| Traffic | 14 | 14 (minor) | stop at 100.6 s instead of 100 s | **No**: detector flow and speed identical in all 14; only the recorded end time and end-of-window snapshot values (spatial flow, speed, vehicles) differ, by up to 4 % |
| En-ROADS | 20 | 0 | – | No |

No run failed without the checks, and no read-back mismatch occurred in these studies (0
"unchecked read-back" notes).

**Effect on the thesis's conclusions.**

- NetLogo breakdown (the 1.3.4 example): first-order effects 1,905 / −48 → 1,895 / −48 cows;
  **interaction +50 → +66** cows (+155 → +171 cooperators). The direction holds (cooperators
  lost with the longer stride, positive interaction) but the reported interaction would be a
  third larger.
- NetLogo share sweep (Table A.7): every value shifts (1,732 → 1,705 cows at share 0.5, 763 → 735
  cooperators); the herd still rises with the share.
- NetLogo share × starting cows: at share 1, 50 and 100 starting cows give 3,181 and 3,226
  with checks, 3,216 and 3,216 without; the conclusion "the share, not the start, sets the herd"
  holds either way.
- Traffic and En-ROADS: every reported number and conclusion unchanged.

**Why the simulators differ.**

- NetLogo: the forever *go* button runs several ticks per frame, so an outside stop always lands
  late. 12 of 20 naive runs ended past their target. The checked approach (slow for the last
  10 ticks) ended exactly on target in all 20.
- Traffic: the reported flow averages complete 20-s detector intervals inside the window, so a
  stop 0.6 s late does not change it. On this machine the headless page ran slightly faster than
  its nominal speed, so the naive wait overshot. On a slower machine it would stop early, the last
  interval would be incomplete and the flow would change or go missing; this was not tested.
- En-ROADS: the page recomputed before the first read in all 20 runs, so the stable-readout wait
  changed nothing here.

**Time.** Mean seconds per executed run, with / without checks: NetLogo 11.3 / 23.1 (the
checked mode is *faster*: it runs at higher speed and slows only for the last 10 ticks, while
the naive stop uses the normal speed); traffic 16.5 / 16.6; En-ROADS – / 0.9 (pass 1 came from
the cache; earlier executed checked runs took a median 1.2 s). The checks cost no meaningful
time.

## Limits

- One seed, one machine; the traffic result depends on the page running at or above its nominal
  speed.
- The scenarios are the thesis's studies, not a random sample of the input space.
- The read-back check had nothing to catch in these studies; its value is shown by the thesis's
  own records (3 FAILED_APPLY, Table 1.8) and by the development failures (pointer input set
  0 of 12 scenarios).
- The naive NetLogo stop uses the normal speed; a naive script at full speed would overshoot
  more.

## Housekeeping

- The checks-off switch was set back to on for the NetLogo, traffic and En-ROADS pages.
- One earlier checks-off test run (NetLogo, 8ade39a236c2) is in `runs/netlogo/provenance/` and
  is not part of these pairs.
