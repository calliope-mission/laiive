"""Render the print kit and pack one zip per language.

The artwork is frontend/public/print/kit.html (the QR beside it was made once:
`uvx segno --error q --border 0 --dark "#0C0A0A" https://laiive.com`, plus a
viewBox). Every poster size in every language, and the language-free sticker
and sticker sheet, go to vector PDFs through Chromium, then into
frontend/public/print/laiive-print-<lang>.zip with a README. Run it from
services/search, the one venv with Playwright: `make print-kit`. The zips are
committed; they change only when the artwork does.
"""

from __future__ import annotations

import sys
import tempfile
import zipfile
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PRINT = ROOT / "frontend" / "public" / "print"
KIT = (PRINT / "kit.html").as_uri()
LANGS = ("en", "es", "it", "ca", "fr")
# file name -> (width mm, height mm, the page's ?size=)
POSTERS = {
    "poster-a3": (297, 420, "a3"),
    "poster-a4": (210, 297, "a4"),
    "poster-a5": (148, 210, "a5"),
    "poster-a6": (105, 148, "a6"),
}
STICKERS = {
    "sticker-70mm": (76, 76, "sticker"),
    "sticker-sheet-a4": (210, 297, "sheet"),
}
FONTS = ("Bebas Neue", "DM Sans", "IBM Plex Mono")

README = {
    "en": """laiive print kit

poster-a3.pdf         297 x 420 mm, to the edge   - the door, the window
poster-a4.pdf         210 x 297 mm, to the edge   - the door, the bar
poster-a5.pdf         148 x 210 mm, to the edge   - the ticket table
poster-a6.pdf         105 x 148 mm, to the edge   - flyers, the counter
sticker-70mm.pdf      76 x 76 mm with 3 mm bleed, cut to a 70 mm circle - a sticker printer
sticker-sheet-a4.pdf  six 70 mm stickers on an A4 - home sticker paper and scissors

tell the print shop: print to the edge (full bleed), matte paper, the black is #0C0A0A.
the QR code opens laiive.com. keep the stickers at 40 mm or more so phones can read them.
""",
    "es": """kit de impresión laiive

poster-a3.pdf         297 x 420 mm, a sangre   - la puerta, el escaparate
poster-a4.pdf         210 x 297 mm, a sangre   - la puerta, la barra
poster-a5.pdf         148 x 210 mm, a sangre   - la mesa de entradas
poster-a6.pdf         105 x 148 mm, a sangre   - flyers, el mostrador
sticker-70mm.pdf      76 x 76 mm con 3 mm de sangre, corte circular de 70 mm - imprenta de pegatinas
sticker-sheet-a4.pdf  seis pegatinas de 70 mm en un A4 - papel adhesivo en casa y tijeras

dile a la imprenta: impresión a sangre, papel mate, el negro es #0C0A0A.
el código QR abre laiive.com. no imprimas las pegatinas por debajo de 40 mm o los móviles no las leen.
""",
    "it": """kit di stampa laiive

poster-a3.pdf         297 x 420 mm, al vivo   - la porta, la vetrina
poster-a4.pdf         210 x 297 mm, al vivo   - la porta, il bancone
poster-a5.pdf         148 x 210 mm, al vivo   - il tavolo dei biglietti
poster-a6.pdf         105 x 148 mm, al vivo   - flyer, la cassa
sticker-70mm.pdf      76 x 76 mm con 3 mm di abbondanza, taglio circolare da 70 mm - tipografia per adesivi
sticker-sheet-a4.pdf  sei adesivi da 70 mm su un A4 - carta adesiva a casa e forbici

di' alla tipografia: stampa al vivo, carta opaca, il nero è #0C0A0A.
il codice QR apre laiive.com. non stampare gli adesivi sotto i 40 mm o i telefoni non li leggono.
""",
    "ca": """kit d'impressió laiive

poster-a3.pdf         297 x 420 mm, a sang   - la porta, l'aparador
poster-a4.pdf         210 x 297 mm, a sang   - la porta, la barra
poster-a5.pdf         148 x 210 mm, a sang   - la taula d'entrades
poster-a6.pdf         105 x 148 mm, a sang   - flyers, el taulell
sticker-70mm.pdf      76 x 76 mm amb 3 mm de sang, tall circular de 70 mm - impremta d'adhesius
sticker-sheet-a4.pdf  sis adhesius de 70 mm en un A4 - paper adhesiu a casa i tisores

digues a la impremta: impressió a sang, paper mat, el negre és #0C0A0A.
el codi QR obre laiive.com. no imprimeixis els adhesius per sota de 40 mm o els mòbils no els llegeixen.
""",
    "fr": """kit d'impression laiive

poster-a3.pdf         297 x 420 mm, bord perdu   - la porte, la vitrine
poster-a4.pdf         210 x 297 mm, bord perdu   - la porte, le bar
poster-a5.pdf         148 x 210 mm, bord perdu   - la table des billets
poster-a6.pdf         105 x 148 mm, bord perdu   - flyers, le comptoir
sticker-70mm.pdf      76 x 76 mm avec 3 mm de fond perdu, découpe ronde de 70 mm - imprimeur de stickers
sticker-sheet-a4.pdf  six stickers de 70 mm sur un A4 - papier autocollant à la maison et ciseaux

dites à l'imprimeur : impression bord perdu, papier mat, le noir est #0C0A0A.
le QR code ouvre laiive.com. pas de stickers sous 40 mm, les téléphones ne les lisent plus.
""",
}


