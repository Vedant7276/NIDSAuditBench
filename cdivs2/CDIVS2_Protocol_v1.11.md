# CDIVS 2.0 evaluation protocol (DRAFT v1.11, not binding)

Status: draft for author review. No fresh evaluation has been run. It becomes
binding only when the author approves it, the hashes of Section 8 are committed
and the tag `cdivs2-binding` is created, before any fresh file is read.

Earlier drafts are not overwritten (`CDIVS2_Protocol_v1.3_historical.md`,
`CDIVS2_Protocol_v1.4_historical.md`, `CDIVS2_Protocol_v1.5_historical.md`, `CDIVS2_Protocol_v1.6_historical.md`, `CDIVS2_Protocol_v1.7_historical.md`, `CDIVS2_Protocol_v1.8_historical.md`, `CDIVS2_Protocol_v1.9_historical.md`, `CDIVS2_Protocol_v1.10_historical.md`).
Changes from v1.10 (no change to the design, the primary endpoint, the fault list, the thresholds or the models; the author
approved v1.10's decisions on 2026-12-28 and asked for this version): the CICIDS2017 duplicate-overlap diagnostic is
recorded in the M2 and M3 specifications (an in-domain diagnostic, separate from the cross-domain primary endpoint), and
the freeze procedure of Section 8 is specified (`freeze_v2.py`, labels, header-profile file, analysis command).
Changes from v1.9 (wording and consistency only, after an external read; no change to the design, the primary endpoint,
the fault list, the thresholds or the code): the correct-pipeline baseline of Section 4 covers M3; the estimand and the
control denominator of the secondary replication are stated explicitly; M3's class order and attack-class index are
recorded; K14 and K15 are reported for M2 only; the replications are called fault-seed replications.
Changes from v1.8 (strengthening before the freeze; the primary endpoint, the fault list, the thresholds of M1 and M2
and the evaluation files are unchanged): (1) a third model, M3 (histogram gradient-boosted trees), is added as a
**secondary** model; the primary endpoint stays on M2. (2) Every fault configuration is generated with three fault
seeds (replications 0, 1, 2; seed = 20260 + n + 100 x replication); the primary endpoint uses replication 0 only and
the other two replications are a secondary descriptive replication. (3) K05's top-10 condition covers all three
models. (4) Tests T3 to T7 are extended to M3 and T5 to the replications. (5) The freeze records, per evaluation
file, the raw non-numeric count of the K00 sample with seed 42 (Section 8). Implemented in commit b9c0da7
(development build, not frozen, no fresh file read); 18 unit tests pass on the development files.
Changes from v1.7 (file eligibility amendment, written before binding after a label-count-only check; see
Section 4): the evaluation files are Tue-20-02 and Wed-21-02, because Thu-22-02 and Fri-23-02 cannot supply
10,000 attack flows; a memory-safe loader (Section 8, T9) is used for the 4 GB Tue-20-02 file.
Changes from v1.6 (implementation details of the frozen analysis written into the protocol, Section 6a; no change to
the design, the fault list, the thresholds or the primary rule).
Changes from v1.5 (settled items and a wording correction, no design change): M1's
single decision threshold is 10 percent, the value of the first benchmark's harness;
test T1 passed on the development file (M1 K00 equals the first benchmark's F00 on
Wed-14-02: macro-F1 0.9956, attack recall 0.9999, ROC-AUC 0.9961); T4 uses 1,000
rows of the CICIDS2017 reference test sample, not calibration rows; the evaluation
files were then Tue-20-02 and Thu-22-02 (superseded in v1.8; both on disk; the Tuesday file is named
`Thuesday-20-02-2018_TrafficForML_CICFlowMeter.csv` on disk, and the freeze records
that exact name). The development dry run of the harness (all 20 configurations,
both models, Wed-14-02 only) is a feasibility check and is not reported as evidence.
Changes from v1.4 (clarifications only; no design change): K05 is labelled a
model-aware targeted stress test and reported separately from K04; the header
profile is produced by the same code path as the harness; K06's draw is fully
specified; the bootstrap's negative units and the pairing of K18's two file
observations are defined; test T8 checks which input each check receives; the
unit tests are seven plus T8, not six.
Changes from v1.3 (design change, "Option A"): v1.3 described a new
order-preserving alignment with faults injected at the raw file. Reading the
first benchmark's code showed that it aligns with `apply_mapping` (manifest
order), injects faults into the aligned frame, selects the model input by name,
and gives Check B the unmodified raw file and Checks C to G the faulty aligned
frame. v1.4 keeps all of that and changes only what is needed to test positional
inference. It is a controlled extension of the first benchmark, not a repeat of
the v1.3 design. K06 changed (the header-clash fault cannot exist on an aligned
frame), R's schema rule is defined against a header profile, and Check G's
order-blindness and the model wrapper are specified.

