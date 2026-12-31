"""OUTPUT MODULE: results as text, highlighted HTML / PDF report and CSV."""
import csv
import html
from pathlib import Path
from xml.sax.saxutils import escape

from .analysis_module import THEORY

COLOURS = ["#ffe066", "#a5d8ff", "#b2f2bb", "#ffc9c9", "#d0bfff", "#ffd8a8"]


def colour_map(result):
    return {s.name: COLOURS[i % len(COLOURS)] for i, s in enumerate(result.sources)}


def highlighted_runs(result):
    """[(text, source name or None)] that together rebuild the whole submission."""
    document, runs, last = result.submission, [], 0
    for passage in result.passages:
        start = document.spans[passage.start][0]
        end = document.spans[passage.end - 1][1]
        runs.append((document.text[last:start], None))
        runs.append((document.text[start:end], passage.sources[0][0]))
        last = end
    runs.append((document.text[last:], None))
    return runs


def heat_map(result, cells=40):
    """Share of copied items in each of `cells` equal parts of the submission (0..1)."""
    n = result.submission.size
    cells = min(cells, n)
    values = []
    for c in range(cells):
        part = range(c * n // cells, (c + 1) * n // cells)
        values.append(sum(i in result.owner for i in part) / len(part))
    return values


def _where(passage):
    return "; ".join(f"{name} ({place})" for name, place in passage.sources)


def summary_text(result):
    lines = [
        f"Submission : {result.submission.name} ({result.submission.size:,} words)",
        f"Engine     : {result.algorithm}   (piece size k = {result.k})",
        f"COPIED     : {result.copied_percent:.1f}%  ->  {result.verdict} similarity",
        f"Copied words {result.copied_words:,} (quoted/cited {result.cited_words:,}) | "
        f"ignored question-sheet words {result.ignored_words:,}",
        f"Comparisons {result.comparisons:,} | rolling-hash steps {result.hash_updates:,} | "
        f"time {result.time_ms:.1f} ms",
        "Routing    : " + ", ".join(f"{k} x{v}" for k, v in result.routing.items()),
    ]
    if result.note:
        lines.append("Note: " + result.note)
    lines.append("Heatmap    : [" + "".join(" .:-=+*#%@"[min(9, int(v * 9.99))]
                                            for v in heat_map(result)) + "]")
    lines += ["", f"{'Source':<32}{'Copied words':>13}{'Containment':>13}{'Jaccard':>9}"]
    for s in result.sources:
        lines.append(f"{s.name[:31]:<32}{s.copied_words:>13,}{s.containment:>12.1f}%{s.jaccard:>8.1f}%")
    if result.passages:
        lines += ["", "Matching passages (submission place -> source place, engine):"]
        for i, p in enumerate(result.passages, 1):
            text = " ".join(p.text.split())
            text = text if len(text) <= 90 else text[:87] + "..."
            flag = "  [quoted/cited]" if p.cited else ""
            lines.append(f"  {i}. {p.line} -> {_where(p)}  <{p.engine}>{flag}")
            lines.append(f"     \"{text}\"")
    return "\n".join(lines)


def race_text(rows, title="Algorithm race"):
    top = max(r["comparisons"] + r["hash_updates"] for r in rows) or 1
    lines = [title, f"{'Algorithm':<26}{'Found':>8}{'Comparisons':>14}{'Hash steps':>12}"
                    f"{'Time (ms)':>11}  Worst case"]
    for r in rows:
        lines.append(f"{r['algorithm']:<26}{r['found']:>8}{r['comparisons']:>14,}"
                     f"{r['hash_updates']:>12,}{r['time_ms']:>11.2f}  {THEORY[r['algorithm']]['worst']}")
    lines += ["", "Total work (comparisons + hash steps):"]
    for r in rows:
        work = r["comparisons"] + r["hash_updates"]
        lines.append(f"{r['algorithm']:<26}{'#' * max(1, round(40 * work / top))} {work:,}")
    return "\n".join(lines)


def matrix_text(result):
    short = [Path(n).stem[:10] for n in result.names]
    lines = [f"Class copy matrix: % of the row file also found in the column file "
             f"({result.pieces:,} pieces, {result.time_ms:.1f} ms)",
             f"{'':<12}" + "".join(f"{s:>11}" for s in short)]
    for i, row in enumerate(result.percent):
        lines.append(f"{short[i]:<12}" + "".join(
            f"{'-':>11}" if i == j else f"{v:>10.0f}%" for j, v in enumerate(row)))
    lines.append("")
    lines += [f"FLAGGED: {a}  <->  {b}  ({v:.0f}% shared)" for a, b, v in result.flagged] \
        or ["No pair is above the limit."]
    return "\n".join(lines)


def search_text(report, limit=40):
    lines = [f"Phrase \"{report.phrase}\": {len(report.hits)} match(es) in {report.files} file(s)",
             f"{report.algorithm}: {report.comparisons:,} comparisons over "
             f"{report.characters:,} characters, {report.time_ms:.1f} ms", ""]
    for hit in report.hits[:limit]:
        lines.append(f"  {hit.file} ({hit.where}): ...{hit.before}[{hit.match}]{hit.after}...")
    if len(report.hits) > limit:
        lines.append(f"  ... and {len(report.hits) - limit} more")
    if report.skipped:
        lines += ["", "Skipped:"] + ["  " + s for s in report.skipped]
    return "\n".join(lines)


def export_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def export_html(result, path):
    colours = colour_map(result)
    body = "".join(html.escape(text) if name is None else
                   f"<mark style='background:{colours[name]}' title='{html.escape(name)}'>"
                   f"{html.escape(text)}</mark>" for text, name in highlighted_runs(result))
    heat = "".join(f"<i style='background:rgba(214,40,40,{v:.2f})'></i>" for v in heat_map(result))
    rows = "".join(
        f"<tr><td><span class='key' style='background:{colours[s.name]}'></span>{html.escape(s.name)}</td>"
        f"<td>{s.copied_words}</td><td>{s.containment:.1f}%</td><td>{s.jaccard:.1f}%</td></tr>"
        for s in result.sources)
    passages = "".join(
        f"<tr><td>{html.escape(p.line)}</td><td>{html.escape(' '.join(p.text.split()))}</td>"
        f"<td>{html.escape(_where(p))}</td><td>{p.engine}{' | cited' if p.cited else ''}</td></tr>"
        for p in result.passages)
    page = f"""<!doctype html><meta charset="utf-8"><title>TextLens report</title>
<style>body{{font-family:'Times New Roman',serif;max-width:900px;margin:30px auto;padding:0 16px}}
table{{border-collapse:collapse;width:100%;margin-bottom:16px}}td,th{{border:1px solid #999;padding:4px 8px;text-align:left}}
.big{{font-size:40px;margin:0}}.key{{display:inline-block;width:12px;height:12px;margin-right:6px}}
.heat{{display:flex;height:22px;border:1px solid #999}}.heat i{{flex:1}}
.text{{white-space:pre-wrap;line-height:1.7;border:1px solid #ccc;padding:14px}}</style>
<h1>TextLens - originality report</h1>
<p><b>{html.escape(result.submission.name)}</b> | {result.submission.size} words | {html.escape(result.algorithm)}, k = {result.k}</p>
<p class="big">{result.copied_percent:.1f}% copied ({result.verdict})</p>
<p>{result.copied_words} copied words ({result.cited_words} quoted or cited),
{result.ignored_words} question-sheet words ignored, {result.comparisons:,} comparisons, {result.time_ms:.1f} ms</p>
<h3>Heatmap (start of document &rarr; end)</h3><div class="heat">{heat}</div>
<h3>Sources</h3><table><tr><th>Source</th><th>Copied words</th><th>Containment</th><th>Jaccard</th></tr>{rows}</table>
<h3>Copied passages</h3><table><tr><th>Where</th><th>Text</th><th>Found in</th><th>Engine</th></tr>{passages}</table>
<h3>Submission with copied parts highlighted</h3><div class="text">{body}</div>
<p><small>A match shows shared text, not guilt. Quotations and common phrases need human judgement.</small></p>
"""
    Path(path).write_text(page, encoding="utf-8")
    return Path(path)


def export_pdf(result, path):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    colours = colour_map(result)
    styles = getSampleStyleSheet()
    story = [Paragraph("TextLens - originality report", styles["Title"]),
             Paragraph(f"{escape(result.submission.name)}: <b>{result.copied_percent:.1f}% copied</b> "
                       f"({result.verdict}). {escape(result.algorithm)}, k = {result.k}, "
                       f"{result.comparisons:,} comparisons, {result.time_ms:.1f} ms.", styles["Normal"]),
             Spacer(1, 10)]
    for i, p in enumerate(result.passages, 1):
        story.append(Paragraph(f"{i}. {escape(p.line)} &rarr; {escape(_where(p))} ({p.engine}"
                               f"{', quoted/cited' if p.cited else ''})", styles["Normal"]))
    story += [Spacer(1, 10), Paragraph("Submission", styles["Heading2"])]
    line = ""
    for text, name in highlighted_runs(result):
        for i, piece in enumerate(text.split("\n")):
            if i:                                       # new line: close the paragraph
                story.append(Paragraph(line or "&nbsp;", styles["BodyText"]))
                line = ""
            if piece:
                line += (escape(piece) if name is None else
                         f"<font backColor='{colours[name]}'>{escape(piece)}</font>")
    story.append(Paragraph(line or "&nbsp;", styles["BodyText"]))
    SimpleDocTemplate(str(path), title="TextLens report").build(story)
    return Path(path)
