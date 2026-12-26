#!/usr/bin/env python3
"""Convert a TrueType/OpenType font into one compact .hgf file for small devices.

Each glyph is cut into connected ink parts. Parts whose pixels differ by less than a
chosen bound are stored once and shared. Decode with hgf.h.
"""
import argparse
import os
import struct
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import find_objects, label

SS = 4  # supersampling used to compute the 4-bit coverage
CHARSETS = {"ascii": (0x20, 95), "jamo": (0x3131, 51), "hangul": (0xAC00, 11172)}
_font = None


def _init(path, px):
    global _font
    _font = ImageFont.truetype(path, px * SS)


def raster(cp, px):
    """Return (4-bit coverage, labelled supersampled mask, advance). Origin is at (px/2, px/2)."""
    side = 2 * px * SS
    im = Image.new("L", (side, side))
    ImageDraw.Draw(im).text((px * SS // 2, px * SS // 2), chr(cp), font=_font, fill=255)
    mask = np.asarray(im) > 127
    cover = np.round(mask.reshape(2 * px, SS, 2 * px, SS).mean((1, 3)) * 15).astype(np.int16)
    return cover, mask, round(_font.getlength(chr(cp)) / SS)


def split(job):
    cp, px = job
    _, mask, adv = raster(cp, px)
    lab, _ = label(mask, np.ones((3, 3)))
    parts = []
    for k, (sy, sx) in enumerate(find_objects(lab), 1):
        y, x = sy.start // SS, sx.start // SS
        h, w = -(-sy.stop // SS) - y, -(-sx.stop // SS) - x
        m = lab[y * SS:(y + h) * SS, x * SS:(x + w) * SS] == k
        t = np.round(m.reshape(h, SS, w, SS).mean((1, 3)) * 15).astype(np.int16)
        if t.any():
            parts.append((y - px // 2, x - px // 2, t))
    return adv, parts


def share(tiles, rms, peak):
    """Greedy grouping inside equal tile sizes. Returns the representative of every tile."""
    rep = np.zeros(len(tiles), int)
    by = {}
    for i, t in enumerate(tiles):
        by.setdefault(t.shape, []).append(i)
    for ix in by.values():
        ix = np.array(ix)
        X = np.stack([tiles[i] for i in ix]).reshape(len(ix), -1)
        left = np.arange(len(ix))
        while len(left):
            r = left[0]
            d = np.abs(X[left] - X[r])
            ink = ((X[left] > 0) | (X[r] > 0)).sum(1).clip(1)
            ok = (np.sqrt((d * d).sum(1) / ink) <= rms) & (d.max(1) <= peak)
            rep[ix[left[ok]]] = ix[r]
            left = left[~ok]
    return rep


def encode(path, px, charsets=("ascii", "hangul"), rms=1.0, peak=3, jobs=os.cpu_count()):
    if not 8 <= px <= 64:
        raise ValueError("size must be 8..64 px")
    ranges = [CHARSETS[c] for c in charsets]
    cps = [s + i for s, n in ranges for i in range(n)]
    with Pool(jobs, _init, (path, px)) as pool:
        glyphs = pool.map(split, [(c, px) for c in cps], 100)
    tiles = [t for _, ps in glyphs for *_, t in ps]
    rep = share(tiles, rms, peak)
    keep = sorted(set(rep.tolist()), key=lambda i: tiles[i].shape)
    if len(keep) > 65535:
        raise ValueError("too many distinct parts; raise --rms/--peak or use fewer characters")
    new = {i: k for k, i in enumerate(keep)}
    ys = [y for _, ps in glyphs for y, _, _ in ps]
    xs = [x for _, ps in glyphs for _, x, _ in ps]
    y0, x0 = min(ys), min(xs)
    small = len(keep) <= 16384 and max(ys) - y0 < 32 and max(xs) - x0 < 32
    refs, counts, base, n = bytearray(), bytearray(), [], 0
    for g, (_, ps) in enumerate(glyphs):
        if g % 32 == 0:
            base.append(n)
        if len(ps) > 255:
            raise ValueError("glyph has too many parts")
        counts.append(len(ps))
        for y, x, _ in ps:
            k = new[int(rep[n])]
            refs += (k << 10 | (y - y0) << 5 | (x - x0)).to_bytes(3, "little") if small \
                else struct.pack("<HBB", k, y - y0, x - x0)
            n += 1
    offs, dims, pix = bytearray(), bytearray(), bytearray()
    for i in keep:
        offs += len(pix).to_bytes(3, "little")
        dims += bytes(tiles[i].shape)
        t = np.pad(tiles[i], ((0, 0), (0, tiles[i].shape[1] % 2))).astype(np.uint8)
        pix += (t[:, ::2] << 4 | t[:, 1::2]).tobytes()
    if len(pix) >= 1 << 24:
        raise ValueError("pixel data exceeds 16 MB")
    head = struct.pack("<4sBBbbHHIII", b"HGF1", px, int(small), y0, x0, len(ranges), len(cps), len(keep), n, len(pix))
    out, first = head, 0
    for s, c in ranges:
        out += struct.pack("<IHH", s, c, first)
        first += c
    out += b"".join(struct.pack("<I", b) for b in base) + bytes(counts)
    out += bytes(min(max(a, 0), 255) for a, _ in glyphs) + bytes(offs) + bytes(dims) + bytes(refs) + bytes(pix)
    return out, {"glyphs": len(cps), "parts": len(tiles), "stored": len(keep), "bytes": len(out)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("font")
    ap.add_argument("px", type=int, help="font size in pixels (8..64)")
    ap.add_argument("-o", "--out")
    ap.add_argument("--chars", default="ascii,hangul", help="comma list of: " + ", ".join(CHARSETS))
    ap.add_argument("--rms", type=float, default=1.0, help="allowed average difference, in 1/15 of full ink")
    ap.add_argument("--peak", type=int, default=3, help="allowed difference of any one pixel, in 1/15 of full ink")
    ap.add_argument("--c-array", metavar="NAME", help="write a C source file instead of a binary")
    a = ap.parse_args()
    data, st = encode(a.font, a.px, a.chars.split(","), a.rms, a.peak)
    out = a.out or os.path.splitext(os.path.basename(a.font))[0] + f"-{a.px}" + (".c" if a.c_array else ".hgf")
    if a.c_array:
        rows = (",".join(map(str, data[i:i + 24])) for i in range(0, len(data), 24))
        with open(out, "w") as f:
            f.write(f"#include <stdint.h>\nconst uint32_t {a.c_array}_len = {len(data)};\n"
                    f"const uint8_t {a.c_array}[] = {{\n" + ",\n".join(rows) + "};\n")
    else:
        with open(out, "wb") as f:
            f.write(data)
    print(f"{out}: {st['bytes']:,} bytes, {st['glyphs']:,} characters, {st['parts']:,} parts -> {st['stored']:,} stored")


if __name__ == "__main__":
    main()
