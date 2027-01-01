# Reverse-direction replication of the CDIVS 2.0 evaluation (protocol v1.0, binding once tagged)

Status: written 2027-01-01, before the reverse models of the evaluation exist and before any CICIDS2017 evaluation
row is used (machinery dry runs are disclosed in section 8). Binding from the git tag rev-binding. Results are
reported whatever they are. No rule below changes after the tag, except through a disclosed patch entry (section 11).

## 1. Purpose
All earlier studies train on CICIDS2017 and evaluate on CSE-CIC-IDS2018. This study swaps the roles: models
are trained on IDS2018 and evaluated on CICIDS2017, with the frozen harness, faults and analysis. It shows
whether the CDIVS 2.0 results depend on the direction. It is not a second dataset: the two datasets are the
same as before and come from related collectors.

## 2. What stays frozen
harness2.py, faults2.py, loader2.py, models2.py, analyze2.py, the auditor package in ~/nids_run_v2, the
expert weights and every threshold of the auditor (hashes in FREEZE_HASHES_V2.txt and the auditor record).
The harness takes all paths as arguments, so it runs on the reverse artifacts without change.
The only new code: build_rev_artifacts.py, train_rev.py, analyze_rev.py and desc_rev.py (section 9), all hashed at the tag.

## 3. Features and mapping
The reverse models use the 77 unique IDS2018 feature names of cicids2017_ids2018_mapping_manifest.json,
in the order of its entries (78 entries, 77 unique target names). Protocol, Timestamp and Label are not
features. The duplicate CICIDS2017 column Fwd Header Length.1 (mapping_type renamed_duplicate) has no
IDS2018 counterpart and is listed in the reverse manifest as a 2017-only column, as Protocol and Timestamp
are listed for the forward manifest. The reverse mapping manifest swaps source_feature and target_feature of
every entry and drops the renamed_duplicate entry; it is built by build_rev_artifacts.py.

## 4. Training data (IDS2018, natural distribution)
All ten IDS2018 day files in ~/Downloads/archive (the .zip files are not used). Each file is read in
chunks of 200,000 rows in alphabetical file order; a chunk row is kept with probability 0.15 (numpy
RandomState(42), one draw per row in reading order). Stray header rows and rows with a non-numeric feature
are dropped, inf is set to NaN, and rows with any NaN feature are dropped. Kept rows, attack share and
per-file counts are reported. Label: attack if Label is not BENIGN (case-insensitive after stripping).
Split as in the forward models: 80/20 stratified (random_state 42) into train and test, then 10% of train
as calibration (stratified, random_state 7); the rest is the fitting split.

## 5. Models and thresholds (the forward recipes, on IDS2018)
M2: StandardScaler fitted on the fitting split plus MLPClassifier (128, 64), relu, adam, learning rate 1e-3,
batch 256, max_iter 200, early stopping, validation fraction 0.1, patience 10, random_state 42.
M3: HistGradientBoostingClassifier, max_iter 300, learning rate 0.1, max_leaf_nodes 31, early stopping,
validation fraction 0.1, patience 10, random_state 42.
M1: RandomForestClassifier, 200 trees, random_state 42, class_weight None, n_jobs -1 and all other
parameters at the scikit-learn defaults (as read from the pickled forward RF), trained on the fitting split. If it cannot be trained in the available memory, the
fitting split is replaced for M1 only by a fixed random half of it (random_state 42); this rule is declared
here and the fallback, if used, is reported.
Deployed threshold of each model: the value on the grid 0.01 to 0.99 (step 0.01) that maximises attack F1 on
the calibration split, ties to the lowest. This is the forward rule of M2 and M3. For M1 it differs from the
forward RF, whose threshold of 10 percent was set in earlier experiments; the harness argument
--m1-threshold-pct receives the rounded M1 threshold in percent.
Permutation importances and manifests follow train_m2.py and train_m3.py (permutation, ROC-AUC, 5 repeats,
20,000-row subsample of the calibration split, clipped at 0). The RF manifest uses its impurity importances.
A model is usable only if its ROC-AUC on the IDS2018 test split is at least 0.90; otherwise the run stops
and the failure is reported (no test file is touched).

## 6. Reference and profiles
reference_stats_ids2018_train.npz: names (77), minv and maxv over the train split, train_sample (20,000
random train rows, random_state 42), test_sample (20,000 random test-split rows), n_train, n_test, in the
layout of the forward file. Header profiles for the two test files come from the frozen
make_header_profiles.py with the reverse mapping, read from the header row only.

