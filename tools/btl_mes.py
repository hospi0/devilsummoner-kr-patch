# -*- coding: utf-8 -*-
r"""전투 메시지 BTL_MES.MD8 + 효과 글꼴 FNT12X12.FON 한글화 (2026-11-28, 하스피 실기 «無効果·回避»)
  BTL_MES.MD8: u16 위치표(0x800 기준, FFFF 끝) 358개 → 0x800~ 바이트 문자열(0x80 끝).
    바이트: 0x0C~0x25 A~Z · 0x26~0x3F a~z · 0x02~0x0B 0~9 · 0x40 공백 · 0x41 が · 0x45/0x46 「」 (FNT8X12 8×12)
            0x48~0x7B = FNT12X12 칸(바이트−0x48, 32 B 칸 52개, 12×12) · 0x80~ 제어(0xA0 끝 대기 · 0xA3/0xA4 HP/MP 이름 등)
    그리는 곳: COMBAT 0x0604D3xx(문자열 해석) → 0x06047218(12×12 칸, R7 = 칸 번호, 글꼴 RAM 0x002F9000)
  한글: 효과 한자 31줄만 번역(TR) — 음절마다 FNT12X12 칸 하나(52칸 안), 그림은 Galmuri11 12px(font12_kr.glyph12).
  python tools/btl_mes.py → 검사 + 미리보기 work/check/미리보기_전투효과글꼴.png · build.py 가 apply(get) 호출"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)

G = '会心必殺反射吸収防御壁無効果回避範囲外皆不足復活攻撃力命中魔出現解除弾切失敗続消滅持正気奪威法呪殺物理所'
N_CELL = 52
# 줄 번호 → 번역(원문 구조 그대로: 앞뒤 공백·제어 코드는 {XX} 로)
TR = {
    296: '공격력', 297: '방어력', 298: '명중력', 299: '마법위력',
    319: ' 회심 {A0}', 320: ' 필살 {A0}', 321: ' 반사 {A0}', 322: ' 물리반사 {A0}', 323: ' 마법반사 {A0}', 325: ' 주살방어 {A0}',
    326: '흡수{A0}', 328: '무효과{A0}', 329: '효과지속중 무효{A0}', 330: '회피{A0}', 331: '실패{A0}', 332: '공격범위밖{A0}',
    333: '{A4} 없음{A0}', 334: '{A4} 부족{A0}', 335: '{A4} 회복{A0}', 336: '{A3} 회복{A0}', 337: '정신회복{A0}', 338: '부활{A0}',
    341: '방어벽 출현{A0}', 342: '반사벽 출현{A0}', 343: 'Kaja 해제{A0}', 344: 'Kumda 해제{A0}', 346: '{45}A Sikai{46} 소멸{A0}',
    347: ' 탄없음 {A0}', 355: 'COMP UNIT 회복{A0}', 356: 'COMP UNIT 부활{A0}', 357: ' 미소지 {A0}'}


def asc(c):
    if 'A' <= c <= 'Z': return 0x0C + ord(c) - 65
    if 'a' <= c <= 'z': return 0x26 + ord(c) - 97
    if '0' <= c <= '9': return 0x02 + ord(c) - 48
    if c == ' ': return 0x40
    raise ValueError(c)


def is_ko(c): return '가' <= c <= '힣'


def plan():
    syl = []
    for t in TR.values():
        i = 0
        while i < len(t):
            if t[i] == '{': i = t.index('}', i) + 1; continue
            if is_ko(t[i]) and t[i] not in syl: syl.append(t[i])
            i += 1
    assert len(syl) <= N_CELL, '음절 %d > 칸 %d' % (len(syl), N_CELL)
    return {c: k for k, c in enumerate(syl)}


def encode(t, cell):
    out = []; i = 0
    while i < len(t):
        if t[i] == '{': j = t.index('}', i); out.append(int(t[i + 1:j], 16)); i = j + 1; continue
        out.append(0x48 + cell[t[i]] if is_ko(t[i]) else asc(t[i])); i += 1
    return bytes(out) + b'\x80'


def split(d):
    n = 0
    while struct.unpack_from('>H', d, 2 * n)[0] != 0xFFFF: n += 1
    tab = struct.unpack_from('>%dH' % n, d, 0)
    msgs = []
    for k in range(n):
        a = 0x800 + tab[k]; b = 0x800 + tab[k + 1] if k + 1 < n else len(d)
        msgs.append(d[a:b])
    return msgs


def build(orig_mes, orig_fnt):
    import font12_kr as F
    cell = plan()
    msgs = split(orig_mes)
    for k, t in TR.items():
        o = ''.join(G[x - 0x48] if 0x48 <= x < 0x7C else '' for x in msgs[k])
        assert o, (k, '원문에 효과 한자 없음')
        msgs[k] = encode(t, cell)
    # 끝 패딩: 원본은 마지막 문자열 뒤 0 채움 — 같은 파일 크기 유지
    body = b''; tab = []
    for m in msgs: tab.append(len(body)); body += m
    head = struct.pack('>%dH' % len(tab), *tab) + b'\xff\xff'
    assert len(head) <= 0x800
    new = head.ljust(0x800, b'\0') + body
    assert len(new) <= len(orig_mes), ('BTL_MES 커짐', len(new), len(orig_mes))
    new = new.ljust(len(orig_mes), b'\0')
    fnt = bytearray(orig_fnt)
    for c, k in cell.items(): fnt[32 * k:32 * k + 32] = F.glyph12(c)
    return new, bytes(fnt), cell


def apply(get):
    import iso
    D = iso.Disc(1)
    mes, fnt, cell = build(D.read('/BTL_MES.MD8'), D.read('/FNT12X12.FON'))
    m = get('BTL_MES.MD8'); m[:] = mes
    f = get('FNT12X12.FON'); f[:] = fnt
    return len(TR), len(cell)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    d1 = open(os.path.join(ROOT, 'work', 'disc1', 'BTL_MES.MD8'), 'rb').read()
    f1 = open(os.path.join(ROOT, 'work', 'disc1', 'FNT12X12.FON'), 'rb').read()
    new, fnt, cell = build(d1, f1)
    print('줄 %d · 음절 %d/%d · 크기 %d → %d(원본)' % (len(TR), len(cell), N_CELL, len(d1), len(new)))
    from PIL import Image, ImageDraw
    S = 4; W = 13; rows = (N_CELL + W - 1) // W
    im = Image.new('RGB', (2 * W * (16 * S + 6) + 30, rows * (16 * S + 6) + 10), (30, 30, 40)); dr = ImageDraw.Draw(im)
    for half, src in enumerate((f1, fnt)):
        ox = half * (W * (16 * S + 6) + 20)
        for g in range(N_CELL):
            x0 = ox + (g % W) * (16 * S + 6); y0 = 5 + (g // W) * (16 * S + 6)
            for y in range(16):
                r = struct.unpack_from('>H', src, 32 * g + 2 * y)[0]
                for x in range(16):
                    if r >> (15 - x) & 1: dr.rectangle([x0 + x * S, y0 + y * S, x0 + x * S + S - 1, y0 + y * S + S - 1], fill=(255, 255, 255))
    out = os.path.join(ROOT, 'work', 'check', '미리보기_전투효과글꼴.png'); im.save(out); print(out)
