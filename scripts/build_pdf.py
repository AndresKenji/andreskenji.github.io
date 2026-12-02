"""Genera un PDF del CV por idioma a partir del HTML ya construido en docs/.

Usa Chromium headless (Playwright) con media "print", así el PDF reutiliza el
CSS de impresión del tema y queda igual que la web. Requiere haber corrido
antes `python main.py`.

Para que el CV quepa en una sola hoja A4, se maqueta sobre una página más
ancha (A4 / escala) y luego se reduce a A4: el texto se reparte en líneas más
largas, ocupa menos alto y la barra lateral no se parte. Se elige la escala
más grande que lo logra sin bajar de MIN_SCALE; si ni así cabe, se imprime a
escala 1 en varias páginas, con la barra lateral rellenando todas.

    pip install -r requirements-pdf.txt
    python -m playwright install chromium
    python -m scripts.build_pdf
"""
import math
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from src.render import page_path, pdf_filename
from src.storage import load_config

# A4 en px CSS (96 dpi).
A4_WIDTH_PX = 210 / 25.4 * 96
A4_HEIGHT_PX = 297 / 25.4 * 96

# Por debajo de esto el texto queda demasiado pequeño para leerse cómodo.
MIN_SCALE = 0.8
SCALE_STEP = 0.01
# Holgura para que redondeos de Chromium no empujen una línea a otra página.
SAFETY_PX = 8


def _content_height(page: Page, scale: float) -> float:
    """Alto del contenido maquetado sobre una página de A4_WIDTH / scale de ancho."""
    page.set_viewport_size({"width": math.floor(A4_WIDTH_PX / scale), "height": 1000})
    return page.evaluate("document.querySelector('.page-wrapper').getBoundingClientRect().height")


def _fit(page: Page) -> tuple[float, int]:
    """Devuelve (escala, páginas): la mayor escala que deja todo en una hoja,
    o escala 1 y las páginas necesarias si no cabe ni con MIN_SCALE."""
    steps = round((1 - MIN_SCALE) / SCALE_STEP)
    for i in range(steps + 1):
        scale = round(1 - i * SCALE_STEP, 2)
        if _content_height(page, scale) <= A4_HEIGHT_PX / scale - SAFETY_PX:
            return scale, 1
    return 1.0, math.ceil((_content_height(page, 1.0) + SAFETY_PX) / A4_HEIGHT_PX)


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
            page.goto(html.resolve().as_uri(), wait_until="networkidle")
            page.evaluate("document.fonts.ready")

            scale, pages = _fit(page)
            # La hoja (y con ella el fondo de la barra lateral) llena exactamente
            # las páginas usadas, sin dejar un trozo en blanco al final.
            min_height = pages * A4_HEIGHT_PX / scale - SAFETY_PX / 2
            page.add_style_tag(content=f".page-wrapper {{ min-height: {min_height:.1f}px !important; }}")

            pdf = html.parent / pdf_filename(lang)
            page.pdf(path=str(pdf), format="A4", print_background=True, scale=scale)
            generated.append(pdf)
            print(f"Generated: {pdf} ({lang.upper()}, {pages} page(s), scale={scale})")
        browser.close()
    return generated


if __name__ == "__main__":
    build_pdfs()
