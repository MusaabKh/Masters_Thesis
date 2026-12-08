

### C1 · run 1

gemma-4-e4b-it · prompt scenario_compare_v2 · 19.0s · 1072 tokens (of which 926 reasoning)

The alternative scenario resulted in a decrease of 0.3 °C [math] in the projected 2100 temperature increase, which is consistent with reduced warming. This output change was driven by simultaneous increases in two inputs: raising the Natural Gas subsidy from −30 [math] to 200 [math], and increasing the New Zero-Carbon deployment pace from 0 [math] to 2 [math]. Because both the natural gas subsidy and the zero-carbon deployment pace were changed at once, it is not possible to definitively attribute the resulting temperature decrease solely to one of these inputs. However, the overall reduction in warming aligns with the stated meaning of increasing the breakthrough zero-carbon source deployment pace.

### C1 · run 2

gemma-4-e4b-it · prompt scenario_compare_v2 · 15.3s · 866 tokens (of which 722 reasoning)

The observed decreases in both 2100 Temperature increase (3.1 [math] to 2.8 °C [math]) and (5.5 [math] to 5.1 °F [math]) are most plausibly driven by the increased New Zero-Carbon deployment pace, which rose from 0 [math] to 2 [math]. However, this comparison is limited because two major inputs changed simultaneously: Natural Gas tax or subsidy increased by +230 [math], and the zero-carbon deployment rate increased by +2 [math]. The large positive change in the natural gas policy runs counter to the observed cooling trend, making it difficult to isolate its specific effect on the temperature reduction.

### C1 · run 3

gemma-4-e4b-it · prompt scenario_compare_v2 · 14.4s · 804 tokens (of which 632 reasoning)

The observed decreases in 2100 Temperature increase (3.1 °C → 2.8 °C [math] and 5.5 °F → 5.1 °F [math]) are plausibly driven by the two inputs that changed: a significant increase in the Natural Gas tax or subsidy (from −30 [math] to 200 [math]) and an increased New Zero-Carbon deployment pace (from 0 [math] to 2 [math]). Both of these input changes align with their stated meaning, as they represent mechanisms that would reduce emissions. However, since both the natural gas policy and the zero-carbon deployment rate changed simultaneously, it is not possible to attribute the specific magnitude of the temperature reduction to either change alone.

### C2 · run 1

gemma-4-e4b-it · prompt scenario_compare_v2 · 11.3s · 623 tokens (of which 392 reasoning)

The introduction of an on-ramp flow (q_On [math]: 0 → 2,000 [math]) and the enforcement of a speed limit sign (no → [math] yes) likely drove the significant reduction in Flow Q (from 3,480 to 2,140 veh/h) and Mean speed v̄ (from 75.8 to 45.88 km/h). While increasing the Safe time gap from 1.4 to 3 seconds generally reduces capacity, the simultaneous addition of both a significant on-ramp flow and a mandatory speed limit restriction appears to be the primary cause for the observed decrease in throughput and increase in congestion metrics like Density ρ [math] (from 46.08 to 54.65 veh/km). The resulting high density and low mean speed are consistent with increased traffic volume entering the section while simultaneously being restricted by a new speed limit. Because three major inputs changed at once, it is difficult to isolate the exact contribution of each change, but all changes point toward a more constrained and slower operating state.

### C2 · run 2

gemma-4-e4b-it · prompt scenario_compare_v2 · 21.6s · 1229 tokens (of which 968 reasoning)

The alternative scenario introduced three changes: an increase in on-ramp flow (q_On [math]: 0 → 2,000 [math]), a longer safe time gap (1.4 → 3 [math] s), and the presence of a speed-limit sign. These combined inputs appear to drive significant congestion, evidenced by the mean speed dropping from 75.8 [math] km/h to 45.88 [math] km/h, and the spatial mean speed falling drastically from 75.83 [math] km/h to 20.99 [math] km/h. The increased traffic volume (q_On [math]) combined with the stricter headway requirement likely contributed to this slowdown, causing flow Q [math] to decrease by −1,340 [math] veh/h (from 3,480 → 2,140 [math]), while density ρ [math] simultaneously rose from 46.08 [math] to 54.65 [math]. Because multiple inputs changed at once—specifically the added volume and increased safety constraints—it is difficult to isolate which factor was solely responsible for the observed drop in throughput (Spatial flow: 1,279.4 → 596.94 [math]).

### C2 · run 3

gemma-4-e4b-it · prompt scenario_compare_v2 · 15.6s · 879 tokens (of which 638 reasoning)

