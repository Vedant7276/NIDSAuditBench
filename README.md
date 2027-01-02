# NIDSAuditBench

A fault-injection benchmark and input-integrity auditor (CDIVS, Cross-Domain
Input Validation System) for cross-domain network intrusion detection:
a Random Forest trained on CICIDS2017 and evaluated on CSE-CIC-IDS2018.

This repository accompanies the manuscript "NIDSAuditBench: A Fault-Injection
Benchmark and Input-Integrity Auditor for Cross-Domain Network Intrusion
Detection" (draft; not yet submitted). The code is released under the MIT licence;
the pre-registration and results are archived at Zenodo (DOI 10.5281/zenodo.25741177).

## 1. Objectives

1. A benchmark of 24 pipeline configurations (one correct baseline, 18
   design-invalid configurations, 5 design-valid controls), each with two
   labels: a *design* label (is the model input expected to change under the
   declared pipeline contract?) and an *outcome* label (did operation change
   on a given traffic file?).
2. CDIVS, a deterministic auditor that scores a candidate input file from five
   components (weighted into the Pipeline Validity Score, PVS) plus a hard
   zero-fill override. One component (check G, sub-checks G3 and G4) queries
   the model on a sample of the input, so CDIVS is not prediction-independent.
3. A pre-registered held-out evaluation (eight new fault configurations, two
   further files), reported including its failures, and a comparison with
   schema, range and drift validators built from CICIDS2017.

The manuscript is the authority for definitions and claims; this README only
describes how the repository supports them.

## 2. Data and model (not included)

| Item | Where it comes from | Check |
|---|---|---|
| CSE-CIC-IDS2018 day files (Wed-14-02, Thu-15-02, Fri-16-02 development; Fri-02-03, Thu-01-03 held-out; Wed-21-02 and Wed-28-02 correct pipeline only) | Canadian Institute for Cybersecurity | not redistributed |
| CICIDS2017 `MachineLearningCVE` CSVs | Canadian Institute for Cybersecurity | used only by `code/build_reference.py` |
| Random Forest `network_rf_model.pkl` (200 trees) | trained by the author's `train_network_classifier.py` (not in this repository) | SHA-256 in `model_sha256.txt` |

Sampling: 10,000 benign + 10,000 attack flows per file, seed 42.
Environment: see `python_version.txt`, `requirements_minimal.txt`,
`requirements_freeze.txt`.

## 3. Repository layout

```
code/                     auditor, injector, benchmark runner, analysis scripts
  cdivs.py                PVS computation and tiers
  pipeline_auditor.py     auditor v1 (frozen before the held-out run)
  pipeline_auditor_v2.py  auditor v2 (non-finite values ignored in the zero-fill test)
  fault_injector.py       fault injection
  run_benchmark.py        runs injector, auditor and model per configuration
  run_heldout.sh          held-out stages (baseline, full)
  run_baselines.py/.sh    baseline validators (S, R, D, S2) on the aligned frame
  build_reference.py      CICIDS2017 training-split reference statistics
  analyze_v2.py           development tables and ledger
  analyze_design.py       design endpoint, N02 relabel, label sensitivity
  analyze_heldout.py      held-out tables
  analyze_baselines*.py   baseline comparison
  ablate_check_g.py       G3/G4 removed, thresholds unchanged
  ablate_degradation_only.py  degradation-only set with and without G3/G4
  make_heldout.py, patch_seed.py   one-off patches applied before the freeze
  freeze_eval_config.py   freeze helper from an earlier phase
  test_auditor.py         unit tests for the auditor
  fault_configs/          see code/fault_configs/README.md
manifests/                schema manifest, mapping manifest, expert weights,
                          reference statistics (CICIDS2017 training split)
results/                  ledger_v2.csv, development outputs (out_full_*),
                          baselines/, ablation and baseline outputs
results_heldout/          held-out run 1 (kept; H04 and H05 failed, see log)
results_heldout_run2/     held-out run 2 (reported results)
HeldOut_Protocol_v1.md    pre-registered protocol
HELDOUT_LOG.md            append-only run log
FREEZE_HASHES.txt         SHA-256 hashes of the frozen held-out components
```

Git tags: `dev-bundle-v2` (development bundle), `heldout-v1-binding` (freeze
before any held-out file was loaded), `heldout-v1-fix1` (injector fix, see log).

## 4. Reproducing the tables

