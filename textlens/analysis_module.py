"""ANALYSIS MODULE: operation counts, execution time, memory and the theory to compare with."""
import gc
import time
import tracemalloc
from dataclasses import replace

from . import algorithms as alg
from .core import AUTO, CHOICES, check_document

# n = text length, m = pattern length, u = number of patterns
THEORY = {
    "Naive": {"prepare": "none", "best": "Theta(n)", "average": "Theta(n)",
              "worst": "Theta(nm)", "space": "O(1)"},
    "KMP": {"prepare": "Theta(m)", "best": "Theta(n)", "average": "Theta(n)",
            "worst": "Theta(n)", "space": "Theta(m)"},
    "Boyer-Moore": {"prepare": "Theta(m)", "best": "Theta(n/m)", "average": "sub-linear on text",
                    "worst": "Theta(nm)", "space": "Theta(m)"},
    "Rabin-Karp": {"prepare": "Theta(m)", "best": "Theta(n)", "average": "Theta(n)",
                   "worst": "Theta(nm)", "space": "O(1)"},
    alg.MULTI: {"prepare": "Theta(um)", "best": "Theta(n)", "average": "Theta(n)",
                "worst": "Theta(unm)", "space": "Theta(um)"},
    AUTO: {"prepare": "Theta(um)", "best": "depends on engine", "average": "Theta(um + n)",
           "worst": "Theta(unm)", "space": "Theta(um)"},
}


def measure(function, *args, repeat=3):
    """Run function several times; return (result, best time in ms)."""
    best, result = float("inf"), None
    enabled = gc.isenabled()
    gc.disable()
    try:
        for _ in range(repeat):
            started = time.perf_counter()
            result = function(*args)
            best = min(best, (time.perf_counter() - started) * 1000)
    finally:
        if enabled:
            gc.enable()
    return result, best


def peak_memory(function, *args):
    """Peak extra memory (bytes) that the function allocates while it runs."""
    tracemalloc.start()
    function(*args)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return peak


def race_check(submission, sources, k=5, ignore=(), repeat=3):
    """ALGORITHM RACE: the same plagiarism check with every algorithm.

    A quick check is repeated and the best time is kept, so that the first algorithm
    does not pay for Python's warm-up.  The number of steps is the same every time.
    """
    rows = []
    for name in CHOICES:
        result = check_document(submission, sources, k, name, ignore)
        for _ in range(repeat - 1 if result.time_ms < 200 else 0):
            again = check_document(submission, sources, k, name, ignore)
            result.time_ms = min(result.time_ms, again.time_ms)
        rows.append({"algorithm": name, "comparisons": result.comparisons,
                     "hash_updates": result.hash_updates, "time_ms": result.time_ms,
                     "memory": result.aux_items,
                     "found": f"{result.copied_percent:.1f}%"})
    return rows


def race_phrase(text, pattern):
    """Race on one phrase at character level (shows how far Boyer-Moore can jump)."""
    rows = []
    expected = alg.brute_force_positions(text, pattern)
    for name, search in alg.SINGLE_PATTERN.items():
        stats, ms = measure(search, text, pattern)
        found = f"{len(stats.positions)}" + ("" if stats.positions == expected else " WRONG")
        rows.append({"algorithm": name, "comparisons": stats.comparisons,
                     "hash_updates": stats.hash_updates, "time_ms": ms,
                     "memory": stats.aux_items, "found": found})
    return rows


GROWTH_LIMIT = 1_000_000        # comparisons of the longest text, so that the graph stays quick


def work_lines(races):
    return {row["algorithm"]: [race[i]["comparisons"] + race[i]["hash_updates"] for race in races]
            for i, row in enumerate(races[0])}


def growth_check(submission, sources, k=5, ignore=()):
    """Repeat the race with every file 1, 2, 3 and 4 times as long: (sizes, {algorithm: [work]}).

    Copy number c gets its own words (word + c), so the longer text has more different pieces
    and the same share of copied text, just like a longer real document.
    """
    pairs = submission.size * sum(d.size for d in [*sources, *ignore])
    share = min(1.0, (GROWTH_LIMIT / max(1, 16 * pairs)) ** 0.5)       # big files: first part only

    def longer(document, times):
        n = max(1, round(document.size * share))
        words = [word if c == 0 else f"{word}~{c}" for c in range(times) for word in document.words[:n]]
        return replace(document, words=words, spans=document.spans[:n] * times)
    sizes, races = [], []
    for times in (1, 2, 3, 4):
        essay = longer(submission, times)
        sizes.append(essay.size)
        races.append(race_check(essay, [longer(d, times) for d in sources], k,
                                [longer(d, times) for d in ignore], repeat=1))
    return sizes, work_lines(races)


def growth_phrase(text, pattern):
    """The same for one phrase: the text gets longer, the phrase stays."""
    part = text[:GROWTH_LIMIT // 16]
    texts = [" ".join([part] * times) for times in (1, 2, 3, 4)]
    return [len(t) for t in texts], work_lines([race_phrase(t, pattern) for t in texts])
