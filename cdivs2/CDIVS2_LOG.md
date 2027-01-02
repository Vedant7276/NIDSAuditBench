
## 2026-12-28 pre-freeze record (no model, fault or validator run on a fresh file)
- Protocol v1.11 (SHA-256 955ba65b1b084afef1d66ccd1476f1b45bd64077fe4c3301a7915e33eab3b7e8) and freeze_v2.py committed as 1e07766.
- Freeze report pass (nothing written): K00 seed-42 raw non-numeric count 0 on both files. Overall SHA-256 of the hash list cff72a555385bc14399f5b7dbda9783203b05e5ab5a9cebb7514fd9cc96de49c.
- Evaluation files: Tue-20-02 Thuesday-20-02-2018_TrafficForML_CICFlowMeter.csv SHA-256 7287a4d7740a1dddbf330ceb2beb6a4889d33ba63674558a68b5eb50d16711df (4054925350 bytes); Wed-21-02 Wednesday-21-02-2018_TrafficForML_CICFlowMeter.csv SHA-256 a5f4a1c2689e0aa6566c03a58466de9c407c0be0cbd3cc69306544026611be04 (328893673 bytes).
- Header-only observation (allowed by Section 3): Tue-20-02 has 84 columns after mapping, Wed-21-02 has 80. The four extra Tue-20-02 columns are Flow ID, Src IP, Src Port, Dst IP; the development files do not have them. The per-file header profile of Section 3 covers this.
- Development-file check (cdivs2/dev_checks/check_extras.py, Wed-14-02 sample, seed 42): inserting four columns with these names into the raw frame leaves the K00 verdict, PVS, sub-scores and reason codes of M1, M2 and M3 identical. No amendment.

## Public preregistration and binding tag (2026-12-29)

- Zenodo record: https://zenodo.org/records/25724728
- Version DOI: 10.5281/zenodo.25724728 (concept DOI 10.5281/zenodo.25724727)
- Published: 2026-12-29, access Public, license CC-BY-4.0, version v1.11
- Protocol v1.11 SHA-256: 955ba65b1b084afef1d66ccd1476f1b45bd64077fe4c3301a7915e33eab3b7e8
- Overall SHA-256 of FREEZE_HASHES_V2.txt: cff72a555385bc14399f5b7dbda9783203b05e5ab5a9cebb7514fd9cc96de49c
- Code repository was private at the time of posting.
- No fresh evaluation file (Tue-20-02, Wed-21-02) was run before this record and the tag cdivs2-binding.
- Fault list, thresholds and primary decision rule are fixed as in protocol v1.11.

## Results run, diagnostics and results archive (2026-12-29)

- Fresh files Tue-20-02 and Wed-21-02 were run after the cdivs2-binding tag (72ed8ad); eval file hashes matched the freeze record.
- Primary endpoint NOT MET (M2: R+CDIVS 10/15, R 6/15, 1 of 8 controls flagged by R+CDIVS and not R). Outputs at tag cdivs2-results (92562ee).
- Exploratory analyses after the result: diag_controls.py (check G on controls, 62b07a7) and weight_sensitivity.py (8840044). They do not change the verdict.
- Results archive: Zenodo DOI 10.5281/zenodo.25741177 (CDIVS2_results_v1.zip, SHA-256 e97f6b40860ebd0dc5d92966d7204bc87b4674329f3ee6633fb166461b38437d), related to the pre-registration 10.5281/zenodo.25724728.

## Threshold-intervention test of check G: freeze, run and results (2026-12-30)

