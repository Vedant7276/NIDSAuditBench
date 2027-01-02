# Stronger third-party baselines: distribution expectations and drift comparators (protocol v1.0, binding once tagged)

Status: written 2027-01-02 before any variant of this protocol is run on Tue-20-02 or Wed-21-02. Binding from the git
tag baselines2-binding. Results are reported whatever they are. No rule below changes after the tag.

## 1. Question
The first baseline round (BASELINES_Protocol.md, tag baselines-results) used Great Expectations (GE) with a column
list, range and null expectations and TFDV with schema checks, and it left out GE distribution expectations and TFDV
drift comparators (its section 7). This round adds them, so that the third-party baselines are composed as strongly as
their documented features allow without labels. It is descriptive. There is no endpoint, and CDIVS 2.0 is not re-opened.

## 2. Inputs (unchanged from BASELINES_Protocol section 2)
- The frames exported for the first baseline round (19 configurations per file: the 15 design-invalid ones, K00 with
  sample seeds 42, 43, 44 and K19 seed 42), replication 0, 20,000 rows, Tue-20-02 and Wed-21-02, already checked against
  the archived validator inputs with zero mismatches. The frames are not rebuilt. Their file hashes are recorded at the
  freeze (FREEZE_HASHES_BASELINES2.txt), so that the frames of this round are fixed before any variant is run on them.
- Reference: reference_stats_cicids2017_train.npz (names, training minimum and maximum, the 20,000-row training
  sample). Frames and reference are cast to float64.

## 3. Variants (fixed; thresholds come from the reference or from a fixed grid, never from an evaluation file)
Every variant is a composed suite. The file is flagged if any check fails.
- GE-full(t), t in {0.01, 0.05, 0.10, 0.20, 0.30, 0.50, 0.75, 1.00}: the ordered column list, range (training min and max, mostly 0.95) and not-null
  (mostly 0.99) expectations of the first round, plus for every feature ExpectColumnQuantileValuesToBeBetween at
  quantiles 0.05, 0.25, 0.50, 0.75 and 0.95, each between q_ref - t*(max_ref - min_ref) and q_ref + t*(max_ref - min_ref),
  where q_ref is the quantile of the reference sample. Features with max_ref = min_ref get the interval [q_ref, q_ref].
- TFDV-full(j), j in {0.05, 0.10, 0.20, 0.30, 0.50, 0.70, 0.90, 1.00}: the TFDV-tol-domain schema of the first round (presence min_fraction 0.99, no
  one-value shape constraint, float domain equal to the training minimum and maximum) plus, for every feature, a drift
  comparator with jensen_shannon_divergence threshold j, checked with validate_statistics(frame statistics, schema,
  previous_statistics = statistics of the reference sample).
- TFDV-drift-only(j), same j: the schema of TFDV-tolerant (presence min_fraction 0.99, no shape constraint, no float
  domain) plus the same drift comparators, so that drift alone is visible without the domain rule.
Calibrated variants (fixed rule, using only the development file Wed-14-02, never an evaluation file): in each of the
three families (GE-full, TFDV-full, TFDV-drift-only) the calibrated variant is the smallest threshold of the grid at
which none of the 4 clean frames of Wed-14-02 (K00 seeds 42, 43, 44 and K19 seed 42) is flagged; if no threshold
qualifies the family has no calibrated variant. This mirrors a user who tolerates the shift between two benign days.
All 8 + 8 + 8 = 24 variants are reported, the three calibrated ones are marked, and none is selected afterwards. The six earlier variants stay as reported in
baselines-results and are copied from there, not rerun.

## 4. Outcomes (descriptive)
For each variant: configurations detected on both files (of 15) with a Wilson 95% interval; detections per file;
control observations flagged (of 8) with a Wilson interval; the same by category (order 3, structure 2, value 7,
semantic 1, compound 2); the reasons or failing expectation types. Comparison columns are copied from analysis_fresh.txt
(model M2) and baselines_analysis.txt, not recomputed. The script is code/analyze_baselines3.py.
One descriptive statement is fixed in advance: a variant is called competitive if it detects at least 10 of 15
configurations and flags 0 of 8 control observations (for comparison, R+CDIVS detected 10 of 15 and flagged 1 of 8
controls on model M2 in CDIVS 2.0). The number of competitive variants, possibly none, is reported.

