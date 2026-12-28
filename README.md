# AI Cyber Threat Intelligence Platform

Read the paper: [corrected copy](paper/AI_CTI_Research_Paper_corrected.pdf), with Fig. 2 withdrawn

Network intrusion detection on CICIDS2017: can flow-level features alone separate benign traffic from attacks? I compare Random Forest and XGBoost as a research project, not a deployed product.

## Problem

I work with CICIDS2017, a public benchmark of labeled network flows, and ask whether flow-level features alone can classify a connection as benign or as one of 14 attack types. The repository holds the experiment notebook, the paper, the presentation slides, and a leakage audit script.

## Figures

![System architecture](figures/architecture.png)

The architecture diagram used in the paper.

An earlier version showed a confusion matrix here. It has been removed. It did not come from the notebook: it was labelled Random Forest, its cells imply about 96% accuracy instead of 99.79%, and it shows more than 900 Infiltration flows when the full dataset has 36. The same figure was Fig. 2 in the original paper. The corrected copy withdraws it.

## Dataset and approach

CICIDS2017 is an intrusion detection benchmark created by the Canadian Institute for Cybersecurity. It contains about 2.8 million labeled flows captured over five days in a controlled lab. Each flow has 78 numeric features such as packet counts, flow duration, flag counts, and inter-arrival times. Flows are labeled either BENIGN or as one of 14 attack types (DoS variants, PortScan, DDoS, brute force, XSS, SQL injection, and others).

The pipeline is deliberately simple:

1. Concatenate the eight daily CSV files from the MachineLearningCSV.zip release into one frame.
2. Clean: strip stray whitespace from column names, convert infinite values to NaN, drop rows with missing values.
3. Sample 200,000 rows with a fixed seed (42) so the experiments stay tractable and reproducible.
4. Encode the label column with a LabelEncoder.
5. Split 80/20 for training and test.
6. Train two tree ensembles: Random Forest (100 trees) and XGBoost (50 shallow trees).
7. Compare accuracy and inspect confusion matrices, feature importances, and ROC curves.

Two things about the data matter for interpretation:

- It is heavily imbalanced. BENIGN flows make up about 80 percent of rows, and rare classes like Heartbleed have only a handful of examples.
- Traffic was generated in a lab, so it is cleaner than live production traffic. Accuracy here should not be read as field performance.

## Results

**These are recorded figures and have not been independently reproduced.** The notebook is committed without outputs, and the random split allows near-identical flows on both sides. Treat them as an upper bound until the audit below has been run.

On the 200,000-row sample with an 80/20 split, from the original recorded run:

| Model | Accuracy |
| --- | --- |
| Random Forest | 99.79% |
| XGBoost | 99.70% |

This is an internal comparison between the two models, not a comparison against external baselines. Both classify the majority classes almost perfectly. The headline accuracy is not the whole story: because the data is imbalanced, per-class precision and recall matter more than the aggregate. The hard cases are the rare attacks. For example, recall on the tiny Web Attack classes is noticeably lower, which is expected when a class has a few dozen training examples at most. I report the numbers alongside that caveat.

## Leakage audit

`audit/leakage_audit.py` retrains the Random Forest and reports how much of the score survives fairer tests: test rows with no copy in training, a deduplicated split, and a split by day. It also scores two baselines (always predict the majority class, and destination port alone) and draws confusion matrices from its own predictions.

```bash
python audit/leakage_audit.py data/MachineLearningCSV.zip
```

Results are written to `audit/output/`. No audit results are published here yet.

## How to run

The notebook expects the dataset archive at `data/MachineLearningCSV.zip`. Steps:

1. Create a virtual environment and install dependencies:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate      # on Windows
   source .venv/bin/activate    # on macOS/Linux
   pip install -r requirements.txt
   ```

   The analysis code needs only the packages in requirements.txt. To open the notebook, also install a notebook frontend: `pip install jupyter` (or use JupyterLab).

2. Download `MachineLearningCSV.zip` from the official CICIDS2017 page (<https://www.unb.ca/cic/datasets/ids-2017.html>) and place it at `data/MachineLearningCSV.zip` inside this folder. The file is about 5 GB, so it is not committed. See `.gitignore`.

3. Run the notebook from the top:

   ```bash
   jupyter notebook notebooks/AI_CTI_Project.ipynb
   ```

   To run it headlessly and produce an executed copy:

   ```bash
   jupyter nbconvert --to notebook --execute notebooks/AI_CTI_Project.ipynb --output executed_notebook.ipynb
   ```

The notebook extracts the archive, concatenates the per-day CSV files, cleans the data, samples 200,000 rows, and trains Random Forest and XGBoost classifiers. The full run takes a few minutes on a typical laptop and needs roughly 4 to 6 GB of RAM for the initial load.

## Limitations

- Class imbalance. Rare attacks are under-represented. Macro-averaged metrics tell a less flattering story than the weighted average.
- Single dataset. Everything is validated on CICIDS2017 alone. What works on lab traffic may not transfer to another network without retraining.
- Random, non-temporal split. The data was split randomly, not by capture time, so leakage between nearby flows is possible and the scores are flattered.
- Sampled subset. Training uses 200,000 of the 2.8 million rows to keep compute reasonable. A full-data run could shift the numbers slightly.
- Lab traffic. The benchmark was generated in a controlled environment, so field performance will differ.
- Not deployed. This is analysis code, not a real-time detection service.
- Metrics are from the original recorded run. The notebook is committed without saved outputs, so the numbers above come from that run. To reproduce them, download the dataset and execute the notebook as described above.

## License

This repository does not currently include a license file. No license is granted, and all rights are reserved by default.

## Author

Kashish Kalim Shaikh
Savitribai Phule Pune University
ashaikh50304@gmail.com
