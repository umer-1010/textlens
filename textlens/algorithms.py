"""ALGORITHM CORE: the string matching algorithms of Lecture 9.

All single-pattern functions have the same form:  result = f(text, pattern)
  text, pattern      : any sequence -> a str (items = characters) or a list of words
  n = len(text), m = len(pattern)
  result.positions   : every start position (shift s) where the pattern occurs
  result.comparisons : item-to-item comparisons made (the basic operation, Lecture 3)
  result.aux_items   : extra memory used, counted in stored entries (space complexity)

Each function has three phases:
  1. INITIALISATION     build the table / hash the pattern
  2. MAIN LOOP          move the pattern over the text
  3. OUTPUT EXTRACTION  fill and return the result object
"""
import zlib
from dataclasses import dataclass, field

BASE = 1_000_003          # radix d of the rolling hash
MOD = 1_000_000_007       # prime modulus q of the rolling hash


@dataclass
class SearchResult:
    positions: list = field(default_factory=list)
    comparisons: int = 0
    aux_items: int = 0
    hash_updates: int = 0     # Rabin-Karp only
    spurious_hits: int = 0    # Rabin-Karp only: equal hash but different items


# ---------------------------------------------------------------- 0. Naive (baseline)
def naive_search(text, pattern):
    """Try every shift s and compare left to right.  O((n-m+1)m) time, O(1) space."""
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return SearchResult()
    positions, comparisons = [], 0            # initialisation

    for s in range(n - m + 1):                # main loop: every shift
        j = 0
        while j < m:
            comparisons += 1
            if text[s + j] != pattern[j]:
                break
            j += 1
        if j == m:
            positions.append(s)

    return SearchResult(positions, comparisons, aux_items=0)          # output


# ---------------------------------------------------------------- 1. KMP
def failure_function(pattern):
    """F[j] = length of the longest proper prefix of pattern[0..j] that is also its suffix.

    Returns (F, comparisons).  Theta(m) time and Theta(m) space.
    Lecture example: abaaba -> [0, 0, 1, 1, 2, 3]
    """
    m = len(pattern)
    F = [0] * m
    i, j, comparisons = 1, 0, 0
    while i < m:
        comparisons += 1
        if pattern[i] == pattern[j]:
            F[i] = j + 1
            i += 1
            j += 1
        elif j > 0:
            j = F[j - 1]
        else:
            i += 1
    return F, comparisons


def kmp_search(text, pattern):
    """The text position never moves backwards.  Theta(n+m) time, Theta(m) space."""
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return SearchResult()
    F, comparisons = failure_function(pattern)          # initialisation
    positions = []

    i = j = 0                                           # i: text, j: pattern
    while i < n:                                        # main loop
        comparisons += 1
        if text[i] == pattern[j]:
            if j == m - 1:                              # whole pattern matched
                positions.append(i - m + 1)
                j = F[j]
            else:
                j += 1
            i += 1
        elif j > 0:
            j = F[j - 1]                                # reuse the matched prefix
        else:
            i += 1

    return SearchResult(positions, comparisons, aux_items=m)          # output


# ---------------------------------------------------------------- 2. Boyer-Moore
def bad_match_table(pattern):
    """Lecture 9 table: value = max(1, m - index - 1); any other item counts as m."""
    m = len(pattern)
    table = {}
    for index, item in enumerate(pattern):
        table[item] = max(1, m - index - 1)
    return table


def good_suffix_table(pattern):
    """shift[j+1] = safe shift after a mismatch at pattern[j]; shift[0] = after a match.

    Theta(m) time and space.
    """
    m = len(pattern)
    shift = [0] * (m + 1)
    border = [0] * (m + 1)
    i, j = m, m + 1
    border[i] = j
    while i > 0:                        # case 1: the matched suffix occurs again in pattern
        while j <= m and pattern[i - 1] != pattern[j - 1]:
            if shift[j] == 0:
                shift[j] = j - i
            j = border[j]
        i -= 1
        j -= 1
        border[i] = j
    j = border[0]                       # case 2: a prefix of pattern matches part of the suffix
    for i in range(m + 1):
        if shift[i] == 0:
            shift[i] = j
        if i == j:
            j = border[j]
    return shift


