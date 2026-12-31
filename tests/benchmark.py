"""ANALYSIS EXPERIMENTS: run on your own computer:  python tests/benchmark.py

Creates results/*.csv, results/graphs/*.png and results/TextLens_Analysis.xlsx.
Takes a few minutes, because the slow algorithms are really run at full size.
"""
import csv
import platform
import random
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.styles import Alignment, Font, PatternFill

from textlens import algorithms as alg
from textlens.analysis_module import measure, peak_memory
from textlens.core import AUTO, check_document, class_matrix
from textlens.input_module import make_document
from textlens.output_module import export_csv

RESULTS = ROOT / "results"
GRAPHS = RESULTS / "graphs"
NAMES = list(alg.SINGLE_PATTERN)
STYLE = {"Naive": ("o", "#d62728"), "KMP": ("s", "#1f77b4"), "Boyer-Moore": ("^", "#2ca02c"),
         "Rabin-Karp": ("D", "#ff7f0e"), alg.MULTI: ("v", "#9467bd"), AUTO: ("*", "#000000")}
M = 10
rng = random.Random(7)


def random_text(n):
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(n))


def inputs(name, case, n, m=M):
    """The input that causes the best / average / worst case of each algorithm."""
    if case == "average":
        return random_text(n), random_text(m)
    text = "a" * n
    if case == "best":
        return text, "b" * m if name in ("Boyer-Moore", "Rabin-Karp") else "b" + "a" * (m - 1)
    if name in ("Boyer-Moore", "Rabin-Karp"):
        return text, "a" * m                       # every shift matches completely
    return text, "a" * (m - 1) + "b"               # mismatch only at the last character


def predicted(name, case, n, m=M):
    """Comparisons predicted by the analysis (None where only an order is known)."""
    full = m * (n - m + 1)
    return {("Naive", "best"): n - m + 1, ("Naive", "worst"): full,
            ("KMP", "best"): n, ("KMP", "worst"): 2 * n,
            ("Boyer-Moore", "best"): n // m, ("Boyer-Moore", "worst"): full,
            ("Rabin-Karp", "best"): 0, ("Rabin-Karp", "worst"): full}.get((name, case))


def cases_experiment():
    rows = []
    for case in ("best", "average", "worst"):
        for n in (100, 1_000, 10_000, 100_000):
            for name in NAMES:
                text, pattern = inputs(name, case, n)
                result, ms = measure(alg.SINGLE_PATTERN[name], text, pattern, repeat=5)
                assert result.positions == alg.brute_force_positions(text, pattern)
                rows.append({"case": case, "n": n, "m": M, "algorithm": name,
                             "comparisons": result.comparisons, "predicted": predicted(name, case, n),
                             "hash_updates": result.hash_updates, "time_ms": round(ms, 4)})
    return rows


