/* cc -O2 example.c -o example && ./example font.hgf "안녕하세요 123" out.pgm */
#include <stdio.h>
#include <stdlib.h>
#include "hgf.h"
#define W 240
#define H 240
int main(int argc, char **argv) {
    static uint8_t screen[W * H];
    if (argc != 4) return fprintf(stderr, "usage: %s font.hgf text out.pgm\n", argv[0]), 2;
    FILE *fp = fopen(argv[1], "rb");
    if (!fp) return perror(argv[1]), 1;
    fseek(fp, 0, SEEK_END); long n = ftell(fp); rewind(fp);
    uint8_t *data = malloc((size_t)n);
    if (!data || fread(data, 1, (size_t)n, fp) != (size_t)n) return fprintf(stderr, "read error\n"), 1;
    fclose(fp);
    hgf_font f;
    if (hgf_open(&f, data, (size_t)n)) return fprintf(stderr, "not a .hgf file\n"), 1;
    hgf_text(&f, argv[2], screen, W, H, 10, 10);
    fp = fopen(argv[3], "wb");
    if (!fp) return perror(argv[3]), 1;
    fprintf(fp, "P5 %d %d 255\n", W, H); fwrite(screen, 1, sizeof screen, fp); fclose(fp); free(data);
    return 0;
}
