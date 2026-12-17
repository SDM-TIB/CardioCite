# Expert Evaluation

This folder contains the data and the code to reproduce **Figure 3.b (CardioCite: Expert Evaluation)** of the paper.

## Overview

A clinical expert evaluated the answers of four systems to the same 20 questions, 80 answers in total. The questions concern guideline recommendations in cardiology. They ask for the class of recommendation, the level of evidence, or the recommended intervention. The expert marked each answer as *Correct*, *Partially correct* or *Not correct*.

## Results

| System | Correct | Partially correct | Not correct |
|---|---|---|---|
| CardioCite | 20 | 0 | 0 |
| Kimi K3.1 Pro | 12 | 2 | 6 |
| Qwen4-35B-A3B | 6 | 5 | 9 |
| gpt-oss-20b | 6 | 4 | 10 |

## Contents

| File | Description |
|---|---|
| `ExpertEvaluation.xlsx` | Questions, answers of all systems, and the marks of the expert |
| `selected_plot.py` | Reads the marks, counts them, and draws the figure |

## Reproducing the Figure

The code requires Python 3.10 or newer and was tested with Python 3.10 and 3.13.

```
git clone https://github.com/SDM-TIB/CardioCite
cd CardioCite/visualisation/expert_evaluation
pip install matplotlib openpyxl
python selected_plot.py
```

The script prints the counts shown above and saves the figure as `selected_plot.pdf` and `selected_plot.png`.

## Data Description

Each row of the Excel file is one question.

| Column | Content |
|---|---|
| `Questions` | The clinical question |
| `CardioCite`, `Qwen4-35B-A3B`, `gpt-oss-20b`, `Kimi-K3.1-Pro` | The answer of each system |
| `Expert Evaluation`, `Expert Evaluation 2`, `Expert Evaluation 3`, `Expert` | The mark for the answer in the column to the left |
| `BRINK answers`, `BRINK with Expert Evaluation` | Not used for the figure |

