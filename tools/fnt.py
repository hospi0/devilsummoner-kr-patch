# -*- coding: utf-8 -*-
"""FONT16 글자 번호 → 글자(임시 판독: 숫자·영문·가나만, 한자는 □) — 판독표 완성 전 조사용"""
T = {0: '　'}
for i, c in enumerate('0123456789'): T[1 + i] = c
for i in range(26): T[11 + i] = chr(65 + i); T[37 + i] = chr(97 + i)
H = 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをんぁぃぅぇぉっゃゅょ'
for i, c in enumerate(H): T[63 + i] = c
K = 'アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンァィゥェォッャュョ'
for i, c in enumerate(K): T[63 + len(H) + i] = c


def ch(v):
    if v & 0x8000: return '{%04X}' % v
    if v > 1871: return '[%X]' % v
    return T.get(v, '□')

# 탁음·반탁음(2026-11-27 OCR 다수결 + 글자판으로 확인) · 문장부호(OCR 다수결 확실 칸)
for i, c in enumerate('がぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽ'): T[0xCD + i] = c
T[0xE6] = 'ヴ'
for i, c in enumerate('ガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポ'): T[0xE7 + i] = c
T.update({0xAD: 'ー', 0xAE: '・', 0xAF: '：', 0xB3: '！', 0xB4: '？', 0xB5: '。', 0xC5: '＞', 0xC7: '、', 0xC8: '～',
          0xCA: '（', 0xCB: '）', 0x100: '…', 0x103: '「', 0x104: '」'})
