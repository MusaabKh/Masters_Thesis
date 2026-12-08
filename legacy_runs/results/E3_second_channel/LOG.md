# P-10 Automation fidelity: log and result (browser simulators)

**Status:** done for all four simulators (40 runs, 40 agree). Madaster section below.

**Question.** Do the app's run records match what the simulator actually did? This checks the
automation only, not whether the simulators are right.

## What was done

1. **Sample** (`sample.py` → `sample.json`): 10 accepted runs per simulator, all made from the app
   (the checks-on studies of P-1, which reproduce the thesis's studies): every run of each
   breakdown plus sweep and grid points. For En-ROADS, 7 of the 10 records are cache hits; the
   check then covers the run that was executed (`executed_run`), all with model v26.11.
2. **Second channel**: each run re-established in a fresh browser through a path that shares no
   code with the framework's adapter, then compared with the run record:

| Simulator | Inputs set through | Outputs read from | Script |
|---|---|---|---|
| NetLogo | the model's Command Center: `set <slider> <value>` for every input, then `random-seed <seed> setup repeat 500 [ go ]` | NetLogo itself: `print (word ticks count greedy-cows count cooperative-cows)` in the Command Center output | `check_netlogo.py` |
| En-ROADS | the page's own scenario link `scenario.html?v=26.11.0&p<id>=<value>` (ids read from the page's slider elements), loaded in a fresh browser | the page's own slider state (`#basic<id>`) to confirm every input, and its headline temperature (°C, °F) once stable for 2 s | `check_enroads.py` |
| Traffic | the page's own sliders (value + `input` event, as a drag), only where the page's value differs from the request, read back from the slider labels; road objects through the page's `trafficObjs` | the page's own **Download** button (started right after the seeded restart, finished after the window), and the flow computed here from its detector files: mean of the 20-s intervals ending in (40, 100] s per detector, then across detectors | `check_traffic.py` |

Screenshots of every re-established run are in `screenshots/<simulator>/`; the traffic detector
files in `traffic_downloads/`.

## Result

| Simulator | Runs | Agree | Compared |
|---|---|---|---|
| NetLogo | 10 | **10** | ticks, greedy cows, cooperative cows: identical |
| En-ROADS | 10 | **10** | every input taken by the page; °C and °F identical |
| Traffic | 10 | **10** | flow (veh/h) from the simulator's own detector files identical to the record |
| Total | 30 | **30** | |

In all 30 runs the record states exactly what the simulator produced for the recorded inputs,
seed and run length, read through a channel independent of the adapter. Deviations: none.

## What went wrong in the second channel on the way (and what it shows)

The traffic check needed three attempts; every failure was in the check script, not in the
records, and each is a trap the framework's adapter avoids:

1. **Playback**: the page's restart already starts the simulation, so a "play" click paused it.
2. **Units**: the truck-fraction slider is in percent; setting it to the schema's 0.1 gave 0 %
   trucks instead of 10 %. All ten flows came out different (e.g. 4,605 instead of 3,870 veh/h).
3. **Slider step**: the lane-bias slider moves in steps of 0.1 and cannot show the page's own
   default of 0.05; setting it through the slider silently changed the model to 0.1.

After the fix (set a slider only where the page's own value differs from the request, in the
slider's unit), all ten agree exactly. These are the errors a person using the sliders by hand
(P-6) would make without noticing; the adapter avoids them because it writes the model's values
in the model's units and reads back what the model uses.

## Limits

- One seed per run (the seed of the app run); deterministic for a given seed.
- En-ROADS output is read from the same headline element the adapter reads; independence is in
  the input path (link instead of keyboard) and in the confirmation of every input through the
  page's own state. The screenshots show the same values.
- Traffic road objects are placed through the page's own `trafficObjs` (no non-drag alternative);
  the seed follows the convention the framework records (seedrandom with the run's seed, inflow
  phase 1, restart).

## Madaster (10 runs from the app, checked in Madaster's own web interface)

**What was done.** Ten single runs on the app's Live tab, each changing one input (or two in
run 10) to a value never run before, so none came from the cache. They cover all five Madaster
actions. After each run, before anything else changed the sandbox, `check_madaster_ui.py` opened
the sandbox in **Madaster's web interface** in a second, separately logged-in Chrome (not the
app's) and read: the Environmental page (EN 15978 A2, GWP-total, A–C), whose lifecycle chart
labels each module in kg CO₂e to two decimals; the A–C headline; the Circularity page (MCI;
detachability); the Performance page (mass). The chart is drawn on a canvas, so its four labels
were read from a saved crop of the chart, as a person reads them (`record_chart.py`,
`read_chart.json`); everything else from the page text. All pages are saved in
`screenshots/madaster/`.

| # | Change (app) | Action | Run | A1–A3, A4–A5, B1–B5, C1–C4 (kg, chart) | MCI, detachability, mass, A–C (page) |
|---|---|---|---|---|---|
| 1 | EPS → cellulose fibre | relink | 38a7a5ac49f6 | 4/4 identical | agree |
| 2 | Carpet → linoleum | relink | 57e348149b52 | 4/4 identical | agree |
| 3 | Gravel → reused | relink | bd8078c5c6f5 | 4/4 identical | agree (MCI 55.7) |
| 4 | Window area × 1.2 | scale | 5e05fce6516e | 4/4 identical | agree (detachability 58.14 vs 58.11) |
| 5 | CLT volume × 0.9 | scale | 426a85ff8d56 | 4/4 identical | agree |
| 6 | CLT lifespan 80 a | edit | 0c47b86f18a3 | 4/4 identical (B1–B5 −151.92 t) | agree |
| 7 | EPS lifespan 60 a | edit | bbf57fa20b1f | 4/4 identical (= baseline, see below) | agree |
| 8 | Window reuse share 50 % | edit | 38af8b0f512a | 4/4 identical | agree |
| 9 | Window detachability glued/closed | edit pattern | 80a2b994bdd1 | 4/4 identical | agree (detachability 52.09 vs 52.07) |
| 10 | Solar tubes left out + carpet area × 1.1 | exclude + scale | 74d125c0597a | 4/4 identical | agree (MCI 52.8) |

**Result: 10 of 10 runs agree.** All 40 module values read from Madaster's chart equal the run
records to the displayed 0.01 kg; MCI, detachability, mass and the A–C total agree to the
page's rounding. Each record's changed inputs are exactly the one (or two) set in the app.

Two runs illustrate the platform's own logic: run 6's B1–B5 step (−151.92 t) is the CLT
replacement step of the running question, now seen on Madaster's page; run 7 leaves B1–B5
unchanged, because EPS is replaced once in 80 years at both 40 and 60 years (⌈80/L⌉ − 1 = 1).
For run 7 the web check therefore cannot show that the write landed; the run's read-back (60)
and the change log (44 elements edited) do.

**Errors in the second channel on the way.** (1) The Circularity page shows the benchmark
building "test" next to the sandbox; the first reader took "test: 57.6 %" for the sandbox's
detachability. Run 4 (detachability 58.11) exposed it; the reader now takes the sandbox's value
(benchmark ± the stated difference), run 4 was re-read, and runs 1–3 were re-read from their saved
screenshots (`reread_cards.json`; all agree). (2) The keep-alive Chrome's Madaster login expired
twice (session cookies); the user logged in again, the sandbox state was unaffected.

**Limits.** Madaster's web interface rounds the headline values (A–C 3–4 significant figures,
MCI and detachability 0.1 %); the four module values are exact to 0.01 kg. The independence lies
in the output path (the platform's own web pages, rendered by its frontend, instead of the API
calls the adapter makes); the platform computes both.