def boyer_moore_search(text, pattern, good_suffix=True):
    """Compare right to left and jump with the bad character and good suffix rules.

    Best Theta(n/m), worst Theta(nm) search time; Theta(m) space.
    good_suffix=False keeps only the bad match table (used in the analysis).
    """
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return SearchResult()
    table = bad_match_table(pattern)                    # initialisation
    suffix = good_suffix_table(pattern) if good_suffix else None
    positions, comparisons = [], 0

    s = 0
    while s <= n - m:                                   # main loop
        j = m - 1
        while j >= 0:
            comparisons += 1
            if text[s + j] != pattern[j]:
                break
            j -= 1
        if j < 0:                                       # match
            positions.append(s)
            s += suffix[0] if suffix else 1
        else:                                           # mismatch: take the larger jump
            bad = max(1, table.get(text[s + j], m) - (m - 1 - j))
            s += max(bad, suffix[j + 1]) if suffix else bad

    extra = len(table) + (len(suffix) if suffix else 0)
    return SearchResult(positions, comparisons, aux_items=extra)      # output


# ---------------------------------------------------------------- 3. Rabin-Karp
def item_code(item):
    """A fixed number for a character or a word (same value on every run)."""
    return ord(item) if len(item) == 1 else zlib.crc32(item.encode("utf-8"))


def pattern_hash(items, m, base=BASE, mod=MOD):
    h = 0
    for i in range(m):
        h = (h * base + item_code(items[i])) % mod
    return h


def rolling_hashes(items, m, base=BASE, mod=MOD):
    """Yield (s, hash of items[s:s+m]).  First window Theta(m), every next one O(1)."""
    n = len(items)
    if m == 0 or m > n:
        return
    high = pow(base, m - 1, mod)
    h = pattern_hash(items, m, base, mod)
    yield 0, h
    for s in range(1, n - m + 1):
        h = ((h - item_code(items[s - 1]) * high) * base + item_code(items[s + m - 1])) % mod
        yield s, h


def _same(text, s, pattern):
    """Verify a hash hit item by item: returns (is_equal, comparisons)."""
    for j, item in enumerate(pattern):
        if text[s + j] != item:
            return False, j + 1
    return True, len(pattern)


def rabin_karp_search(text, pattern, base=BASE, mod=MOD):
    """Compare hash numbers first, items only when the hashes are equal.

    Expected Theta(n+m), worst Theta(nm) time; O(1) space.
    """
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return SearchResult()
    target = pattern_hash(pattern, m, base, mod)        # initialisation
    result = SearchResult(aux_items=1, hash_updates=n - m)

    for s, h in rolling_hashes(text, m, base, mod):     # main loop
        if h == target:                                 # possible match: verify
            equal, used = _same(text, s, pattern)
            result.comparisons += used
            if equal:
                result.positions.append(s)
            else:
                result.spurious_hits += 1

    return result                                       # output


def multi_rabin_karp(text, patterns, base=BASE, mod=MOD):
    """Search many patterns of the same length m in ONE pass over the text.

    Expected Theta(um + n) time and Theta(um) space for u patterns.
    Returns (found, stats) where found = {pattern_tuple: [positions]}.
    """
    stats = SearchResult()
    patterns = {tuple(p) for p in patterns}
    if not patterns:
        return {}, stats
    m = len(next(iter(patterns)))
    if len({len(p) for p in patterns}) > 1:
        raise ValueError("all patterns must have the same length")

    table = {}                                          # initialisation: hash -> patterns
    for p in patterns:
        table.setdefault(pattern_hash(p, m, base, mod), []).append(p)
    stats.aux_items = len(patterns) * m               # u patterns of m items
    found = {}

    for s, h in rolling_hashes(text, m, base, mod):     # main loop: a single pass
        if h in table:                                  # O(1) expected lookup
            for p in table[h]:
                equal, used = _same(text, s, p)
                stats.comparisons += used
                if equal:
                    found.setdefault(p, []).append(s)
                else:
                    stats.spurious_hits += 1
    stats.hash_updates = max(0, len(text) - m)

    return found, stats                                 # output


# ---------------------------------------------------------------- reference answer
def brute_force_positions(text, pattern):
    """Independent answer used only to check the algorithms above."""
    n, m = len(text), len(pattern)
    if m == 0:
        return []
    return [s for s in range(n - m + 1) if text[s:s + m] == pattern]


SINGLE_PATTERN = {
    "Naive": naive_search,
    "KMP": kmp_search,
    "Boyer-Moore": boyer_moore_search,
    "Rabin-Karp": rabin_karp_search,
}
MULTI = "Multi-pattern Rabin-Karp"
ALL_NAMES = list(SINGLE_PATTERN) + [MULTI]
