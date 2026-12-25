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

## Run 1 problem and fix (protocol 7.2)
Run 1 (stage 2) completed, but H04 and H05 failed on all four file/version
combinations with: "Invalid value 'inf' for dtype 'int64'". Cause: Inf
injection assigns np.inf into integer columns (fault_injector.py, step 6).
Development configs were unaffected because their NaN step converts the
columns to float first. Run 1 outputs are kept unchanged in results_heldout/.
Fix: cast each numeric column to float before assigning Inf. No auditor file
is changed. The injector hash in FREEZE_HASHES.txt is therefore superseded;
the new hash is recorded below. Run 2 repeats the full stage; both runs are
reported.

## Run 1 problem and fix (protocol 7.2)
Run 1 (stage 2) completed, but H04 and H05 failed on all four file/version
combinations with: "Invalid value 'inf' for dtype 'int64'". Cause: Inf
injection assigns np.inf into integer columns (fault_injector.py, step 6).
Development configs were unaffected because their NaN step converts the
columns to float first. Run 1 outputs are kept unchanged in results_heldout/.
Fix: cast each numeric column to float before assigning Inf. No auditor file
is changed. The injector hash in FREEZE_HASHES.txt is therefore superseded;
the new hash is recorded below. Run 2 repeats the full stage; both runs are
reported.
Fix applied (Inf-injection integer cast). fault_injector.py sha256 after fix:
13952cc8ac8967aab67ffea7158f1f0f7b08f40f48b3fb04e7f4c3595e5a7948
Regression check: development Wed-14 rerun, 24 faults compared on verdict,
PVS and zero-fill, 0 differences. The auditor files (v1, v2) are unchanged.
Logged: 2026-12-25T11:27:27Z
