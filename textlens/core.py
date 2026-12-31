"""ALGORITHM CORE, application level. Three tasks, all built on the algorithms of Lecture 9.

check_document : which parts of a submission also appear in the source files?
class_matrix   : which students in a folder share work with each other?
search_library : in which file and on which page is a word or phrase?
"""
import re
import time
from dataclasses import dataclass, field

from . import algorithms as alg
from .input_module import check_k, read_pages
from .router import choose_engine

AUTO = "Auto (router)"
CHOICES = [AUTO] + alg.ALL_NAMES


# ------------------------------------------------------------------ 1. document check
@dataclass
class Passage:
    start: int                 # first item index in the submission
    end: int                   # one past the last item index
    text: str                  # original text
    line: str                  # place in the submission
    sources: list = field(default_factory=list)    # [(source name, place in that source)]
    places: dict = field(default_factory=dict)     # source name -> (first, last + 1) item there
    engine: str = ""           # algorithm that located it in the source
    cited: bool = False        # written as a quotation or with a citation


@dataclass
class SourceScore:
    name: str
    words: int
    matched_shingles: int
    containment: float         # % of submission pieces found in this source
    jaccard: float             # % shared / all distinct pieces
    copied_words: int = 0


@dataclass
class CheckResult:
    algorithm: str
    k: int
    submission: object
    copied_percent: float = 0.0
    copied_words: int = 0
    cited_words: int = 0
    ignored_words: int = 0
    sources: list = field(default_factory=list)
    passages: list = field(default_factory=list)
    owner: dict = field(default_factory=dict)       # item index -> list of source names
    ignored: set = field(default_factory=set)       # item indexes that came from the question sheet
    comparisons: int = 0
    hash_updates: int = 0
    aux_items: int = 0         # most items that one search had to keep in extra memory
    time_ms: float = 0.0
    routing: dict = field(default_factory=dict)     # engine -> number of tasks it received
    note: str = ""

    @property
    def verdict(self):
        p = self.copied_percent
        return "High" if p >= 50 else "Moderate" if p >= 25 else "Some" if p >= 10 else "Low"


def shingles(words, k):
    """{k-item piece: [start positions]}.  Theta(nk) time and space."""
    table = {}
    for i in range(len(words) - k + 1):
        table.setdefault(tuple(words[i:i + k]), []).append(i)
    return table


def _count(result, stats, engine):
    result.comparisons += stats.comparisons
    result.hash_updates += stats.hash_updates
    result.aux_items = max(result.aux_items, stats.aux_items)
    result.routing[engine] = result.routing.get(engine, 0) + 1


def find_patterns(text_words, patterns, algorithm, result):
    """Which patterns occur in text_words, and where first?  {pattern: position}"""
    if not patterns:
        return {}
    if algorithm in (AUTO, alg.MULTI):                  # bulk screening -> Rabin-Karp
        found, stats = alg.multi_rabin_karp(text_words, patterns)
        _count(result, stats, alg.MULTI)
        return {p: positions[0] for p, positions in found.items()}
    search = alg.SINGLE_PATTERN[algorithm]
    present = {}
    for pattern in patterns:                            # one search for every pattern
        stats = search(text_words, pattern)
        _count(result, stats, algorithm)
        if stats.positions:
            present[pattern] = stats.positions[0]
    return present


def locate(source, pattern, first_piece, algorithm, result):
    """Deep scan: find where a whole passage sits in a source.  Returns (position, engine, exact)."""
    engine = choose_engine([pattern])[0] if algorithm == AUTO else algorithm
    if engine == alg.MULTI:
        engine = "Rabin-Karp"
    stats = alg.SINGLE_PATTERN[engine](source.words, pattern)
    _count(result, stats, engine)
    if stats.positions:
        return stats.positions[0], engine, True
    return first_piece, engine, False      # the passage is stitched from pieces in different places


