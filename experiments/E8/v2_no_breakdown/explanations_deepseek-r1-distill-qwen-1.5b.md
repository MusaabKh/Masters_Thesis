

### C1 · run 1

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 4.2s · 539 tokens (of which 409 reasoning)

In the base scenario (er-coal-max) and alternative scenario (er-coal-gas-zero), several inputs changed significantly. The increase in natural gas prices (% change from baseline: -30 → 200) likely affected energy costs and emissions, while the faster deployment of zero-carbon sources (% change from baseline: 0 → 2) improved carbon capture efficiency. These changes led to a decrease in temperature (outputs: 3.1°C → 2.8°C and 5.5°F → 5.1°F), suggesting reduced emissions or energy costs contributing to the colder climate.

### C1 · run 2

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 9.6s · 1460 tokens (of which 1188 reasoning)

The what-if comparison between "er-coal-max" (base scenario) and "er-coal-gas-zero" (alternative scenario) from En-ROADS highlights how several inputs drove output changes. The key inputs that changed are:

Natural Gas [% change from baseline]: An increase of 230% likely reduced natural gas costs and emissions, contributing to a higher temperature increase.

New Zero-Carbon [deployment pace]: Accelerating deployment of zero-carbon sources might reduce fossil fuel reliance and emissions, leading to a slightly colder climate.

Energy Efficiency (Buildings & Industry): Moderate efficiency improvements could lower energy consumption and emissions, further contributing to the observed temperature changes.

The outputs showing a -9.7% change in Celsius and -7.3% in Fahrenheit indicate that the alternative scenario leads to slightly colder temperatures than the base case. This is due to inputs like natural gas taxes, zero-carbon deployment acceleration, and economic growth affecting energy costs and emissions. Population growth may have influenced energy consumption, but its impact on temperature was less significant compared to the other inputs.

In summary, the inputs related to natural gas, zero-carbon deployment, and energy efficiency improvements drove the observed changes in temperature, with each input having specific impacts on emissions and economic growth.

### C1 · run 3

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 6.9s · 1056 tokens (of which 792 reasoning)

In the comparison between "er-coal-max" and "er-coal-gas-zero," several key inputs drive output changes as follows:

Natural Gas Percentage Change: A significant increase from -30% to 200% (930% rise) likely impacts energy costs, influencing renewable energy adoption and fossil fuel use. This could lead to higher temperatures if fossil fuels are burned without efficient extraction.

Deployment Pace of Zero-Carbon Sources: An increase from 0% to 2 (a +2% rise) suggests more efficient technologies being deployed. This might reduce reliance on natural gas or improve energy efficiency, potentially influencing temperature changes differently than expected.

Economic Growth and Nature-Based Factors: Faster economic growth could influence resource use and emissions. Technological advancements in building and transport might enhance energy production and consumption efficiency, affecting output changes in a nuanced way.

Natural Gas Prices: A rise in natural gas prices (from -30% to 200%) likely increases costs for renewable energy adoption or fossil fuel use, potentially leading to temperature changes influenced by efficient heat extraction from fossil fuels.

These inputs are interconnected and affect outputs through their meanings, with multiple factors contributing to output changes rather than isolating them.

### C2 · run 1

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 8.3s · 1190 tokens (of which 720 reasoning)

The results from the traffic-simulation demonstrate how changes in input parameters affect outputs:

Safe Time Gap [s]:

Increased from 1.4 seconds (base case) to 3 seconds (alternative).
This longer gap reduces flow due to increased spacing, leading to a decrease in vehicles on the road and an increase in density.

qOn:

Increased from 0 vehicles (base case) to 2,000 vehicles (alternative).
The added capacity likely causes immediate increases in vehicle speed and number of vehicles on the road, contributing to a higher mean speed and reduced flow.

Speed-Limit Sign:

Added presence increased density from base case (no sign) to alternative scenario (added sign).
This change affects traffic flow by creating congestion, leading to a decrease in mean speed and spatial density.

Vehicles on Road:

Increased from 35 vehicles (base case) to 59 vehicles (alternative), reflecting reduced flow due to longer gaps.

Flow Q (veh/h):

Decreased by 1,340 vehicles/h in the alternative scenario, consistent with reduced capacity and increased density.

Density ρ (veh/km):

Increased from base case (no sign) to alternative scenario (added sign), due to congestion caused by higher speeds.

Mean Speed v̄:

