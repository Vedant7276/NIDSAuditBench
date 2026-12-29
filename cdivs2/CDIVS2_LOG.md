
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
