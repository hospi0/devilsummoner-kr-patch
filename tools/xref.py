# -*- coding: utf-8 -*-
"""SH-2 리터럴 참조 찾기 — python tools/xref.py 파일 적재주소 값(16진) [앞 명령수] [뒤 명령수]
  값을 담은 4바이트 리터럴 자리를 찾고, 그것을 MOV.L @(d,PC) 로 읽는 명령 주소와 주변 역어셈을 보여 준다."""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2dis


def refs(g, L, v):
    b = struct.pack('>I', v); out = []; i = g.find(b)
    while i >= 0:
        if i % 4 == 0:
            for o in range(max(0, i - 1024), i, 2):
                w = struct.unpack('>H', g[o:o + 2])[0]
                if w >> 12 == 0xD and ((L + o + 4) & ~3) + (w & 0xFF) * 4 == L + i: out.append((L + i, L + o))
        i = g.find(b, i + 1)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    p = sys.argv[1]; p = p if os.path.exists(p) else os.path.join(ROOT, 'work', 'disc1', p)
    g = open(p, 'rb').read(); L = int(sys.argv[2], 16); v = int(sys.argv[3], 16)
    nb = int(sys.argv[4]) if len(sys.argv) > 4 else 12; na = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    for lit, at in refs(g, L, v):
        print('--- 리터럴 %08X ← %08X' % (lit, at))
        print('\n'.join(sh2dis.dis(g, L, at - nb * 2, nb + na)))
