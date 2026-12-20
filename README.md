# AI Cyber Threat Intelligence Platform

A machine learning project for network intrusion detection using the CICIDS2017 dataset. This repository holds research work on classifying network flows as benign or as one of 14 attack types using Random Forest and XGBoost.

This is a research repo, not a deployed product. It started as an academic question: can flow-level features alone tell a malicious connection from a normal one? The short answer is yes, at least on this dataset. The longer answer, including where that breaks down, is in the notebook and the paper.

## Repository layout

| Path | What it is |
| --- | --- |
| `notebooks/AI_CTI_Project.ipynb` | Main experiment notebook: data loading, cleaning, modeling, evaluation |
| `paper/AI_CTI_Research_Paper.pdf` | Short IEEE-style paper describing the approach and results |
| `presentation/AI_Cybersecurity_IEEE_Presentation.pptx` | Slides version of the paper |
| `figures/architecture.png` | System architecture diagram used in the paper |
| `figures/confusion_matrix.png` | Confusion matrix produced by the notebook |
| `requirements.txt` | Python libraries needed to run the notebook |

## The dataset

CICIDS2017 is an intrusion detection benchmark created by the Canadian Institute for Cybersecurity. It contains about 2.8 million labeled network flows captured over five days in a controlled environment. Each flow has 78 numeric features such as packet counts, flow duration, flag counts, and inter-arrival times. Flows are labeled either BENIGN or as one of 14 attack types (DoS variants, PortScan, DDoS, brute force, XSS, SQL injection, and others).

Two things about this dataset matter for interpretation:

- It is heavily imbalanced. BENIGN flows make up about 80 percent of rows, and rare classes like Heartbleed have only a handful of examples.
- Traffic was generated in a lab, so it is cleaner than live production traffic. Accuracy here should not be read as field performance.

Download the dataset archive from the official page: <https://www.unb.ca/cic/datasets/ids-2017.html>. The file is about 5 GB, so it is not committed to this repository.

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

2. Download `MachineLearningCSV.zip` and place it at `data/MachineLearningCSV.zip` inside this folder.
3. Launch the notebook and run it from the top:

   ```bash
   jupyter notebook notebooks/AI_CTI_Project.ipynb
   ```

The notebook extracts the archive, concatenates the per-day CSV files, cleans the data, samples 200,000 rows, and trains Random Forest and XGBoost classifiers. The full run takes a few minutes on a typical laptop and needs roughly 4 to 6 GB of RAM for the initial load.

## Approach

The pipeline is straightforward and deliberately kept simple:

1. Load and concatenate the eight daily CSV files.
2. Strip stray whitespace from column names, replace infinite values with NaN, and drop rows with missing values.
3. Sample 200,000 rows with a fixed seed so the experiments stay tractable.
4. Encode the label column and split the data 80/20.
5. Train two ensemble models: Random Forest (100 trees) and XGBoost (50 shallow trees).
6. Compare accuracy and inspect confusion matrices, feature importances, and ROC curves.

## Results

On the 200,000-row sample with an 80/20 split:

| Model | Accuracy |
| --- | --- |
| Random Forest | 99.79% |
| XGBoost | 99.70% |

Both models classify the majority classes almost perfectly. The hard cases are the rare attacks. For example, recall on the tiny Web Attack classes is noticeably lower, which is expected when a class has a few dozen training examples at most. High aggregate accuracy hides weak performance on minority classes, so I report the numbers alongside that caveat.

## Limitations

- Single dataset. Everything is validated on CICIDS2017. What works on lab traffic may not transfer to another network without retraining.
- Class imbalance. Rare attacks are under-represented. Macro-averaged metrics tell a less flattering story than the weighted average.
- Sampled subset. Training uses 200,000 of the 2.8 million rows to keep compute reasonable. A full-data run could shift the numbers slightly.
- No temporal holdout. The data was split randomly, not by capture time, so leakage between nearby flows is possible.
- Not deployed. This is analysis code, not a real-time detection service.

## What is gitignored

The dataset archive (about 5 GB) and anything generated during runs are ignored. See `.gitignore`.

## Author

Kashish Kalim Shaikh  
Savitribai Phule Pune University  
ashaikh50304@gmail.com