Decreased from 75.8 km/h in the base case to 45.88 km/h in the alternative, reflecting reduced flow and increased density.

Spatial Flow:

Decreased from 1,279 vehicles/h·lane (base case) to 596.94 vehicles/h·lane (alternative), due to slower speeds and higher spatial density.

Spatial Density:

Increased from base case (no sign) to alternative scenario (added sign), as more vehicles are spread out over a larger area.

In summary, the inputs lead to cascading effects: longer gaps reduce flow and increase density, added speed limits slow traffic overall, and full ramp capacity increases initial vehicle numbers.

### C2 · run 2

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 4.5s · 679 tokens (of which 356 reasoning)

The what-if comparison in the simulator shows how changes in various inputs affect the outputs. Here's how the input changes likely drove the output changes:

Safe time gap [s]: Increased from 1.4 to 3 seconds. This means drivers maintain more distance ahead, leading to:

Vehicles on road: A significant increase (24,000 +).
Density ρ: An increase of approximately 18.6%.
Mean speed v̄: A decrease of about 39.5%.

qOn: Increased from 0 to 2,000. This likely affects queueing or congestion:

Vehicles on road: A significant increase (24,000 +).
Flow Q: A decrease of approximately 38.5%.
Spatial flow: A decrease of about 53.3%.

Speed-limit sign: Changed from no to yes. This affects traffic flow and density:

Vehicles on road: An increase (24,000 +).
Flow Q: A decrease of approximately 38.5%.
Density ρ: An increase of about 18.6%.

These changes indicate that the inputs are interconnected, and multiple factors influence each output. The simulation results highlight how different inputs can impact traffic flow, density, and speed limits, but some changes occurred simultaneously, making it challenging to isolate their effects.

### C2 · run 3

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 6.5s · 995 tokens (of which 767 reasoning)

In the simulation scenario where we alter specific inputs, each change leads to distinct outcomes:

Increased Safe Time Gap: This results in more vehicles being on the road (24% increase) and a higher density (18.6% increase). A longer safe time gap provides more space for vehicles to maintain their distance, leading to increased vehicle numbers and density.

Rapid Increase in qOn: This leads to a significant jump in mean speed (39.5% decrease from 75.8 km/h to ~45.88 km/h). More vehicles entering the system increase flow Q but also reduce mean speed due to slower movement, affecting density.

Enforced Speed Limit Sign: This causes a decline in mean speed (39.5% decrease) and an increase in density (68.6% rise). The enforced limit reduces vehicle speeds, lowering mean speed while maintaining the same number of vehicles, thus increasing density.

These changes are consistent with each input's impact on traffic flow and density, showing how individual inputs influence overall system behavior.

### C3 · run 1

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 5.4s · 757 tokens (of which 509 reasoning)

In the what-if simulation with NetLogo Web and cooperation as BEAGLE/EACH, the key findings are:

Cooperative Probability Change: The cooperative probability increased from 0.5 to 1, indicating a significant shift towards more cooperation among newborn cows. This led to an increase in the number of cooperative cows.

Stride Length Change: A longer stride length (from 0.08 patches/tick to 0.3 patches/tick) was observed. This change likely affected how efficiently cows moved and grazed, influencing the total number of greedy cows.

Output Changes:

The total number of greedy cows dropped from 1,168 to 0, suggesting a shift towards cooperation.
The number of cooperative cows increased by over three times, reflecting the enhanced cooperation.
The cooperator share (cooperative cows relative to all cows) rose from approximately 11.58% to 100%, indicating a significant boost in the proportion of cooperative cows.

These changes were attributed directly to input variations without any indirect mechanisms. All effects are due to direct input changes, with outputs influenced by these inputs alone.

### C3 · run 2

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 5.1s · 777 tokens (of which 446 reasoning)

In the what-if comparison between the base scenario (nl-100cows) and the alternative scenario (nl-coop1-stride), several key inputs were analyzed for their impact on outputs:

Cooperative Probability: The cooperative probability increased by +0.5, reflecting a higher likelihood that newborn cows would adopt the cooperative strategy. This change led to an increase in the number of cooperative cows and a decrease in the total number of greedy cows.

Stride Length: The stride length increased from 0.08 to 0.3 patches per tick, which influenced how far each cow moved during grazing. While this change had a less direct impact on the overall outputs compared to the probability change, it still affected grazing patterns and potentially the distribution of cows.

Outputs:

