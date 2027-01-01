# Screening of fresh files for a second M2 test (protocol v1.0, binding once tagged)

Status: written 2027-01-01 before any run. Binding from the git tag screen-binding. Results are reported
whatever they are. No rule below changes after the tag.

## 1. Purpose
The threshold test of check G tested M2 on one file (Wed-21-02, M2 eligible and collapsed). The Tue-20-02
replication could not include M2 (ROC-AUC 0.57). This screen looks for a second file where M2 can be tested.
It uses labels only; no auditor verdict or PVS enters the decision.

## 2. Files and runs
Five CSE-CIC-IDS2018 day files not used in any earlier study: Thursday-22-02, Friday-23-02, Wednesday-28-02,
Thursday-01-03 and Friday-02-03. Wed-14-02, Thu-15-02 and Fri-16-02 are development files; Tue-20-02 and
Wed-21-02 were used in CDIVS 2.0. One run per file of the frozen harness2.py with the CDIVS 2.0 arguments:
K00, sample seed 42, 20,000 rows, --m1-threshold-pct 10 (command in section 5). Code unchanged.

## 3. Rule
For M2 on the correct pipeline: eligible means perf.roc_auc >= 0.70; collapsed means perf.attack_recall < 0.01
at the deployed threshold (61 percent). A file qualifies if M2 is eligible and collapsed. The same quantities
are printed for M1 and M3 for information only.

## 4. Decision
The qualifying files, taken in calendar order and at most two, become the files of a second-file replication
of the threshold test for M2 (a separate protocol, written and tagged before that run). If no file
qualifies, the paper states that M2 could be tested on one file only. A file is not chosen by any other
criterion, and the screen is not repeated with other seeds.

## 5. Procedure
From cdivs2/code, once per file, output to ../screen_<name>:
python3 harness2.py --csv FILE --out DIR --m1-threshold-pct 10 --faults K00 --k00-seeds 42
then python3 screen_m2.py. Run once; no reruns. Commit outputs with tag screen-results.

## 6. Limits
One sample of 20,000 rows per file. Recall and AUC are sample estimates. The screen selects files on
the model's behaviour, which is a property of the files and the models and does not involve CDIVS.
