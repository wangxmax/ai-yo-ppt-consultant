"""Inspect PPTX and/or PDF locally. Success still requires review of real rendered pages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

from deck_check import Deck, text

DAMAGED = re.compile(r"�|(?:[?？□▯]\s*){3,}")
HAN = re.compile(r"[\u3400-\u9fff]")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run(*args):
    proc = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=120, env={**os.environ, "LC_ALL": "C"})
    if proc.returncode or b"Syntax Error" in proc.stderr:
        raise ValueError(str(args[0]) + " failed. Check the document locally.")
    return proc.stdout.decode("utf-8", "replace")


def check_text(pages, expected, issues, label):
    for i, body in enumerate(pages, 1):
        if DAMAGED.search(body):
            issues.append(f"{label} {i}: possible missing glyphs or repeated question marks")
    compact = [re.sub(r"\s+", "", body) for body in pages]
    for sample in expected:
        if not sample.strip() or not any(re.sub(r"\s+", "", sample) in part for part in compact):
            issues.append(f"{label}: expected text absent")


def powerpoint(path, expected, issues):
    with ZipFile(path) as archive:
        deck = Deck(archive)
        info = deck.summary(None)
        deck.strict_check(info)
        pages = [text(deck.xml(name)) for name in deck.pages]
    check_text(pages, expected, issues, "PPTX")
    return dict(sha256=digest(path), pages=len(pages), package=info["package_parts"],
                external_links=info["external_links"], structural_check="passed",
                hidden=[s["page"] for s in info["slides"] if s["hidden"]],
                charts=sum(s["objects"].get("chart", 0) for s in info["slides"]),
                tables=sum(s["objects"].get("table", 0) for s in info["slides"])), pages


def pdf(path, expected, image_mode, original, output, issues):
    p = str(path.resolve())
    match = re.search(r"^Pages:\s+(\d+)", run("pdfinfo", p), re.M)
    if not match or not 1 <= int(match[1]) <= 500:
        raise ValueError("PDF pages not found or outside 1–500 inspection range")
    count = int(match[1])
    content = run("pdftotext", "-layout", "-enc", "UTF-8", p, "-").split("\f")
    if content and not content[-1].strip():
        content.pop()
    if len(content) != count:
        issues.append("PDF: text extraction page count mismatch")
    check_text(content, expected, issues, "PDF")
    empty = [i for i, body in enumerate(content, 1) if not body.strip()]
    if empty and not image_mode:
        issues.append("PDF: no extractable text on pages " + str(empty))
    for i, (src, dst) in enumerate(zip(original, content), 1):
        if HAN.search(src) and (not image_mode or dst.strip()) and not HAN.search(dst):
            issues.append(f"PDF {i}: original Chinese missing in extracted text")
    fonts = run("pdffonts", p).splitlines()[2:]
    unembedded = sum(bool(re.search(r"\sno\s+(?:yes|no)\s+(?:yes|no)\s+\d+\s+\d+\s*$", line)) for line in fonts)
    if image_mode and empty:
        images = run("pdfimages", "-list", p)
        found = {int(i) for i in re.findall(r"^\s*(\d+)\s+\d+\s+image\s", images, re.M)}
        if set(empty) - found:
            issues.append("PDF: no image or readable text found on some pages")
    if unembedded and not (image_mode and len(empty) == count):
        issues.append("PDF: check unembedded fonts")
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        if output:
            output.mkdir(exist_ok=False)
            folder = output.resolve()
        run("pdftoppm", "-png", "-scale-to", "1280", p, str(folder / "page"))
        rendered = sum(f.stat().st_size > 8 for f in folder.glob("page-*.png"))
        if rendered != count:
            issues.append("PDF: incomplete render")
    return dict(sha256=digest(path), pages=count, rendered=rendered, no_text_pages=empty,
                unembedded_fonts=unembedded, image_mode=image_mode)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("deck", nargs="?", type=Path)
    ap.add_argument("--baseline", type=Path, help="Same deck before round-trip save, for object-loss checks")
    ap.add_argument("--pdf", type=Path, help="Requires Poppler command-line utilities")
    ap.add_argument("--expected-pages", type=int)
    ap.add_argument("--expect-text", action="append", default=[], help="Visible body text to find in each text document")
    ap.add_argument("--image-pdf", action="store_true", help="Permit a non-searchable PDF, inspect every image manually")
    ap.add_argument("--render-dir", type=Path, help="New private directory to keep PDF page renders")
    a = ap.parse_args()
    if not (a.deck or a.pdf) or ((a.image_pdf or a.render_dir) and not a.pdf):
        ap.error("Provide a PPTX, --pdf, or both. PDF options require --pdf.")
    if a.baseline and not a.deck:
        ap.error("--baseline requires the re-saved PPTX as the positional argument")
    if a.image_pdf and not a.deck and a.expect_text:
        ap.error("An image PDF alone cannot prove the expected text. Inspect it manually.")
    issues, source = [], []
    report = {"issues": issues, "visual_review_required": True, "presentation_app_tested": False}
    checks = (("pptx", a.deck), ("pdf", a.pdf))
    for kind, path in checks:
        if not path:
            continue
        try:
            if kind == "pptx":
                report[kind], source = powerpoint(path, a.expect_text, issues)
            else:
                report[kind] = pdf(path, [] if a.image_pdf else a.expect_text, a.image_pdf,
                                   source, a.render_dir, issues)
            if a.expected_pages is not None and report[kind]["pages"] != a.expected_pages:
                issues.append(kind + ": unexpected page count")
        except (BadZipFile, OSError, ET.ParseError, ValueError, RuntimeError, KeyError,
                AttributeError, TypeError, subprocess.SubprocessError) as exc:
            issues.append(kind + ": " + str(exc))
    if a.baseline and "pptx" in report:
        try:
            baseline, _ = powerpoint(a.baseline, [], issues)
            final = report["pptx"]
            report["baseline"] = baseline
            if final["pages"] != baseline["pages"]:
                issues.append("PPTX: page count changed after saving")
            for key in ("charts", "tables", "embeddings", "notesSlides"):
                before = baseline.get(key, baseline["package"].get(key))
                after = final.get(key, final["package"].get(key))
                if after < before:
                    issues.append(f"PPTX: {key} decreased from {before} to {after}, verify editability")
        except (BadZipFile, OSError, ET.ParseError, ValueError, RuntimeError, KeyError,
                AttributeError, TypeError) as exc:
            issues.append("baseline: " + str(exc))
    if "pptx" in report and "pdf" in report and report["pptx"]["pages"] != report["pdf"]["pages"]:
        issues.append("Different page counts. Check version and intentional omissions.")
    report["status"] = "investigate" if issues else "needs_visual_review"
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return int(bool(issues))


if __name__ == "__main__":
    raise SystemExit(main())
