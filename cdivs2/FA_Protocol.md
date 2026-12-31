# False-alarm study of the validators on clean samples (protocol v1.0, binding once tagged)

Status: written 2026-12-31 before any run. Binding from the git tag fa-binding. Results are reported
whatever they are. No rule below changes after the tag.

## 1. Purpose
In the CDIVS 2.0 evaluation the correct pipeline was sampled 8 times (K00 with three seeds and K19, on two
files), and one of those 8 observations decided the primary endpoint. This study estimates the false-alarm
rate of every validator on many more clean samples of the same two files. It is descriptive and does not
re-open the CDIVS 2.0 endpoint (not met).

## 2. Data and runs
- Files: Tue-20-02 and Wed-21-02, as in CDIVS 2.0. No new data.
- Configuration: K00 (the correct pipeline) with sample seeds 45 to 64 (20 per file), plus seed 42 as a
  reproduction check; 20,000-row stratified samples; models M1, M2 and M3.
- Code: harness2.py, faults2.py, loader2.py, models2.py and analyze2.py unchanged (hashes in
  FREEZE_HASHES_V2.txt). The runs use the same arguments as the CDIVS 2.0 runs (--m1-threshold-pct 10,
  default 20,000 rows). Command: section 7.

## 3. Reproduction check (stops the study)
For every file and model, the seed-42 output of this study must equal the archived CDIVS 2.0 output
(verdict, PVS and validator inputs). If any differs, the arguments differ from the archived run, the
analysis prints STOP and no result is read.

## 4. Flags
Exactly the definitions of analyze2.flags with header_profiles_v2.json: CDIVS, CDIVS without G3 and G4
(CDIVS-noG), Range (R), Range-aligned, R+CDIVS, R+CDIVS-noG, Drift (D) and Contract (S2). A clean sample is
a false alarm for a validator if it flags it.

## 5. Outcomes (all descriptive)
For each model: clean samples flagged out of 40 (20 seeds, 2 files) by each validator, with a Wilson 95%
interval and counts per file; the number of samples flagged by R+CDIVS and not by R (the quantity that
decided the CDIVS 2.0 endpoint) with its interval; and, per file, how often check G3 fires, how often the
attack recall at the deployed threshold is below 0.01 (a label-based collapse), and how often both occur.

## 6. Expectations stated before running (not endpoints)
They come from CDIVS 2.0 and the threshold tests, and may be wrong.
- R, Range-aligned, CDIVS-noG and R+CDIVS-noG flag 0 of 40 for every model; D flags 40 of 40.
- CDIVS false alarms occur only on samples where G3 fires, and G3 fires when the label-based recall at the
  deployed threshold has collapsed: for M3 on both files and for M2 on Wed-21-02, not for M1 and not for M2
  on Tue-20-02. Whether a G3 alert becomes a flag also depends on G4 (a G3 alert alone lowers the PVS by
  0.06 and leaves it in the SAFE tier).

## 7. Procedure
From cdivs2/code, once per file (Tue-20-02 file with --out ../fa_tue20, Wed-21-02 with --out ../fa_wed21):
python3 harness2.py --csv FILE --out DIR --m1-threshold-pct 10 --faults K00 --k00-seeds 42 $(seq 45 64)
then python3 analyze_fa.py with both runs, both archived run directories (run_tue20, run_wed21) and
../header_profiles_v2.json. Run once; no reruns and no change after results. If a run fails for a
machinery reason, the error and any fix are disclosed and no rule above changes. Commit the outputs with
tag fa-results.

## 8. Limits
The 20 seeds per file are draws from the same file, not independent days, so the intervals describe
sampling variability within these two files and not generalisation. One dataset pair. Great Expectations
and TFDV are not included (their frames are not exported for these samples). G3 and G4 depend on the
models, so false-alarm rates are model-specific.