- Follow-up to the CDIVS 2.0 evaluation. Protocol v1.0 (CDIVS3_2x2_Protocol.md), script code/run_2x2.py and FREEZE_HASHES_2X2.txt (overall SHA-256 bac8239936f00b8d26eada499b24dbe3356741e5575c2a0370f2bbdf02856e94) were committed as 309253e and tagged twoby2-binding; commit and tag were pushed to GitHub before the run. Zenodo record of the same files: 10.5281/zenodo.25777398.
- Development before the freeze: dry runs only on Wednesday-14-02-2018 (M2, replication 1). The recalibration rule was changed once, from the F1 score of the attack class to balanced accuracy, after the first dry run chose a threshold of 0.0001 percent. No run on Wed-21-02 or Tue-20-02 with this script before the freeze.
- Run once on Wed-21-02-2018 (M1, M2, M3; replications 1 to 3; K00 and K04; deployed and recalibrated threshold): 36 cells, no errors.
- Primary endpoint P1 MET (6 of 6 model-replications). P2 held (integrity alert on K04 at both thresholds); invariance check OK. P3 (M1, descriptive) not met: G3 fired at the recalibrated threshold (M1 ranks the file inverted, ROC-AUC about 0.11).
- Outputs at tag twoby2-results (61f75f6). Results archive: Zenodo DOI 10.5281/zenodo.25784307 (CDIVS2_2x2_results_v1.zip, SHA-256 4b5fa298f9badb07cbdd428bdfc49b3099d7b5d5913c110d7273f4625618563a), continues 10.5281/zenodo.25777398.
- Manuscript: new Section V-J; the CDIVS 2.0 endpoint (NOT MET) is unchanged.

## Third-party validator baselines: freeze, run and results (2026-12-31)
Protocol frozen at commit 532e7f9 (tag baselines-binding) before any run on the fresh files. Frames rebuilt and checked against the archive (38 of 38 matched), baselines run once, results at commit 0dd0fb0 (tag baselines-results). Development file Wed-14-02 was used to test the machinery; changes made there are disclosed in protocol section 6 (float64 cast, TFDV tolerant forms). Two stated expectations were wrong (TFDV default flagged controls on one file only; TFDV with a domain did not flag every frame).

## Replication of the threshold-intervention test on Tue-20-02 (2026-12-31)
Protocol frozen at commit 95b24b2 (tag twoby2-rep-binding) before the run. File chosen from archived label-based quantities (M3 collapsed at its deployed threshold with ROC-AUC 0.926; M2 ineligible; M1 healthy). The run was interrupted after two replications (cause not recorded, probably computer sleep) and the third replication was run in a second invocation of the same frozen script before any result had been inspected. Results at commit 60caecb (tag twoby2-rep-results): P1-rep MET 3 of 3 for M3; P2 held; M1 did not fire G3 at either threshold.

## 2026-12-31 False-alarm study

Protocol frozen (tag fa-binding, commit 469ba5e). Runs: harness2.py once per file (Tue-20-02 18:39 start, Wed-21-02 18:41 start local time), 63 output files each, no interruption. Analysis: analyze_fa.py, reproduction check OK for all six pairs. Results committed with tag fa-results (commit eb8c8f5). Outputs: fa_tue20/, fa_wed21/, fa_tue20.log, fa_wed21.log, fa_analysis.txt.

## 2027-01-01 Screen of fresh files for a second M2 test

Protocol frozen (tag screen-binding, commit d0c412c). Harness run once per file on Thu-22-02, Fri-23-02, Wed-28-02, Thu-01-03 and Fri-02-03 (K00, seed 42), then screen_m2.py once. No file qualifies for M2. Results committed with tag screen-results (commit 5ba14bb).

## Reverse-direction replication

Frozen (rev-binding, e643d6c), models trained (rev-models, 2486805), single run of each test file (rev-results, 1bade00). Primary endpoint not met: R+CDIVS 10 of 15, R 10 of 15. CDIVS 7 of 15, 0 of 8 controls; range check flagged 4 of 8 controls. See README section 15.

## Stronger baselines round

Frozen (baselines2-binding, bb2ed53), single run (baselines2-results, 4d3d41c). 0 of 24 variants competitive; calibrated Great Expectations 5 of 15 with 0 of 8 controls, calibrated TFDV drift-only 0 of 15 with 0 of 8 controls. See README section 16.
