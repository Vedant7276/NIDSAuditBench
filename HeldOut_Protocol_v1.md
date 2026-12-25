# NIDSAuditBench held-out evaluation: pre-registration record (v1)

Status: BINDING. Committed and tagged heldout-v1-binding before any
held-out file was loaded.

## 1. Purpose

The development evaluation (three IDS2018 days, 24 configurations) was used
to build and debug the auditor, so its results are development results. This
record fixes, in advance, a single evaluation on traffic and faults that
played no role in development.

## 2. What is frozen (auditor v1)

Hash these files before any held-out run and record the output here:

    shasum -a 256 cdivs.py pipeline_auditor.py cdivs_expert_weights.json \
        model_schema_manifest.json cicids2017_ids2018_mapping_manifest.json \
        network_rf_model.pkl

    freeze timestamp (UTC): 2026-12-25T11:06:29Z
    11b77ab3fce723a3ca248d99cf457479c4897710f574aca034e92da54de53146  code/cdivs.py
    431d96baab4ae314ac1af23149f193a0f48d485cb60bcd6805a733ffef77f4cb  code/pipeline_auditor.py
    807988558d92478864f614df19d4b9b36fda3456f741af0396ac54993604c6d2  code/pipeline_auditor_v2.py
    43a5c34d0e4036edb90677f727d979309cc39b387f8c60d5363fec0b85e267db  code/fault_injector.py
    7b8a775d6ffcbb58ae8020271523638356bce528a8a9a2a91dff302a03233a60  code/run_benchmark.py
    1269cb7debdfcb6155f8ca25a05ef5748dbcb82e3a30c7743cfb2bb994009486  code/analyze_heldout.py
    bd8bfbf019ef56bca67700aefd6d7f7cf21525fd05d7a072d8bbb49dd13b31da  code/run_heldout.sh
    a12c44b0097bcb811e557147fce2a350135e3176fc2387c1ecb9d2e1f21b668a  manifests/cdivs_expert_weights.json
    fa98216102296a76bfc0c0e73c253f922b83c7bcb3d4462e353d66da7a20efa9  manifests/model_schema_manifest.json
    5e7128f58d89f9c2abcb238080f178320919c7a518c363beb6dbe733802f9dc9  manifests/cicids2017_ids2018_mapping_manifest.json
    b79eb21fed8fe88bb3c22012ce29cdc36624e53e3fab01d6b3092c97989d9aec  code/fault_configs/heldout_v1/H00_correct_pipeline_heldout.json
    d49f38ce5f8d2aa9c73f1a974697132211a61e3bf835b31d349284c02ae4fc31  code/fault_configs/heldout_v1/H01_wrong_units_10_features.json
    cb37344792e47d6f34b4c1c4a49b9e99df7b866c2b62502a3eb8b802cbf690b9  code/fault_configs/heldout_v1/H02_sign_errors_nonnegative_features.json
    d6c7a5bc3272c3e0bb90a2cf5fe19d3a108d375af54cbe36b1a0ed3032e32bb5  code/fault_configs/heldout_v1/H03_ten_all_nan_columns.json
    dbbf49ff3d2282ad033de698b191ae5df07b6286dfddc5d63729358a329cd727  code/fault_configs/heldout_v1/H04_inf_contamination_correct_pipeline.json
    88c255468668a43c8d4a49b789389f605999420437a1acfdd2dfa5c8e96586cb  code/fault_configs/heldout_v1/H05_empty_columns_hidden_by_inf.json
    427918fddb4d175096ab323cc0d2f30c2732ba841818556961c35590b9ed0b64  code/fault_configs/heldout_v1/H06_partial_mapping_80pct.json
    de7f1ba6786097623ebde8b87ec750f6a18ecff7e1668a3347f9d237a58b3558  code/fault_configs/heldout_v1/H07_two_extra_leading_columns_shift.json
    f1f1427f5f816fe067465ad2d1e91836a6fb47d085307d40cba338e43122ca0b  code/fault_configs/heldout_v1/H08_no_mapping_plus_nan.json
    f4debf92150ba9d9325c320197908cd0bf1735f38c1fc1bdefcb85462a4ce161  network_rf_model.pkl
    d96f38e7496aba83475031e6fb8c6fdf1abf6aa1b71325a917798f3c7de93de1  Friday-02-03-2018_TrafficForML_CICFlowMeter.csv
    b0534c5d7d8b41e03df71c6966c995d116a8ed28e61f377c8b14cdf5d28f4edf  Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv

