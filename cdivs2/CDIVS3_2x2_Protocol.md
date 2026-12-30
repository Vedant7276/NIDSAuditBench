# Threshold-intervention test of check G (2x2) - pre-registration protocol

Version: v1.0, 2026-12-30. Binding from the commit tagged `twoby2-binding`. Nothing in this document may
be run on the evaluation file until it has been hashed, tagged and deposited on Zenodo.

## 1. Status and motivation

This is a follow-up study. It does not change, replace or reinterpret the primary endpoint of the
CDIVS 2.0 evaluation (Zenodo 10.5281/zenodo.25724728, results 10.5281/zenodo.25741177), which was
NOT MET.

The hypothesis below was formed AFTER seeing those results. In them, check G3 (prediction collapse)
fired on all 8 M2 and M3 correct-pipeline controls on Wed-21-02 and on M3 on Tue-20-02, although the
correct-pipeline ROC-AUC of those models was 0.87 to 0.995. The interpretation offered in the
manuscript (G3 reports that the decision threshold does not transfer under domain shift, not an input
defect) was supported by the outputs but never tested by intervention. This protocol tests it
prospectively.

## 2. Hypothesis

H1. On a correct pipeline, check G3 fires when the model's decision threshold fails on the evaluated
domain (labelled attack recall at that threshold is near zero), and not when the threshold works
(recall at least 0.50). Changing only the decision threshold, with models and inputs unchanged, removes
the G3 alert. P1 tests both directions.

H2. The input-integrity score without check G (PVS-noG) does not depend on the decision threshold.

## 3. Design

Factors, fully crossed, for each model and replication:

- Threshold: T0 (frozen, the deployed value: M1 10, M2 61, M3 43 percent) or T1 (recalibrated, Section 5).
- Input: K00 (correct pipeline) or K04 (20 random features absent, fault seed of replication 0 of
  the CDIVS 2.0 protocol, NSEED + 4 with NSEED = 20260; the script asserts the seed recorded in the run
  equals 20264).

Models: M2 and M3 are the primary models. M1 is a negative control (G3 did not fire on it in the
CDIVS 2.0 evaluation) and is reported descriptively. File: Wed-21-02-2018 (primary). Optional,
descriptive only, run only if time allows: M3 on Tue-20-02-2018 by the same procedure.

Replications: three (r = 1, 2, 3).

## 4. Data and split

For replication r, one stratified sample of 40,000 rows (20,000 attack, 20,000 benign) is drawn from
the evaluation file with seed 7000 + r, by the frozen loader (`loader2.load_sample`, as in the harness).
The sample is split by a permutation seeded with 7000 + r, within each class, into a calibration half
and an evaluation half of 20,000 rows each (10,000 attack, 10,000 benign). The two halves are disjoint
by construction; the script asserts that the intersection of the row positions is empty and that each
half has exactly 10,000 attack rows. The evaluation half is used for every reported cell. The
calibration half is used only to compute T1.

## 5. Recalibrated threshold T1

For each model and replication: run the correct pipeline (K00) on the calibration half, obtain the
attack probabilities exactly as `evaluate()` in the harness does (positional input; scaler for M2),
and compute the ROC curve of the attack class against the calibration labels
(`sklearn.metrics.roc_curve`, all points kept). T1 is the candidate threshold that maximises balanced
accuracy (Youden's J = true-positive rate minus false-positive rate; the calibration half is balanced
by construction, 50/50); ties go to the highest threshold. The rule was changed from F1 of the attack
class to balanced accuracy before any run on the evaluation file, after a dry run on a development file
showed that F1 can select a threshold at the very bottom of the probability range. T1 is expressed in percent so that it enters
`S.thr[model]`, which is the value used by check G3 (through `schema_for`) and by the labelled
evaluation. No other quantity is changed. T1 uses labels; it is an intervention for diagnosis and not
a proposed deployment method.

## 6. Definitions fixed in advance

- Health, from labels, never from check G: attack recall at the threshold in force, on the evaluation
  half, K00. Healthy: recall >= 0.50. Collapsed: recall < 0.01. Otherwise intermediate (reported, not
  used in the endpoint).
- Eligibility: K00 ROC-AUC on the evaluation half >= 0.70 (probabilities do not depend on the
  threshold, so this is the same at T0 and T1). A model-replication below it is reported and excluded
  from P1.