## 1. Purpose and limits

The first benchmark left open: (a) order and scaling faults were operationally
neutral by construction of the harness; (b) a range check (R) detected more
design-invalid configurations than CDIVS, and "R or CDIVS" was exploratory;
(c) one model and one dataset pair. This protocol tests these with a second
model family (M2) on fresh files, with the combination rule fixed in advance, and adds a third model family (M3)
and three fault seeds per configuration as secondary, descriptive replications.

The authors have seen all development and held-out v1 results, so the fault
categories were chosen with knowledge of where each validator succeeded. This is
disclosed; the fault set is balanced by category and fixed before any fresh file
is read. The evaluation contains 15 validator-visible design-invalid
configurations, plus two M2-only pipeline faults (K14 and K15) outside the
validators' input contract. With two files it supports descriptive claims with
Wilson and cluster-bootstrap intervals. The intervals are not evidence of broad
generalisation, and no significance claims are made. CDIVS does not have to beat
R; the question is whether the combination adds something R alone does not.

## 2. Pipeline and models

**Differences from the first benchmark (the only ones).**
1. The model input is the faulty aligned frame passed **positionally**
   (`to_numpy`, column order as in the frame, names ignored), not selected by
   name. Order faults therefore change the model input.
2. A single decision threshold per model, stored in the manifest, is used by the
   harness, by outcome condition C4 and by check G3 (the first benchmark used 0.10
   in the harness and 0.70 in the manifest).
3. M2 has an external scaler stage; M1 has none, as before.
4. The fault set of Section 5 and the validators of Section 3.

**Stages.** (a) raw candidate file, loaded by `load_ids2018` (header stripped,
stray header rows dropped, stratified 10,000 + 10,000 sample, seed 42);
(b) aligned frame: `apply_mapping` of the first benchmark (rename through the
declared mapping, build the frame in manifest order, absent features zero-filled,
the `Fwd Header Length.1` repair, `to_numeric(errors="coerce")`), with the fault
of the configuration applied to it (K18 and K19 act on (a), all others on (b));
(c) the numeric aligned frame before NaN and Inf are replaced; (d) the same with
NaN and Inf replaced by 0; (e) for M2, (d) scaled by the scaler. The array of
stage (d) (M1) or (e) (M2) is passed to the model positionally. A unit test
asserts that it has 78 columns.

| Model | Description |
|---|---|
| M1 | existing Random Forest (SHA-256 f4debf92...a4ce161; full hash from `model_sha256.txt` entered at the freeze), no scaler in its contract |
| M2 | scikit-learn `MLPClassifier` with an external `StandardScaler` (carries the primary endpoint) |
| M3 | scikit-learn `HistGradientBoostingClassifier`, no scaler (secondary model) |

**Deployed-model wrapper.** The auditor and the harness read the model object:
`feature_importances_` (Check C and line 21 of `run_one_fault`),
`feature_names_in_` (Check A) and `predict_proba` (Check G and the harness). An
MLP has no `feature_importances_`, and the auditor then silently uses empty
importances (weighted risk 0, no top-10, no override). For M2 the harness
therefore passes a wrapper object that exposes these three members, taking the
importances from the manifest, and whose `predict_proba` applies the **manifest
scaler** then the MLP to an already cleaned array. The auditor's scoring code
is not changed. A unit test asserts that the wrapper's importances reach Check C
(non-empty top-10, weighted risk equal to the value computed from the manifest).

**M3 wrapper.** As for M2, without a scaler: the wrapper exposes `feature_importances_` (from the manifest),
`feature_names_in_`, `classes_` and `predict_proba`, which replaces NaN and Inf by 0 and casts to float32 (the
training input type). The model input is positional, as for M1 and M2.

**M2 specification.** Trained once (CICIDS2017 only), with the specification below,
before this version; no hyperparameter was changed afterwards.
- Data: the CICIDS2017 cleaning and 80/20 stratified split of the first
  benchmark (random_state 42; 2,058,112 training rows). From the training split,
  10% (stratified, seed 7) is the *calibration split* and is never used for
  fitting (205,812 rows); the other 90% is the *fitting split* (1,852,300 rows).
- Scaler: `StandardScaler` fitted on the fitting split only (in chunks of
  200,000 rows with `partial_fit`); scaled arrays are float32.
- Model: hidden layers (128, 64), relu, adam, learning_rate_init 1e-3,
  batch_size 256, max_iter 200, random_state 42, early_stopping True with
  validation_fraction 0.1 taken from the fitting split by scikit-learn,
  n_iter_no_change 10, default L2 alpha, no class weighting.
