"""Correctness and edge-case tests.   Run:  python tests/test_correctness.py -v"""
import random
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from textlens import algorithms as alg
from textlens.analysis_module import growth_check
from textlens.core import AUTO, CHOICES, check_document, class_matrix, \
    load_library, place_hit, search_library, shared_items
from textlens.input_module import MAX_WORDS, check_k, folder_files, load_document, \
    make_document
from textlens.opener import pdf_place
from textlens.router import choose_engine

DATA = ROOT / "data"


def doc(text, name="a.txt", **options):
    return make_document(name, text, **options)


class BruteForceTests(unittest.TestCase):
    """Every algorithm must give exactly the same positions as brute force."""

    def check(self, text, pattern):
        expected = alg.brute_force_positions(text, pattern)
        for name, search in alg.SINGLE_PATTERN.items():
            self.assertEqual(search(text, pattern).positions, expected, (name, text, pattern))
        self.assertEqual(alg.boyer_moore_search(text, pattern, good_suffix=False).positions,
                         expected, ("bad match only", text, pattern))

    def test_random_characters(self):
        rng = random.Random(1)
        for trial in range(20_000):
            letters = "ab" if trial % 2 else "abcd"      # small alphabet = many overlaps
            text = "".join(rng.choice(letters) for _ in range(rng.randint(0, 30)))
            pattern = "".join(rng.choice(letters) for _ in range(rng.randint(1, 7)))
            self.check(text, pattern)

    def test_random_words(self):
        rng = random.Random(2)
        vocabulary = ["data", "tree", "sort", "hash", "key"]
        for _ in range(3_000):
            text = [rng.choice(vocabulary) for _ in range(rng.randint(1, 40))]
            pattern = [rng.choice(vocabulary) for _ in range(rng.randint(1, 4))]
            self.check(text, pattern)

    def test_multi_pattern(self):
        rng = random.Random(3)
        for _ in range(3_000):
            text = "".join(rng.choice("abc") for _ in range(rng.randint(0, 40)))
            m = rng.randint(1, 5)
            patterns = ["".join(rng.choice("abc") for _ in range(m)) for _ in range(rng.randint(1, 8))]
            found, _ = alg.multi_rabin_karp(text, patterns)
            for p in set(patterns):
                self.assertEqual(found.get(tuple(p), []), alg.brute_force_positions(text, p))

    def test_hash_collisions_never_give_wrong_answers(self):
        rng = random.Random(4)
        spurious = 0
        for _ in range(2_000):
            text = "".join(rng.choice("abcdefgh") for _ in range(60))
            pattern = text[10:14]
            result = alg.rabin_karp_search(text, pattern, mod=7)     # tiny q forces collisions
            spurious += result.spurious_hits
            self.assertEqual(result.positions, alg.brute_force_positions(text, pattern))
        self.assertGreater(spurious, 0)