**From the stored outputs (no data or model needed).**

```
cd results
python ../code/analyze_design.py            # design endpoint, label sensitivity
python ../code/ablate_check_g.py            # G3/G4 removed (development and held-out)
python ../code/ablate_degradation_only.py   # degradation-only set, 8 of 14 vs 4 of 14
cd ..
python code/analyze_heldout.py results_heldout_run2/v1_Fri0203 results_heldout_run2/v1_Thu0103
python code/analyze_heldout.py results_heldout_run2/v2_Fri0203 results_heldout_run2/v2_Thu0103
python code/analyze_baselines.py
python code/analyze_baselines_extra.py
```

`analyze_heldout.py` takes run directories as arguments and pools them; its
stored outputs are `results_heldout_run2/results_v1.txt` and `results_v2.txt`.
`analyze_baselines.py` and `analyze_baselines_extra.py` take no arguments and
read `results/baselines/` and `results/out_full_*`; they set the repository
path to `~/nids_audit_bundle_v2` at the top of the file (variable `B`), which
must be edited if the repository is cloned elsewhere. Stored text outputs for
comparison: `results/g_ablation_output.txt`, `results/degradation_only_output.txt`,
`results/baselines_output.txt`, `results/baselines_extra_output.txt`,
`results/final_numbers.txt`; the development ledger is `results/ledger_v2.csv`.

**Re-running the injection and model runs.** This needs the IDS2018 CSVs, the
model pickle matching `model_sha256.txt`, and the author's original directory
layout: `run_heldout.sh` and `run_baselines.sh` contain absolute paths to the
author's machine (`$HOME/Desktop/Desktop/ICTDS 2/...`) and run from directories
`~/nids_run` (auditor v1) and `~/nids_run_v2` (auditor v2) that hold the code
as the `auditor` package. The repository does not yet include a portable
launcher; adapting the paths in those scripts is required.

## 5. Results (development: three files; held-out: two files)

Numbers are those of the manuscript; consult it for definitions and intervals.

- Design endpoint: CDIVS detects 13, 11 and 12 of 18 design-invalid
  configurations (Wed-14, Thu-15, Fri-16; 72.2%, 61.1%, 66.7%), 0 of 6
  false alarms.
- With G3 and G4 removed: 9, 9 and 8 of 18.
- Held-out (pre-registered): 37.5% per file for v1 and 50% for v2, no false
  alarm on six samples of the correct pipeline. The outcome endpoint could
  not be evaluated (correct-pipeline ROC-AUC 0.49 to 0.58).
- A range check learned from CICIDS2017 detects 83.3%, 94.4% and 72.2% on the
  development files and 87.5% (14 of 16) on the held-out files, more than
  CDIVS; a drift test flags the correct pipeline.
- Degradation-only cases flagged: 8 of 14, and 4 of 14 without G3 and G4.

## 6. Limitations

One model, one dataset pair, three development files of one week; the files
share the same injected faults and are not independent replicates. The
development benchmark was not frozen in advance, so its results are
optimistic; the held-out set is small. The model-querying check G affects part
of the detection. The weights of PVS are hand-assigned. The baseline
validators were specified after the held-out run, and S2 and the R-or-CDIVS
union are post hoc. See Section VI of the manuscript.

## 7. Provenance notes

- Three benchmark definitions changed after first results (F18 definition, N02
  relabelled design-valid, outcome condition C5 uses a harness-side count); the
  ledger keeps `design_label_original` next to the primary `design_label`.
- Held-out run 1 failed for H04 and H05 (Inf written into integer columns); the
  failure, the fix and run 2 are documented in `HELDOUT_LOG.md`. Run 1 outputs
  are retained.
- Legacy names remain in two configuration files: F14 ("feature leakage") and
  F17 ("prediction probability collapse"); the manuscript states the actual
  mechanisms. Configuration files were left unchanged because their hashes are
  recorded.

## 8. Status and licence

Licence: MIT (see LICENSE). Citation: manuscript in
preparation.

## 9. CDIVS 2.0 evaluation (second pre-registered evaluation)

Two fresh files (Tue-20-02 and Wed-21-02 of CSE-CIC-IDS2018), a positional model
input and three models trained on CICIDS2017: M1 (the random forest above), M2
(MLP with StandardScaler, primary endpoint) and M3 (histogram gradient
boosting). The protocol (v1.11) and the freeze record were posted before any
fresh file was read: Zenodo DOI 10.5281/zenodo.25724728 (29 December 2026),
git tag `cdivs2-binding`.

