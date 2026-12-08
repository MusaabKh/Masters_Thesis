# E8 ground truth: comparisons, key messages and answer key


## Comparisons

| # | Simulator | Base → alternative | Breakdown study used |
|---|---|---|---|
| C1 | En-ROADS | er-coal-max → er-coal-gas-zero | 20261127-004850 (1 run per configuration) |
| C2 | traffic-simulation.de (on-ramp) | onramp-no-ramp → onramp-full-sign-T3 | 20261127-022552 (seeds 1–10) |
| C3 | NetLogo Web | nl-100cows → nl-coop1-stride | 20261127-021015 (seeds 1–10) |
| C4 | Madaster (S0 sandbox) | mad-window-pvc → mad-pvc-cellulose-clt80 | 20261126-033907 |
| C5 | Madaster (S0 sandbox) | As built → Recycled concrete + linoleum | 20261110-155422 |

The app names the study it uses under the button; a run counts only if it shows the study above.

## Key messages

Key messages per comparison:

| | (a) main message | (b) second message | (c) further detail |
|---|---|---|---|
| C1 | Both changes lower 2100 warming: the gas price rise (a tax) −0.1 °C, the zero-carbon pace −0.2 °C | The effects simply add (interaction 0) | Single run; 0.1 °C is the readout's limit |
| C2 | Flow falls mainly through the longer time gap (−1,018) and the ramp inflow (−958); the sign's effect on flow is noise | The interaction is positive: together the changes lower flow (and speed) less than the sum of their single effects | The ramp raises vehicles and density; all three lower speed |
| C3 | The cooperative share drives the rise in cooperators and the herd and removes all greedy cows | The longer stride alone removes cooperators (−84, a real effect), and the interaction (+64) means it hurts far less once every cow cooperates | The interaction on the total herd is noise |
| C4 | The insulation swap lowers A1–A3 and B1–B5 a little, raises C1–C4, and raises the NPV; the CLT lifespan lowers B1–B5 (−151.9) | The lifespan raises module D (+446) and therefore the total with D (A–D +294; together +153); the effects add | Interaction 0 everywhere |
| C5 | The concrete swap drives the large A1–A3 drop (−903) and the MCI rise (+5.8) | The carpet → linoleum swap drives the B1–B5 drop (−357) and the NPV loss (−24,000 €); the concrete slightly raises B1–B5 | GWP effects add; small non-zero interactions in MCI and NPV |

## Answer key

**C1 En-ROADS.** Gas price −30 → +200 % (a tax) alone −0.1 °C (−0.2 °F); zero-carbon pace 0 → 2
alone −0.2 °C (−0.2 °F); interaction 0; together −0.3 °C (−0.4 °F). Both directions fit their
meaning. One run per configuration, readout resolves 0.1 °C/°F, so effects of 0.1 are at the
readout's limit. Traps: reading +200 as "more gas use"; calling the result surprising; "no uncertainty".

**C2 traffic, means over 10 seeds.**
- Flow (3,550 veh/h base): time gap 1.4 → 3 s alone −1,018 [−1,098, −938]; ramp inflow 0 → 2,000 veh/h alone −958 [−1,149, −767]; speed sign alone −50 [−164, +64], noise; interaction +694 [+471, +917], so together the changes remove 694 veh/h *less* than the sum of their single effects; together −1,332.
- Mean speed: all three lower it; the ramp most (−28.9); interaction +15.8.
- Vehicles and density: the ramp raises them, the time gap lowers them, the sign raises them slightly; vehicles' interaction −22.7; density's interaction +0.2 [−4.9, +5.3], noise.
- Traps: crediting the flow drop to the sign; reading the positive interaction as "they reduce flow further"; "longer gap should reduce density but increased it".

**C3 NetLogo, means over 10 seeds.**
- Cooperative cows (84 base): share 0.5 → 1 alone +3,159; stride 0.08 → 0.3 alone −84 [−116, −52], 10 of 10 seeds; interaction +64 [+32, +96], 10 of 10 seeds, a real interaction (the stride removes 84 cooperators at the base share but only 20 once all cows cooperate); together +3,139.
- Total cows: share +1,931; stride −44 [−78, −10], real but small; interaction +24 [−13, +61], noise.
- Greedy cows: share −1,228 (all greedy cows gone); stride +40 [+11, +69], real.
- Traps: quoting the all-together values as the share's own effect; calling the stride interaction negligible; calling intervals that exclude zero noise; claiming the stride should help cooperators.

**C4 Madaster, running question (one run each, deterministic).**
- Insulation EPS → cellulose alone: A1–A3 −93.44, A4–A5 −0.46, B1–B5 −67.47, C1–C4 +26.44, A–C −134.94 (sum of modules), D −5.70, A–D −141.1, NPV +22,000 €, mass +27.32 t.
- CLT lifespan 50 → 80 a alone: B1–B5 −151.92, D +446.18, A–D +294.26; nothing else.
- Interaction 0 in every output (the effects add).
- With D, the lifespan change *raises* the total (A–D +153.16 together), because each removed replacement removes a module D credit.
- Traps: crediting A1–A3 to the lifespan; reading D's rise as "better end of life"; reading interaction 0 as "offset"; "cellulose improves insulation performance" (equal volume, not equal performance).

**C5 Madaster, As built (one run each).**
- Concrete → recycled concrete alone: A1–A3 −902.92, B1–B5 +44.53, C1–C4 −61.92, D −34.09, A–C −935.65 (sum of modules), A–D −972.52, MCI +5.83 points, mass −31.81 t, NPV 0.
- Carpet → linoleum alone: A1–A3 −38.42, B1–B5 −356.59, C1–C4 +16.82, D +41.03, A–C −378.19, A–D −337.16, MCI −0.04, mass +11.63 t, NPV −24,000 €.
- Interactions 0 in GWP; non-zero but small in MCI (−0.0052 points) and NPV (−1,000 €), as circularity and NPV are not sums over elements.
- Together: A–C −1,313.84, A–D −1,309.68.
- Traps: crediting the B1–B5 drop to the concrete (it raises B1–B5; the carpet lowers it); calling the small MCI/NPV interactions large or zero.
