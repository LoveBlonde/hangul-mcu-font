/* hgf.h - draw text from a .hgf font made by hgf.py. C99, no heap, no float.
 * The font stays in flash; hgf_font needs about 60 bytes of RAM.
 *
 *   hgf_font f;
 *   if (hgf_open(&f, data, len)) ...error...
 *   hgf_text(&f, "배터리 80%", gray, W, H, 10, 10);   // gray: W*H bytes, 0..255, cleared by you
 */
#ifndef HGF_H
#define HGF_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    const uint8_t *ranges, *base, *counts, *adv, *offs, *dims, *refs, *pix;
    uint32_t nparts, nrefs, npix;
    uint16_t nranges, nglyphs;
    uint8_t px, small;
    int8_t y0, x0;
} hgf_font;

static uint32_t hgf_u16(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8; }
static uint32_t hgf_u24(const uint8_t *p) { return hgf_u16(p) | (uint32_t)p[2] << 16; }
static uint32_t hgf_u32(const uint8_t *p) { return hgf_u24(p) | (uint32_t)p[3] << 24; }

/* Returns 0 on success, -1 if the data is not a complete .hgf file. */
static int hgf_open(hgf_font *f, const uint8_t *d, size_t len) {
    if (len < 24 || d[0] != 'H' || d[1] != 'G' || d[2] != 'F' || d[3] != '1') return -1;
    f->px = d[4]; f->small = d[5]; f->y0 = (int8_t)d[6]; f->x0 = (int8_t)d[7];
    f->nranges = (uint16_t)hgf_u16(d + 8); f->nglyphs = (uint16_t)hgf_u16(d + 10);
    f->nparts = hgf_u32(d + 12); f->nrefs = hgf_u32(d + 16); f->npix = hgf_u32(d + 20);
    if (f->nparts > 65535 || f->nrefs > 255u * 65535u || f->npix >= 1u << 24) return -1;
    f->ranges = d + 24;
    f->base = f->ranges + 8u * f->nranges;
    f->counts = f->base + 4u * ((f->nglyphs + 31u) / 32u);
    f->adv = f->counts + f->nglyphs;
    f->offs = f->adv + f->nglyphs;
    f->dims = f->offs + 3u * f->nparts;
    f->refs = f->dims + 2u * f->nparts;
    f->pix = f->refs + (f->small ? 3u : 4u) * f->nrefs;
    return (size_t)(f->pix - d) + f->npix == len ? 0 : -1;
}

/* Glyph index of a Unicode code point, or -1. */
static int hgf_find(const hgf_font *f, uint32_t cp) {
    for (int i = 0; i < f->nranges; i++) {
        const uint8_t *r = f->ranges + 8 * i;
        uint32_t s = hgf_u32(r);
        if (cp >= s && cp - s < hgf_u16(r + 4)) return (int)(hgf_u16(r + 6) + cp - s);
    }
    return -1;
}

/* Draw one character with its em box's top-left corner at (x, y). Clips. Returns the advance in pixels. */
static int hgf_char(const hgf_font *f, uint32_t cp, uint8_t *buf, int w, int h, int x, int y) {
    int g = hgf_find(f, cp);
    if (g < 0) return f->px / 2;
    uint32_t n = hgf_u32(f->base + 4 * (g >> 5));
    for (int i = g & ~31; i < g; i++) n += f->counts[i];
    for (uint32_t end = n + f->counts[g]; n < end && n < f->nrefs; n++) {
        uint32_t id; int px, py;
        if (f->small) {
            uint32_t v = hgf_u24(f->refs + 3 * n);
            id = v >> 10; py = (int)(v >> 5 & 31); px = (int)(v & 31);
        } else {
            const uint8_t *r = f->refs + 4 * n;
            id = hgf_u16(r); py = r[2]; px = r[3];
        }
        if (id >= f->nparts) continue;
        int ph = f->dims[2 * id], pw = f->dims[2 * id + 1], stride = (pw + 1) / 2;
        uint32_t off = hgf_u24(f->offs + 3 * id);
        if (off + (uint32_t)ph * (uint32_t)stride > f->npix) continue;
        const uint8_t *s = f->pix + off;
        px += x + f->x0; py += y + f->y0;
        for (int j = 0; j < ph; j++, s += stride) {
            if (py + j < 0 || py + j >= h) continue;
            uint8_t *row = buf + (size_t)(py + j) * (size_t)w;
            for (int i = 0; i < pw; i++) {
                int v = i & 1 ? s[i >> 1] & 15 : s[i >> 1] >> 4;
                if (!v || px + i < 0 || px + i >= w) continue;
                v = row[px + i] + v * 17;
                row[px + i] = (uint8_t)(v > 255 ? 255 : v);
            }
        }
    }
    return f->adv[g];
}

/* Draw UTF-8 text; '\n' starts a new line. Returns the x position after the last character. */
static int hgf_text(const hgf_font *f, const char *t, uint8_t *buf, int w, int h, int x, int y) {
    const uint8_t *s = (const uint8_t *)t;
    int x0 = x;
    while (*s) {
        uint32_t c = *s++;
        int more = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : c >= 0xC0 ? 1 : 0;
        if (more) c &= 0x3Fu >> more;
        while (more-- && (*s & 0xC0) == 0x80) c = c << 6 | (*s++ & 0x3F);
        if (c == '\n') { x = x0; y += f->px + f->px / 3; continue; }
        x += hgf_char(f, c, buf, w, h, x, y);
    }
    return x;
}
#endif