def check_document(submission, sources, k=5, algorithm=AUTO, ignore=()):
    k = check_k(k)
    if algorithm not in CHOICES:
        raise ValueError(f"Unknown algorithm: {algorithm}")
    result = CheckResult(algorithm, k, submission)
    started = time.perf_counter()

    # ---- initialisation: cut the submission into k-item pieces
    pieces = shingles(submission.words, k)
    if not pieces:
        result.note = f"Submission is shorter than k = {k} words: nothing to compare. Use a smaller k."

    skip = set()                        # pieces from the question sheet are not copying
    for sheet in ignore:
        skip |= set(find_patterns(sheet.words, list(pieces), algorithm, result))
    for piece in skip:
        for start in pieces[piece]:
            result.ignored.update(range(start, start + k))
    wanted = [p for p in pieces if p not in skip]

    # ---- main loop, stage 1: screen every source
    found_in = {}                                        # source name -> {piece: position}
    for source in sources:
        present = find_patterns(source.words, wanted, algorithm, result)
        covered = {i for p in present for start in pieces[p] for i in range(start, start + k)}
        covered -= result.ignored
        for i in covered:
            result.owner.setdefault(i, []).append(source.name)
        found_in[source.name] = present
        union = len(pieces.keys() | shingles(source.words, k).keys())
        result.sources.append(SourceScore(
            source.name, source.size, len(present),
            containment=100 * len(present) / len(wanted) if wanted else 0.0,
            jaccard=100 * len(present) / union if union else 0.0,
            copied_words=len(covered)))

    # ---- main loop, stage 2: locate every copied passage inside its source
    result.passages = build_passages(submission, result.owner)
    by_name = {s.name: s for s in sources}
    for passage in result.passages:
        names = []
        for i in range(passage.start, passage.end):
            names += [n for n in result.owner[i] if n not in names]
        for name in names:
            source, present = by_name[name], found_in[name]
            # the longest run of this passage that belongs to this source
            own = [i for i in range(passage.start, passage.end) if name in result.owner[i]]
            pattern = submission.words[own[0]:own[-1] + 1]
            first = 0
            for i in own:                                # first piece of it seen in stage 1
                piece = tuple(submission.words[i:i + k])
                if piece in present:
                    first = present[piece]
                    break
            position, passage.engine, exact = locate(source, pattern, first, algorithm, result)
            length = len(pattern) if exact else 0
            while length < len(pattern) and source.words[position + length:position + length + 1] == \
                    pattern[length:length + 1]:
                length += 1                              # stitched passage: as far as it really matches
            passage.places[name] = (position, position + max(length, 1))
            passage.sources.append((name, source.location(position)))

    # ---- output extraction
    result.ignored_words = len(result.ignored)
    result.copied_words = len(result.owner)
    result.cited_words = sum(p.end - p.start for p in result.passages if p.cited)
    counted = submission.size - result.ignored_words
    result.copied_percent = 100 * result.copied_words / counted if counted else 0.0
    result.sources.sort(key=lambda s: -s.copied_words)
    result.time_ms = (time.perf_counter() - started) * 1000
    return result


CITATION = re.compile(r"\[\d+\]|\([A-Z][A-Za-z\-]+(?: et al\.)?,? (?:19|20)\d\d\)")


def is_cited(text, start, end):
    """Citation check: is the passage in quotation marks or followed by a reference?"""
    quoted = text[max(0, start - 2):start].strip()[-1:] in ('"', "\u201c")
    stop = re.search(r"[.!?](\s|$)|\n\s*\n", text[end:])
    tail = text[end:end + (stop.end() if stop else 60) + 25]
    return quoted or bool(CITATION.search(tail[:90]))


def build_passages(document, owner):
    """Join neighbouring copied items into passages.  Theta(c log c) for c copied items."""
    passages, indexes = [], sorted(owner)
    at = 0
    while at < len(indexes):
        first = last = indexes[at]
        while at + 1 < len(indexes) and indexes[at + 1] == last + 1:
            at += 1
            last = indexes[at]
        start, end = document.spans[first][0], document.spans[last][1]
        passage = Passage(first, last + 1, document.text[start:end], document.location(first))
        passage.cited = document.kind == "text" and is_cited(document.text, start, end)
        passages.append(passage)
        at += 1
    return passages


# ------------------------------------------------------------------ 2. class matrix
@dataclass
class MatrixResult:
    names: list
    percent: list                  # percent[i][j] = share of i's pieces also found in j
    flagged: list                  # [(name a, name b, percent)]
    pieces: int = 0
    time_ms: float = 0.0


