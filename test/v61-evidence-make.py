# -*- coding: utf-8 -*-
"""증거 이미지 — 「토끼와 흑곰」 v61 전수 크로스체크 결과 1장."""
from PIL import Image, ImageDraw, ImageFont

SHOTS = '/workspace/tmp/v61shots'
OUT = '/workspace/downloads/토끼와흑곰_크로스체크_확인.png'
FONT = '/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf'
W, H = 1600, 1360
INK = (58, 36, 46)
MUTED = (128, 100, 112)
PINK = (224, 57, 107)


def font(sz):
    return ImageFont.truetype(FONT, sz)


img = Image.new('RGB', (W, H), (255, 250, 251))
d = ImageDraw.Draw(img)
for y in range(H):
    t = y / H
    d.line([(0, y), (W, y)], fill=(int(255 - 6 * t), int(250 - 24 * t), int(251 - 18 * t)))

d.text((80, 62), '토끼와 흑곰  v61 전수 크로스체크', font=font(56), fill=INK)
d.text((82, 140), '320×568 · 360×800 · 390×844 실브라우저에서 탭 9종 · 키보드 · 주요 기능 182개 검사 전부 통과',
       font=font(28), fill=MUTED)
d.text((82, 182), '콘솔 · JS 예외 0건  |  가로 넘침 0건  |  배포 : 16a505374-dot.github.io/couple-date',
       font=font(26), fill=PINK)

PH_H = 700
shots = [('320×568', SHOTS + '/ev-home-320.png'), ('360×800', SHOTS + '/ev-home-360.png'),
         ('390×844', SHOTS + '/ev-home-390.png')]
ims = []
for label, path in shots:
    im = Image.open(path).convert('RGB')
    w = int(im.width * PH_H / im.height)
    ims.append((label, im.resize((w, PH_H), Image.LANCZOS)))

total_w = sum(i.width for _, i in ims) + 2 * 70
x = (W - total_w) // 2
top = 250
for label, im in ims:
    d.rectangle([x - 6, top - 6, x + im.width + 6, top + im.height + 6], fill=(246, 214, 224))
    img.paste(im, (x, top))
    d.rounded_rectangle([x - 2, top - 2, x + im.width + 2, top + im.height + 2], radius=18,
                        outline=(235, 190, 205), width=2)
    d.text((x + im.width // 2 - 44, top + im.height + 14), label, font=font(24), fill=MUTED)
    x += im.width + 70

box_top = top + PH_H + 66
d.rounded_rectangle([80, box_top, W - 80, box_top + 300], radius=22, fill=(255, 255, 255),
                    outline=(245, 205, 216), width=3)
d.text((116, box_top + 26), '이번 점검에서 찾아 고친 것 (v61)', font=font(32), fill=PINK)
lines = [
    '1. 설정 시트 「처음 만난 날」의 [오늘로]·[비우기] 버튼이 각각 100% 폭이라 시트가 오른쪽으로 348px 삐져나옴',
    '     → 한 줄에서 반씩 나눠 갖도록 고침 (320·360·390 모두 해결)',
    '2. 이모티콘·스티커 판(36칸)이 320px 화면에서 6px 넘침 — 스티커 SVG 가 64px 고정이었음',
    '     → 칸 폭에 맞춰 줄어들게 고침 (넓은 화면은 그대로 64px)',
]
yy = box_top + 76
for ln in lines:
    d.text((116, yy), ln, font=font(25), fill=INK)
    yy += 42
d.text((116, box_top + 264), '검사 도구 : couple-date-web/test/v61-crosscheck.py  ·  2026-12-16',
       font=font(22), fill=MUTED)

img.save(OUT)
print('saved', OUT, img.size)