## 7. Blocking checks (before any test-file run)
(a) Every forward mapping entry except the renamed_duplicate has a reverse entry with the two names swapped;
(b) applying the reverse mapping to the header of each of the two test files yields exactly the 77 schema
names as a set, with Fwd Header Length.1 the only unmatched column; (c) manifests carry the hash of their
feature order; (d) each model reproduces its in-domain test metrics when reloaded from disk. If any check
fails, the failure is reported and no test file is run.

## 8. Test files and runs
Two CICIDS2017 files, chosen by calendar to mirror the forward pair (Tue-20-02 and Wed-21-02) and before any
model exists: Tuesday-WorkingHours.pcap_ISCX.csv (key Tue-2017) and Wednesday-workingHours.pcap_ISCX.csv (key
Wed-2017). Monday has no attacks and is not used. The other six files are not used. Machinery dry runs use
Friday-WorkingHours-Morning.pcap_ISCX.csv only, a file outside the evaluation, and their outputs are kept
outside the evaluation directories.
Before this tag, machinery dry runs were made with the four scripts: a 1 percent sample of one IDS2018 file
(Wednesday-14-02) for training, and the full harness and analysis settings on Friday-Morning only, into scratch
folders that are not committed. They showed that the harness, descriptive script and analysis run with the
reverse artifacts. No Tuesday or Wednesday row was read; only their header rows, for check (b) of section 7.
Each test file: the frozen harness, 20,000-row stratified samples, configurations K00 to K19, three
replications, K00 with sample seeds 42, 43 and 44, as in CDIVS 2.0, with the reverse artifacts as arguments
(--mapping, --schema, --reference, --rf-pkl, --m2-dir, --m3-dir) and --m1-threshold-pct set to the M1
threshold of section 5. Output: cdivs2/rev_run_tue17 and cdivs2/rev_run_wed17. Each file is run once.

## 9. Analysis
analyze_rev.py sets analyze2.N_FEAT to 77 and calls the frozen main() of analyze2.py; nothing else changes.
N_FEAT gates three flags in analyze2.py (the zero-fill penalty of CDIVS without G, the header-width rule of
R-aligned and S2, and the drift threshold 0.10 times N_FEAT). Header profiles from section 6.
The design endpoint, the primary endpoint (M2), the controls (K00 seeds 42 to 44 and K19 on both files), the
validators (CDIVS, CDIVS without G, R, R-aligned, R+CDIVS, R+CDIVS without G, D, S2), the intervals and the
category table are exactly those of analyze2.py. The primary endpoint is decided by the printed verdict of
analyze2.py, as in CDIVS 2.0.
Descriptive additions, computed from the same JSON files: for each model and file, attack recall and ROC-AUC
on the correct pipeline, and whether check G3 fires (desc_rev.py).

## 10. Expectations (not endpoints; they may be wrong)
Written from the forward results: no expectation is set for the endpoint. The forward pattern was that CDIVS
detects order, structure and compound faults, none of the value faults, and raises alerts through check G
only for a model collapsed at its deployed threshold. Any of these may change with the direction.

## 11. Disclosure and procedure
Tags: rev-binding (this protocol and the four scripts, hashed in FREEZE_HASHES_REV.txt), rev-models (the
built artifacts and training reports, before any test-file run), rev-results (the outputs of section 8 and
the analysis). Each stage runs once. A failure caused by the machinery (memory, a path, a typo) is fixed by a
dated patch entry in CDIVS2_LOG.md that names the change and shows that no result had been read; a rule of
this protocol is not changed after the tag. If the run is interrupted it is completed with the same
arguments for the missing files only, and the interruption is disclosed.

## 12. Limits
The two datasets are the same as before, collected by related tools, so this is not independent data. The
auditor weights and thresholds were set in the forward direction and are not tuned here. Models are trained
on a 15 percent sample of IDS2018, not its full size. The test files are two days of CICIDS2017. M1 uses a
different threshold rule from the forward RF. The forward RF has trees of about 6,800 nodes on average, which suggests a much smaller training sample than
M2 and M3 had; the reverse RF uses the full fitting split. Faults act on column positions, so which columns a fault
touches differs from the forward direction.