**Result: the primary endpoint was not met.** On M2, Range+CDIVS detected 10 of
15 design-invalid configurations and Range 6 of 15 (difference 4, bootstrap 95%
interval 1 to 8), but 1 of 8 correct-pipeline controls was flagged by
Range+CDIVS and not by Range, where the rule required none. Outputs are in git
tag `cdivs2-results`; the results archive is Zenodo DOI 10.5281/zenodo.25741177.
Analyses run after the result (`diag_controls.py`, `weight_sensitivity.py`) are
exploratory and do not change the verdict.

Validator names: the manuscript uses descriptive names; the protocol, code and
outputs use the short ones.

| Manuscript | Code and outputs |
|---|---|
| Schema | S |
| Range | R |
| Drift | D |
| Contract | S2 |
| Range-aligned | R-aligned |
| Range+CDIVS | R+CDIVS |

Layout of `cdivs2/`:

    CDIVS2_Protocol_v1.11.md    the pre-registered protocol
    FREEZE_HASHES_V2.txt        SHA-256 of code, models, manifests and evaluation files
    FREEZE_META_V2.json         freeze metadata (software versions, git commit)
    header_profiles_v2.json     per-file header profiles used by Range
    CDIVS2_LOG.md               append-only log (freeze, runs, archive)
    code/                       harness2.py, faults2.py, models2.py, loader2.py,
                                analyze2.py, train_m2.py, train_m3.py, dup_check.py,
                                freeze_v2.py, test_harness2.py; exploratory:
                                diag_controls.py, weight_sensitivity.py
    artifacts/                  M2 model and scaler (the M3 model is hashed in the
                                freeze list but not committed)
    run_tue20/, run_wed21/      per-run ledgers (168 JSON files each) and *.log
    analysis_fresh.txt          output of analyze2.py (the pre-registered result)
    diag_controls.txt, weight_sensitivity.txt   exploratory outputs
    dev_checks/                 development-only checks before the freeze

Reproducing the tables from the stored outputs (no data or model needed), from
`cdivs2/code`:

    python3 analyze2.py --file Tue-20-02=../run_tue20 --file Wed-21-02=../run_wed21 --profiles ../header_profiles_v2.json
    python3 diag_controls.py
    python3 weight_sensitivity.py

`analyze2.py` is part of the frozen set; do not edit it (its hash is in
`FREEZE_HASHES_V2.txt`). Re-running the injection and model runs needs the two
evaluation files (hashes in `FREEZE_HASHES_V2.txt`), the models, and
`harness2.py`, which refuses evaluation files unless the freeze record exists:

    python3 harness2.py --csv <evaluation csv> --out <output dir> --m1-threshold-pct 10 --reps 0 1 2

CDIVS 2.0 limitations: two files, both DDoS traffic; 15 design-invalid
configurations that are not independent; the failure of the primary endpoint
traces to check G flagging a correct pipeline on which the model had collapsed
under domain shift (diagnosed exploratorily, not tested by an intervention); the
weight analysis is exploratory. See Sections V-I and VI of the manuscript.

## 10. Threshold-intervention test of check G

Follow-up to section 9, pre-registered before the run (protocol and freeze hashes: Zenodo 10.5281/zenodo.25777398; tag `twoby2-binding`, commit 309253e). Wed-21-02-2018, models M2 and M3 (primary) and M1 (negative control), three replications; the decision threshold (deployed, or recalibrated on a disjoint labelled half) crossed with the input (correct pipeline K00, or 20 absent features K04).

Result: primary endpoint P1 MET (check G3 fires at the deployed threshold and not at the recalibrated one on the correct pipeline, in 6 of 6 model-replications). P2 held (the integrity alert on K04 is raised at both thresholds) and the invariance check passed. The descriptive expectation for M1 (P3) was not met: G3 fired at the recalibrated threshold, where M1's predictions collapsed (M1 ranks the file inverted, ROC-AUC 0.11).

Files: `cdivs2/CDIVS3_2x2_Protocol.md`, `cdivs2/FREEZE_HASHES_2X2.txt`, `cdivs2/code/run_2x2.py` (sub-commands `run` and `analyze`), `cdivs2/twoby2_run/` (36 run outputs), `cdivs2/twoby2_run.log`, `cdivs2/twoby2_analysis.txt`. Results tag `twoby2-results` (commit 61f75f6); archive: Zenodo 10.5281/zenodo.25784307.

