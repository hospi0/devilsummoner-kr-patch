# -*- coding: utf-8 -*-
"""FONT16 칸 → 문자 최종 표 data/charmap.tsv (칸 16진 · 문자 · 근거)
근거: 고정(tools/fnt.py) > 손(MANUAL) > OCR 다수결(3표+60%, work/ocr/vote.tsv) > OCR 약함 > 모양 대조(work/charmap.tsv)
python tools/charmap.py"""
import collections, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import fnt
MANUAL = {   # 2026-11-27 교정 시트(work/check/교정시트_1~3.png) 눈 확인
    0x0B0: '．', 0x0B2: '’', 0x0B6: '＄', 0x0B8: '♂', 0x105: '♡', 0x106: '♪', 0x107: '＝', 0x108: '％', 0x10E: '×',
    0x2CA: '口', 0x2FF: '断', 0x347: '鍛', 0x475: '格', 0x485: '淵', 0x48C: '罰', 0x4C5: '繰', 0x500: '臭', 0x509: '寂',
    0x50E: '僧', 0x513: '炊', 0x52D: '告', 0x545: '娘', 0x55C: '皮', 0x585: '姉', 0x586: '妹', 0x598: '塁', 0x5E1: '祟',
    0x5EE: '慣', 0x5F7: '齢', 0x4E0: '功',
    0x0C9: '＜', 0x142: '威', 0x1A2: '細'}   # 추출 검토(2026-11-27): «く魔法＞»→＜, «戚力»→威力


def build():
    shape = {int(l.split('\t')[0], 16): l.rstrip('\n').split('\t')[1] for l in list(open(os.path.join(ROOT, 'work', 'charmap.tsv'), encoding='utf-8'))[1:]}
    vote = {}
    p = os.path.join(ROOT, 'work', 'ocr', 'vote.tsv')
    for l in list(open(p, encoding='utf-8'))[1:]:
        f = l.rstrip('\n').split('\t'); vote[int(f[0], 16)] = (f[1], int(f[2]), int(f[3]))
    m = {}
    for k in range(1872):
        if k in fnt.T: m[k] = (fnt.T[k], '고정'); continue
        if k in MANUAL: m[k] = (MANUAL[k], '손'); continue
        if k in vote:
            c, a, t = vote[k]
            if a >= 3 and a >= 0.6 * t: m[k] = (c, 'OCR%d/%d' % (a, t)); continue
        if shape.get(k): m[k] = (shape[k], '모양') if k not in vote else (vote[k][0], 'OCR약%d/%d' % (vote[k][1], vote[k][2]))
    return m


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    m = build(); os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    with open(os.path.join(ROOT, 'data', 'charmap.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('칸\t문자\t근거\n')
        for k in sorted(m): f.write('%03X\t%s\t%s\n' % (k, m[k][0], m[k][1]))
    c = collections.Counter(v[1].rstrip('0123456789/') for v in m.values())
    print('칸', len(m), dict(c))


if __name__ == '__main__':
    main()
