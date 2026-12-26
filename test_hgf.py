"""python3 test_hgf.py font.ttf  - encodes, decodes with the C code, compares with the original pixels."""
import ctypes
import subprocess
import sys
import tempfile
import unittest

import numpy as np

import hgf

FONT = sys.argv.pop() if len(sys.argv) > 1 else None
SHIM = '#include "hgf.h"\nint dopen(hgf_font*f,const uint8_t*d,int n){return hgf_open(f,d,n);}\n' \
       'int dchar(hgf_font*f,unsigned c,uint8_t*b,int w,int h,int x,int y){return hgf_char(f,c,b,w,h,x,y);}\n' \
       'int dtext(hgf_font*f,const char*t,uint8_t*b,int w,int h,int x,int y){return hgf_text(f,t,b,w,h,x,y);}\n'


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.mkdtemp()
        with open(d + "/s.c", "w") as fp:
            fp.write(SHIM)
        subprocess.check_call(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-O1", "-fsanitize=undefined",
                               "-fno-sanitize-recover", "-shared", "-fPIC", "-I.", d + "/s.c", "-o", d + "/s.so"])
        cls.c = ctypes.CDLL(d + "/s.so")

    def load(self, data):
        f = ctypes.create_string_buffer(256)
        return f, self.c.dopen(f, data, len(data))

    def draw(self, f, cp, n, x, y):
        b = np.zeros((n, n), np.uint8)
        adv = self.c.dchar(f, cp, b.ctypes.data_as(ctypes.c_void_p), n, n, x, y)
        return b, adv

    def check(self, px, rms, peak, chars, step):
        data, st = hgf.encode(FONT, px, chars, rms, peak)
        f, err = self.load(data)
        self.assertEqual(err, 0)
        hgf._init(FONT, px)
        worst, se, n = 0, 0.0, 0
        for s, c in (hgf.CHARSETS[k] for k in chars):
            for cp in range(s, s + c, step):
                want, _, adv = hgf.raster(cp, px)
                got, a = self.draw(f, cp, 2 * px, px // 2, px // 2)
                d = np.abs(got.astype(int) // 17 - want)
                worst, se, n = max(worst, d.max()), se + (d ** 2).sum() / 225, n + d.size
                self.assertEqual(a, adv)
        print(f"\n{px}px rms={rms} peak={peak}: {st['bytes']:,} bytes, worst pixel {worst}/15, "
              f"PSNR {-10 * np.log10(se / n + 1e-12):.1f} dB")
        return data, worst

    def test_exact_sharing(self):
        self.assertLessEqual(self.check(16, 0, 0, ("ascii", "jamo"), 1)[1], 2)

    def test_full_hangul(self):
        data, worst = self.check(24, 1.0, 3, ("ascii", "hangul"), 13)
        self.assertLessEqual(worst, 6)
        for cut in (0, 10, 23, 24, len(data) // 2, len(data) - 1):
            self.assertEqual(self.load(data[:cut])[1], -1)
        f, _ = self.load(data)
        whole, _ = self.draw(f, 0xBDC1, 96, 30, 30)
        for x, y in ((-10, -10), (85, 85), (-200, 0), (0, 500)):  # clipping
            got, _ = self.draw(f, 0xBDC1, 96, x, y)
            pad = np.pad(whole, 600)
            self.assertTrue((got == pad[600 + 30 - y:][:96, 600 + 30 - x:][:, :96]).all())
        b = np.zeros((96, 96), np.uint8)
        end = self.c.dtext(f, "가a\n나".encode(), b.ctypes.data_as(ctypes.c_void_p), 96, 96, 0, 0)
        self.assertEqual(end, self.draw(f, ord("나"), 96, 0, 0)[1])
        self.assertTrue(b[32:].any())
        self.assertEqual(self.draw(f, 0x4E00, 96, 0, 0)[1], 12)  # missing character

    def test_large_size(self):
        self.check(40, 1.0, 3, ("ascii",), 1)


if __name__ == "__main__":
    if not FONT:
        sys.exit(__doc__)
    unittest.main()
