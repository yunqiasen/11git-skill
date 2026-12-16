from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup


TEXT_SUFFIXES = {".txt"}
MARKDOWN_SUFFIXES = {".md", ".markdown"}
YAML_SUFFIXES = {".yaml", ".yml"}
HTML_SUFFIXES = {".html", ".htm"}


def detect_input_type(path: Path | None, text: str | None) -> str:
    if text is not None:
        return "plain_text"
    assert path is not None
    suffix = path.suffix.lower()
    if suffix in MARKDOWN_SUFFIXES:
        return "markdown"
    if suffix in YAML_SUFFIXES:
        return "yaml"
    if suffix in HTML_SUFFIXES:
        return "html"
    if suffix in TEXT_SUFFIXES:
        return "text_file"
    if suffix in {".doc", ".docx"}:
        return "document"
    if suffix == ".pdf":
        return "document"
    return "text_file"


def extract_file_text(path: Path, input_type: str) -> str:
    suffix = path.suffix.lower()
    if input_type in {"markdown", "yaml", "text_file"}:
        return path.read_text(encoding="utf-8")
    if input_type == "html":
        html = path.read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")
        return soup.get_text("\n")
    if suffix == ".docx":
        try:
            from docx import Document

            doc = Document(str(path))
            return "\n".join(paragraph.text for paragraph in doc.paragraphs)
        except Exception:
            return _extract_with_textutil(path)
    if suffix == ".doc":
        return _extract_with_textutil(path)
    if suffix == ".pdf":
        import pdfplumber

        chunks = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                chunks.append(page.extract_text() or "")
        return "\n".join(chunks)
    return path.read_text(encoding="utf-8")


def _extract_with_textutil(path: Path) -> str:
    import subprocess

    proc = subprocess.run(
        ["/usr/bin/textutil", "-convert", "txt", "-stdout", str(path)],
        text=True,
        capture_output=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"failed to extract {path.name}")
    return proc.stdout