Set "frozen_for_held_out_eval": true in cdivs_expert_weights.json BEFORE
hashing it. Thresholds stay at 0.80 and 0.50; weights stay expert_v1.
No auditor parameter may change after this point.

## 3. Auditor v2 (pre-specified, evaluated alongside v1)

One change only: in the zero-fill test, non-finite values (NaN, +Inf, -Inf)
are treated as zero when deciding whether a column is zero-filled.
Nothing else changes. v2 is implemented in a separate file
(pipeline_auditor_v2.py) and hashed together with v1. Both versions are run
on every held-out configuration and both are reported. v2 is not selected
after seeing results.

## 4. Data

Primary held-out files (never used for development or evaluation):
  - Friday-02-03-2018   (Bot, 286,191 attack flows)
  - Thursday-01-03-2018 (Infiltration, 93,063 attack flows)
Reserve file (used only if a primary file is excluded by rule 4.2):
  - Wednesday-28-02-2018 (Infiltration, 68,871 attack flows)

Sampling is unchanged: seed 42, 10,000 benign + 10,000 attack flows,
repeated header rows removed.

4.1 The model is the same fixed Random Forest (SHA-256 f4debf92...a4ce161),
decision threshold 0.10.
4.2 Exclusion rule, fixed now: if the correct pipeline (H00) on a file has
ROC-AUC < 0.70, the file is a boundary case. It is excluded from the
OUTCOME endpoint, kept for the DESIGN endpoint, and reported.
4.3 Wednesday-21-02 and Tuesday-20-02 are not used.

## 5. Fault configurations (written before any run)

All are injected into the raw file, as in the development protocol. Faults
that need new injector parameters are implemented AFTER this record is
committed and BEFORE any held-out run; the injector is hashed too.

  ID   Fault                                                  Design  Injector support
  H00  correct pipeline (baseline)                            V       existing
  H01  wrong units: 10 features (rng seed 7, chosen once)     I       existing (magnitude_shift, factor 1e-3)
  H02  sign errors: 5% of rows negated in 10 non-negative     I       NEW parameter
       count/duration features
  H03  ten columns entirely NaN (10 features, rng seed 11,     I       NEW parameter
       chosen once), correct mapping
  H04  2% Inf injected into a correct pipeline                I       existing (inf_injection_rate 0.02)
  H05  empty columns hidden by Inf: 40 features set to 0,     I       existing (keep_features_n=38) + Inf 2%
       2% Inf injected into them
  H06  partial mapping, 80% of columns correctly mapped       I       existing
  H07  extra column at position 0, trimmed, renamed (shift 2) I       NEW parameter (F14 variant)
  H08  no mapping + 5% NaN                                    I       existing (F01 + NaN)
  H09  baseline on two extra samples (sampling seeds 43, 44)   V       new --sample-seed option

H09 consists of two additional runs of H00 on independent samples of the
same file; each counts as a design-valid configuration, so each file has
three distinct design-valid cases (seeds 42, 43, 44).

Row-level faults (truncated files, duplicated rows) are outside the
auditor's design scope, which checks columns and values; they are not
evaluated and are listed as a limitation.

H05 is a test of auditor v2 (the repair), not a blind test of v1:
the v1 weakness is already known.

## 6. Endpoints (as in the development paper)

Primary: design endpoint, detection on design-invalid configurations
(verdict is not SAFE) and false alarms on design-valid ones, with 95%
Wilson intervals, per file and pooled. Secondary: outcome endpoint using
conditions C1-C4, C5 (harness-side) and E, computed against H00 on the
same file. AUROC with -PVS as the score, with bootstrap intervals.

## 7. Reporting commitments

 7.1 Every held-out result is reported, including configurations the
     auditor misses and files excluded under 4.2.
 7.2 No threshold, weight, check or sampling rule is changed after the first
     held-out run. If an error in the harness is found, the run is repeated
     and both runs are reported.
 7.3 If held-out detection is below the development range (61.1%-72.2% on
     the design endpoint), the paper states that, and development results
     are described as optimistic.
 7.4 Auditor v1 and v2 are both reported, in the same table.
 7.5 Results from files that were run but not listed here are not hidden.

## 8. Run order

 1. Finish sections 2-5, commit this file, record the commit: see git tag heldout-v1-binding
 2. Implement the new injector parameters; hash the injector; commit.
 3. Run H00 only on both primary files; apply rule 4.2.
 4. Run H00-H09 on the primary files with auditor v1 and v2.
 5. Generate tables with the unchanged analysis scripts.