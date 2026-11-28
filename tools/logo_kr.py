# -*- coding: utf-8 -*-
r"""타이틀 한글 로고 손질 (2026-11-28) — 하스피 그림 work/gfx/title_logo_kr_src.png(1518×1036, my files 원본 사본) → work/gfx/title_logo_kr_v4.png
  1) «전»(빨간 «진 여신전생»의 넷째 글자, 연결 성분 ㅈ·ㅓ·ㄴ)을 아래 24px·왼쪽 12px — 원본 «転»처럼 내림(하스피 «살짝», «오른쪽으로 붙었잖아 조금 왼쪽»)
     빈자리 = 배경 다시 그림: 문양 빨간 반쪽 가장자리를 «전» 주변 실제 가장자리 점(x 740~980)으로 원 맞춤 → 안쪽 = 근처 원 색, 바깥 = 검정
     (처음엔 원을 6점으로 맞춰 가장자리가 7px 높게 잡혀 원 색이 검정 자리로 번짐 — 하스피 «동그란 배경 어긋났어»)
     옮긴 글자 = 빨강 화소 + 2px 어두운 테두리만 붙임(원본 테두리 두께)
  2) «머» ㅓ 세로획 왼편 톱니(y 363~377, 6px 돌출)만 깎아 1103→1101 직선으로(하스피 A 지정)
  python tools/logo_kr.py → 결과 + 비교 미리보기 work/gfx/미리보기_로고v4_*.png"""
import os
import numpy as np
from PIL import Image, ImageFilter
from collections import deque
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GFX = os.path.join(ROOT, 'work', 'gfx')
DY, DX = 24, -12


def dil(m, r):
    return np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(2 * r + 1))) > 0


def label(m):
    lab = np.zeros(m.shape, int); n = 0
    for y, x in zip(*np.nonzero(m)):
        if lab[y, x]: continue
        n += 1; q = deque([(y, x)]); lab[y, x] = n
        while q:
            cy, cx = q.popleft()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < m.shape[0] and 0 <= nx < m.shape[1] and m[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = n; q.append((ny, nx))
    return lab


def main():
    src = Image.open(os.path.join(GFX, 'title_logo_kr_src.png')).convert('RGB')
    a = np.array(src).astype(np.float64); R, G, B = a[..., 0], a[..., 1], a[..., 2]
    red = (R > 100) & (R > G + 60) & (R > B + 60)
    # «전» 성분: 빨간 글자 줄(y 180~310) 안에서 x 820~925 에 중심이 있는 성분(ㅈ 827~888 · ㅓ 877~919 · ㄴ 846~890)
    box = (180, 310, 520, 1030)
    lab = label(red[box[0]:box[1], box[2]:box[3]])
    jeon = np.zeros(red.shape, bool)
    for i in range(1, lab.max() + 1):
        ys, xs = np.nonzero(lab == i)
        if len(ys) > 100 and 820 <= xs.mean() + box[2] <= 905 and xs.min() + box[2] >= 820: jeon[box[0]:box[1], box[2]:box[3]] |= lab == i
    ys, xs = np.nonzero(jeon); print('전 x %d~%d y %d~%d 화소 %d' % (xs.min(), xs.max(), ys.min(), ys.max(), len(ys)))
    other = dil(red & ~jeon, 1)
    # 배경 가장자리(원) — «전» 주변 실제 점
    busy = dil(red, 3); circ = (R > 25) & (R < 90) & (G < 20) & (B < 20); dark = (R + G + B) < 20
    pts = []
    for x in range(740, 981):
        for y in range(240, 340):
            if busy[y - 2:y + 3, x].any(): continue
            if dark[y - 2:y, x].all() and circ[y:y + 3, x].all(): pts.append((x, y)); break
    pts = np.array(pts, float)
    A = np.c_[2 * pts[:, 0], 2 * pts[:, 1], np.ones(len(pts))]; bb = (pts ** 2).sum(1)
    cx, cy, c = np.linalg.lstsq(A, bb, rcond=None)[0]; r = np.sqrt(c + cx * cx + cy * cy)
    res = np.abs(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r)
    print('가장자리 점 %d · 원 중심 (%.1f, %.1f) r %.1f · 오차 중앙 %.2f 최대 %.2f' % (len(pts), cx, cy, r, np.median(res), res.max()))
    H, W = red.shape; yy, xx = np.mgrid[0:H, 0:W]
    t = np.clip(r - np.hypot(xx - cx, yy - cy) + 0.5, 0, 1)
    circ_ok = circ & ~dil(red, 4)
    out = a.copy()
    V = dil(jeon, 3) & ~other                                   # 비울 자리(글자 + 테두리)
    for y, x in zip(*np.nonzero(V)):
        y0, y1, x0, x1 = max(0, y - 8), y + 9, max(0, x - 40), x + 41
        win = circ_ok[y0:y1, x0:x1]
        col = np.median(a[y0:y1, x0:x1][win], axis=0) if win.sum() > 5 else np.array([50., 2., 0.])
        out[y, x] = col * t[y, x]
    P = dil(jeon, 2) & ~other                                   # 붙일 것: 빨강 + 2px 테두리
    for y, x in zip(*np.nonzero(P)):
        ny, nx = y + DY, x + DX
        if other[ny, nx]: continue
        if jeon[y, x]: out[ny, nx] = a[y, x]
        else:                                                    # 테두리: 원 안이면 원 색과 섞지 않고 원본처럼 어둡게(원본 테두리 ≈ 20)
            out[ny, nx] = np.minimum(a[y, x], out[ny, nx]) if a[y, x].sum() > 60 else a[y, x] * 0 + np.minimum(out[ny, nx], 22)
    # 2) «머» 톱니
    ink = (out[..., 2] > 40) | (out.sum(-1) > 120)
    for y in range(363, 378):
        lx = 1103 + (1101 - 1103) * (y - 362) / (378 - 362)
        for x in range(1088, int(np.floor(lx))):
            if ink[y, x] or out[y, x].sum() > 30: out[y, x] = 0
    o = Image.fromarray(out.clip(0, 255).astype(np.uint8)); o.save(os.path.join(GFX, 'title_logo_kr_v4.png'))
    # 미리보기: «전» 주변 원본|새것, 위 = 그대로 · 아래 = 4배 밝게(검붉은 원 가장자리 확인용)
    bx = (760, 190, 980, 330)
    cmp = Image.new('RGB', (1340, 860), (60, 60, 60))
    for i, im in enumerate((src, o)):
        cr = im.crop(bx); cmp.paste(cr.resize((660, 420), Image.NEAREST), (i * 680, 0))
        br = Image.fromarray(np.clip(np.array(cr).astype(float) * 4, 0, 255).astype(np.uint8))
        cmp.paste(br.resize((660, 420), Image.NEAREST), (i * 680, 440))
    cmp.save(os.path.join(GFX, '미리보기_로고v4_전_원본왼쪽_새것오른쪽.png'))
    print('저장', os.path.join(GFX, 'title_logo_kr_v4.png'))


if __name__ == '__main__':
    main()