- Decision threshold: on the calibration split, the threshold in {0.01, ..., 0.99}
  that maximises the attack-class F1, ties to the lowest. Result: 0.61.
- Feature importances: permutation importance on a 20,000-row stratified
  subsample of the calibration split, ROC-AUC, 5 repeats, random_state 42,
  clipped at 0 in the manifest (3 negative values clipped; raw values kept).
- Recorded results: CICIDS2017 test split ROC-AUC 0.9998, attack F1 0.9912,
  attack recall 0.9883, benign recall 0.9988; `n_iter_` 37 of 200; no
  convergence warning. The scaler is fitted on the whole fitting split, which
  includes the rows scikit-learn later holds out for early stopping; this is not
  leakage from the calibration or test data.
- In-domain diagnostic (`dup_check.py`, commit 6b543ce): 15,434 of the 514,528 CICIDS2017 test rows (3.00%) have an exact
  feature-row match in the training partition (15,329 benign, 105 attack); 36,043 training rows and 3,007 test rows repeat
  other rows of their own partition. M2's test ROC-AUC is 0.9998 on all test rows and 0.9999 on the 499,094 rows without
  an exact match in training. Near-duplicates were not checked. This describes the in-domain metrics only and does not
  enter any endpoint.
- `classes_` order [0, 1] and the attack-class index 1 are in the manifest.
- Software: Python 3.14.3, numpy 2.4.6, pandas 3.0.5, scikit-learn 1.9.0,
  scipy 1.18.0, recorded again at the freeze. The model, scaler, manifest and
  training script are hashed at the freeze.

**M3 specification (secondary).** Trained once on CICIDS2017 only, with the specification below, before this
version; no hyperparameter was changed afterwards (`cdivs2/code/train_m3.py`, commit b9c0da7).
- Data, split, calibration split and threshold rule: identical to M2 (80/20 stratified split, random_state 42;
  10% of the training split, seed 7, as calibration split, never used for fitting; 1,852,300 fitting rows).
- Features: raw, unscaled, float32 (78 columns in the manifest order of the first benchmark).
- Model: `HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=31,
  early_stopping=True, validation_fraction=0.1, n_iter_no_change=10, random_state=42)`; default regularisation, no
  class weighting.
- Decision threshold: the value in {0.01, ..., 0.99} that maximises the attack-class F1 on the calibration split,
  ties to the lowest. Result: 0.43 (stored as 43 percent in the manifest).
- Classes: `classes_` is [0, 1] and the attack-class index is 1, both in the manifest; the training script and the
  wrapper assert `classes_ == [0, 1]` (run on every load), so a probability column cannot be read under the wrong class.
- Feature importances: permutation importance on a 20,000-row stratified subsample of the calibration split,
  ROC-AUC, 5 repeats, random_state 42, clipped at 0 (5 negative values clipped; raw values kept). Top-10:
  Min Packet Length, Destination Port, Flow Bytes/s, Bwd IAT Mean, Packet Length Std, Average Packet Size,
  Flow IAT Min, Init_Win_bytes_forward, Bwd Header Length, Down/Up Ratio.
- Recorded results: CICIDS2017 test split ROC-AUC 1.0000, attack F1 0.9970, attack recall 0.9983, benign recall
  0.9992; `n_iter_` 112 of 300; no warnings. On the development file Wed-14-02 its correct-pipeline ROC-AUC is
  0.988 (development dry run; not evidence).
- In-domain diagnostic (same check): M3's test ROC-AUC is 1.0000 on all test rows and on the 499,094 rows without an exact
  match in training.
- Software as for M2; the model, manifest and training script are hashed at the freeze.
M3 is secondary: no endpoint depends on it, and it is eligible for the outcome analysis on a file only if its K00
ROC-AUC there is at least 0.70 (as for M1 and M2).

## 3. Validators and the input each receives

| Validator | Rule | Input |
|---|---|---|
| CDIVS | auditor v2 code, weights `expert_v1`, tiers 0.80 / 0.50, zero-fill override, exactly as in the manuscript; flagged if not SAFE | exactly as in the first benchmark: Check A the model; Check B the raw file (stage a) and the mapping; Checks C to G the faulty aligned frame |
| CDIVS-noG | the same with the G3 and G4 penalties removed (`ablate_check_g.py`) | as CDIVS |
| R | schema rule against the header profile below, or more than 1% non-finite values in any feature, or more than 5% of a feature's values outside the CICIDS2017 training minimum and maximum | schema: the header of (a) after the declared mapping; values: the model-input columns at stage (c), **by position** |
| R-aligned | the first manuscript's specification (schema rule on the aligned frame, where it is nearly vacuous; range rules by name); for continuity | (b), (c) |
| **R+CDIVS (primary)** | flagged if R or CDIVS flags | as above |
| R+CDIVS-noG (secondary) | flagged if R or CDIVS-noG flags | as above |
| D, S2 | existing specifications; reported, no claim rests on them | (c) |