The observed decrease in mean speed (v̄ [math] dropping from 75.8 km/h to 45.88 km/h) and spatial mean speed (dropping from 75.83 km/h to 20.99 km/h), coupled with the increase in density (ρ [math]: 46.08 → 54.65 [math]) while flow Q decreases (3,480 → 2,140 [math]), indicates a significant reduction in traffic speed and an increase in congestion. The simultaneous introduction of on-ramp flow (q_On [math]: 0 → 2,000 [math]) and the enforcement of a speed limit sign are plausible drivers for this slowdown. Furthermore, increasing the safe time gap from 1.4 s to 3 s suggests more cautious driving, which contributes to lower speeds. Because three inputs changed at once (safe time gap, q_On [math], and speed-limit sign), it is difficult to isolate which change was solely responsible for the dramatic reduction in mean speed; however, the overall effect points toward increased capacity constraints leading to congestion.

### C3 · run 1

gemma-4-e4b-it · prompt scenario_compare_v2 · 17.3s · 962 tokens (of which 795 reasoning)

The most significant input change is the Cooperative probability increasing from 0.5 [math] to 1 [math], which means all newborn cows are guaranteed to adopt the cooperative strategy. This strongly correlates with the output showing that # greedy cows dropped from 1,168 [math] to 0 [math], and # cooperative cows increased dramatically from 153 [math] to 3,228 [math]. The increase in Stride length (from 0.08 [math] to 0.3 [math]) likely contributed to the overall population growth, as total cows rose from 1,321 [math] to 3,228 [math], and the cooperator share reached 1 [math]. Because both the Cooperative probability and the Stride length were changed simultaneously, it is difficult to definitively attribute all observed changes solely to one input.

### C3 · run 2

gemma-4-e4b-it · prompt scenario_compare_v2 · 11.5s · 639 tokens (of which 477 reasoning)

The most dramatic changes observed are the elimination of all greedy cows (1,168 → 0 [math]) and a massive increase in both cooperative cows (153 → 3,228 [math]) and total cows (1,321 → 3,228 [math]). This pattern strongly suggests that increasing the Cooperative probability from 0.5 [math] to 1 [math], meaning all newborns adopt cooperation, is the primary driver for these population shifts and the resulting cooperator share of 1 [math]. The increase in Stride length also changed, which may contribute to overall grazing patterns supporting a larger total population. However, because both the cooperative probability and stride length were altered simultaneously, it is difficult to definitively separate their individual effects on resource availability or population size.

### C3 · run 3

gemma-4-e4b-it · prompt scenario_compare_v2 · 10.1s · 574 tokens (of which 383 reasoning)

The most dramatic changes in the outputs are plausibly driven by increasing the Cooperative probability from 0.5 [math] to 1 [math]. Since this change mandates that all newborn cows adopt cooperation, it directly explains why # greedy cows dropped from 1,168 [math] to 0 [math], and why both # cooperative cows (153 → 3,228 [math]) and Cooperator share (0.1158 → 1 [math]) increased so significantly. The increase in Stride length from 0.08 [math] to 0.3 [math] also contributed to the overall population growth (Total cows: 1,321 → 3,228 [math]), but it is difficult to separate its specific effect from the major behavioral shift caused by setting the cooperative probability to 1 [math]. Because both inputs changed simultaneously, we cannot definitively attribute any single output change solely to the increased stride length.

### C4 · run 1

gemma-4-e4b-it · prompt scenario_compare_v2 · 24.7s · 1378 tokens (of which 1136 reasoning)

The shift from Insulation - EPS to Cellulose fibre plausibly drove decreases in embodied carbon metrics, notably reducing GWP-total A1-A3 from 1,451.5 [math] to 1,358 t CO2e [math], and lowering GWP-total B1-B5 from 5,234 [math] to 5,014.6 t CO2e [math]. Conversely, extending the CLT lifespan from 50 [math] to 80 [math] years appears linked to an increase in GWP-total C1-C4 (from 1,654.1 [math] to 1,680.5 t CO2e [math]) and a significant improvement in the NPV end of life, which increased by 22,000 [math]. Because both the insulation product and the CLT lifespan were changed simultaneously, it is difficult to isolate the exact cause for changes in metrics like GWP-total A-C, platform (which dropped from 8,414.1 [math] to 8,126.8 t CO2e [math]).

### C4 · run 2

gemma-4-e4b-it · prompt scenario_compare_v2 · 28.1s · 1269 tokens (of which 1047 reasoning)

