"""Font Awesome Free icons, inlined as SVG (no web font, no CDN, nothing loaded from outside).

The icons used by the site live in tools/fontawesome/{solid,brands}/<name>.svg, copied
from Font Awesome Free 7.3.1 (icons CC BY 4.0, see tools/fontawesome/LICENSE.txt).
    fa("gamepad")            -> solid icon
    fa("github", "brands")   -> brand icon
"""
from functools import lru_cache
from pathlib import Path
import re

DIR = Path(__file__).resolve().parent / "fontawesome"


@lru_cache(maxsize=None)
def _load(name, style):
    src = (DIR / style / f"{name}.svg").read_text(encoding="utf-8")
    box = re.search(r'viewBox="([^"]+)"', src).group(1)
    paths = "".join(re.findall(r"<path[^>]*/>", src))
    return box, paths


def fa(name, style="solid", cls="fa"):
    box, paths = _load(name, style)
    return (f'<svg class="{cls} fa-{name}" viewBox="{box}" aria-hidden="true" focusable="false">'
            f"{paths}</svg>")