Reproduce the analysis (the run itself needs the CSE-CIC-IDS2018 files and the models, and was made once):

    cd cdivs2/code
    python3 run_2x2.py analyze --out ../twoby2_run

Limits: one file, three models, one corruption fault; recalibration uses labels and is a diagnostic, not a method.

## 11. Third-party validator baselines

Pre-registered descriptive comparison of Great Expectations (1.25.0) and TFDV (1.22.0, three forms) with the Range, Drift and CDIVS validators on the CDIVS 2.0 faulty inputs (Tue-20-02, Wed-21-02), by fault category.
Protocol: cdivs2/BASELINES_Protocol.md (commit 532e7f9, tag baselines-binding). Results: cdivs2/baselines_run/ (commit 0dd0fb0, tag baselines-results).
Result: Great Expectations detects 5 of 15 design-invalid configurations (order, K08, K16) with 0 of 8 controls flagged; TFDV default flags controls on one file, TFDV tolerant detects none, TFDV with a domain flags all controls.
Reproduce: export frames with cdivs2/code/export_frames.py (cnn_env, with --rundir for the archive check), run cdivs2/code/run_baselines.py in a separate environment, then python3 analyze_baselines2.py.
Limits: default or simple tool settings, no drift comparators, one file pair, replication 0 only. The exported frames (about 300 MB) are not in the repository.

## 12. Replication of the threshold-intervention test on Tue-20-02

Protocol: cdivs2/REP_Protocol.md (commit 95b24b2, tag twoby2-rep-binding). Results: cdivs2/twoby2_rep_tue20/ (commit 60caecb, tag twoby2-rep-results). Same frozen script run_2x2.py, replications 4 to 6.
Result: only M3 could be tested (M2 ineligible, ROC-AUC below 0.70; M1 healthy at its deployed threshold). Primary endpoint P1-rep MET in 3 of 3: G3 fires at the deployed threshold and not at the recalibrated one. The verdict label printed by the script (INCONCLUSIVE) uses a threshold of 4 set for the first test and was not used, as the protocol states.
The run was interrupted after replications 4 and 5 and completed with replication 6 in a second invocation (log twoby2_rep_tue20_part2.log; the first log is empty because of output buffering).
Reproduce: python3 run_2x2.py analyze --out ../twoby2_rep_tue20 (from cdivs2/code).

## 13. False-alarm study on clean samples (pre-registered, descriptive)

Protocol: cdivs2/FA_Protocol.md (commit 469ba5e, tag fa-binding). Results: cdivs2/fa_tue20/ and cdivs2/fa_wed21/ (commit eb8c8f5, tag fa-results). Frozen harness and analysis code, run once.
Design: correct pipeline (K00) with 20 further sample seeds (45 to 64) on each of Tue-20-02 and Wed-21-02, models M1, M2 and M3; seed 42 was re-run as a reproduction check and matched the archive for all six file and model pairs.
Result (clean samples flagged out of 40): Range, Range-aligned, CDIVS without G3 and G4, and Range+CDIVS without G3 and G4 flagged 0 for every model; Drift flagged 40 for every model; CDIVS flagged 0 (M1), 1 (M2) and 15 (M3); Contract (S2) flagged 16 (all on Wed-21-02).
CDIVS flags occurred only where check G3 fired, and G3 fired exactly where the label-based recall at the deployed threshold was below 0.01 (M3 on both files, M2 on Wed-21-02). Both statements written before the run held.
Reproduce: python3 analyze_fa.py --file Tue-20-02=../fa_tue20 --file Wed-21-02=../fa_wed21 --archive Tue-20-02=../run_tue20 --archive Wed-21-02=../run_wed21 --profiles ../header_profiles_v2.json (from cdivs2/code).

## 14. Screen of fresh files for a second M2 test (pre-registered, label-only)