def render(
    page: Page, lang: str, size: str, width: int, height: int, out: Path
) -> None:
    page.goto(f"{KIT}?lang={lang}&size={size}")
    page.wait_for_function("document.body.dataset.ready === '1'")
    # A fallback font prints without a word of complaint, so the fonts are
    # checked: a face loads only where it is used, so one that failed says
    # 'error' and the wordmark's Bebas, on every page, must say 'loaded'. A
    # layout that spills past the page would print a second page or lose its
    # foot, so the one block may not scroll.
    status = page.evaluate(
        "Object.fromEntries([...document.fonts].map((f) => [f.family, f.status]))"
    )
    failed = [font for font, state in status.items() if state == "error"]
    if failed or status.get(FONTS[0]) != "loaded":
        sys.exit(
            f"{lang}/{size}: fonts failed {failed}, loaded {status} (Google Fonts unreachable?)"
        )
    spill = page.evaluate(
        "(() => { const b = document.body.firstElementChild; return b.scrollHeight - b.clientHeight; })()"
    )
    if spill > 0:
        sys.exit(f"{lang}/{size}: the artwork spills {spill}px past the page")
    page.pdf(
        path=str(out),
        width=f"{width}mm",
        height=f"{height}mm",
        print_background=True,
        page_ranges="1",
    )


def main() -> None:
    PRINT.mkdir(exist_ok=True)
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as tmp:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        work = Path(tmp)
        stickers: dict[str, Path] = {}
        for name, (width, height, size) in STICKERS.items():
            stickers[name] = work / f"{name}.pdf"
            render(page, "en", size, width, height, stickers[name])
        for lang in LANGS:
            files = dict(stickers)
            for name, (width, height, size) in POSTERS.items():
                files[name] = work / f"{name}-{lang}.pdf"
                render(page, lang, size, width, height, files[name])
            out = PRINT / f"laiive-print-{lang}.zip"
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as pack:
                for name, path in files.items():
                    pack.write(path, f"laiive-print-{lang}/{name}.pdf")
                pack.writestr(f"laiive-print-{lang}/README.txt", README[lang])
            print(f"{out.relative_to(ROOT)}  {out.stat().st_size // 1024} KB")
        browser.close()


if __name__ == "__main__":
    main()