## 5. Expectations stated before running (not endpoints)
They come from the behaviour of the Drift validator (flags every control) and of TFDV-tol-domain (flags every frame).
- At the tight end of each grid (GE-full t <= 0.10, TFDV j = 0.05) almost every control is flagged, because the shift
  between benign days exceeds those tolerances (first seen on Wed-14-02, section 6).
- The calibrated variants flag few or no controls and detect few of the value faults, because the tolerance that
  admits a benign day also admits most value faults. The calibrated TFDV-drift-only variant is expected to detect
  nothing, and the calibrated GE-full variant to behave like the first-round GE suite.
- At most one or two variants are expected to be competitive as defined above; it may be none.
These may be wrong.

## 6. Development disclosure
Nothing of this round has been run on any evaluation frame. Machinery (tool versions, the drift-comparator API, the
quantile expectation API) was tested on the development file Wed-14-02 only. First development run, with the grids
t in {0.01, 0.05, 0.10} and j in {0.05, 0.10, 0.20}: all nine variants flagged all 19 frames, including the 4 clean
ones. A pandas check of the same clean frame against the reference showed that 26 of 78 features had a quantile
deviating by more than 10 percent of the training range, so this is real shift between CICIDS2017 and a benign
IDS2018 day and not a tool artefact. In response, before the tag, the grids were widened to those of section 3 and the
calibration rule of section 3 was added. The calibration uses Wed-14-02 only. Second development run (GE t up to 1.00,
TFDV j up to 0.50): only GE-full at t = 1.00 cleared the four clean frames, and it flagged 5 of the 15 faults (K01, K02,
K03, K08, K16), so its quantile check can no longer fire; every TFDV variant up to j = 0.50 flagged all clean frames. A
direct TFDV check on a clean frame showed Jensen-Shannon divergences between 0.55 and 1.0 (scale 0 to 1) on several
features, Fwd Header Length at 1. The TFDV grid was therefore extended to j = 1.00, where the drift check cannot fire, so
that the calibration rule can end at a vacuous check, as GE does. Third development run (final grids, script hash
9161090f): GE-full calibrates at t = 1.00 (5 of the 15 faults flagged, no clean frame); TFDV-drift-only calibrates at
j = 1.00 and flagged none of the 19 frames, so it detects nothing by construction; TFDV-full has no calibrated variant
because its domain rule flags every frame at every j. The third development output is committed at the freeze as
baselines2_dev_wed14.json because the calibration rule reads it; the earlier development outputs are not kept.

## 7. Limits
- The grids are small and fixed; other thresholds could separate the controls from the faults on these files. The
  grids are not tuned on the evaluation files and this cannot be shown to be the best any user could do.
- Drift comparators work on marginal distributions only. Faults that keep the marginals (for example the order faults
  when columns swap positions of similar scale) are invisible to them unless the column list is also checked; GE-full
  includes the column list and TFDV-full does not, which is stated and not corrected.
- One file pair, one dataset pair, 15 faults, 8 control observations, replication 0. The reverse-direction files are not
  covered. The intervals are wide.

## 8. Procedure
1. Freeze this protocol, the scripts (code/run_baselines3.py, code/analyze_baselines3.py), the development output
(baselines2_dev_wed14.json, used by the calibration rule) and the frame hashes; tag baselines2-binding. 2. Run run_baselines3.py in bl_env on both frame folders. 3. Run analyze_baselines3.py.
4. Commit the outputs and tag baselines2-results. No reruns. A tool failure on a fresh frame and any machinery fix are
disclosed and no rule above changes. Software: Great Expectations 1.25.0, TFDV 1.22.0, as in the first round.
