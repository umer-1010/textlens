import collections

def word_counts(path):
    with open(path, encoding="utf-8") as handle:
        words = handle.read().lower().split()
    return collections.Counter(words)

for word, count in word_counts("notes.txt").most_common(5):
    print(f"{word}: {count}")