- Manipulation check: T0 gives Collapsed and T1 gives Healthy for that model-replication. If not, the
  intervention did not work there; it is reported and excluded from P1.
- G3 fired: the serialised result of the run contains the code G3_PREDICTION_COLLAPSE (the test that
  `removed_pvs` of `analyze2.py` uses). G4 fired: G4_PROBABILITY_COLLAPSE. G2 fired:
  G2_FEATURE_VARIANCE_COLLAPSE. Results are serialised and reloaded as in the harness ledger (JSON, with
  the `file` field set) before these tests and before `removed_pvs` is applied.
- Integrity alert: the CDIVS-noG flag of `analyze2.py`, that is `not removed_pvs(r)[0].startswith("SAFE")`
  (the verdict with the G3 and G4 penalties removed, including the zero-fill override). The function
  `removed_pvs` is imported from the frozen `analyze2.py`, not reimplemented. PVS-noG is the second value
  it returns.
- Check G reads the first 5,000 rows of the evaluated frame (`head(min(5000, n))` in the auditor code), as in
  the CDIVS 2.0 evaluation; the evaluation half is a fixed set of rows in a fixed order.

## 7. Predictions

P1 (primary). For M2 and M3, in every eligible replication that passes the manipulation check: on K00,
G3 fires at T0 and does not fire at T1. The endpoint is MET if this holds in all eligible
model-replications, and NOT MET otherwise. If fewer than 4 of the 6 model-replications are eligible
and pass the manipulation check, the result is INCONCLUSIVE and is reported as such.

P2 (secondary, descriptive). On K04, the integrity alert is raised at T0 and at T1 (it does not depend
on the threshold), for M2 and M3.

P3 (secondary, descriptive). M1: G3 does not fire on K00 at T0, and does not fire at T1.

Invariance check (implementation test, not a prediction): for every model, replication and input, PVS-noG at T0
differs from PVS-noG at T1 by at most 2e-4 (the auditor rounds check scores to four decimals) and the
integrity alert is identical. A violation is reported and the analysis is not interpreted.

Falsification. P1 is rejected if G3 still fires at T1 where recall is Healthy, or does not fire at T0
where recall is Collapsed. Either result is reported as it is.

## 8. What is reported

For every model, replication, input and threshold (no exclusions after the fact, no reruns): G3 fired,
G4 fired, G2 fired, attack recall, ROC-AUC, dominant class rate, PVS, PVS-noG, tier, T0, T1. G4 is
independent of the threshold by construction (it uses the standard deviation of the attack
probability), so it may still fire at T1; this is reported and is not part of P1.

## 9. Limitations stated in advance

One file pair (Wed-21-02 primary), three models, one corruption fault. K04 removes features and
therefore also changes the model outputs, so on K04 a health alert and an integrity alert can overlap;
they are reported separately. The three replications are repeated draws from the same file, so they
measure sampling variability, not external validity. The result concerns check G and these models; it
does not show that the auditor generalises.

## 10. Implementation and freeze

New script `cdivs2/code/run_2x2.py` (sub-commands `run` and `analyze`; it asserts that the halves are disjoint,
that labels and probabilities are row-aligned, that K04 uses seed 20264, and it refuses to run on a
non-development file before `FREEZE_HASHES_2X2.txt` exists). Frozen files (`harness2.py`, `faults2.py`, `loader2.py`,
`models2.py`, `analyze2.py`, the auditor, models, manifests) are imported unchanged, and their hashes
from `FREEZE_HASHES_V2.txt` are verified before the run. The new script and this protocol are
hashed into `FREEZE_HASHES_2X2.txt`, committed, tagged `twoby2-binding`, and deposited on Zenodo before
any result is produced. The run happens once. Outputs are archived under `cdivs2/twoby2/`.

## 11. Development before the freeze (disclosed)

The script was developed and dry-run only on the development file Wednesday-14-02-2018, with M2 and
replication 1. No run was made on Wed-21-02-2018 or Tue-20-02-2018 with this script. The recalibration
rule was changed once, from the F1 score of the attack class to balanced accuracy (Section 5), after the
first dry run showed a threshold of 0.0001 percent. The dry-run outputs are not evidence for the
hypothesis and are not reported as results.