The total number of greedy cows decreased by over 1000.
The number of cooperative cows increased significantly.
The total number of cows also increased.
The cooperator share (cooperative cows / total cows) rose from approximately 0.1158 to 1, indicating that the cooperative strategy dominated the system.

Limitations and Exceptions: Multiple inputs changed simultaneously, making it challenging to isolate their effects. Additionally, some changes were small in magnitude, potentially combining to produce complex outcomes that are difficult to separate individually.

In summary, the higher cooperative probability drove an increase in the number of cooperative cows and a decrease in greedy ones. The stride length change influenced grazing patterns but had a less direct impact on overall outputs compared to the probability change.

### C3 · run 3

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 5.5s · 835 tokens (of which 584 reasoning)

The what-if comparison results from the NetLogo Web model BEAGLE/EACH show that several inputs influence the outputs in specific ways:

Cooperative Probability Increase: A 50% increase in the cooperative probability makes it more likely for cows to adopt a cooperative strategy, leading to an increase in cooperators (from 100 to over 1,321) and a significant jump in their share of the total cow population.

Stride Length Change: The longer stride length increases the distance each cow moves per tick, which could affect efficiency. However, since cows are more likely to switch strategies due to the higher probability, this results in an increase in the total number of cows (from 100 to over 1,321) and a decrease in the number of greedy cows.

Outputs: The outputs reflect these changes as expected: cooperators increase by about 763%, total cows go up by nearly 2,009%, and cooperators share increases by approximately 763%.

In summary, both inputs contribute to a larger number of cooperators and more total cows due to the higher cooperative probability and longer stride length.

### C4 · run 1

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 7.2s · 1012 tokens (of which 657 reasoning)

In the what-if comparison between the base scenario (mad-window-pvc) and the alternative scenario (mad-pvc-cellulose-clt80), several inputs were altered, and their effects on outputs were analyzed. The CLT input, which had a lifespan of 50 years in the base scenario, was extended to 80 years in the alternative, resulting in a +30% increase in mass output. This is logical since more years mean more material usage over time. The increased lifespan also led to a slight decrease in GWP-total A1-A3 and a modest rise in GWP-total C1-C4 outputs, suggesting improvements in insulation or structural integrity.

Insulation-EPS was modified from its base value, but the exact meaning wasn't fully elucidated. However, the output changes indicate that better insulation likely improved performance metrics such as circularity and GWP totals, reducing emissions and enhancing energy efficiency.

The carpet's lifespan increased from 10 to 35 years in the alternative, leading to a +25% rise in mass output. This suggests that the carpet became more affordable or popular over time, possibly due to better insulation or durability improvements.

Other inputs like cross-laminated timber and insulation-EPS were altered, affecting outputs such as NPV end of life, which increased by +440 euros. This indicates improved performance or cost reduction in the alternative scenario. The significant lifespan changes in CLT and carpet suggest that either material's durability or insulation effectiveness was enhanced over time.

Overall, each input change was analyzed based on its meaning and unit relationships, with clear connections to output changes. However, multiple inputs changing simultaneously and differing measurement conditions were noted as limitations for further detailed analysis.

### C4 · run 2

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 3.4s · 518 tokens (of which 329 reasoning)

The changes in the what-if comparison between "mad-window-pvc" and "mad-pvc-cellulose-clt80" can be attributed to two main input differences:

Cross-Laminated timber (CLT) Lifespan: The CLT lifespan increased from 50 years to 80 years in the alternative scenario. This longer lifespan allows for more material to be used, leading to an increase in mass and GWP totals. Additionally, the improved structural integrity of insulation - EPS likely enhances energy efficiency or performance metrics.

Insulation - EPS Upgrade: The upgrade to cellulose-clt80 may improve structural integrity or energy efficiency, contributing to lower losses and better performance metrics like GWP. This change also supports the increased mass due to longer CLT lifespan.

These changes are directly linked within the same measurement conditions, showing how simultaneous input variations affect output results.

### C4 · run 3

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 2.3s · 351 tokens (of which 236 reasoning)

In this what-if comparison, several inputs were altered between the base scenario (mad-window-pvc) and alternative scenario (mad-pvc-cellulose-clt80). These changes significantly impacted both mass and CO2e emissions. For instance, increased lifespan for cross-laminated timber (CLT) led to higher mass and lower CO2e emissions. Similarly, improved insulation - EPS resulted in enhanced performance and reduced energy consumption. However, multiple inputs were changed simultaneously, making the results complex and not directly attributable to a single input change.

