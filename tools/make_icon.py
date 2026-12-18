"""Draws the Tunnel Vision icon (concentric rings on a dark rounded square) and writes
assets/icon.ico plus PNG sizes for the window header. Standard library only. Run once after design changes."""
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets"
BG = (23, 27, 33)
RINGS = [  # (radius, stroke width, colour) as fractions of the icon size
    (0.355, 0.075, (61, 90, 158)),
    (0.225, 0.075, (91, 140, 255)),
]
DOT = (0.095, (207, 224, 255))
CORNER = 0.22
SS = 4  # supersampling factor for anti-aliasing


def _inside_rounded_square(x, y):
    r = CORNER
    cx = min(max(x, r), 1 - r)
    cy = min(max(y, r), 1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def _sample(x, y):
    """Colour (or None for transparent) at a point in the unit square."""
    if not _inside_rounded_square(x, y):
        return None
    d = math.hypot(x - 0.5, y - 0.5)
    if d <= DOT[0]:
        return DOT[1]
    for radius, width, colour in RINGS:
        if abs(d - radius) <= width / 2:
            return colour
    return BG


def render(size):
    rows = []
    n = SS * SS
    for py in range(size):
        row = bytearray()
        for px in range(size):
            r = g = b = a = 0
            for sy in range(SS):
                for sx in range(SS):
                    c = _sample((px + (sx + 0.5) / SS) / size, (py + (sy + 0.5) / SS) / size)
                    if c:
                        r, g, b, a = r + c[0], g + c[1], b + c[2], a + 1
            if a:
                row += bytes((r // a, g // a, b // a, 255 * a // n))
            else:
                row += b"\0\0\0\0"
        rows.append(bytes(row))
    return rows


def png_bytes(size, rows):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\0" + r for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    OUT.mkdir(exist_ok=True)
    pngs = {}
    for size in (256, 64, 48, 32, 16):
        pngs[size] = png_bytes(size, render(size))
        if size in (32, 48, 64):
            (OUT / f"icon-{size}.png").write_bytes(pngs[size])
    sizes = sorted(pngs)
    offset = 6 + 16 * len(sizes)
    header = struct.pack("<HHH", 0, 1, len(sizes))
    entries, blobs = b"", b""
    for s in sizes:
        data = pngs[s]
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset + len(blobs))
        blobs += data
    (OUT / "icon.ico").write_bytes(header + entries + blobs)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
