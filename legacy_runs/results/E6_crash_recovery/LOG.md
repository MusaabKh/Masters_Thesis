# P-5 Recovery: log and result

**Status:** done, from the app. Log with time stamps: `log.txt`, `events.jsonl`.

**Question.** If the app crashes in the middle of a write to the Madaster sandbox, does it notice
on restart, and does its restore bring every element and every indicator back to the baseline?

## What was done

1. **Clean start (in the app).** *Restore baseline* (the sandbox was still in a P-10 run's
   state), then *Verify baseline (full diff)*: "identical to the snapshot".
2. **Run (in the app, Live tab).** One run that writes many elements: concrete →
   recycled concrete (relink), concrete volume × 1.2, CLT lifespan 80.
3. **Crash.** `kill_app_midwrite.py` watched the change log (`runs/madaster/journal.jsonl`)
   and, as soon as the run's write entry was open, killed the app's whole process tree hard
   (`taskkill /F /T`: the Streamlit server, its Playwright drivers and the app's own Chrome).
   Killed **1 s after the write began**: entry `7aa90191c605`, op apply, 575 elements; the change
   log ends with that entry's "begin" and no "done".
4. **Restart (in the app).** The app was started again and Madaster started on its page. The
   crash had also ended the app's Chrome session, so the user logged in again.
5. **What the restarted app reported** (sidebar, screenshot in the session): "State: modified
   (575 element(s)/layer(s) changed since the last restore)"; "Madaster: dirty=True ·
   processing=False · open journal entries: 1"; on the Live tab, "Product swaps · 1 changed"
   (the concrete relink had reached the platform before the kill).
6. **Recovery (in the app).** *Restore baseline* → "State: at baseline", dirty=False (recalculated),
   "Last restore: OK", no open journal entries. *Verify baseline (full diff)* → "identical to the
   snapshot".
7. **Indicators (read only, second channel).** The 11 indicators of the baseline manifest
   against the recalculated sandbox (`check_indicators.py`): **11 compared, 0 mismatching**
   (e.g. A1–A3 1,782.481 t, B1–B5 7,142.641 t, D −3,108.520 t, MCI 51.202 %).

## Result

The app recognised the interrupted write after the crash (the 575 touched elements, one open
write, stale results), and its own restore returned every element to the snapshot and every
recorded indicator to the baseline. The change log did what a write-ahead log is for: the write
that never finished still identified exactly which elements to check.

## Findings for the write-up

- **Appendix A.4 overstates one point.** It says that at opening "a fingerprint of the sandbox
  is compared with the baseline, and runs are refused until an unknown state has been
  restored". In the code, opening compares the elements the change log names (not a
  fingerprint of the whole sandbox) and marks the state unknown; the next run's reset restores
  touched elements outside the inputs and then writes every input element to its absolute
  target, which repairs the input elements instead of refusing the run. The outcome is correct
  either way, but the sentence should describe it as "restored, or overwritten with absolute
  targets, before any result is read". This path (a run directly after a crash, without
  *Restore baseline*) was not tested here.
- **A crash ends the browser's Madaster login** (session cookies), so recovery needs a new login.

## Limits

- One crash, at the first write of a run; a crash during a restore was not tested.
- The kill came 1 s after the write began; whether the platform had finished that request is
  not known from the client side (the "1 changed" product swap shows at least part of it had).
