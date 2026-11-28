# -*- coding: utf-8 -*-
r"""빌더 자체 검산 (2026-11-28) — work/check/시험번역.json 의 번역을 넣은 임시 TSV 로 tools/build.py 를 돌리고(디스크 안 씀),
  나온 파일을 다시 풀어 «번역(부호 뒤 공백 지움·반각→전각 바꿈 뒤)»과 같은지 · 손 안 댄 메시지는 원문 그대로인지 확인.
  data/kmap.json 은 건드리지 않음(임시 kmap). python tools/build_selftest.py"""
import json, os, re, shutil, struct, subprocess, sys, tempfile, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import extract_all as X
import namehook2 as H
from iso import Disc


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    tr = json.load(open(os.path.join(ROOT, 'work', 'check', '시험번역.json'), encoding='utf-8'))
    T = tempfile.mkdtemp(); O = tempfile.mkdtemp()
    try:
        rows = {}
        for f in sorted(glob.glob(os.path.join(ROOT, 'my files', 'tsv', '*.tsv'))):
            ls = open(f, encoding='utf-8').read().splitlines(); out = [ls[0]]
            for l in ls[1:]:
                p = l.split('\t')
                if p[0] in tr: p[7] = tr[p[0]]
                rows[p[0]] = p; out.append('\t'.join(p))
            open(os.path.join(T, os.path.basename(f)), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
        env = dict(os.environ, DS_TSV=T, DS_KMAP=os.path.join(O, 'kmap.json'), DS_DUMP=O, PYTHONIOENCODING='utf-8')
        r = subprocess.run([sys.executable, os.path.join(HERE, 'build.py')], env=env, capture_output=True, text=True, encoding='utf-8')
        print(r.stdout[-1500:], r.stderr[-1500:])
        if r.returncode: raise SystemExit('빌드 실패')
        kmap = json.load(open(os.path.join(O, '_kmap.json'), encoding='utf-8'))['kmap']
        inv = {v: k for k, v in kmap.items()}
        sys.path.insert(0, HERE); import build as BLD
        D = Disc(1); ok = True
        for id_, t in tr.items():
            p = rows[id_]; f, kind, pos, n = p[1], p[2], int(p[3], 16), int(p[4])
            q = os.path.join(O, f)
            if not os.path.exists(q): print('  ✗', id_, '파일 안 바뀜', f); ok = False; continue
            d = open(q, 'rb').read()
            if kind == 'EVE':
                w = struct.unpack('>%dH' % (len(d) // 2), d); ms = X.eve(w)
                k = [a for a, b, ws in X.eve(struct.unpack('>%dH' % (len(D.read('/' + f)) // 2), D.read('/' + f)))].index(pos)
                ws = ms[k][2]
            elif kind == 'MDT':
                e = d[:len(d) // 2 * 2]; w = struct.unpack('>%dH' % (len(e) // 2), e)
                o0 = D.read('/' + f); o0 = o0[:len(o0) // 2 * 2]
                k = [a for a, b, ws in X.mdt(struct.unpack('>%dH' % (len(o0) // 2), o0))].index(pos)
                ws = X.mdt(w)[k][2]
            elif kind in ('FIX', 'REC2'):
                w = struct.unpack('>%dH' % (n // 2), d[pos:pos + n]); ws = list(w[:list(w).index(0x8000)])
            else:
                b = d[pos:pos + (8 if kind == 'REC1' else 6)]
                good = b[0] in (H.M2, H.M3); print('  %s %s %-6s %s 표식=%s' % ('✓' if good else '✗', id_, kind, b.hex(), good)); ok &= good; continue
            got = ''.join('{%04X}' % x if x & 0x8000 else inv.get(x) or X.M.get(x, '{%03X}' % x) for x in ws).replace('　', ' ')
            want = BLD.squeeze(t)
            for a_, b_ in BLD.NORM.items(): want = want.replace(a_, b_)
            want = want.replace(',', ',').replace('　', ' ')
            same = got == want
            print('  %s %s %-4s %s' % ('✓' if same else '✗', id_, kind, got if same else '\n      나옴 %s\n      바람 %s' % (got, want))); ok &= same
        # 손 안 댄 메시지 그대로인지(EVFILE_0 전체)
        f = 'EVFILE_0.EVE'; d = open(os.path.join(O, f), 'rb').read(); o = D.read('/' + f)
        new = X.eve(struct.unpack('>%dH' % (len(d) // 2), d)); old = X.eve(struct.unpack('>%dH' % (len(o) // 2), o))
        changed = {rows[i][3] for i in tr if rows[i][1] == f}
        keep_ok = all(n_[2] == o_[2] for n_, o_ in zip(new, old) if '%X' % o_[0] not in changed) and len(new) == len(old)
        print('  손 안 댄 EVFILE_0 메시지 그대로=%s (%d개)' % (keep_ok, len(old))); ok &= keep_ok
        print('빌더 검산', '통과' if ok else '실패')
    finally:
        shutil.rmtree(T, ignore_errors=True); shutil.rmtree(O, ignore_errors=True)


if __name__ == '__main__':
    main()
