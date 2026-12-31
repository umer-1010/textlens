"""INPUT MODULE: reads files or typed text, validates them and builds the data structures.

"Smart normalisation" happens here:
  text : lower case, punctuation and extra spaces removed, filler words optionally dropped
  code : comments removed; every variable name -> ID, number -> NUM, string -> STR,
         so renaming variables does not hide a copied program
"""
import re
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path

CODE_TYPES = (".py", ".c", ".cpp", ".h", ".java")
TEXT_TYPES = (".txt", ".md", ".pdf", ".docx", ".pptx")
SUPPORTED = TEXT_TYPES + CODE_TYPES
MAX_WORDS = 50_000
MIN_K, MAX_K = 2, 12
WORD = re.compile(r"[^\W_]+")

FILLER = set("a an the is am are was were be been it its of in on at to and or so very".split())

KEYWORDS = set("""and as assert async await auto bool break case catch char class const continue def
default del delete do double elif else enum except extends false final finally float for from global
goto if implements import in include int interface is lambda long namespace new none not null or pass
print private protected public raise return short signed sizeof static std struct switch template this
throw true try typedef typename union unsigned using virtual void volatile while with yield cout cin
endl printf scanf len range main self""".split())

_STRING = r'''(?P<string>"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')'''
_REST = (r"|(?P<name>[A-Za-z_]\w*)|(?P<number>\d+(?:\.\d+)?)"
         r"|(?P<symbol>==|!=|<=|>=|\+=|-=|\*=|/=|\+\+|--|&&|\|\||->|::|<<|>>|\*\*|//|[^\s\w])")
PYTHON_TOKEN = re.compile(_STRING + r"|(?P<comment>\#[^\n]*)" + _REST)
C_TOKEN = re.compile(r"(?P<comment>//[^\n]*|/\*[\s\S]*?\*/)|" + _STRING + _REST)


@dataclass
class Document:
    name: str
    text: str                  # original text (used for highlighting)
    words: list                # the items the algorithms compare
    spans: list                # (start, end) of every item inside text
    kind: str = "text"
    parts: list = field(default_factory=list)   # [(start offset, "page 3")] for PDF / PPTX
    path: object = None                         # the file itself, so that it can be opened

    @property
    def size(self):
        return len(self.words)

    def location(self, index):
        """Human-readable place of item number index: page, slide or line."""
        offset = self.spans[index][0]
        if self.parts:
            return self.parts[bisect_right([start for start, _ in self.parts], offset) - 1][1]
        return f"line {self.text.count(chr(10), 0, offset) + 1}"


def tokenize(text, drop_filler=False):
    words, spans = [], []
    for match in WORD.finditer(text):
        word = match.group().lower()
        if drop_filler and word in FILLER:
            continue
        words.append(word)
        spans.append(match.span())
    return words, spans


def tokenize_code(text, python=True):
    words, spans = [], []
    for match in (PYTHON_TOKEN if python else C_TOKEN).finditer(text):
        kind, value = match.lastgroup, match.group()
        if kind == "comment":
            continue
        if kind == "name":
            value = value.lower() if value.lower() in KEYWORDS else "ID"
        elif kind == "number":
            value = "NUM"
        elif kind == "string":
            value = "STR"
        words.append(value)
        spans.append(match.span())
    return words, spans


def make_document(name, text, drop_filler=False, max_words=MAX_WORDS, parts=None):
    suffix = Path(name).suffix.lower()
    if suffix in CODE_TYPES:
        kind = "code"
        words, spans = tokenize_code(text, python=suffix == ".py")
    else:
        kind = "text"
        words, spans = tokenize(text, drop_filler)
    if max_words and len(words) > max_words:
        raise ValueError(f"{name}: {len(words):,} words is over the limit of {max_words:,}")
    return Document(name, text, words, spans, kind, parts or [])


def read_pages(path):
    """Return [(label, text)] so that results can show the page or slide."""
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"File not found: {path.name}")
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError(f"Unsupported file type '{suffix}'. Use: {', '.join(SUPPORTED)}")
    if suffix == ".pdf":
        from pypdf import PdfReader
        return [(f"page {i}", page.extract_text() or "")
                for i, page in enumerate(PdfReader(str(path)).pages, 1)]
    if suffix == ".docx":
        import docx
        document = docx.Document(str(path))
        parts = [p.text for p in document.paragraphs]
        for table in document.tables:
            parts += [cell.text for row in table.rows for cell in row.cells]
        return [("", "\n".join(parts))]
    if suffix == ".pptx":
        from pptx import Presentation
        slides = []
        for i, slide in enumerate(Presentation(str(path)).slides, 1):
            texts = [s.text_frame.text for s in slide.shapes if s.has_text_frame]
            slides.append((f"slide {i}", "\n".join(texts)))
        return slides
    return [("", path.read_text(encoding="utf-8", errors="replace"))]


def load_document(path, drop_filler=False, max_words=MAX_WORDS):
    pages = read_pages(path)
    parts, offset, texts = [], 0, []
    for label, text in pages:
        if label:
            parts.append((offset, label))
        texts.append(text)
        offset += len(text) + 1
    document = make_document(Path(path).name, "\n".join(texts), drop_filler, max_words, parts)
    if not document.words:
        raise ValueError(f"{document.name}: no readable text (empty or scanned file)")
    document.path = Path(path)
    return document


def check_k(k):
    if not MIN_K <= int(k) <= MAX_K:
        raise ValueError(f"k must be between {MIN_K} and {MAX_K}")
    return int(k)


def folder_files(folder):
    """All supported files in a folder and its sub-folders."""
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError(f"Folder not found: {folder}")
    return sorted(p for p in folder.rglob("*")
                  if p.is_file() and p.suffix.lower() in SUPPORTED and not p.name.startswith("~$"))