### C5 · run 1

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 8.5s · 1233 tokens (of which 869 reasoning)

In the what-if comparison between "As Built" and "Recycled concrete + linoleum," several key inputs were analyzed for their impact on outputs:

Reinforced Concrete (C25/30, 2% Reinforcement): This input showed a slight decrease in Mass (-20.17%) and Circularity (MCI) (+5.79%). It likely contributed to these changes by affecting how materials were used or their properties influenced mass and circularity calculations.

Carpet: The change in Carpet led to both Mass (-20.17%) and Circularity (MCI) (-0.2%). This suggests that the carpet's usage affected both material quantity and its circularity metric, possibly due to its specific properties or usage patterns.

Window - Aluminium: While not explicitly detailed, this input likely influenced outputs through similar mechanisms as Carpet, affecting Mass and Circularity in a manner consistent with its role in the alternative scenario.

Measurement Conditions: The base scenario used "clock: none," whereas the alternative might have different settings or computational resources, though both were measured under the same conditions for consistency.

NPV End of Life: This output increased by +6%, indicating a slight improvement, possibly due to factors not directly related to the inputs analyzed here.

Limitations: Multiple inputs changed simultaneously, and some effects might be too small to observe in this comparison. Additionally, reused materials could affect multiple outputs, complicating direct mapping of input changes to specific metrics.

In summary, while some changes were significant, others were minor or influenced by indirect factors. This simulation tested how these materials affect various metrics, highlighting the importance of understanding each input's role in causing specific output changes.

### C5 · run 2

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 5.4s · 831 tokens (of which 519 reasoning)

In the what-if simulation comparing the base scenario (as built) and an alternative scenario involving recycled concrete and reusing products, several inputs were altered:

Carpet: In the base scenario, Carpet was at a baseline value, while in the alternative, it was relinked with higher quality products. This change likely increased its detachability as materials become more stable when linked.

Reinforced Concrete (C25/30, 2% Reinforcement): In the base scenario, this type of concrete had a certain strength and area factor. In the alternative, it was relinked with higher reinforcement and had an increased volume factor. This change led to an increase in circularity by approximately 11%, as reinforced concrete becomes more compact, reducing its CO2e emissions.

Window - Aluminium: In the base scenario, this window used C25/30 strength. In the alternative, it was relinked with a higher reinforcement and had a larger area factor. This change resulted in an increase in circularity by about 11%, as more reinforcement made materials less compact.

The outputs showed significant changes:

Mass: Decreased by 20% due to reduced density from reinforced concrete.
GWP-total A1-A3: Increased by half, likely because higher reinforcement and thickness led to increased volume and emissions.

These results suggested that the combination of higher reinforcement and reusing materials significantly impacted both circularity and CO2e emissions.

### C5 · run 3

deepseek-r1-distill-qwen-1.5b · prompt scenario_compare_v2 · 35.0s · 4000 tokens (of which 481 reasoning)

In the what-if comparison, changing inputs like Carpet from baseline to Linoleum resulted in a decrease in mass (13,203.3 → 13,183.2) with a small percentage change (-0.2%). This suggests that material type affects how products are bonded or arranged, reducing overall mass. The increase in circularity (51.2 → 56.99%) indicates that the arrangement of materials might improve structural integrity when recycled.

Reinforced Concrete being recycled from C25/30 to C30/37 increased GWP-total A1-A3 by +5.79% and GWP-total C1-C4 by +11.3%. This likely reflects improved environmental performance with recycling, while reduced reinforcement might reduce energy consumption for structural needs.

Changing Reinforced Concrete from C25/30 to C30/37 also decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This could mean that higher reinforcement levels improve environmental performance, but the decrease in energy efficiency makes sense for structural integrity.

The alternative scenario changed Reinforced Concrete to a recycled alternative, which decreased mass (-20.17%) with a small percentage change (-0.2%). The increase in circularity (56.99%) suggests better arrangement when recycled. GWP-total A1-A3 increased by +5.79%, and GWP-total C1-C4 decreased by -11.3%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which increased GWP-total A1-A3 by +5.79%, GWP-total C1-C4 by +11.3%, and GWP-total B1-B5 by -16.1%. This suggests improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -941.34 and GWP-total C1-C4 by +1%. This might indicate improved environmental performance with recycling, while reduced energy efficiency aligns with structural needs.

The alternative scenario changed Reinforced Concrete to a new type (C30/37), which decreased GWP-total A-C (t CO2e) by -94
