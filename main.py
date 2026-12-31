"""TextLens - terminal version.

    python main.py demo                      run everything on the sample data
    python main.py check ESSAY --sources A B [--sheet Q] [--k 5] [--drop-filler]
    python main.py race ESSAY --sources A B
    python main.py matrix FOLDER [--sheet Q] [--flag 40]
    python main.py search FOLDER "phrase"
    python main.py trace "TEXT" "PATTERN"    show the tables each algorithm builds
"""
import argparse
import sys
from pathlib import Path

from textlens import algorithms as alg
from textlens.analysis_module import race_check, race_phrase
from textlens.core import AUTO, CHOICES, check_document, class_matrix, \
    load_library, search_library
from textlens.input_module import folder_files, load_document
from textlens.output_module import export_html, export_pdf, matrix_text, \
    race_text, search_text, summary_text

DATA = Path(__file__).resolve().parent / "data"


def load(paths, drop_filler=False):
    return [load_document(p, drop_filler) for p in paths]


def trace(text, pattern):
    """Intermediate states, useful for understanding and for the viva."""
    print(f"Text    : {text}  (n = {len(text)})\nPattern : {pattern}  (m = {len(pattern)})\n")
    print("KMP failure function :", alg.failure_function(pattern)[0])
    table = alg.bad_match_table(pattern)
    print("Bad match table      :", {**table, "*": len(pattern)})
    print("Good suffix shifts   :", alg.good_suffix_table(pattern))
    target = alg.pattern_hash(pattern, len(pattern), 256, 101)
    print(f"Rabin-Karp (d = 256, q = 101): pattern hash = {target}")
    for s, h in alg.rolling_hashes(text, len(pattern), 256, 101):
        if h == target:
            word = text[s:s + len(pattern)]
            print(f"   shift {s}: window '{word}' has the same hash ->",
                  "match" if word == pattern else "spurious hit")
    print()
    print(race_text(race_phrase(text, pattern), "All algorithms on this input"))


def demo():
    sources = load(sorted((DATA / "sources").iterdir()))
    sheet = load([DATA / "question_sheet.txt"])
    essay = load_document(DATA / "submission.txt")
    line = "\n" + "=" * 78 + "\n"
    print(line + "1. DOCUMENT CHECK" + line)
    print(summary_text(check_document(essay, sources, 5, AUTO, sheet)))
    print(line + "2. SMART NORMALISATION (filler words removed)" + line)
    essay2, sources2 = load([DATA / "submission.txt"], True)[0], load(sorted((DATA / "sources").iterdir()), True)
    result = check_document(essay2, sources2, 5, AUTO, load([DATA / "question_sheet.txt"], True))
    plain = check_document(essay, sources, 5, AUTO, sheet).copied_percent
    print(f"Copied text: {plain:.1f}% without and {result.copied_percent:.1f}% with filler removal "
          "(changed filler words no longer hide copying).")
    print(line + "3. ALGORITHM RACE" + line)
    print(race_text(race_check(essay, sources, 5, sheet), "Same document check with every algorithm"))
    text = " ".join(essay.text.lower().split())
    phrase = "the text pointer never moves backwards during the search"
    print()
    print(race_text(race_phrase(text, phrase), f"One long phrase, character level (m = {len(phrase)})"))
    print(line + "4. CLASS COPY MATRIX (renamed variables are still caught)" + line)
    print(matrix_text(class_matrix(load(folder_files(DATA / "class")), 8)))
    print(line + "5. SEARCH MY STUDY FILES" + line)
    library, skipped = load_library(folder_files(DATA / "notes"))
    report = search_library(library, "failure function")
    report.skipped = skipped
    print(search_text(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    for name in ("check", "race"):
        p = sub.add_parser(name)
        p.add_argument("submission")
        p.add_argument("--sources", nargs="+", required=True)
        p.add_argument("--sheet", nargs="*", default=[])
        p.add_argument("--k", type=int, default=5)
        p.add_argument("--drop-filler", action="store_true")
        if name == "check":
            p.add_argument("--algorithm", default=AUTO, choices=CHOICES)
            p.add_argument("--html")
            p.add_argument("--pdf")
    p = sub.add_parser("matrix")
    p.add_argument("folder")
    p.add_argument("--sheet", nargs="*", default=[])
    p.add_argument("--k", type=int, default=8)
    p.add_argument("--flag", type=float, default=40)
    p = sub.add_parser("search")
    p.add_argument("folder")
    p.add_argument("phrase")
    p.add_argument("--algorithm", default=AUTO, choices=CHOICES)
    p = sub.add_parser("trace")
    p.add_argument("text")
    p.add_argument("pattern")
    args = parser.parse_args()

    if args.command == "demo":
        demo()
    elif args.command in ("check", "race"):
        essay = load_document(args.submission, args.drop_filler)
        sources = load(args.sources, args.drop_filler)
        sheet = load(args.sheet, args.drop_filler)
        if args.command == "race":
            print(race_text(race_check(essay, sources, args.k, sheet)))
            return
        result = check_document(essay, sources, args.k, args.algorithm, sheet)
        print(summary_text(result))
        if args.html:
            print("\nSaved", export_html(result, args.html))
        if args.pdf:
            print("Saved", export_pdf(result, args.pdf))
    elif args.command == "matrix":
        documents = load(folder_files(args.folder))
        if len(documents) < 2:
            raise ValueError("The folder needs at least two files.")
        print(matrix_text(class_matrix(documents, args.k, args.flag, load(args.sheet))))
    elif args.command == "search":
        library, skipped = load_library(folder_files(args.folder))
        report = search_library(library, args.phrase, args.algorithm)
        report.skipped = skipped
        print(search_text(report))
    else:
        if not args.text or not args.pattern or len(args.pattern) > len(args.text):
            raise ValueError("Give a text and a pattern that is not longer than the text.")
        trace(args.text, args.pattern)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        sys.exit(f"Error: {error}")
