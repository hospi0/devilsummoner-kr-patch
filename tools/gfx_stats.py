# -*- coding: utf-8 -*-
r"""능력치 그림 한글화 (2026-11-28) — 상태·레벨업·장비 전·악마 화면의 RGB 스프라이트
  묶음(아이콘 16×16 ×6 → 이름 48×12 ×10)이 4벌: DA_3D 0x12000 · EVENT 0x48FCC · LEVEL_UP 0xC750 · NORMCOM 0x2076C
  이름 = 흰 글자(FFFF) + 검은 그림자(8000, +1,+1), 바탕 투명(0000). 한글 = Galmuri11(12px 칸).
  아이콘 = 대각선 그라데이션 바탕(값 = 열−행 대각선) + 밝은 글자(행마다 FFxx) + 그림자(8000, +1,+1) + 테두리. 바탕은 6장의 같은 대각선 최빈값.
  python tools/gfx_stats.py → work/check/미리보기_능력치그림.png (원본|한글) · build.py 가 apply() 호출"""
import os, struct, sys
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from bdf import Font

G11 = Font(r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri11.bdf')
COPIES = {'DA_3D.BIN': 0x12000, 'EVENT.BIN': 0x48FCC, 'LEVEL_UP.BIN': 0xC750, 'NORMCOM.BIN': 0x2076C}
ICONS = ['힘', '지', '마', '내', '속', '운']                     # 力 知 魔 耐 速 運
TYPES_OFF, TYPES_N = 0x3900, 11                              # 묶음 뒤 40×12 그림: 忠誠度 + 성격 10종(악마 상태 2쪽 «TYPE»)
TYPES = ['충성도', '강건', '흉포', '성급', '교활', '오만', '온화', '소심', '냉정', '신중', '겸허']   # 忠誠度 剛健 獰猛 気短 狡猾 高慢 温和 臆病 冷静 慎重 虚心
TYPES_IN = {'EVENT.BIN': 11, 'NORMCOM.BIN': 11, 'DA_3D.BIN': 1}       # DA_3D 는 忠誠度 한 장만 있음
LABELS = ['검공격력', '검명중력', '총공격력', '총명중력', '방어력', '회피력', '마법위력', '마법방어', '공격력', '명중력']


def glyph_pts(ch):
    pts, _ = G11.draw(ch)
    return [(x, y - 3) for x, y in pts]                     # 잉크 y 3~13 → 0~10


def make_label(text, W=48):
    H = 12; px = [0] * (W * H); x0 = 0
    for ch in text:
        pts = glyph_pts(ch)
        for x, y in pts:                                    # 그림자 먼저
            X, Y = x0 + x + 1, y + 1
            if 0 <= X < W and 0 <= Y < H and px[Y * W + X] == 0: px[Y * W + X] = 0x8000
        for x, y in pts:
            X, Y = x0 + x, y
            if 0 <= X < W and 0 <= Y < H: px[Y * W + X] = 0xFFFF
        x0 += 12
    return struct.pack('>%dH' % (W * H), *px)


def icon_parts(icons):
    """6장 원본 → (대각선 바탕 표, 행별 글자 색)"""
    diag = {}; rowcol = {}
    for d in icons:
        ws = struct.unpack('>256H', d)
        for y in range(1, 15):
            for x in range(1, 15):
                v = ws[y * 16 + x]
                if v == 0x8000: continue
                if v >= 0xFF00 or (v & 0x7FFF) > 0x7FC0: rowcol.setdefault(y, Counter())[v] += 1; continue
                diag.setdefault(x - y, Counter())[v] += 1
    D = {k: c.most_common(1)[0][0] for k, c in diag.items()}
    R = {k: c.most_common(1)[0][0] for k, c in rowcol.items()}
    return D, R


def make_icon(orig, ch, D, R):
    ws = list(struct.unpack('>256H', orig))
    for y in range(1, 15):
        for x in range(1, 15):
            k = x - y
            while k not in D: k += 1 if k < 0 else -1
            ws[y * 16 + x] = D[k]
    pts = [(x + 2, y + 2) for x, y in glyph_pts(ch)]
    for x, y in pts:
        if 1 <= x + 1 < 15 and 1 <= y + 1 < 15: ws[(y + 1) * 16 + x + 1] = 0x8000
    for x, y in pts:
        if 1 <= x < 15 and 1 <= y < 15:
            ry = min(R, key=lambda r: abs(r - y)); ws[y * 16 + x] = R[ry]
    return struct.pack('>256H', *ws)


def build(orig_bytes):
    base = 0
    icons = [orig_bytes[base + 0x200 * i: base + 0x200 * (i + 1)] for i in range(6)]
    D, R = icon_parts(icons)
    new = bytearray(orig_bytes[:0xC00 + 0x480 * 10])
    for i, ch in enumerate(ICONS): new[0x200 * i:0x200 * (i + 1)] = make_icon(icons[i], ch, D, R)
    for i, t in enumerate(LABELS): new[0xC00 + 0x480 * i:0xC00 + 0x480 * (i + 1)] = make_label(t)
    return bytes(new)


def apply(get):
    import iso
    src = iso.Disc(1).read('/DA_3D.BIN')[0x12000:0x12000 + 0xC00 + 0x480 * 10]
    new = build(src)
    global EV_TYPES
    EV_TYPES = iso.Disc(1).read('/EVENT.BIN')[0x48FCC + TYPES_OFF:0x48FCC + TYPES_OFF + 0x3C0 * TYPES_N]
    for f, off in COPIES.items():
        d = get(f)
        assert bytes(d[off:off + len(src)]) == src, f
        d[off:off + len(new)] = new
        for i in range(TYPES_IN.get(f, 0)):                     # 40×12 유형 그림(EVENT 사본과 같은 바이트인지 확인)
            o = off + TYPES_OFF + 0x3C0 * i; ref = EV_TYPES[0x3C0 * i:0x3C0 * (i + 1)]
            assert bytes(d[o:o + 0x3C0]) == ref, (f, i)
            d[o:o + 0x3C0] = make_label(TYPES[i], 40)
    return len(COPIES)


if __name__ == '__main__':
    import iso
    from PIL import Image, ImageDraw
    src = iso.Disc(1).read('/DA_3D.BIN')[0x12000:0x12000 + 0xC00 + 0x480 * 10]
    new = build(src)

    def img(b, off, w, h):
        px = []
        for k in range(w * h):
            p = struct.unpack_from('>H', b, off + 2 * k)[0]
            px.append(((p & 31) << 3, ((p >> 5) & 31) << 3, ((p >> 10) & 31) << 3) if p & 0x8000 else (90, 90, 110))
        im = Image.new('RGB', (w, h)); im.putdata(px); return im
    S = 5; sh = Image.new('RGB', (2 * (48 * S + 30) + 20, 10 * (12 * S + 10) + 6 * (16 * S + 10) + 40), (40, 40, 50)); dr = ImageDraw.Draw(sh)
    dr.text((10, 2), '원본', fill=(255, 255, 0)); dr.text((48 * S + 50, 2), '한글', fill=(255, 255, 0))
    y = 20
    for i in range(6):
        sh.paste(img(src, 0x200 * i, 16, 16).resize((16 * S, 16 * S), Image.NEAREST), (10, y))
        sh.paste(img(new, 0x200 * i, 16, 16).resize((16 * S, 16 * S), Image.NEAREST), (48 * S + 50, y)); y += 16 * S + 10
    for i in range(10):
        sh.paste(img(src, 0xC00 + 0x480 * i, 48, 12).resize((48 * S, 12 * S), Image.NEAREST), (10, y))
        sh.paste(img(new, 0xC00 + 0x480 * i, 48, 12).resize((48 * S, 12 * S), Image.NEAREST), (48 * S + 50, y)); y += 12 * S + 10
    out = os.path.join(ROOT, 'work', 'check', '미리보기_능력치그림.png'); sh.save(out); print(out)
