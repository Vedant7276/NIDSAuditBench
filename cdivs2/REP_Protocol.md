# Replication of the threshold-intervention test on Tue-20-02 (protocol v1.0, binding once tagged)

Status: written 2026-12-31 before any run of this replication. Binding from the git tag
twoby2-rep-binding. Results are reported whatever they are. No rule below changes after the tag.

## 1. Purpose
Repeat the primary test (P1) of the threshold-intervention protocol CDIVS3_2x2_Protocol v1.0 (Zenodo DOI
10.5281/zenodo.25777398, commit 309253e, tag twoby2-binding) on a second file, with new samples. The first
test was on Wed-21-02 only.

## 2. Design
Identical to the first test except: file Tue-20-02 (Thuesday-20-02-2018_TrafficForML_CICFlowMeter.csv);
replications 4, 5 and 6 (sample and split seeds 7004, 7005, 7006); models M2, M3 and M1; output directory
cdivs2/twoby2_rep_tue20. The script cdivs2/code/run_2x2.py is used unchanged (frozen, first 2x2 hashes in
FREEZE_HASHES_2X2.txt). Each replication: a 40,000-row stratified sample (20,000 attack, 20,000 benign)
split into disjoint calibration and evaluation halves; T1 is the threshold that maximises balanced accuracy on
the calibration half; the input factor is K00 against K04 (20 absent features); health is defined from labels:
attack recall at the threshold in force, collapsed below 0.01 and healthy from 0.50; eligible means ROC-AUC
of at least 0.70 on the evaluation half; the manipulation check is collapsed at the deployed threshold and
healthy at T1.

## 3. Why this file
Tue-20-02 was chosen from label-based quantities of the archived CDIVS 2.0 run on the correct pipeline
(K00, sample seed 42), not from check G: M3 recall 0.0007 and ROC-AUC 0.926 (collapsed, ranks well);
M2 recall 0.4496 and ROC-AUC 0.574; M1 recall 0.936 and ROC-AUC 0.976. Tue-20-02 was already used in the
CDIVS 2.0 evaluation; the samples here are new draws (new seeds), not new traffic.

## 4. Primary endpoint (P1-rep) and decision rule
Among the model-replications that are eligible and pass the manipulation check, check G3 fires on the correct
pipeline at the deployed threshold and does not fire at T1 in every one of them. The replication is
informative only if at least 3 model-replications are included. MET if all included model-replications show
the pattern; NOT MET if any included one does not; INCONCLUSIVE if fewer than 3 are included. The decision is
read from the printed per-model-replication lines of "run_2x2.py analyze". The verdict label printed by that
command uses a threshold of 4 included model-replications, set for the six of the first test, and is not
used. P2 (the K04 integrity alert at both thresholds) and P3 (M1, G3 at both thresholds) are descriptive, as
before, as is the PVS invariance check.

## 5. Expectations stated before running (not endpoints)
They come from the archived label-based quantities of section 3 and not from the archived check-G outputs.
- M3 is eligible and passes the manipulation check in 3 of 3 replications; M2 is ineligible (AUC about 0.57)
  and M1 does not pass the manipulation check (healthy at the deployed threshold).
- Hence at most 3 model-replications can be included (M3 only), and the result concerns one model.

## 6. Limits
One file and, in effect, one model; the three replications are samples from the same file, so they measure
sampling variability and not generalisation. A MET result would show that the effect is not specific to
Wed-21-02 for M3; it would not show it for M2 or for other pipelines. M2 cannot be tested on this file.

## 7. Procedure
Run once: python3 run_2x2.py run --csv <Tue-20-02 file> --out ../twoby2_rep_tue20 --reps 4 5 6
--models M2 M3 M1, then python3 run_2x2.py analyze --out ../twoby2_rep_tue20. No reruns and no change
after results. Commit outputs with tag twoby2-rep-results. If the run fails for a machinery reason, the error
and any fix are disclosed; no rule above changes.
