import io
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
from matplotlib.transforms import Bbox

COLORS = {"Correct": "#0b4f9e", "Partially correct": "#7fb2ee", "Not correct": "#d9652b"}
NAMES = {"CardioCite": "CardioCite", "Kimi-K3.1-Pro": "Kimi K3.1 Pro",
         "Qwen4-35B-A3B": "Qwen4-35B-A3B", "gpt-oss-20b": "gpt-oss-20b"}
HEADING = "Expert Evaluation For {total} Questions"
WIDTH = 3.33
BAR = 0.23
FONT = "Arial"
TEXT_SIZE = 8
LEFT, TOP, RIGHT, BOTTOM = 0.015, 0.015, 0.02, 0
PNG_WIDTH = 480

INK = "black"
HERE = pathlib.Path(__file__).resolve().parent
EXCEL = HERE / "ExpertEvaluation.xlsx"


def read_counts():
    if not EXCEL.exists():
        sys.exit(f"STOP: put {EXCEL.name} into the folder {HERE}")
    for sheet in openpyxl.load_workbook(EXCEL, data_only=True).worksheets:
        head, *rows = sheet.iter_rows(values_only=True) if sheet.max_row > 1 else [()]
        if all(system in head for system in NAMES):
            break
    else:
        sys.exit(f"STOP: no sheet in {EXCEL.name} has the columns {', '.join(NAMES)}")
    rows = [(number, row) for number, row in enumerate(rows, 2) if row[0]]
    counts = {}
    for system, name in NAMES.items():
        marks = []
        for number, row in rows:
            mark = " ".join(str(row[head.index(system) + 1] or "").split()).capitalize()
            if mark not in COLORS:
                sys.exit(f"STOP: row {number}, {system}: the mark is '{mark}'")
            marks.append(mark)
        counts[name] = [marks.count(mark) for mark in COLORS]
    return counts, len(rows)


def draw(counts, total):
    plt.rcParams.update({"font.family": [FONT, "DejaVu Sans"], "font.size": TEXT_SIZE, "text.color": INK, "pdf.fonttype": 42})
    heading, above, below = 0.185 if HEADING else 0, 0.15, 0.27
    height = heading + above + BAR * len(counts) + below
    fig = plt.figure(figsize=(WIDTH, height))
    title = fig.text(0.5, 1, HEADING.format(total=total), ha="center", va="top", fontsize=TEXT_SIZE + 1.5, fontweight="bold")
    ax = fig.add_axes([0.25, below / height, 0.75, BAR * len(counts) / height])
    for line, numbers in enumerate(counts.values()):
        start = 0
        for number, color, ink in zip(numbers, COLORS.values(), ["white", "#0b0b0b", "white"]):
            if number:
                ax.barh(line, number, 1, left=start, color=color, edgecolor="white", linewidth=1)
                ax.text(start + number / 2, line, number, ha="center", va="center_baseline",
                        color=ink, fontweight="bold", fontsize=TEXT_SIZE + 0.5)
            start += number
    ax.set_yticks(range(len(counts)), list(counts), fontweight="bold")
    ax.set_ylim(len(counts) - 0.5, -0.5)
    ax.set_xlim(0, total)
    ax.set_xticks(range(0, total + 1, 5), range(0, total + 1, 5), fontweight="bold")
    ax.set_xlabel("Number of questions", fontweight="bold", labelpad=1.5)
    ax.get_xticklabels()[0].set_ha("left")
    ax.get_xticklabels()[-1].set_ha("right")
    ax.tick_params(length=0, pad=2.5)
    ax.spines[:].set_visible(False)

    longest = max(label.get_window_extent().width for label in ax.get_yticklabels()) / fig.dpi + 2.5 / 72
    left = longest / WIDTH
    ax.set_position([left, below / height, 1 - left, BAR * len(counts) / height])
    title.set_x((left + 1) / 2)
    point = 1 / 72 / WIDTH

    fig.legend([plt.Rectangle((0, 0), 1, 1, color=color) for color in COLORS.values()], list(COLORS), loc="upper center",
               bbox_to_anchor=(left + point, 0, 1 - left - 1.5 * point, 1 - heading / height), bbox_transform=fig.transFigure,
               ncols=len(COLORS), frameon=False, handlelength=0.9, handleheight=0.9, handletextpad=0.4,
               columnspacing=1, borderpad=0, borderaxespad=0, mode="expand")
    edge = edge_of_ink(fig)
    edge = Bbox([[edge.x0 - LEFT, edge.y0 - BOTTOM], [edge.x1 + RIGHT, edge.y1 + TOP]])
    for ending in ("pdf", "png"):
        fig.savefig(HERE / f"selected_plot.{ending}", dpi=PNG_WIDTH / edge.width, bbox_inches=edge)


def edge_of_ink(fig, dpi=1200, around=0.2, inside=0.002):
    page = io.BytesIO()
    width, height = fig.get_size_inches()
    fig.savefig(page, format="png", dpi=dpi, bbox_inches=Bbox([[-around, -around], [width + around, height + around]]))
    page.seek(0)
    ink = (plt.imread(page)[..., :3] < 0.9).any(axis=2)
    rows, columns = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    top = height + around
    return Bbox([[columns[0] / dpi - around, top - (rows[-1] + 1) / dpi + inside],
                 [(columns[-1] + 1) / dpi - around - inside, top - rows[0] / dpi]])


counts, total = read_counts()
for name, numbers in counts.items():
    print(f"{name:15}", "  ".join(f"{mark}: {number}" for mark, number in zip(COLORS, numbers)))
draw(counts, total)
print("Saved: selected_plot.pdf and selected_plot.png")
