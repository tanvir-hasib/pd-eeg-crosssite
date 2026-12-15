# Cross-cohort resting EEG markers of Parkinson's disease

Analysis code for **"Resting EEG slowing in Parkinson's disease is consistent across three public cohorts"** (Hasib, manuscript under revision at *npj Parkinson's Disease*).

The same preprocessing and feature pipeline is applied, unchanged, to three public resting-state EEG cohorts of Parkinson's disease (PD). Group differences are pooled by random-effects meta-analysis, and classifiers are tested on a cohort they were not trained on.

## Datasets

All data are public on OpenNeuro. Nothing from the datasets is stored in this repository.

| Cohort | OpenNeuro | Version | Folder name expected under `DATA_ROOT` |
|---|---|---|---|
| San Diego | [ds002778](https://doi.org/10.18112/openneuro.ds002778.v1.0.5) | 1.0.5 | `Parkinson's_Dataset_UO_San_Diego` |
| New Mexico | [ds003490](https://doi.org/10.18112/openneuro.ds003490.v1.1.0) | 1.1.0 | `Auditory Oddball - ON OFF` |
| Iowa | [ds004584](https://doi.org/10.18112/openneuro.ds004584.v1.0.0) | 1.0.0 | `Parkinson's_Dataset_UO_Iowa_original` |

Download each dataset (e.g. with the AWS CLI: `aws s3 sync --no-sign-request s3://openneuro.org/ds002778 <folder>`) and rename the folders as above, or change the folder names in the *EDIT HERE* cells.

`data/ucsd_pd_clinical_mapped.csv` holds the per-session UPDRS-III scores and time since last dose for the San Diego patients. The values are transcribed from the patient-level table of George et al. (2013, *NeuroImage: Clinical* 3:261–270). They were matched to OpenNeuro subject IDs by age, sex, handedness and disease duration. Copy this file into the San Diego dataset folder before running.

## Repository layout

```
notebooks/
  pd_crosssite_paper.ipynb    # full analysis: features, meta-analysis, levodopa, cognition,
                              # generalisation, Tables 1-2, Figures 1-3, results summary
  pd_reviewer_checks.ipynb    # sensitivity analyses: Hartung-Knapp, leave-one-cohort-out,
                              # aperiodic fit range, theta-peak presence, sex, disease duration
  pd_revision_analyses.ipynb  # revision 1: reprocessing with ICA (ICLabel) and 4-s epochs,
                              # data quality by group, aperiodic-corrected theta, sample flow,
                              # medication vs the same controls, classifier transfer at matched
                              # training size, site discrimination, calibration, cognition,
                              # quality-covariate adjustment (Supplementary Tables S7-S12)
  pd_revision2_analyses.ipynb # revision 2: residual ocular/muscle artefact indices, effects
                              # adjusted for them, aperiodic exponent vs theta with and without
                              # ICA, cognition after ICA, calibration-slope bootstrap CIs,
                              # clinical variables in the datasets (Supplementary Tables S13-S15)
  pd_revision3_analyses.ipynb # revision 3: cohort weights and leave-one-out, common-channel average
                              # reference and current source density (CSD), alpha-frequency
                              # reliability (2-s vs 4-s ICC, Bland-Altman), Firth regression for
                              # alpha-peak absence, literature-only classifier, site information
                              # under each reference, spectra and calibration figures, package
                              # versions (Supplementary Tables S16-S21, Figs S2-S3)
scripts/
  make_manuscript_figures.py  # Figures 1-3 and Supplementary Fig. S1 from saved results
data/
  ucsd_pd_clinical_mapped.csv # San Diego clinical scores (see above)
```

## How to run

```bash
pip install -r requirements.txt
```

1. **`notebooks/pd_crosssite_paper.ipynb`**
   - Set `DATA_ROOT` (raw datasets) and `OUT_ROOT` (results) in the two *EDIT HERE* cells, then run all cells.
   - Features are cached per recording, so later runs only recompute what is missing.
   - The last cell writes `OUT_ROOT/pd_crosssite_followup/paper/results_for_manuscript.txt`, which holds every number reported in the paper.
2. **`notebooks/pd_reviewer_checks.ipynb`**
   - Set the same two paths and run all cells.
   - It needs no EEG reprocessing: it reads the saved features and cached spectra.
   - It writes `reviewer_checks/reviewer_checks.txt`.
3. **`notebooks/pd_revision_analyses.ipynb`**, **`notebooks/pd_revision2_analyses.ipynb`** and **`notebooks/pd_revision3_analyses.ipynb`**
   - Run in that order after the paper notebook, with the same two paths.
   - The first two re-run preprocessing with ICA (about 30 min each with 4 jobs); the third has no ICA (about 10-25 min). Results are cached per recording in `OUT_ROOT/pd_revision/`, `OUT_ROOT/pd_revision2/` and `OUT_ROOT/pd_revision3/`.
   - They need `mne-icalabel`, `onnxruntime` and `python-picard` (in `requirements.txt`).
   - They write `revision_results.txt`, `revision2_results.txt` and `revision3_results.txt`, which hold the numbers in the revised text and Supplementary Tables S7-S21. The third also writes Supplementary Figs S2 and S3 (`figS2_spectra.pdf`, `figS3_calibration.pdf`).
4. **`scripts/make_manuscript_figures.py`** (optional)
   - Run it to redraw the figures without rerunning the notebooks: `python scripts/make_manuscript_figures.py "<OUT_ROOT>" "<DATA_ROOT>"`.

Outputs are written as CSV tables and vector PDF figures to `OUT_ROOT/pd_crosssite_followup/paper/`.

## Pipeline summary

- **Preprocessing:** MNE-Python. The data are notch filtered at 60/120 Hz, band-pass filtered at 1–45 Hz and resampled to 250 Hz. Bad channels are interpolated, the data are re-referenced to the common average, and 2-s epochs are rejected by a robust peak-to-peak criterion.
- **Sensitivity preprocessing (revisions):** ICA (Picard) with ICLabel removal of eye, muscle, heart, line-noise and channel-noise components (probability ≥ 0.7); 4-s epochs; residual-artefact indices (Fp1/Fp2 1–4 Hz power, 30–40 Hz power over all channels and T7/T8); average reference recomputed from the 31 channels common to all montages; current source density (spherical splines, MNE defaults) on all or on the common channels.
- **Spectra:** Welch spectra are averaged over frontal, central and posterior regions. Features are:
  - relative band power and slowing ratios
  - robust aperiodic fits (3–40 Hz, 20–40 Hz, and 3–40 Hz with 4–13 Hz removed)
  - flattened-spectrum alpha peak and centre frequency
  - FOOOF 1.1 parameters
  - central beta bursts
- **Statistics:**
  - Age-adjusted Hedges' *g* per cohort, pooled by DerSimonian–Laird, with Hartung–Knapp and modified Hartung–Knapp intervals and Benjamini–Hochberg correction.
  - The medication effect is estimated with session order as a covariate (counterbalanced on/off designs), and patients on and off medication are also compared with the same controls (bootstrap difference in *g*), with Hartung–Knapp intervals for two cohorts and Holm correction.
- **Classification:** L2 logistic regression, evaluated by within-cohort repeated cross-validation and by testing on a held-out cohort, with training-size-matched comparisons, learning curves, calibration (Brier score, slope and intercept with bootstrap CIs) and a site-discrimination test on controls.

## Citation

If you use this code, please cite the paper (citation to be added on publication) and the three OpenNeuro datasets above.

## License

MIT (see `LICENSE`).

## Software environment

The results in the manuscript were produced with Python 3.10.11, MNE-Python 1.12.1, NumPy 2.2.6, SciPy 1.15.3, pandas 2.3.3, scikit-learn 1.7.2, statsmodels 0.15.0, FOOOF 1.1.1, mne-icalabel 0.10.0, python-picard 0.8.2, onnxruntime 1.23.2 and Matplotlib 3.10.9 (Windows). `pd_revision3_analyses.ipynb` prints the versions installed on your machine.
