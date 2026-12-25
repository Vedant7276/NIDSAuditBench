# NIDSAuditBench held-out evaluation: pre-registration record (v1)

Status: DRAFT. It becomes binding only when every [FILL] below is completed
and the file is committed (git commit hash recorded) BEFORE any held-out
file is loaded.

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

    [FILL: paste hashes]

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

 1. Finish sections 2-5, commit this file, record the commit hash: [FILL]
 2. Implement the new injector parameters; hash the injector; commit.
 3. Run H00 only on both primary files; apply rule 4.2.
 4. Run H00-H09 on the primary files with auditor v1 and v2.
 5. Generate tables with the unchanged analysis scripts.