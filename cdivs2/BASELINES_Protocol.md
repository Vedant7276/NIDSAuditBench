# Third-party validator baselines for CDIVS 2.0 (protocol v1.0, binding once tagged)

Status: written 2026-12-31 before any baseline was run on Tue-20-02 or Wed-21-02. Binding from the git
tag baselines-binding. Results are reported whatever they are. No rule below changes after the tag.

## 1. Question
How do two widely used third-party data-validation tools, Great Expectations and TensorFlow Data
Validation (TFDV), compare with the Range, Drift and CDIVS validators of the CDIVS 2.0 evaluation on the
same faulty inputs, reported by fault category? This is a descriptive comparison. There is no endpoint
and no claim that CDIVS is better; CDIVS 2.0 itself (primary endpoint NOT MET) is not re-opened.

## 2. Inputs
- Files: Tue-20-02 and Wed-21-02 of CSE-CIC-IDS2018, as in CDIVS 2.0.
- Configurations: the 15 design-invalid ones (K01-K13, K16, K17) and the 4 control observations per file
  (K00 with sample seeds 42, 43, 44, and K19 with seed 42), replication 0, 20,000-row stratified samples.
- Frames: rebuilt by code/export_frames.py with the frozen faults2, harness2 and loader2 (unchanged).
  Each rebuilt frame is checked against the archived validator inputs of the CDIVS 2.0 run
  (M2 files in run_tue20 and run_wed21). All 19 configurations on both files must match. If any
  mismatches, the baselines are not run and the mismatch is reported.
- Reference statistics: reference_stats_cicids2017_train.npz (feature names, CICIDS2017 training minimum
  and maximum, the 20,000-row training sample), the same reference as the Range and Drift validators.
- Frames and reference are cast to float64 before either tool sees them.

## 3. Baselines (fixed, default tool settings, nothing tuned on any evaluation file)
- GE: one expectation suite. Ordered column list equal to the 78 feature names; for every feature,
  values between the training minimum and maximum with mostly=0.95; values not null with mostly=0.99.
  The file is flagged if any expectation fails. Failing expectation types are recorded.
- TFDV-default: schema inferred from the reference sample by tfdv.infer_schema, no edits. Flagged if
  validate_statistics reports any anomaly.
- TFDV-tolerant: as TFDV-default with, for every feature, presence min_fraction set to 0.99 and the
  one-value shape constraint removed (so that NaN in at most 1% of rows is allowed).
- TFDV-tol-domain: TFDV-tolerant plus a float domain equal to the training minimum and maximum
  (any out-of-range value is an anomaly).
All four variants are reported. None is selected afterwards.

## 4. Outcomes (all descriptive)
For each variant: configurations detected on both files (of 15) with a Wilson 95% interval; detections
per file; controls flagged (of 8 control observations) with a Wilson interval; the same counts by
category (order 3, structure 2, value 7, semantic 1, compound 2). Comparison columns are copied from
analysis_fresh.txt (model M2) and not recomputed: R, Range-aligned, Contract (S2), Drift (D), CDIVS,
CDIVS-noG, R+CDIVS. The script is code/analyze_baselines2.py.

## 5. Expectations stated before running (not endpoints)
They come from the development file Wed-14-02 and may be wrong.
- GE detects the order faults (K01-K03, K16 through the column list) and at most a few range-visible
  value faults, and flags no control.
- TFDV-default flags the controls, because the inferred schema requires every feature in every row and
  IDS2018 contains NaN in Flow Bytes/s.
- TFDV-tolerant detects none of the 15 and flags no control; TFDV-tol-domain flags every frame.

## 6. Development disclosure
The development file Wed-14-02 (M2 frames, no model) was used to test the machinery. Changes made after
seeing its outputs, all before this protocol was tagged: (a) the float64 cast (53 of the 78 frame columns
were integers against an all-float reference, so TFDV reported a type mismatch on every frame);
(b) the TFDV-tolerant and TFDV-tol-domain variants, added because TFDV-default flagged all controls
through the NaN presence rule and the one-value shape rule. Development outputs are untracked.

## 7. Limits
- Third-party tools are used with default and simple settings, as a user without labelled failures
  would use them. TFDV drift and skew comparators and GE distribution expectations are not used (the
  KS-based Drift validator covers that category and flags every control).
- The configurations are those of CDIVS 2.0 (one file pair, one dataset pair, 15 faults, 8 controls).
  The intervals are wide. CDIVS columns are model-specific (M2).
- Frames are exported at replication 0 only.

## 8. Procedure
1. Export frames with --rundir (both files), check zero mismatches. 2. Run run_baselines.py in bl_env.
3. Run analyze_baselines2.py. 4. Commit outputs and tag baselines-results. No reruns. If a tool fails
on a fresh frame, the error and any machinery fix are disclosed; no rule above changes.
Software: Great Expectations 1.25.0, TFDV 1.22.0 (versions recorded in the run log).
