# Update the DT-SPM code

Repository: [RichardLiuCoding/Publications/DT-SPM](https://github.com/RichardLiuCoding/Publications/tree/main/DT-SPM). The dataset ZIP is not part of the repository. `dataset_config.json` records its addresses, size, and SHA-256.

## Before a commit

If you edit code or documentation, refresh the code manifests and check them:

```bash
python build_archives.py --manifests-only
python verify_package.py --part code
python -m unittest discover -s tests
```

Without `--manifests-only`, `build_archives.py` also writes `DT-SPM_R2_code_and_data.zip`, the file of the Zenodo record, to `dist/`, which Git ignores. It holds the code files and the installed dataset, so install the dataset first; each dataset file is checked against `MANIFEST_data.sha256` before it goes into the ZIP. The code manifests list the code files only, whether or not the dataset is installed. The dataset manifest must not change. A new dataset needs a new archive, checksum, and version.

## Commit

The repository holds several projects. Commit only the `DT-SPM` folder:

```bash
git status --short -- DT-SPM
git add -- DT-SPM
git diff --cached --stat -- DT-SPM
git commit -m "Describe the change" -- DT-SPM
```

## Check the public version

Clone the repository into a new folder, follow `README.md`, and run:

```bash
python verify_package.py --part code
python download_dataset.py
python verify_package.py
python run_reproduction.py --stage fd --run-dir runs/upload_check
```

For a complete numerical validation, run all stages and then `compare_results.py`, as described in the README. [DEPOSITION_CHECKLIST.md](DEPOSITION_CHECKLIST.md) lists the release tag, the DOI, and the licences.
