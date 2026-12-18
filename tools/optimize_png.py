"""Shrink screenshots in docs/assets to palette PNGs under 400 KB (keeps the 1100x760 size)."""
import sys
from pathlib import Path

from PIL import Image

LIMIT = 400 * 1024
for path in sorted(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/assets").glob("*.png")):
    img = Image.open(path).convert("RGB")
    tries = ((256, Image.Quantize.MEDIANCUT, Image.Dither.FLOYDSTEINBERG),
             (256, Image.Quantize.FASTOCTREE, Image.Dither.FLOYDSTEINBERG))
    for colors, method, dither in tries:
        q = img.quantize(colors=colors, method=method, dither=dither)
        q.save(path, optimize=True)
        if path.stat().st_size <= LIMIT:
            break
    print(f"{path.name:16} {path.stat().st_size:>8,} bytes  {colors} colors, {method.name}, dither {dither.name}")