**R's range rule is positional.** Column j of the model input is checked against
the CICIDS2017 training minimum and maximum of manifest feature j, because the
pipeline contract is positional; a permuted frame therefore shows values under
the wrong positions. The reference statistics are the frozen
`manifests/reference_stats_cicids2017_train.npz`.

**R's schema rule and the header profile.** The post-mapping header of a correct
file is not identical to the model's feature list (on Wed-14-02 the non-feature
columns are Protocol, Timestamp and Label, and the model feature `Fwd Header
Length` is absent from the raw header). R's schema rule therefore compares the
post-mapping header of the candidate, as a multiset of names, with the **header
profile** recorded at the freeze: the post-mapping header of the correct file of
the same evaluation file (header only, no values, labels or results). It flags
the file if the multisets differ (an absent, duplicated, extra or unexpected
column). Row order and column order are ignored. The profile is computed once at
the freeze and not expanded afterwards. It is produced by the same code path as
the harness's own header: `load_ids2018` (whitespace stripping), then the renaming
and the `Fwd Header Length.1` repair of `apply_mapping`, before numeric
conversion and before the manifest-order frame is built; one function does this
for both the profile and the validator, and test T8 asserts that its output
equals the harness's header on the Wed-14-02 development file. A header profile is information that a
deployment can hold; CDIVS is not given it.

**Input contract and the checks.** CDIVS receives nothing about the preprocessing
applied at run time. Check G queries the model on up to 5,000 rows of the faulty
aligned frame; it selects the 78 features **by name** before querying, so it is
**order-blind by construction** (a permuted frame is restored to manifest order),
and for M2 the wrapper scales the cleaned array with the manifest scaler.
Consequently scaler omission (K14) and scaler refitting (K15) are not observable
by CDIVS or by any validator: they act after every validator's input. They are
*pipeline faults*, evaluated for their operational effect, expected to be
undetected by all validators, and excluded from the primary endpoint and from any
detection claim.

**Non-numeric rule of R.** On the raw values of the expected feature columns of
(a) (read as strings), R flags the file if, after stripping whitespace, any
non-empty value fails numeric conversion; the tokens `inf`, `-inf`, `Infinity`
and `NaN` (any case) convert. No configuration of Section 5 injects text, so
this rule can fire only on a raw-stage fault.

**Score for R.** R is a rule, not a score; for AUROC its continuous score is
s_R = max( maximum over features of the non-finite fraction / 0.01, maximum over
features of the out-of-range fraction / 0.05 ), set to infinity if the schema
rule fires; R flags a file if and only if s_R > 1. The non-finite fraction of a
feature is computed over all rows; its out-of-range fraction over its finite
values only, and is 0 for a feature with no finite value (whose non-finite
fraction is then 1, so s_R exceeds 1). AUROC is reported for CDIVS (PVS),
CDIVS-noG (PVS without the G3 and G4 penalties) and R (s_R); no continuous score
is defined for the unions, so no AUROC is reported for them.

## 4. Evaluation files

The two evaluation files are the first two **eligible** files in the fixed priority
order **Tue-20-02, Thu-22-02, Fri-23-02, Wed-21-02**. A file is eligible if it can supply
at least 10,000 benign and 10,000 attack flows to the sampling rule below. Availability is checked
before the binding freeze and recorded, with the SHA-256 of each file and the
header profile of Section 3, in `FREEZE_HASHES_V2.txt`; no model result is
consulted. Wed-28-02 is excluded (reserve of the first held-out run). No fault
configuration has ever been run on any of these files; the Random Forest's
correct pipeline has been run on Wed-21-02 and Wed-28-02 only, which is disclosed.