class LectureExamples(unittest.TestCase):
    def test_failure_function(self):
        self.assertEqual(alg.failure_function("abaaba")[0], [0, 0, 1, 1, 2, 3])

    def test_bad_match_table(self):
        table = alg.bad_match_table("TEAMMAST")
        self.assertEqual(table, {"T": 1, "E": 6, "A": 2, "M": 3, "S": 1})

    def test_operation_counts(self):
        text, n = "a" * 1000, 1000
        self.assertEqual(alg.naive_search(text, "aaaaaaaaab").comparisons, 10 * (n - 9))
        self.assertLessEqual(alg.kmp_search(text, "aaaaaaaaab").comparisons, 2 * n + 2 * 10)
        self.assertEqual(alg.boyer_moore_search(text, "bbbbbbbbbb").comparisons, n // 10)
        self.assertEqual(alg.rabin_karp_search(text, "aaaaaaaaaa").comparisons, 10 * (n - 9))


class EdgeCases(unittest.TestCase):
    def test_empty_and_tiny_inputs(self):
        for search in alg.SINGLE_PATTERN.values():
            self.assertEqual(search("", "a").positions, [])          # empty text
            self.assertEqual(search("abc", "").positions, [])        # empty pattern
            self.assertEqual(search("a", "a").positions, [0])        # single element
            self.assertEqual(search("ab", "abc").positions, [])      # pattern longer than text
        self.assertEqual(alg.multi_rabin_karp("abc", [])[0], {})

    def test_overlapping_matches(self):
        for search in alg.SINGLE_PATTERN.values():
            self.assertEqual(search("aaaa", "aa").positions, [0, 1, 2])

    def test_disjoint_and_identical_documents(self):
        a = doc("one two three four five six seven eight")
        b = doc("red blue green yellow black white pink grey", "b.txt")
        for name in CHOICES:
            self.assertEqual(check_document(a, [b], 3, name).copied_percent, 0.0, name)
            self.assertEqual(check_document(a, [a], 3, name).copied_percent, 100.0, name)

    def test_shorter_than_k(self):
        result = check_document(doc("only three words"), [doc("only three words", "b.txt")], 5)
        self.assertIn("shorter", result.note)
        self.assertEqual(result.copied_percent, 0.0)

    def test_maximum_size(self):
        words = [f"w{i}" for i in range(MAX_WORDS)]
        big = doc(" ".join(words))
        self.assertEqual(big.size, MAX_WORDS)
        self.assertEqual(check_document(big, [big], 5).copied_percent, 100.0)
        with self.assertRaises(ValueError):
            doc(" ".join(words) + " more")

    def test_invalid_input(self):
        for k in (1, 13):
            with self.assertRaises(ValueError):
                check_k(k)
        with tempfile.TemporaryDirectory() as folder:
            empty = Path(folder) / "empty.txt"
            empty.write_text("")
            other = Path(folder) / "picture.png"
            other.write_text("x")
            for path in (empty, other, Path(folder) / "missing.txt"):
                with self.assertRaises(ValueError):
                    load_document(path)


class Features(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.essay = load_document(DATA / "submission.txt")
        cls.sources = [load_document(p) for p in sorted((DATA / "sources").iterdir())]
        cls.sheet = [load_document(DATA / "question_sheet.txt")]

    def test_every_engine_gives_the_same_answer(self):
        answers = {name: check_document(self.essay, self.sources, 5, name, self.sheet).owner.keys()
                   for name in CHOICES}
        self.assertEqual(len({frozenset(a) for a in answers.values()}), 1)

    def test_question_sheet_is_ignored(self):
        plain = check_document(self.essay, self.sheet, 5)
        ignored = check_document(self.essay, self.sheet, 5, AUTO, self.sheet)
        self.assertGreater(plain.copied_words, 0)
        self.assertEqual(ignored.copied_words, 0)

    def test_router(self):
        self.assertEqual(choose_engine(["abc", "abd"])[0], alg.MULTI)
        self.assertEqual(choose_engine(["ab" * 8])[0], "KMP")
        self.assertEqual(choose_engine(["string matching"])[0], "Boyer-Moore")

    def test_filler_words_do_not_hide_copying(self):
        a, b = "The algorithm is fast", "Algorithm fast"
        self.assertEqual(check_document(doc(a), [doc(b, "b.txt")], 2).copied_percent, 0.0)
        hidden = check_document(doc(a, drop_filler=True), [doc(b, "b.txt", drop_filler=True)], 2)
        self.assertEqual(hidden.copied_percent, 100.0)

    def test_renamed_variables_in_code(self):
        files = [load_document(p) for p in folder_files(DATA / "class")]
        flagged = {(a, b) for a, b, _ in class_matrix(files, 8).flagged}
        self.assertEqual(flagged, {("student_01.py", "student_02.py"),
                                   ("student_03.py", "student_05.py")})

    def test_search(self):
        library, skipped = load_library(folder_files(DATA / "notes"))
        report = search_library(library, "Failure   Function")
        self.assertEqual((len(report.hits), skipped), (3, []))
        self.assertIn("page 2", [hit.where for hit in report.hits])

    def test_compare_files(self):
        """Every match knows its place in both files, and points at the right page."""
        essay = load_document(DATA / "submission.txt")
        sources = {d.name: d for d in map(load_document, sorted((DATA / "sources").iterdir()))}
        for passage in check_document(essay, list(sources.values())).passages:
            for name, (first, last) in passage.places.items():
                same = essay.words[passage.start:passage.start + last - first]
                self.assertGreaterEqual(last - first, 5)
                self.assertEqual(sources[name].words[first:last], same)
                shared = shared_items(essay, sources[name], 5, range(passage.start, passage.end))
                self.assertTrue(set(range(first, last)) <= shared)
        notes = load_document(DATA / "notes" / "string_matching_revision.pdf")
        start = notes.words.index("failure")
        hit = place_hit(notes, start, start + 2)
        self.assertEqual((hit.match, hit.where, hit.nth), ("failure function", "page 2", 1))

    def test_growth(self):
        """Double text: about 4 times the work one by one, about 2 times with all pieces hashed.

        The files share no text, so no copied part has to be located afterwards."""
        files = [load_document(p) for p in folder_files(DATA / "class")]
        sizes, work = growth_check(load_document(DATA / "submission.txt"), files)
        self.assertEqual(sizes[3], 2 * sizes[1])
        for name in ("Naive", "KMP", "Boyer-Moore", "Rabin-Karp"):
            self.assertAlmostEqual(work[name][3] / work[name][1], 4, delta=0.3)
        for name in (AUTO, alg.MULTI):
            self.assertAlmostEqual(work[name][3] / work[name][1], 2, delta=0.3)

    def test_open_at_place(self):
        """A PDF link points at this hit only; repeated words fall back to the page number."""
        pages = [("page 1", "we like active work here"), ("page 2", "be active now. be proactive too"),
                 ("page 3", "we like active work here")]
        library = [(Path("a.pdf"), label, words) for label, words in pages]
        links = [pdf_place(hit, pages) for hit in search_library(library, "active").hits]
        self.assertEqual(links, ["#page=1:~:text=like-,active,-work", "#page=2",
                                 "#page=2:~:text=be-,proactive", "#page=3"])


if __name__ == "__main__":
    unittest.main()