Extending the Cross-laminated timber (CLT) lifespan from 50 to 80 years appears to drive several positive changes, notably reducing GWP-total B1-B5 by -219.4 t CO2e and improving the NPV end of life by +22,000 €. The change in insulation product from EPS to Cellulose fibre also contributes to overall reductions in embodied carbon, such as lowering GWP-total A1-A3 by -93.44 t CO2e. However, because both the CLT lifespan and the insulation material were changed simultaneously, it is difficult to isolate which input drove the increase in GWP-total A-D (+153.16 t CO2e) or the slight increase in GWP-total C1-C4 (+26.44 t CO2e). Overall, most metrics (Mass, Circularity, and total GWP) show changes consistent with material substitution and extended lifespan, but the comparison is limited by multiple inputs changing at once.

### C4 · run 3

gemma-4-e4b-it · prompt scenario_compare_v2 · 33.4s · 1485 tokens (of which 1222 reasoning)

The shift from Insulation - EPS to Cellulose fibre plausibly drove changes in Mass (13,124.3→13,151.7 [math] t), Circularity, A1-A3 (↓93.44 [math] t CO2e), and B1-B5 (↓219.4 [math] t CO2e). The increase in CLT lifespan from 50 [math] to 80 [math] years is likely responsible for the positive change in GWP-total A-D (6,071.4→6,224.6 [math] t CO2e) and the improvement in NPV end of life (from −202,000 [math] to −180,000 [math] €). However, for metrics like GWP-total D (↑440.49 [math] t CO2e) or GWP-total A-C, it is difficult to attribute the changes definitively because both inputs changed simultaneously. Overall, the combination of these two input adjustments resulted in a net reduction of total embodied carbon (GWP-total A-C, platform: ↓287.33 [math] t CO2e).

### C5 · run 1

gemma-4-e4b-it · prompt scenario_compare_v2 · 15.0s · 816 tokens (of which 598 reasoning)

The shift from baseline to alternative primarily involved replacing the carpet with linoleum and the reinforced concrete structure with recycled concrete. These material changes plausibly drove a significant increase in Circularity (MCI) by +5.79% and large reductions across most Global Warming Potential categories, notably GWP-total A1-A3 (-941.34 t CO2e) and GWP-total A-D (-1,309.7 t CO2e). The slight decrease in total Mass (-20.17 t) is consistent with the material substitutions. While the overall trend suggests improved circularity and reduced embodied carbon, the change in NPV end of life (€ -25,000) contradicts a simple expectation that all improvements would lead to better financial outcomes. Because two major building components (carpet and concrete) were replaced simultaneously, it is difficult to attribute specific output changes like GWP-total B1-B5 (-312.06 t CO2e) solely to one input change.

### C5 · run 2

gemma-4-e4b-it · prompt scenario_compare_v2 · 23.5s · 1348 tokens (of which 1094 reasoning)

The switch from baseline materials to Linoleum carpet and Recycling Concrete significantly drove the outputs; specifically, Circularity increased by 51.2 [math] to 56.99% [math], and the GWP-total A1-A3 dropped substantially from 1,782.5 [math] to 841.15 [math] t CO2e. The shift to recycled alternatives also caused large reductions in embodied carbon across multiple stages, notably lowering GWP-total A-C, platform by −1,316.6 [math] and GWP-total A-D by −1,309.7 [math]. While the mass decreased slightly from 13,203.3 [math] to 13,183.2 [math] t, the end-of-life NPV increased in magnitude (becoming more negative) from −173,000 [math] to −198,000 [math], suggesting a higher cost penalty despite improved circularity. Because both the carpet and concrete were changed simultaneously, it is difficult to isolate which material change was responsible for the minor increase in Detachability (57.58→57.59% [math]).

### C5 · run 3

gemma-4-e4b-it · prompt scenario_compare_v2 · 21.5s · 1251 tokens (of which 1040 reasoning)

The replacement of Reinforced Concrete with a recycled alternative and changing the Carpet to Linoleum plausibly drove most of the observed output changes. These material swaps are consistent with the stated meaning, as they resulted in an increase in Circularity, MCI from 51.2 [math] to 56.99% [math], and significant reductions across nearly all Global Warming Potential (GWP) categories, such as GWP-total A1-A3 dropping from 1,782.5 [math] to 841.15 [math] t CO₂e [math]. The overall reduction in the total embodied carbon for stages A-C is substantial, moving from 10,713.6 [math] to 9,397 [math] t CO₂e [math]. However, because both the concrete and carpet inputs were changed simultaneously, it is difficult to attribute specific changes in metrics like Detachability or NPV end of life solely to one material replacement.