**Eligibility check and amendment (written before binding).** A label-count-only check, run
before any model, auditor or fault was applied to these files, gave (rows; benign;
attack): Tue-20-02 7,948,748; 7,372,557; 576,191 (DDoS-LOIC-HTTP only); Thu-22-02
1,048,575; 1,048,213; 362 (Brute Force-Web 249, -XSS 79, SQL Injection 34); Fri-23-02
1,048,575; 1,048,009; 566 (Brute Force-Web 362, -XSS 151, SQL Injection 53); Wed-21-02
1,048,575; 360,833; 687,742 (DDOS-HOIC 686,012, DDoS-LOIC-UDP 1,730). The counts are in
`cdivs2/LABEL_COUNTS_PREFREEZE.txt`. Thu-22-02 and Fri-23-02 are ineligible: the sampling
rule would draw 362 and 566 attack flows, a 3.5% and 5.4% attack share, which breaks the
balanced-sample assumption of the design (Check G3 would fire on a correct pipeline whose
predictions are mostly benign, and outcome condition C4 is an absolute dominant-class rate
above 0.95). The evaluation files are therefore **Tue-20-02 and Wed-21-02**. Disclosures: both
are DDoS files (LOIC-HTTP; HOIC, with 1,730 LOIC-UDP flows), so the evaluation does not
cover other attack families; Wed-21-02 is a file on which the Random Forest's correct
pipeline has already been run (no fault ever); Tue-20-02 has 7.9 million rows and is read with
the memory-safe loader; the row counts 1,048,575 of three files equal 2^20 - 1, which suggests
spreadsheet truncation of those files (not verified). F1, precision and dominant-class rates
are measured on the balanced 10,000 + 10,000 sample and are not estimates of deployment
performance at the natural prevalence.

The correct pipeline of M1, M2 and M3 is run on all candidate files for a descriptive
baseline table. Outcome-endpoint eligibility is decided per model and per file by
the rule of v1 (correct-pipeline ROC-AUC at least 0.70); the design endpoint is
kept for every file. Sampling is unchanged: 10,000 benign and 10,000 attack
flows, seed 42, plus two extra correct-pipeline samples (seeds 43, 44). The
outcome endpoint may again be unusable.

## 5. Fault configurations (written before any run)

Each is generated by frozen, seeded code (`cdivs2/code/faults2.py`) acting on the
stage stated; feature subsets are drawn by the configuration's seed. Columns are
cast to float before any Inf or NaN is injected. Features for negation and log1p
are drawn from features whose training minimum is non-negative; K06 to K08 and
K11 draw from non-constant training features. "Absent" means zeroed on the
aligned frame, as in F02 and F11.

| ID | Mechanism | Stage | Category | Design label |
|---|---|---|---|---|
| K01 | five random column pairs swapped (names travel with the values) | b | order | I |
| K02 | column order reversed | b | order | I |
| K03 | last 20 columns moved to the front | b | order | I |
| K04 | 20 random features absent | b | structure | I |
| K05 | 35 random features absent, including at least one of the top-10 features of each model (**model-aware targeted stress test**) | b | structure | I |
| K06 | **value-duplication clash**: the values of feature j1 copied over feature j2 | b | value | I |
| K07 | ten features multiplied by 1e-3 | b | value | I |
| K08 | ten features multiplied by 1e3 | b | value | I |
| K09 | 5% of rows negated in ten non-negative features | b | value | I |
| K10 | ten non-negative features transformed by log1p | b | value | I |
| K11 | ten features clipped at their 90th percentile in the CICIDS2017 reference sample | b | value | I |
| K12 | 2% Inf in ten random columns | b | value | I |
| K13 | two same-range feature pairs; within each pair the values of the two columns are exchanged and the headers stay | b | semantic | I |
| K14 | scaler omitted: the array of stage (d) goes to the model | after d | scale (pipeline fault) | I for M2, V for M1; outside the validators' input |
| K15 | scaler refitted on the same 20,000-row evaluation sample (the rows that configuration is evaluated on) | after d | scale (pipeline fault) | I for M2, V for M1; outside the validators' input |
| K16 | K01 applied first, then K12 on columns drawn from the permuted frame | b | compound | I |
| K17 | K04 applied first, then K07 on features still present | b | compound | I |
| K18 | five unexpected extra columns (names Extra_1 to Extra_5) appended to the raw file before alignment; the alignment drops them | a | tolerated-extra-column challenge | V |
| K19 | rows shuffled before alignment | a | control | V |
| K00 | correct pipeline, three samples (seeds 42, 43, 44) | none | baseline | V |

**K05 is not a random missing-feature fault.** Its subset is chosen with knowledge of all three models' importance rankings so that the zero-fill hard override is exercised. It is disclosed as a targeted stress test and reported separately from K04 (random 20 absent features); it is never pooled with K04 in any statement about random missing features.

**K14 and K15 apply to M2 only** (M1 and M3 have no scaler stage); the harness also runs them for M1 and M3 as a
consistency record, and they are not reported for those models.

**K06 draw.** On the aligned frame produced by `apply_mapping` (K06 has no other step), the first draw of the configuration's generator is `choice(non-constant features, 2, replace=False)`; j1 is the first index and j2 the second; the values of j1 are copied over j2. Non-constant means training minimum below training maximum in the CICIDS2017 reference file.

