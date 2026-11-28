# -*- coding: utf-8 -*-
r"""업마전(SHOPSMP) 전용 글꼴 FONT12 판독 (2026-11-28)
  업마전 화면은 FONT12.FON(32 B×432칸)을 FONT16 RAM 버퍼(LWRAM 0x0021A000) 0x000~0x1AF 에 덮어씀(스테이트 work/states/업마전_합체표.state 대조).
  0x00~0xFF 는 FONT16 과 같은 글자 배치(그림만 12px), 0x100~0x1AF 는 data/font12_charmap.tsv.
  python tools/font12.py → work/check/shopsmp_두글꼴.tsv (SHOPSMP 메시지마다 FONT16 / FONT12 풀이)"""
import os, sys, struct, glob, csv
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import build as B


def charmap12():
    m = {}
    for l in open(os.path.join(ROOT, 'data', 'font12_charmap.tsv'), encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        a, s = l.rstrip('\n').split('\t')
        for i, ch in enumerate(s): m[int(a, 16) + i] = ch
    return m


def decode(ws, cm16, cm12, use12):
    out = ''
    for w in ws:
        if w & 0x8000: out += '{%04X}' % w if w != 0x8000 else ''; continue
        if use12 and 0x100 <= w < 0x1B0: out += cm12.get(w, '{%03X}' % w); continue
        c = cm16.get(w, ('', ''))[0]
        out += c if c else '{%03X}' % w
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    from iso import Disc
    cm16 = B.charmap(); cm12 = charmap12()
    d = Disc(1).read('/SHOPSMP.EVE')
    rs = [r for f in sorted(glob.glob(os.path.join(ROOT, 'my files', 'tsv', '*.tsv'))) for r in csv.DictReader(open(f, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE) if r['파일'] == 'SHOPSMP.EVE']
    with open(os.path.join(ROOT, 'work', 'check', 'shopsmp_두글꼴.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('id\t1B0넘는칸\tFONT16\tFONT12\n')
        for r in rs:
            pos = int(r['위치'], 16); n = int(r['바이트']) // 2
            ws = struct.unpack('>%dH' % n, d[pos:pos + 2 * n])
            hi = sum(1 for w in ws if 0x1B0 <= w < 0x8000)
            fo.write('%s\t%d\t%s\t%s\n' % (r['id'], hi, decode(ws, cm16, cm12, False), decode(ws, cm16, cm12, True)))
    print('ok')
