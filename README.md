# hangul-mcu-font

[한국어](README.ko.md)

Compact Korean (Hangul) bitmap fonts for embedded systems: smartwatches, microcontroller (MCU) boards and other small devices. The converter turns a TTF or OTF font into one `.hgf` file with all 11,172 Hangul syllables plus ASCII, and a single C header draws it.

[![The same text drawn by mcufont (left) and hangul-mcu-font (right)](docs/compare.png)](https://loveblonde.github.io/hangul-mcu-font/)

**[Try it in your browser](https://loveblonde.github.io/hangul-mcu-font/)**: type your own text and compare the two side by side.

It stores similar strokes only once. Nanum Gothic at 24 px takes 545 KB, compared with about 1,390 KB in mcufont, which keeps every pixel exact.

## Usage

Convert a font (24 is the size in pixels):

```
pip install -r requirements.txt
python3 hgf.py NanumGothic.ttf 24 -o nanum24.hgf
```

Try it on a PC:

```
cc -O2 example.c -o example
./example nanum24.hgf "배터리 80%" out.pgm
```

Draw text on a device:

```c
#include "hgf.h"

hgf_font f;
if (hgf_open(&f, data, len) == 0)
    hgf_text(&f, "안녕하세요", screen, 240, 240, 10, 10);  /* screen: 240*240 bytes, 0..255 */
```

Add `--c-array NAME` to write a C source file you can compile into firmware. Run `python3 hgf.py -h` for all options.

## Notes

- Glyphs differ slightly from the original font. Use `--rms 0 --peak 0` to share only identical parts.
- Each pixel size needs its own file.
- Tested on a PC only, not yet on a real board.
- Check the font's licence before you distribute a converted file.

## License

[MIT](LICENSE)

The font data in `docs/` is derived from Nanum Gothic and is under the [SIL Open Font License](docs/OFL.txt).