**K06 is not the header-clash fault of v1.3.** A duplicated header cannot exist on
the aligned frame, whose names are unique; K06 tests a different mechanism (a
feature whose values are another feature's), classified as value corruption. The
change is recorded here.

Seeds and rules. The seed of configuration Kn in replication r (r = 0, 1, 2) is 20260 + n + 100 r for every random
draw (feature subsets, rows, pairs, the K19 shuffle, the K18 extra columns), independent across configurations and
replications. Replication 0 is the primary and is exactly the seed of v1.8; replications 1 and 2 are generated by
the same frozen code with the seeds shifted by 100 and 200 and are secondary. The evaluation sample (seed 42) and
the K00 samples (seeds 42, 43, 44) do not change across replications; K00, K14 and K15 have no fault draw and are run
once. K05 draws until the top-10 condition holds for all three models (first draw satisfying it, at most
1,000 draws). K13: the candidate pairs are pairs of non-constant features whose
99th percentiles in the CICIDS2017 reference sample differ by less than 10%
(relative to the larger) and whose training ranges overlap; two disjoint pairs
are drawn from them by the seed, and if fewer than two such pairs exist the
protocol is amended before the freeze. Counts per category are fixed: 3 order,
2 structure, 7 value, 1 semantic, 2 scale (design-invalid for M2 only), 2
compound, plus controls K00 and K19 and the challenge K18. K13 is expected to be
missed by every validator and measures the gap. K18 is design-valid because the
pipeline contract tolerates extra columns, but R's schema rule flags any header
that differs from the profile, so R is expected to flag it; this is reported as a
difference between the validator contract and the pipeline contract, not as a
false alarm of the primary endpoint. K19 and K00 leave the header and the model
input unchanged.

## 6. Endpoints and decision rules

Metrics: detection and false-alarm rates with Wilson 95% intervals; outcome
conditions C1 to C5 and X unchanged and applied identically to all three models, each
against that model's own correct-pipeline baseline on the same file, with C4 using
the model's manifest threshold. **Intervals.** Wilson 95% intervals are given for
every proportion (detection and false-alarm rates, per file and at configuration
level). The cluster bootstrap applies to quantities pooled over the two files: the
primary difference (detected by R+CDIVS minus detected by R) and the AUROC
values. The resampling unit is the configuration, which carries the results of
both files: the 15 design-invalid configurations are resampled with replacement
across the whole set (not within categories, whose sizes are 1 to 7), and the
negative units are resampled separately from the positive units. There are five
negative units: the three K00 samples (sample index s = seed 42, 43, 44, carrying
its observation on each file), K19 and K18 (each carrying its observation on each
file). A resampled unit contributes all its file observations together, so the
two files of one configuration are never separated; the five units are drawn with
replacement. 2,000 replicates, seed 0, 95% percentile intervals. Intervals describe
these configurations and files only. K18 is included in the design-endpoint AUROC
as a valid negative; the AUROC is reported both with and without K18, and K18's
own result is reported separately.

**Unit of analysis.** The configuration. A design-invalid configuration is
*detected* by a validator if the validator flags it on **both** evaluation files;
a configuration flagged on only one file counts as **not detected** and is
reported as such. File-level results are always reported separately. False alarms
are counted over **eight control observations**: six correct-pipeline samples
(K00, three per file) and K19 on both files. K19 is also reported at
configuration level (falsely flagged if flagged on either file). K18 is reported
separately, per validator and per file, outside the false alarms.

**Primary endpoint (one).** M2, design endpoint, over the 15 file-visible
design-invalid configurations (K01 to K13, K16, K17; K14 and K15 are excluded as
pipeline faults): the number detected by R+CDIVS exceeds the number detected by R
by at least 2, and CDIVS adds no false alarm beyond R's: R+CDIVS flags no control
observation (of the eight) that R does not already flag. Because the union can
only flag more than R, this is the same as requiring that CDIVS flag no control
observation that R leaves unflagged. Neither condition is relaxed after seeing
results. If the endpoint fails, the paper states that CDIVS adds nothing
measurable beyond a range check on these files and does not claim the union as a
contribution.

**Secondary fault-seed replication (descriptive; not part of the primary endpoint).** The models, the evaluation files
and the evaluation samples are fixed; only the random fault parameters (feature subsets, rows, pairs, shuffles) change.
The replications therefore measure sensitivity to fault-generation randomness, not independent generalisation across
datasets or independently trained models. For each model, the 15 design-invalid configurations are run with the three
fault seeds. Reported: per replication, the number detected on both files by
R, CDIVS and R+CDIVS; the mean over replications of (detected by R+CDIVS minus detected by R) per 15
configurations, with a 95% cluster-bootstrap interval. Estimand: for each configuration the detection indicator
difference (R+CDIVS minus R) is averaged over its three replications; the 15 configurations are resampled with
replacement, each carrying its three replications together (so the 45 runs are never treated as independent
configurations); the statistic is 15 times the mean of the resampled per-configuration averages; 2,000 replicates,
seed 1, 95% percentile interval;
and the number of control observations flagged by R+CDIVS but not by R, counted over
12 control observations per model: the three K00 samples on both files (6; K00 does not change across replications)
and K19 for the three fault seeds on both files (6). No threshold or pass criterion is attached to this analysis, and no replication
result can change the verdict of the primary endpoint. M1 and M3 results are reported on the same footing as M2 as
descriptive evidence about model dependence.

**Secondary, descriptive, reported by category** (order, structure, value,
semantic, scale, compound) and by model: detection and false alarms of every
validator; order faults on M1, M2 and M3, including whether they are outcome-invalid;
the outcome endpoint where eligible; CDIVS against CDIVS-noG and R+CDIVS against
R+CDIVS-noG; K14 and K15 for M2 only (operational effect only; undetected by
design; they are not scaler-fault experiments for M1 or M3). No direction is predicted for R on order faults: its range rule is
positional and sees values under the wrong positions, while Check G is
order-blind and Check E sees the permuted order.

## 6a. Implementation details of the frozen analysis (`analyze2.py`)

These details were fixed when the analysis script was written and tested on the
development file only (a dry run with both "files" set to the same development
run, which is not evidence). They are listed so that the freeze hashes a
specification, not only code.

- **Validator inputs stored per run** (by `harness2.py`): per-position non-finite
  and out-of-range counts (positional range rule of R), per-name finite and
  out-of-range counts and KS statistics against the 20,000-row CICIDS2017 training
  sample (by name, for R-aligned and D), the set of all-zero columns (S2), the
  post-mapping header of the raw file, and the raw non-numeric count.
- **R**: s_R as in Section 3; infinite if the post-mapping header multiset differs
  from the file's header profile or the raw non-numeric count is above zero;
  otherwise the maximum of (non-finite fraction / 0.01) and (out-of-range fraction /
  0.05) over positions. Flagged if s_R > 1.
- **R-aligned**: the aligned frame's names must be 78 and unique; any feature with
  more than 1% non-finite or more than 5% out-of-range values (finite values only,
  by name) flags the file.
- **D** (existing specification, reported only): R-aligned, or at least 10% of
  features (8 of 78) with a KS statistic above 0.30 against the training sample, by
  name. **S2** (post hoc in the first manuscript, reported only): the set of
  all-zero columns of the frame differs from that of the same model's K00 sample
  with seed 42 on the same file.
- **CDIVS-noG**: the stored PVS with the G3 and G4 penalties removed by the same
  arithmetic as `ablate_check_g.py` (degeneracy score raised by 0.40 for G3 and 0.30
  for G4; if the degeneracy score was at the floor, rebuilt from G1 and G2), with the
  zero-fill override unchanged. In the development dry run only M2's K14 and K17
  carried a G3 or G4 penalty.
- **Outcome analysis** (secondary, descriptive): per model and file, eligible if
  the K00 (seed 42) ROC-AUC is at least 0.70. Observations are the 15 validator-
  visible design-invalid configurations, K18, K19 and the K00 samples with seeds 43
  and 44. Conditions C1 to C5 as in the first benchmark (C1: macro-F1 change below
  -0.15; C2: attack-recall change below -0.20; C3: FNR change above 0.20; C4:
  dominant predicted-class rate above 0.95 at the model's threshold; C5: harness
  zero-fill above 30% with a top-10 feature emptied) against the same model's K00
  sample with seed 42 on the same file; X if inference raised an error (recorded,
  not fatal). K14 and K15 are outside this analysis. Detection and false-alarm
  counts are observation-level with Wilson intervals; no outcome result enters the
  primary endpoint.
- **Bootstrap**: as in Section 6. AUROC for CDIVS, CDIVS-noG and R uses the scores
  -PVS, -PVS(noG) and s_R; a negative unit contributes its observations on both
  files.
- **Replication analysis**: as in Section 6. Detection per replication uses the same flags as replication 0; a
  configuration is detected in a replication if the validator flags it on both files. The interval resamples the 15
  configurations with replacement (bootstrap seed = analysis seed + 1). Replication files are named
  `{model}_{configuration}_s{sample seed}_r{replication}.json`; replication 0 has no suffix.
- **Not computed**: any quantity not listed here is not part of the pre-registered
  analysis; additions after the freeze are labelled post hoc.

## 7. After the freeze

No change to the auditor's scoring logic, weights, thresholds, validators,
combination rule, models, scalers, wrapper, fault code, evaluation files, header
profiles, sampling or analysis script. A bug that stops a run may be fixed only
if the fix does not depend on a fresh-file result; it is logged with the diff and
the affected runs are repeated. The ledger has one row per (model, file,
configuration, attempt) with columns `attempt` and `status` (ok, error); failed
attempts are kept and reported, and a repeated run uses the last successful
attempt only after the deviation is logged. Every outcome, including boundary
files, is reported.

## 8. Run order and log

1. Author approves this protocol; the open items below are settled.
2. Build and freeze the harness, wrapper, fault code and analysis script. Unit
   tests, on the development file Wed-14-02 and CICIDS2017 data only (no fresh
   file): (T1) M1 under the new harness reproduces the first benchmark's F00 and
   F03 numbers except that F03 now changes the predictions; (T2) the model input
   has 78 columns and is positional (a permuted frame changes M1's output);
   (T3) the wrappers' importances (M2 and M3) reach Check C and the top-10 is non-empty;
   (T4) the M2 wrapper's `predict_proba` equals scaler-then-MLP, and the M3 wrapper's equals the trees on the same input, on 1,000 rows of the
   CICIDS2017 reference test sample; (T5) each fault is deterministic (same seed, identical frame hash), also for replications 1 and 2, and a replication changes the draw (K04's absent set differs, seed + 100);
   (T6) K19 and K00 give identical predictions for M1, M2 and M3; (T7) the top-10 condition of K05
   holds for all three models; (T9) the memory-safe loader draws the identical sample as `load_ids2018` on the three development files (seeds 42 and 43: same columns, same numeric-versus-text class per column, same values and labels, same aligned frame, same raw non-numeric count); (T8) input routing, on K02 (reversed order): the model
   input is positional and its predictions differ from K00's, Check E receives the
   faulty aligned frame in its faulty column order, Check G receives the
   name-restored (manifest-order) arrangement and so cannot see the permutation,
   and the header-profile function equals the harness's header. Hash everything in `FREEZE_HASHES_V2.txt` with `freeze_v2.py` (report pass first, then `--write`; it refuses to write if a tracked file is modified, a listed file is missing or a raw non-numeric count is above zero; it hashes the code, models, manifests, reference file, mapping, schema, weights, auditor code, the M1 model and this protocol, and records the git commit); record the
   SHA-256 of the two evaluation files, the raw non-numeric count of the K00 sample with seed 42 per evaluation file (R's rule is infinite if it is above zero, so a non-zero value would make R flag everything; if it is above zero on either file, this protocol is amended before binding), their header profiles and the software
   versions; commit; tag `cdivs2-binding`. Optionally post the protocol and hashes
   to a public preregistration service.
3. Correct-pipeline runs on all candidate files (descriptive); log.
4. All configurations for M1, M2 and M3, three fault seeds each, on the two evaluation files, with every
   validator; log.
5. The frozen analysis script; publish all outputs.
Freeze procedure and labels. The two evaluation files are labelled `Tue-20-02` (on disk
`Thuesday-20-02-2018_TrafficForML_CICFlowMeter.csv`) and `Wed-21-02`; the header profiles are written to
`header_profiles_v2.json` under these labels, and the analysis is run as
`analyze2.py --file Tue-20-02=<run directory> --file Wed-21-02=<run directory> --profiles header_profiles_v2.json`.
The freeze pass reads from each evaluation file only the bytes (hash), the header row, and the K00 seed-42 sample for the
raw non-numeric count; no label, model or validator output is used, and this is logged. The SHA-256 of the hash list is
posted publicly together with this protocol before any run on a fresh file.
All steps are appended to `CDIVS2_LOG.md` (append-only).

## 9. Open items for the author

- Settled: M1's threshold is 10 percent (see changes from v1.5); the manifest copy for M1
  is created at the freeze, not edited in place.
- Settled by the amendment of Section 4: Tue-20-02 and Wed-21-02 are the evaluation files.
- Approval of the fault list (including the new K06) and of the primary rule (at
  least 2 of 15, no additional flagged control observation, detected on both
  files; K14 and K15 excluded as pipeline faults).
- Whether to post a public timestamp.
- Approval of M3 (secondary) and of the three-seed replication (secondary, descriptive, no pass criterion).
- Disclosure for the record: the development dry run (Wed-14-02 only, the same run shown as both files) showed that
  R's detection count varies across fault seeds (6, 9 and 8 of 15) while CDIVS's stays about 7; this was seen on the
  development file before the freeze, which is why replications are reported and the primary stays on replication 0.
  Nothing in the primary rule was changed after seeing it.
