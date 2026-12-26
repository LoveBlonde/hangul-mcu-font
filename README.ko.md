# hangul-mcu-font

[English](README.md)

스마트 시계나 마이크로컨트롤러 보드 같은 소형 기기용 한글 글꼴 도구입니다. TTF나 OTF 글꼴을 한글 11,172자와 영문·숫자가 모두 든 `.hgf` 파일 하나로 바꾸고, C 헤더 파일 하나로 화면에 그립니다.

![기기 화면 예시](preview.png)

비슷한 획을 한 번만 저장해 용량을 줄입니다. 나눔고딕 24px은 545KB입니다. mcufont로는 한글만 담아도 1,700KB입니다.

## 사용법

글꼴을 변환합니다. 24는 글자 크기(픽셀)입니다.

```
pip install -r requirements.txt
python3 hgf.py NanumGothic.ttf 24 -o nanum24.hgf
```

PC에서 결과를 확인합니다.

```
cc -O2 example.c -o example
./example nanum24.hgf "배터리 80%" out.pgm
```

기기에서 글자를 그립니다.

```c
#include "hgf.h"

hgf_font f;
if (hgf_open(&f, data, len) == 0)
    hgf_text(&f, "안녕하세요", screen, 240, 240, 10, 10);  /* screen: 240*240바이트, 0..255 */
```

`--c-array 이름`을 붙이면 펌웨어에 바로 넣을 수 있는 C 파일로 저장합니다. 전체 옵션은 `python3 hgf.py -h`로 볼 수 있습니다.

## 알아 둘 점

- 글자 모양이 원본과 조금 다릅니다. `--rms 0 --peak 0`을 쓰면 똑같은 조각만 합칩니다.
- 글자 크기마다 파일이 따로 필요합니다.
- PC에서만 시험했습니다. 실제 기기에서는 아직 시험하지 않았습니다.
- 변환한 파일을 배포하기 전에 원본 글꼴의 라이선스를 확인하십시오.

## 라이선스

[MIT](LICENSE)