Protocol: cdivs2/SCREEN_Protocol.md (commit d0c412c, tag screen-binding). Results: cdivs2/screen_thu22/, screen_fri23/, screen_wed28/, screen_thu01/, screen_fri02/ and screen_analysis.txt (commit 5ba14bb, tag screen-results). Frozen harness, one K00 sample (seed 42) per file, run once.
Rule: M2 qualifies on a file if ROC-AUC is at least 0.70 and attack recall at the deployed threshold (61 percent) is below 0.01 on the correct pipeline.
Result: no file qualifies. M2 ROC-AUC was 0.45 (Thu-22-02), 0.39 (Fri-23-02), 0.49 (Wed-28-02), 0.58 (Thu-01-03) and 0.40 (Fri-02-03); recall was below 0.01 on Thu-22-02 and Fri-02-03 only. M2 therefore stays tested on one file (Wed-21-02). M3 on Fri-02-03 (recall 0.0000, ROC-AUC 0.868) would be eligible, but no test on it is pre-registered.
Reproduce: python3 screen_m2.py (from cdivs2/code).

## 15. Reverse-direction replication (pre-registered)

Models trained on CSE-CIC-IDS2018 (15 percent sample of ten day files, 77 features) and evaluated on two CICIDS2017 files (Tuesday, Wednesday) with the frozen harness, faults and analysis. Protocol: cdivs2/REV_Protocol.md.

Git record: rev-binding (e643d6c), rev-models (2486805), rev-results (1bade00). Model binaries are not committed; their hashes are in cdivs2/rev_artifacts/MODEL_HASHES_REV.txt.

Result (model M2; M3 identical, M1 differs only for CDIVS without check G): primary endpoint NOT MET. Range + CDIVS detected 10 of 15 design-invalid configurations, the range check alone 10 of 15 (difference 0, at least 2 required); no control was flagged by the union and not by the range check.

CDIVS detected 7 of 15 (order 3/3, structure 2/2, compound 2/2, value 0/7, semantic 0/1) with 0 of 8 controls flagged. The range check flagged 4 of 8 controls, all on the Wednesday file; the cause was not examined.

Full output: cdivs2/rev_analysis.txt and cdivs2/rev_desc.txt. Dry-run folders (rev_dry, rev_dry_run, rev_dry_run_full) are not committed and are disclosed in REV_Protocol section 8.

## 15. Reverse-direction replication (pre-registered)

Models trained on CSE-CIC-IDS2018 (15 percent sample of ten day files, 77 features) and evaluated on two CICIDS2017 files (Tuesday, Wednesday) with the frozen harness, faults and analysis. Protocol: cdivs2/REV_Protocol.md.

Git record: rev-binding (e643d6c), rev-models (2486805), rev-results (1bade00). Model binaries are not committed; their hashes are in cdivs2/rev_artifacts/MODEL_HASHES_REV.txt.

Result (model M2; M3 identical, M1 differs only for CDIVS without check G): primary endpoint NOT MET. Range + CDIVS detected 10 of 15 design-invalid configurations, the range check alone 10 of 15 (difference 0, at least 2 required); no control was flagged by the union and not by the range check.

CDIVS detected 7 of 15 (order 3/3, structure 2/2, compound 2/2, value 0/7, semantic 0/1) with 0 of 8 controls flagged. The range check flagged 4 of 8 controls over both files; the split by file was not tabulated and the cause was not examined.

Full output: cdivs2/rev_analysis.txt and cdivs2/rev_desc.txt. Dry-run folders (rev_dry, rev_dry_run, rev_dry_run_full) are not committed and are disclosed in REV_Protocol section 8.

## 16. Stronger third-party baselines (pre-registered)

Great Expectations quantile expectations and TFDV drift comparators were added to the first-round suites, on the same 38 frames (Tue-20-02, Wed-21-02), over fixed grids plus a calibration rule (smallest grid value flagging none of four clean frames of the development file Wed-14-02). 24 variants. Protocol: cdivs2/BASELINES2_Protocol.md.

Git record: baselines2-binding (bb2ed53), baselines2-results (4d3d41c). Hashes: cdivs2/FREEZE_HASHES_BASELINES2.txt. The frames are hashed but not committed.

Result: 0 of 24 variants detect at least 10 of 15 design-invalid configurations with 0 of 8 control observations flagged. 21 variants detect all 15 and flag all 8 controls; TFDV with domain at j = 1.00 detects 13 and flags 8 controls; calibrated Great Expectations (t = 1.00) detects 5 of 15 with 0 of 8 controls; calibrated TFDV drift-only (j = 1.00) detects 0 of 15 with 0 of 8 controls; TFDV with domain has no calibrated variant. The first development run with narrower grids flagged every frame; the grids and the calibration rule were changed before the tag (protocol section 6).

Full output: cdivs2/baselines2_analysis.txt.
