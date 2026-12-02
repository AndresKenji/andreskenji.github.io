"""Genera un PDF del CV por idioma a partir del HTML ya construido en docs/.

Usa Chromium headless (Playwright) con media "print", así el PDF reutiliza el
CSS de impresión del tema y queda igual que la web. Requiere haber corrido
antes `python main.py`.

    pip install -r requirements-pdf.txt
    python -m playwright install chromium
    python -m scripts.build_pdf
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

from src.render import page_path, pdf_filename
from src.storage import load_config


def build_pdfs(output_dir: str | Path = "docs") -> list[Path]:
    config = load_config()
    generated = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.emulate_media(media="print")
        for lang in config["languages"]:
            html = page_path(lang, output_dir)
            if not html.exists():
                sys.exit(f"No existe {html}: corre primero `python main.py`.")
            pdf = html.parent / pdf_filename(lang)
            page.goto(html.resolve().as_uri(), wait_until="networkidle")
            page.pdf(path=str(pdf), format="A4", print_background=True, prefer_css_page_size=True)
            generated.append(pdf)
            print(f"Generated: {pdf} ({lang.upper()})")
        browser.close()
    return generated


if __name__ == "__main__":
    build_pdfs()
