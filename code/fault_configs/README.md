# Fault configurations

Partition names below are those of the run directories and configuration
files, which were kept unchanged because the held-out freeze records their hashes.

| Folder | Contents | Used in the manuscript |
|---|---|---|
| `development/` | F00 to F08 | development benchmark (24 configurations with the folders below) |
| `validation/` | F09 to F13 | development benchmark |
| `held_out/` | F14 to F17 | **development configurations despite the folder name** (named when an earlier plan reserved them for a held-out test; they were run and inspected with the others and are not held-out evidence) |
| `compound/` | F18 to F20 | development benchmark |
| `natural/` | N01 to N03 | development benchmark |
| `heldout_v1/` | H00 to H08 | the pre-registered held-out evaluation (frozen before any held-out file was loaded) |
| `semantic_dev/` | S00 to S06 | not reported: semantic-swap experiments kept for provenance; the manuscript does not evaluate a semantic layer |
| `semantic_held_out/` | S07 to S09 | not reported, as above |

Folders are retained so that every configuration that was ever run can be
traced; removing them would break the recorded hashes and the history.
Only `heldout_v1/` is held-out evidence.
