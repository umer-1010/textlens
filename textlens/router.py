"""ENGINE ROUTER: give each task to the algorithm whose complexity fits it best."""
from . import algorithms as alg


def is_repetitive(pattern):
    """True when a long part of the pattern repeats itself, e.g. abababab or 'la la la la'.

    KMP's failure function measures this: max(F) is the longest prefix that
    appears again inside the pattern.  Theta(m) time.
    """
    m = len(pattern)
    if m < 4:
        return False
    F, _ = alg.failure_function(pattern)
    return max(F) >= m // 2


def choose_engine(patterns):
    """Return (algorithm name, reason) for a list of equal tasks."""
    if len(patterns) > 1:
        return alg.MULTI, "many patterns: one pass with hash lookup"
    pattern = patterns[0]
    if is_repetitive(pattern) or len(set(pattern)) <= 2:
        return "KMP", "repetitive pattern: needs the linear worst case"
    return "Boyer-Moore", "normal text: right-to-left jumps skip most of it"
