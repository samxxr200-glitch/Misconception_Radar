"""Render docs/CASE_STUDY.md to docs/CASE_STUDY.pdf using Microsoft Edge (headless).

Usage: python tools/build_pdf.py
"""
import re
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "docs" / "CASE_STUDY.md"
HTML = ROOT / "docs" / "CASE_STUDY.html"
PDF = ROOT / "docs" / "CASE_STUDY.pdf"
EDGE = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")]

CSS = """
@page { size: A4; margin: 16mm 16mm 18mm 16mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1d2433; }
h1 { font-size: 22pt; margin: 0 0 2px; color: #13315c; }
h3:first-of-type { margin-top: 0; color: #2a7f7f; font-weight: 600; }
h2 { font-size: 14pt; color: #13315c; border-bottom: 2px solid #2a7f7f; padding-bottom: 3px; margin-top: 22px; break-after: avoid; }
h3 { font-size: 11.5pt; color: #13315c; margin: 14px 0 4px; break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 9.2pt; break-inside: auto; }
th { background: #13315c; color: white; text-align: left; padding: 4px 6px; }
td { border-bottom: 1px solid #d5dbe5; padding: 4px 6px; vertical-align: top; }
tr { break-inside: avoid; }
blockquote { border-left: 4px solid #2a7f7f; background: #eef6f6; margin: 8px 0; padding: 6px 12px; }
code { background: #f1f3f7; padding: 0 3px; border-radius: 3px; font-size: 9pt; }
pre { background: #f1f3f7; padding: 8px; font-size: 8.4pt; white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; }
hr { border: none; border-top: 1px solid #d5dbe5; }
em { color: #444; }
"""


def _blank_line_before_lists(md: str) -> str:
    """Python-Markdown needs a blank line before a list; GitHub doesn't. Insert one where missing."""
    out, in_code = [], False
    is_item = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")
    for line in md.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        if (not in_code and is_item.match(line) and out and out[-1].strip()
                and not is_item.match(out[-1]) and not out[-1].startswith((" ", "\t"))):
            out.append("")
        out.append(line)
    return "\n".join(out)


def main():
    src = _blank_line_before_lists(SRC.read_text(encoding="utf-8"))
    body = markdown.markdown(src, extensions=["tables", "fenced_code"])
    HTML.write_text(f"<!doctype html><html><head><meta charset='utf-8'><title>Misconception Radar</title>"
                    f"<style>{CSS}</style></head><body>{body}</body></html>", encoding="utf-8")
    edge = next((p for p in EDGE if p.exists()), None)
    if not edge:
        sys.exit(f"Edge not found. Open {HTML} in a browser and Print -> Save as PDF.")
    profile = ROOT / ".tmp" / "edge-profile"  # keep Edge's temp profile off the C: drive
    subprocess.run([str(edge), "--headless", "--disable-gpu", f"--user-data-dir={profile}",
                    "--no-pdf-header-footer", f"--print-to-pdf={PDF}", HTML.as_uri()],
                   check=True, timeout=120)
    print(f"Wrote {PDF}")


if __name__ == "__main__":
    main()