def quadratic_experiment():
    """Lecture 9: when m = n/2 the naive method takes Theta(n^2)."""
    rows = []
    for n in (100, 500, 1_000, 5_000, 10_000):
        for name in NAMES:
            text, pattern = inputs(name, "worst", n, n // 2)
            result, ms = measure(alg.SINGLE_PATTERN[name], text, pattern, repeat=1 if n > 1000 else 3)
            rows.append({"n": n, "m": n // 2, "algorithm": name,
                         "comparisons": result.comparisons, "time_ms": round(ms, 3)})
    return rows


def two_documents(n):
    """Two documents of n words; 20% of the submission is one block copied from the source."""
    vocabulary = [random_text(rng.randint(3, 9)) for _ in range(5_000)]
    source = [rng.choice(vocabulary) for _ in range(n)]
    mine = [rng.choice(vocabulary) for _ in range(n)]
    block = n // 5
    mine[n // 2:n // 2 + block] = source[:block]
    return make_document("a.txt", " ".join(mine)), make_document("b.txt", " ".join(source))


def document_experiment():
    rows = []
    for n in (100, 1_000, 3_000, 10_000, 50_000):
        mine, source = two_documents(n)
        engines = [AUTO, alg.MULTI] if n > 10_000 else [AUTO, alg.MULTI] + NAMES
        for name in engines:
            repeats = 5 if name in (AUTO, alg.MULTI) else 1        # best of 5 for the fast ones
            result = min((check_document(mine, [source], 5, name) for _ in range(repeats)),
                         key=lambda r: r.time_ms)
            rows.append({"words": n, "algorithm": name, "comparisons": result.comparisons,
                         "hash_updates": result.hash_updates, "time_ms": round(result.time_ms, 2),
                         "copied_percent": round(result.copied_percent, 2)})
            print(f"  n={n:>6,} {name:<26}{result.time_ms:>12.1f} ms", flush=True)
    return rows


def space_experiment():
    """Extra memory used by each algorithm (pattern that never matches)."""
    rows, text = [], "a" * 100_000
    for m in (10, 100, 1_000, 10_000):
        pattern = "b" * m
        for name in NAMES:
            rows.append({"m": m, "algorithm": name,
                         "bytes": peak_memory(alg.SINGLE_PATTERN[name], text, pattern),
                         "stored_entries": alg.SINGLE_PATTERN[name](text, pattern).aux_items})
    return rows


def modulus_experiment():
    """Rabin-Karp: a small prime q gives spurious hits, about (n-m+1)/q of them."""
    n = 100_000
    text, pattern = random_text(n), random_text(M)
    rows = []
    for q in (13, 101, 10_007, 1_000_000_007):
        result, ms = measure(alg.rabin_karp_search, text, pattern, 256, q)
        rows.append({"q": q, "spurious_hits": result.spurious_hits,
                     "expected_about": round((n - M + 1) / q, 1),
                     "comparisons": result.comparisons, "time_ms": round(ms, 2)})
    return rows


def good_suffix_experiment():
    """Effect of the second Boyer-Moore rule on the input b aaaaaaaaa."""
    rows = []
    for n in (1_000, 10_000, 100_000):
        text, pattern = "a" * n, "b" + "a" * (M - 1)
        for label, flag in (("bad match table only", False), ("bad match + good suffix", True)):
            result, ms = measure(alg.boyer_moore_search, text, pattern, flag)
            rows.append({"n": n, "version": label, "comparisons": result.comparisons,
                         "time_ms": round(ms, 3)})
    return rows


def matrix_experiment():
    """Class matrix: index every piece once, so time grows with the total number of words."""
    vocabulary = [random_text(6) for _ in range(3_000)]
    rows = []
    for files in (10, 20, 40, 80):
        documents = [make_document(f"s{i}.txt", " ".join(rng.choice(vocabulary) for _ in range(500)))
                     for i in range(files)]
        result, ms = measure(class_matrix, documents, 5)
        rows.append({"files": files, "total_words": files * 500, "time_ms": round(ms, 1)})
    return rows


# ------------------------------------------------------------------ graphs
def finish(figure, name):
    figure.tight_layout()
    figure.savefig(GRAPHS / name, dpi=170)
    plt.close(figure)


def line(axis, rows, key, value, label, **filters):
    data = [r for r in rows if all(r[k] == v for k, v in filters.items())]
    marker, colour = STYLE[label]
    axis.plot([r[key] for r in data], [max(r[value], 1e-4) for r in data],
              marker=marker, color=colour, label=label, linewidth=1.6, markersize=5)


def reference(axis, sizes, anchor, power, text):
    """Dashed theoretical curve c*n^power through the point anchor = (n, value)."""
    axis.plot(sizes, [anchor[1] * (n / anchor[0]) ** power for n in sizes],
              "--", color="grey", linewidth=1, label=text)


def graphs(cases, quadratic, documents, space):
    plt.rcParams.update({"font.size": 12})          # stays readable inside the report
    sizes = [100, 1_000, 10_000, 100_000]
    cases = [{**r, "work": r["comparisons"] + r["hash_updates"]} for r in cases]
    for value, title, file in (("work", "comparisons + hash steps", "1_operations.png"),
                               ("time_ms", "Time (ms)", "2_time.png")):
        figure, axes = plt.subplots(1, 3, figsize=(11, 3.6), sharey=True)
        for axis, case in zip(axes, ("best", "average", "worst")):
            for name in NAMES:
                line(axis, cases, "n", value, name, case=case, algorithm=name)
            base = next(r for r in cases if r["case"] == case and r["n"] == sizes[-1]
                        and r["algorithm"] == "Naive")
            reference(axis, sizes, (sizes[-1], base[value] * 2.2), 1, "theory: c·n")
            axis.set(xscale="log", yscale="log", xlabel="text length n", title=f"{case} case (m = 10)")
            axis.grid(alpha=0.3)
        axes[0].set_ylabel(title)
        axes[2].legend(fontsize=9)
        finish(figure, file)

    figure, axis = plt.subplots(figsize=(5.2, 3.6))
    sizes = sorted({r["n"] for r in quadratic})
    for name in NAMES:
        line(axis, quadratic, "n", "time_ms", name, algorithm=name)
    top = next(r for r in quadratic if r["n"] == sizes[-1] and r["algorithm"] == "Naive")
    low = next(r for r in quadratic if r["n"] == sizes[-1] and r["algorithm"] == "KMP")
    reference(axis, sizes, (sizes[-1], top["time_ms"] * 2.5), 2, "theory: c·n²")
    reference(axis, sizes, (sizes[-1], low["time_ms"] * 0.4), 1, "theory: c·n")
    axis.set(xscale="log", yscale="log", xlabel="text length n (pattern m = n/2)",
             ylabel="time (ms)", title="Worst case, pattern grows with text")
    axis.grid(alpha=0.3)
    axis.legend(fontsize=9)
    finish(figure, "3_quadratic.png")

    figure, axis = plt.subplots(figsize=(5.2, 3.6))
    for name in [alg.MULTI, AUTO] + NAMES:
        line(axis, documents, "words", "time_ms", name, algorithm=name)
    sizes = [100, 1_000, 10_000]
    top = next(r for r in documents if r["words"] == 10_000 and r["algorithm"] == "Rabin-Karp")
    low = next(r for r in documents if r["words"] == 10_000 and r["algorithm"] == alg.MULTI)
    reference(axis, sizes, (10_000, top["time_ms"] * 2), 2, "theory: c·n²")
    reference(axis, sizes, (10_000, low["time_ms"] * 0.35), 1, "theory: c·n")
    axis.set(xscale="log", yscale="log", xlabel="words in each document (n)",
             ylabel="time (ms)", title="Whole document check (k = 5)")
    axis.grid(alpha=0.3)
    axis.legend(fontsize=8, loc="upper left", ncol=2)
    axis.set_ylim(top=2e7)
    finish(figure, "4_document_check.png")

    figure, axis = plt.subplots(figsize=(6.4, 3.4))
    for name in NAMES:
        line(axis, space, "m", "bytes", name, algorithm=name)
    axis.set(xscale="log", yscale="log", xlabel="pattern length m", ylabel="extra memory (bytes)",
             title="Memory used besides the input")
    axis.grid(alpha=0.3)
    axis.legend(fontsize=9)
    finish(figure, "5_space.png")


# ------------------------------------------------------------------ Excel
def excel(tables, path):
    book = Workbook()
    book.remove(book.active)
    for title, rows in tables.items():
        sheet = book.create_sheet(title)
        sheet.append(list(rows[0]))
        for row in rows:
            sheet.append(list(row.values()))
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="1F4E78")
            cell.alignment = Alignment(horizontal="center")
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = \
                max(12, max(len(str(c.value)) for c in column) + 2)
        sheet.freeze_panes = "A2"

    # one sheet of real Excel charts, each fed by a small pivot table
    pivot = book.create_sheet("Charts", 0)
    row = 1
    groups = [("Worst case time, m = 10", "n", "time_ms", [r for r in tables["Cases"] if r["case"] == "worst"]),
              ("Worst case time, m = n/2", "n", "time_ms", tables["Quadratic"]),
              ("Document check time", "words", "time_ms", tables["Document check"]),
              ("Extra memory (bytes)", "m", "bytes", tables["Space"])]
    for number, (title, key, value, rows) in enumerate(groups):
        names = list(dict.fromkeys(r["algorithm"] for r in rows))
        xs = sorted({r[key] for r in rows})
        pivot.cell(row, 1, title).font = Font(bold=True)
        for c, header in enumerate([key] + names, 1):
            pivot.cell(row + 1, c, header).font = Font(bold=True)
        for i, x in enumerate(xs):
            pivot.cell(row + 2 + i, 1, x)
            for c, name in enumerate(names, 2):
                found = [r[value] for r in rows if r[key] == x and r["algorithm"] == name]
                pivot.cell(row + 2 + i, c, found[0] if found else None)
        chart = ScatterChart()
        chart.title, chart.x_axis.title, chart.y_axis.title = title, key, value
        chart.x_axis.scaling.logBase = chart.y_axis.scaling.logBase = 10
        chart.x_axis.delete = chart.y_axis.delete = False
        chart.width, chart.height = 18, 8
        x_values = Reference(pivot, min_col=1, min_row=row + 2, max_row=row + 1 + len(xs))
        for c in range(2, len(names) + 2):
            data = Reference(pivot, min_col=c, min_row=row + 1, max_row=row + 1 + len(xs))
            series = Series(data, x_values, title_from_data=True)
            series.marker.symbol = "circle"
            chart.series.append(series)
        pivot.add_chart(chart, f"I{1 + number * 17}")
        row += len(xs) + 4
    pivot.column_dimensions["A"].width = 26
    for letter in "BCDEFG":
        pivot.column_dimensions[letter].width = 16
    book.save(path)


def computer():
    cpu = platform.processor()
    info = Path("/proc/cpuinfo")
    if info.exists():
        cpu = next((l.split(":")[1].strip() for l in info.read_text().splitlines()
                    if l.startswith("model name")), cpu)
    return f"{cpu} | {platform.system()} {platform.release()} | Python {platform.python_version()}"


def read_csv(path):
    def value(text):
        for kind in (int, float):
            try:
                return kind(text)
            except ValueError:
                pass
        return text or None
    with open(path, newline="", encoding="utf-8") as handle:
        return [{k: value(v) for k, v in row.items()} for row in csv.DictReader(handle)]


EXPERIMENTS = {"cases": ("Cases", cases_experiment), "quadratic": ("Quadratic", quadratic_experiment),
               "document": ("Document check", document_experiment), "space": ("Space", space_experiment),
               "modulus": ("RK modulus", modulus_experiment),
               "suffix": ("Good suffix", good_suffix_experiment),
               "matrix": ("Class matrix", matrix_experiment)}


def csv_path(title):
    return RESULTS / (title.lower().replace(" ", "_") + ".csv")


def main():
    """No arguments: run everything. Or name experiments, e.g. 'cases space', or 'graphs'."""
    GRAPHS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "environment.txt").write_text(computer() + "\n", encoding="utf-8")
    print(computer())
    chosen = sys.argv[1:] or list(EXPERIMENTS) + ["graphs"]
    for name in chosen:
        if name != "graphs":
            title, experiment = EXPERIMENTS[name]
            print("Running:", title, flush=True)
            export_csv(experiment(), csv_path(title))
    if "graphs" in chosen:
        tables = {title: read_csv(csv_path(title)) for title, _ in EXPERIMENTS.values()}
        graphs(tables["Cases"], tables["Quadratic"], tables["Document check"], tables["Space"])
        excel(tables, RESULTS / "TextLens_Analysis.xlsx")
    print("Done. See the results folder.")


if __name__ == "__main__":
    main()
