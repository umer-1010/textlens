# TextLens

Finds copied text between documents and shows both files side by side, with the same words highlighted.
Built with three string matching algorithms: **KMP**, **Boyer-Moore** and **Rabin-Karp**.

Semester project for Design and Analysis of Algorithms (CS332), NASTP Institute of Information Technology, Fall 2026.
By Muhammad Umer Iqbal, Abdullah Tahir and Murad Kamran.

## What it does

- **Check a document** against old work and notes
- **Check a class** and find pairs of students who share work, even when variable names were changed
- **Search my notes** and open the file at the found place
- **Compare algorithms** with graphs of work, time, memory and growth

It reads Word, PDF, PowerPoint, text and code files.

## The main idea

No single algorithm is best for every search, so a small router picks one for each job:

| Job | Algorithm | Why |
|---|---|---|
| Many pieces to find | Rabin-Karp (many patterns) | hashes all pieces, reads the text once |
| One piece that repeats itself | KMP | stays linear, never goes back |
| One normal piece | Boyer-Moore | jumps over most of the text |

On the sample files this needs 716 steps, and the naive method needs 49,942. Both find the same copied text.

## Run it

Python 3.10 or newer.

```
pip install -r requirements.txt
python gui.py
```

Press **Try with sample files** to fill everything in. In the terminal:

```
python main.py demo
python main.py matrix data/class
python main.py search data/notes "failure function"
python main.py trace "ABABDABABCABAB" "ABABCABAB"
```

## Tests

```
python tests/test_correctness.py
python tests/benchmark.py
```

The first runs 22 tests, including checks against brute force. The second measures every algorithm and
writes graphs and an Excel file to `results/` (a few minutes).

## Folders

| Path | Content |
|---|---|
| `textlens/algorithms.py` | Naive, KMP, Boyer-Moore, Rabin-Karp |
| `textlens/router.py` | picks the algorithm |
| `textlens/core.py` | document check, class check, note search |
| `gui.py`, `main.py` | window and terminal versions |
| `data/` | sample files, all written for this project |
| `tests/` | tests and benchmark |

## Limits

A match shows shared text, not guilt. Rewritten or translated text and scanned pages are not detected.
