# Held-out evaluation log (append-only)

Binding commit: tag heldout-v1-binding (e9cc20a).

## Stage 1: baseline-only runs (H00, auditor v1, sampling seed 42)

Command: bash code/run_heldout.sh baseline (Fri-02-03, Thu-01-03).
Reserve file Wed-28-02 was run once with the same arguments
(run_benchmark with --fault-dir ~/nids_heldout_h00cfg --partitions heldout_h00
--max-rows 20000 --sample-seed 42), because rule 4.2 names it as the reserve.

  File         Baseline ROC-AUC  H00 verdict (PVS)   Baseline outcome flag
  Fri-02-03    0.5470            SAFE (0.8252)       C4
  Thu-01-03    0.5795            SAFE (0.8640)       C4
  Wed-28-02    0.4869            SAFE (0.8639)       C4

Decision under rule 4.2: all three files are boundary cases. The outcome
endpoint is excluded for all three; the design endpoint is kept. No other
file is substituted. The full stage runs on the two primary files only
(protocol section 8, step 4); Wed-28-02 is reported as a baseline only.
Logged: 2026-12-25T11:17:28Z

## Stage 2: full run (auditor v1 and v2; files Fri-02-03 and Thu-01-03; seeds 42, 43, 44)
Command: bash code/run_heldout.sh full. 12 runs completed, no run errors.
Outputs: results_heldout/. Analysis: code/analyze_heldout.py (results_v1.txt, results_v2.txt).
Logged: 2026-12-25T11:23:50Z
