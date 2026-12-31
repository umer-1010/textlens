"""OPENER: open a file at the exact place where the search found the phrase.

PDF         : Chrome, at the page, with the found words highlighted (Edge: at the page)
Word        : Microsoft Word, with the found words selected
PowerPoint  : Microsoft PowerPoint, on the slide
other files : returns False, and gui.py shows its own reading window at the place
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

from .core import normalise, place_hit
from .input_module import CODE_TYPES, read_pages

PLAIN_WORD = re.compile(r"[\w']+")

# Word and PowerPoint are driven through Windows PowerShell, which every Windows PC has.
# File name and phrase travel as environment variables, never as part of the script.
START = """
$ErrorActionPreference = 'Stop'
function Attach($name) {
  try { [Runtime.InteropServices.Marshal]::GetActiveObject($name) }
  catch { New-Object -ComObject $name }
}
function Clean($t) { return ($t -replace '[\\s\\x07]+', ' ').ToLower() }
"""
WORD = START + """
try {
  $app = Attach 'Word.Application'
  $app.Visible = $true
  $doc = $app.Documents.Open($env:DS_FILE)
  $best = $null
  $total = $doc.Content.End
  $r = $doc.Content
  $r.Find.ClearFormatting()
  $r.Find.Text = $env:DS_PHRASE
  $r.Find.MatchCase = $false
  $r.Find.Forward = $true
  $r.Find.Wrap = 0
  for ($i = 0; $i -lt 3000 -and $r.Find.Execute(); $i++) {
    if ($best -eq $null) { $best = $doc.Range($r.Start, $r.End) }
    $from = [Math]::Max(0, $r.Start - 40)
    $to = [Math]::Min($total, $r.End + 40)
    $left = $doc.Range($from, $r.Start).Text
    $right = $doc.Range($r.End, $to).Text
    if ((Clean $left).EndsWith($env:DS_BEFORE) -and (Clean $right).StartsWith($env:DS_AFTER)) {
      $best = $doc.Range($r.Start, $r.End)
      break
    }
    $r.Collapse(0)
  }
  $app.Activate()
  if ($best -ne $null) {
    $best.Select()
    $app.ActiveWindow.ScrollIntoView($best, $true)
  }
  exit 0
} catch { [Console]::Error.WriteLine($_); exit 1 }
"""
POWERPOINT = START + """
try {
  $app = Attach 'PowerPoint.Application'
  $app.Visible = -1
  $show = $null
  foreach ($p in $app.Presentations) { if ($p.FullName -eq $env:DS_FILE) { $show = $p } }
  if ($show -eq $null) { $show = $app.Presentations.Open($env:DS_FILE) }
  $window = $show.Windows.Item(1)
  $app.Activate()
  $window.Activate()
  $window.View.GotoSlide([int]$env:DS_PAGE)
} catch { [Console]::Error.WriteLine($_); exit 1 }
try {
  $n = 0
  foreach ($shape in $show.Slides.Item([int]$env:DS_PAGE).Shapes) {
    if (-not $shape.HasTextFrame) { continue }
    $all = $shape.TextFrame.TextRange
    $f = $all.Find($env:DS_PHRASE, 0, 0, 0)
    while ($f -ne $null) {
      $n++
      if ($n -eq [int]$env:DS_NTH) { $f.Select(); exit 0 }
      $last = $f.Start
      $f = $all.Find($env:DS_PHRASE, $f.Start + $f.Length - 1, 0, 0)
      if ($f -ne $null -and $f.Start -le $last) { break }
    }
  }
} catch { }
exit 0
"""


def page_number(where):
    digits = re.findall(r"\d+", where)
    return int(digits[0]) if digits else 1


def is_first(hit, words, shift, pages):
    """Chrome jumps to the first place with these words: is that the place of this hit?"""
    for label, text in pages:
        if label != hit.where:
            if words in text:
                return False
            continue
        start = -1
        for _ in range(hit.nth):
            start = text.find(hit.match, start + 1)
        return text.find(words) == start - shift
    return False


def pdf_place(hit, pages):
    """'#page=7:~:text=before-,found,-after': Chrome highlights exactly this occurrence.

    pages = [(label, text)] of this file.  If the same words also stand earlier in the
    file, only the page number is used, so Chrome can never jump to a wrong page.
    """
    place = f"#page={page_number(hit.where)}"
    head = re.search(r"\w*$", hit.before).group()        # a hit inside a word needs the full word
    tail = re.match(r"\w*", hit.after).group()
    found = head + hit.match + tail
    before = hit.before[:len(hit.before) - len(head)].split(" ")
    after = hit.after[len(tail):].split(" ")
    left, right = [], []
    if before[-1] == "":
        for word in reversed(before[1:-1]):              # the first word may be cut off
            if len(left) == 3 or not PLAIN_WORD.fullmatch(word):
                break
            left.insert(0, word)
    if after[0] == "":
        for word in after[1:-1]:
            if len(right) == 3 or not PLAIN_WORD.fullmatch(word):
                break
            right.append(word)
    shift = len(" ".join(left + [head])) if left else len(head)
    if not is_first(hit, " ".join(left + [found] + right), shift, pages):
        return place

    def code(words):
        return quote(words, safe="").replace("-", "%2D")
    text = (code(" ".join(left)) + "-," if left else "") + code(found) + \
           (",-" + code(" ".join(right)) if right else "")
    return f"{place}:~:text={text}"


def find_browser():
    """(path, name) of Chrome, else Edge, else (None, '')."""
    if sys.platform != "win32":
        path = shutil.which("google-chrome") or shutil.which("chromium")
        return (path, "Chrome") if path else (None, "")
    import winreg
    for program, name in (("chrome.exe", "Chrome"), ("msedge.exe", "Edge")):
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths" + "\\" + program
                path = winreg.QueryValue(root, key).strip('"')
            except OSError:
                continue
            if Path(path).is_file():
                return path, name
    return None, ""


def run_office(script, hit, nth_page):
    """True when Word or PowerPoint opened the file at the place."""
    shell = shutil.which("powershell")
    if not shell:
        return False
    values = {"DS_FILE": str(Path(hit.path).resolve()), "DS_PHRASE": hit.match[:250],
              "DS_BEFORE": hit.before[-15:], "DS_AFTER": hit.after[:15],
              "DS_PAGE": str(nth_page), "DS_NTH": str(hit.nth)}
    try:
        done = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", script],
                              env={**os.environ, **values}, capture_output=True, timeout=60,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def open_at(hit, pages=()):
    """Open the real file at the place.  Returns a message, or '' when no program can do it."""
    path = Path(hit.path)
    if not path.is_file():
        raise ValueError(f"{path.name} was moved or deleted. Search again.")
    kind = path.suffix.lower()
    if kind == ".pdf":
        browser, name = find_browser()
        if browser:
            place = pdf_place(hit, pages) if name == "Chrome" else f"#page={page_number(hit.where)}"
            subprocess.Popen([browser, path.resolve().as_uri() + place],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"Opened in {name} at {hit.where}."
    if kind == ".docx" and run_office(WORD, hit, 1):
        return "Opened in Word at the found words."
    if kind == ".pptx" and run_office(POWERPOINT, hit, page_number(hit.where)):
        return f"Opened in PowerPoint at {hit.where}."
    return ""


def open_plain(path):
    """Open the file in the program that the computer normally uses for it.

    Text and code go to Notepad: Windows would RUN a .py file instead of showing it.
    """
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"{path.name} was moved or deleted.")
    if sys.platform == "win32":
        if path.suffix.lower() in CODE_TYPES + (".txt", ".md"):
            subprocess.Popen(["notepad.exe", str(path)])
        else:
            os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])


def open_document(document, start=0, end=0):
    """Open a checked file, at the items start..end when its program can do that."""
    if end > start and document.path.suffix.lower() in (".pdf", ".docx", ".pptx"):
        pages = [(label or "document", normalise(words)) for label, words in read_pages(document.path)]
        message = open_at(place_hit(document, start, end), pages)
        if message:
            return message
    open_plain(document.path)
    return f"Opened {document.path.name}."