def class_matrix(documents, k=5, flag=40.0, ignore=()):
    """Index every piece once by its rolling hash, then count shared pieces.

    Expected Theta(Nk) to index N items in total, plus the pair counting.
    This avoids comparing every file with every other file.
    """
    k = check_k(k)
    started = time.perf_counter()
    skip = {p for sheet in ignore for p in shingles(sheet.words, k)}

    index = {}                                        # hash -> {piece: set of documents}
    for d, document in enumerate(documents):
        for s, h in alg.rolling_hashes(document.words, k):
            piece = tuple(document.words[s:s + k])    # kept to rule out hash collisions
            if piece not in skip:
                index.setdefault(h, {}).setdefault(piece, set()).add(d)

    size = len(documents)
    total = [0] * size
    shared = [[0] * size for _ in range(size)]
    for bucket in index.values():
        for owners in bucket.values():
            for i in owners:
                total[i] += 1
                for j in owners:
                    shared[i][j] += 1

    percent = [[100 * shared[i][j] / total[i] if total[i] else 0.0 for j in range(size)]
               for i in range(size)]
    flagged = []
    for i in range(size):
        for j in range(i + 1, size):
            value = max(percent[i][j], percent[j][i])
            if value >= flag:
                flagged.append((documents[i].name, documents[j].name, value))
    flagged.sort(key=lambda row: -row[2])
    return MatrixResult([d.name for d in documents], percent, flagged, sum(total),
                        (time.perf_counter() - started) * 1000)


# ------------------------------------------------------------------ 3. study search
@dataclass
class Hit:
    file: str
    where: str
    before: str
    match: str
    after: str
    path: object = None        # the file itself, so that a result can be opened
    nth: int = 1               # 1 = first match on this page


@dataclass
class SearchReport:
    phrase: str
    algorithm: str
    hits: list = field(default_factory=list)
    files: int = 0
    characters: int = 0
    comparisons: int = 0
    time_ms: float = 0.0          # time spent inside the algorithm only
    skipped: list = field(default_factory=list)


def normalise(text):
    """Lower case and single spaces, so a phrase broken over two lines is still found."""
    return " ".join(text.split()).lower()


def load_library(files):
    """Read the files once: [(path, page label, normalised text)] and skipped files."""
    library, skipped = [], []
    for path in files:
        try:
            for label, text in read_pages(path):
                library.append((path, label or "document", normalise(text)))
        except Exception as error:                 # one bad file must not stop the search
            skipped.append(f"{path.name}: {error}")
    return library, skipped


def place_hit(document, start, end):
    """Items start..end of a document as a search hit, so that opener.py can open the file there."""
    end = min(end, start + 6)                       # six words are enough to find the place
    first, last = document.spans[start][0], document.spans[end - 1][1]
    page, page_end = 0, len(document.text)
    for offset, _ in document.parts:
        if offset <= first:
            page = offset
        else:
            page_end = offset
            break
    last = min(last, page_end)
    before, words = document.text[page:first], normalise(document.text[first:last])
    after = document.text[last:page_end]
    left = normalise(before) + (" " if before[-1:].isspace() else "")
    right = (" " if after[:1].isspace() else "") + normalise(after)
    return Hit(document.name, document.location(start), left[-45:], words, right[:45], document.path,
               left.count(words) + 1)


def shared_items(document, other, k, items=None):
    """Item numbers of `other` that belong to a k-item piece shared with `document`.

    items: use only these item numbers of `document` (for example the copied ones).
    """
    size, found = document.size, set()
    items = set(range(size) if items is None else items)
    wanted = {tuple(document.words[i:i + k]) for i in range(size - k + 1) if items.issuperset(range(i, i + k))}
    for i in range(other.size - k + 1):
        if tuple(other.words[i:i + k]) in wanted:
            found.update(range(i, i + k))
    return found


def search_library(library, phrase, algorithm=AUTO, context=45):
    pattern = normalise(phrase)
    if not pattern:
        raise ValueError("Type a word or phrase to search for.")
    if algorithm == AUTO:
        algorithm = choose_engine([pattern])[0]
    if algorithm == alg.MULTI:
        algorithm = "Rabin-Karp"                   # only one pattern here
    search = alg.SINGLE_PATTERN[algorithm]
    report = SearchReport(phrase, algorithm, files=len({f for f, _, _ in library}))
    for path, label, text in library:
        started = time.perf_counter()
        stats = search(text, pattern)
        report.time_ms += (time.perf_counter() - started) * 1000
        report.comparisons += stats.comparisons
        report.characters += len(text)
        for nth, s in enumerate(stats.positions, 1):
            end = s + len(pattern)
            report.hits.append(Hit(path.name, label, text[max(0, s - context):s],
                                   text[s:end], text[end:end + context], path, nth))
    return report
