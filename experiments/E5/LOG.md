# E5 Repeats: log and result

**Status:** done. Generated tables: `results.md`, `results.json` (from `analyse_e5.py` with
`studies.json`).

**Question.** Do the NetLogo and traffic relations and examples of the thesis, measured with one
seed, hold for the mean over seeds, and how large is the seed-to-seed noise?

## What was done

Every NetLogo and traffic study of the thesis was run again **from the app** with the sidebar's
*Repeats per configuration* = 10 and *Fixed seeds* (seeds 1–10), checks on. Two app sessions ran
in parallel (NetLogo in one, traffic in the other). For each configuration the app writes every
run (`runs.csv`) and n, mean, SD and 95 % CI (`summary.csv`); `analyse_e5.py` adds, per sweep,
the direction of each step between means and whether neighbouring CIs overlap, and per breakdown
the first-order effects and the interaction computed **per seed** (base and changes share a seed:
common random numbers), then their mean and 95 % CI over the ten seeds.

| ID | Study | App study | Runs |
|---|---|---|---|
| N1 | Cooperative share 0, 0.25, 0.5, 0.75, 1 (20 cows; Table A.7) | 20261208-164359_sweep1d_E5_N1_share_sweep | 60 |
| N2 | Stride example: nl-100cows → nl-coop1-stride (share → 1, stride → 0.3) | 20261208-184126_compare_nl-100cows_vs_nl-coop1-stride_breakdown | 40 |
| N3 | Share 0/0.5/1 × starting cows 0/50/100 (Table 1.7) | 20261208-180013_sweep2d_E5_N3_share_x_cows | 100 |
| N4 | Stride 0.08/0.19/0.30 × share 0.25/0.5/0.75, 100 cows (new) | 20261208-182106_sweep2d_E5_N4_stride_x_share | 100 |
| T1 | On-ramp breakdown: time gap 3 s, ramp 2,000 veh/h, sign | 20261208-171039_compare_onramp-no-ramp_vs_onramp-full-sign-T3_breakdown | 50 |
| T2 | Ring road, desired speed 20/90/160 km/h | 20261208-164331_sweep1d_E5_T2_speed_sweep | 40 |
| T3 | Ring road, desired speed 20/160 × obstacle off/on | 20261208-165515_sweep2d_E5_T3_speed_x_obstacle | 50 |

440 runs, all OK, none failed. Every sweep also runs its base configuration (m + 1, m₁m₂ + 1);
in N1 the base equals the point 0.5 and is therefore run twice per seed with identical results.
N4's base is share 0.5, stride 0.08, 100 cows (the same as its grid point 0.08 x 0.5); stride points are the
app's even spacing 0.08, 0.19, 0.30.

## Result

### Relations that hold for the means (and clearly)

| Relation | Means (95 % CI) | Seeds |
|---|---|---|
| Herd grows with the cooperative share (N1) | 1,151 → 1,487 → 1,951 → 2,566 → 3,224 cows; no neighbouring CIs overlap | |
| Share 0 gives no cooperators, share 1 only cooperators (N1) | 0 of 1,151 and 3,224 of 3,224 | 10/10 |
| A longer stride removes the cooperators (N2) | 84 → 0 cooperators; first-order effect −84 (−116 to −53) | 10/10 |
| Cooperators survive only with a short stride (N4, 100 cows) | stride 0.08: 22, 84, 404 cooperators at share 0.25/0.5/0.75; stride 0.19 and 0.30: **0 in all 60 runs** | 60/60 |
| A longer time gap lowers the flow (T1) | first-order −1,018 veh/h (−1,098 to −938) | 10/10 |
| Ramp inflow lowers the mainline flow (T1) | −958 veh/h (−1,149 to −767) | 10/10 |
| The changes do not add up: positive interaction (T1) | +694 veh/h (471 to 917) | 10/10 |
| An obstacle caps the flow, strongly only where the flow is high (T3) | 160 km/h: 4,343 → 1,182 (−3,161); 20 km/h: 1,739 → 1,559 (−180) | |
| Flow rises with desired speed, then saturates (T2) | 1,739 → 4,274 → 4,343 veh/h; 90 and 160 km/h overlap | |

### What the means change in the thesis

1. **Seed 1 is a low draw for the NetLogo share sweep.** At shares 0.25–0.75 the single-seed
   values of Table A.7 lie 10–14 % below the means (e.g. 1,732 against 1,951 cows at share 0.5).
   The relation is unchanged; the table should report means with 95 % CIs.
2. **The stride example's herd effects are noise-sized; the cooperator effect is not.** On the
   herd, the stride's first-order effect is −44 cows (−78 to −10; 8/10 seeds) and the interaction
   +24 (−13 to +61; 6/10): the +50 interaction reported from seed 1 is not distinguishable from
   zero, as the text already warns. On the cooperators, every effect holds in 10/10 seeds:
   share → 1 +3,159, stride −84 and interaction +64 (32 to 97). The robust statement is "a
   longer stride removes every cooperator", and N4 adds that this holds for every share tested.
3. **"The share, not the start, sets the herd" is true only for a single breed.** At shares 0 and 1,
   50 and 100 starting cows end at the same herd (1,221 vs 1,244; 3,238 vs 3,243; CIs overlap).
   At share 0.5 they do not: 50 cows end at 1,507 (399 cooperators), 100 cows at 1,312 (84
   cooperators); the CIs do not overlap. With both breeds, a larger starting herd crowds out the
   cooperators. Table 1.7 and Appendix A.5 ("for each share") must be corrected.
4. **Traffic numbers move a little, the conclusions not at all.** The time-gap effect is −1,018
   veh/h (seed 1: −900) and the interaction +694 (seed 1: +600); the speed-limit sign's effect on
   the flow (−50, CI −164 to +64) is not distinguishable from zero.

### E2 in perspective

The silent errors measured in E2 (NetLogo stop at tick 501–502) are small against the seed
noise where the herd varies a lot (share 0.5: −27 cows against an SD of 188), but of the size of
one SD where it varies little (share 1: +12 to +35 cows against an SD of 20–42). The change in
the stride example's interaction (+50 → +66) is within its CI (±37). The checks therefore matter
most for single-seed comparisons of quiet configurations, and for exact reproduction.

### Fundamental diagram

The traffic relations hold for the means in every seed (time gap, ramp, obstacle). Nothing
contradicts the explanations, so a fundamental-diagram experiment stays unneeded.

## Limits

- Ten seeds; CIs from the t distribution (t₀.₉₇₅,₉ = 2.262).
- Run length and window as in the thesis (NetLogo 500 ticks; traffic 40 + 60 s). The ring road
  does not reach a steady state within this window (Appendix A.6), so traffic means describe
  this window, not an equilibrium.
- Two app sessions ran in parallel; results are per seed deterministic, so parallel running
  does not affect them, only the run times.
