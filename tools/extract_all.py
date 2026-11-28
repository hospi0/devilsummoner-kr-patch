# -*- coding: utf-8 -*-
r"""전체 텍스트 추출(2026-11-27) → work/tsv/ds_NNN.tsv (id · 파일 · 종류 · 위치 · 바이트 · 원문 · 번역)
  글자 = u16 빅엔디언 FONT16 번호(data/charmap.tsv), 0x8000 끝, 0x8001 줄바꿈 등 0x8xxx 제어는 {80XX}.
  종류
    EVE   : 0x4800 메시지 위치표(0x5000 기준 word, 증가) → 0x5000~ 메시지
    MDT   : word1~ 위치표(0x400 기준 word) → 0x400~ 문자열 (BTL_SRF·BUTU_SRF)
    REC1  : 1바이트 이름(FONT16 번호 < 256, 0 채움) — DVLNAME.DAT 8B×319, ITEMNAME/MAGNAME.DAT 96B 레코드 +4 (8B)
    REC2  : ITEMNAME/MAGNAME 레코드 안 u16 설명(0x8000 끝)
    RACE  : 종족 이름(1바이트) — DA_3D.BIN 0x4517C 6B×43 (빌더가 COMBAT.BIN 0x50DD8 «：» 끝 목록에도 같이 씀) — 맨 끝에 붙임(기존 id 유지, 2026-11-28)
  열 «최대» = 1바이트 이름(REC1·RACE)의 한글 최대 글자 수(띄어쓰기 포함) — 이름 훅(namehook) 한도: 8칸 이름 8자 · 종족 6자
  출력: work/tsv/ds_NNN.tsv(400줄) + my files/tsv/ds_NNN.tsv(18 KB 단위, 하스피 번역용)
    FIX   : 그 밖 파일 안 u16 문자열(0x8000 끝, EVE 에 쓰인 글자만으로 된 것) — 제자리(바이트 = 원래 길이+끝)
  python tools/extract_all.py"""
import collections, glob, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import iso

M = {int(l.split('\t')[0], 16): l.rstrip('\n').split('\t')[1] for l in list(open(os.path.join(ROOT, 'data', 'charmap.tsv'), encoding='utf-8'))[1:]}


def dec(ws):
    return ''.join('{%04X}' % v if v & 0x8000 else (M.get(v) or '{%03X}' % v) for v in ws)


def eve(w):
    tab = []; i = 0x2400
    while i < 0x2800 and (not tab or w[i] > tab[-1]): tab.append(w[i]); i += 1
    out = []
    for o in tab:
        a = 0x2800 + o; j = a
        if a >= len(w): continue
        while j < len(w) and w[j] != 0x8000: j += 1
        out.append((a * 2, (j + 1 - a) * 2, w[a:j]))
    return out


def mdt(w):
    tab = []; i = 1
    while i < 0x200 and (not tab or w[i] > tab[-1]): tab.append(w[i]); i += 1
    out = []
    for o in tab:
        a = 0x200 + o; j = a
        if a >= len(w): break
        while j < len(w) and w[j] != 0x8000: j += 1
        if j - a > 0: out.append((a * 2, (j + 1 - a) * 2, w[a:j]))
    return out


def name1(b):
    return ''.join(M.get(c, '{%03X}' % c) for c in b if c)


def rec(d, size, name_at, name_len, desc):
    out = []
    for r in range(len(d) // size):
        o = r * size; nm = d[o + name_at:o + name_at + name_len]
        if any(nm): out.append(('REC1', o + name_at, name_len, name1(nm)))
        if desc:
            w = struct.unpack('>%dH' % (size // 2), d[o:o + size])
            for k in range(len(w)):
                if w[k] == 0x8000:
                    s = k
                    lo = (name_at + name_len + 1) // 2                      # 이름 칸 뒤부터(레코드 안 u16 설명 — 칸 0 = 빈칸도 글자, 2026-11-27 «攻撃力18 命中7 ♂♀»)
                    while s > lo and (w[s - 1] < 1872 or w[s - 1] == 0x8001) and not (w[s - 1] == 0 and s - 2 >= lo and w[s - 2] == 0): s -= 1
                    while s < k and w[s] == 0: s += 1
                    if k - s >= 2 and all(x < 1872 or x == 0x8001 for x in w[s:k]):
                        out.append(('REC2', o + s * 2, (k + 1 - s) * 2, dec(w[s:k])))
    return out


def fix(w, ok, freq):
    """제자리 u16 문자열: 앞 0(빈칸 채움) 떼고, 2자 이상, EVE 에서 자주(30번+) 쓰인 글자 비율 60%+, 한 글자 반복 아님"""
    out = []; i = 0
    while i < len(w):
        j = i
        while j < len(w) and (w[j] in ok or w[j] in (0x8001, 0x8002, 0x8003, 0x8004)): j += 1
        s = i
        while s < j and w[s] == 0: s += 1
        seg = [x for x in w[s:j] if x < 0x8000]
        if j < len(w) and w[j] == 0x8000 and len(seg) >= 2:
            com = sum(1 for x in seg if freq[x] >= 30) / len(seg)
            top = collections.Counter(seg).most_common(1)[0][1] / len(seg)
            if com >= 0.6 and top <= 0.5 and any(x >= 0x3F for x in seg):
                out.append((s * 2, (j + 1 - s) * 2, w[s:j]))
        i = j + 1
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    D = iso.Disc(1); rows = []; files = {}
    for p, l, s in D.files: files[p.strip('/')] = (l, s)
    get = lambda n: D.sec(files[n][0], (files[n][1] + 2047) // 2048)[:files[n][1]]
    used = collections.Counter()
    for n in sorted(files):
        if n.endswith('.EVE'):
            d = get(n); w = struct.unpack('>%dH' % (len(d) // 2), d)
            for a, b, ws in eve(w):
                used.update(x for x in ws if x < 0x8000); rows.append((n, 'EVE', a, b, dec(ws)))
    ok = set(k for k, c in used.items() if c >= 2)
    for n in ('BTL_SRF.MDT', 'BUTU_SRF.MDT'):
        d = get(n); w = struct.unpack('>%dH' % (len(d) // 2), d[:len(d) // 2 * 2])
        for a, b, ws in mdt(w): rows.append((n, 'MDT', a, b, dec(ws)))
    for k, (t, o, b, txt) in enumerate(rec(get('DVLNAME.DAT'), 8, 0, 8, False)): rows.append(('DVLNAME.DAT', t, o, b, txt))
    for n in ('ITEMNAME.DAT', 'MAGNAME.DAT'):
        for t, o, b, txt in rec(get(n), 96, 4, 8, True): rows.append((n, t, o, b, txt))
    done = set(r[0] for r in rows)
    for n in sorted(files):
        if n in done or n.endswith(('.EVE', '.AIF', '.PCM', '.CPK', '.CHR', '.ECD', '.FON', '.COF', '.MDL')) or '/' in n or files[n][1] > 3_000_000: continue
        d = get(n)
        for al in (0,):
            dd = d[al:]; dd = dd[:len(dd) // 2 * 2]; w = struct.unpack('>%dH' % (len(dd) // 2), dd)
            for a, b, ws in fix(w, ok, used): rows.append((n, 'FIX', a + al, b, dec(ws)))
    d3 = get('DA_3D.BIN')
    for r in range(43): rows.append(('DA_3D.BIN', 'RACE', 0x4517C + 6 * r, 6, name1(d3[0x4517C + 6 * r:0x4517C + 6 * r + 6])))
    cn = get('CHARNAME.DAT')                                                   # 사람 이름 8 B×6(0 = 기본 주인공, 1 レイ・レイホゥ …) — 2026-11-28 추가
    for r in range(len(cn) // 8): rows.append(('CHARNAME.DAT', 'REC1', 8 * r, 8, name1(cn[8 * r:8 * r + 8])))
    nb = get('NAME.BIN')                                                       # 이름 입력 화면 문구(FIX 거름망에서 빠짐) — 2026-11-28 실기 «あなたの氏名は？»
    for a in (0x20B78, 0x20BA0, 0x20BC8, 0x20C40, 0x20CB8, 0x20D30, 0x20DD0):
        j = a
        while struct.unpack_from('>H', nb, j)[0] != 0x8000: j += 2
        rows.append(('NAME.BIN', 'FIX', a, j + 2 - a, dec(struct.unpack('>%dH' % ((j - a) // 2), nb[a:j]))))
    lim = {'REC1': 8, 'RACE': 6}
    lines = ['D%05d\t%s\t%s\t%X\t%d\t%s\t%s\t\n' % (i, n, t, a, b, lim.get(t, ''), txt) for i, (n, t, a, b, txt) in enumerate(rows)]
    head = 'id\t파일\t종류\t위치\t바이트\t최대\t원문\t번역\n'
    out = os.path.join(ROOT, 'work', 'tsv'); os.makedirs(out, exist_ok=True)
    for f in glob.glob(os.path.join(out, 'ds_*.tsv')): os.remove(f)
    for k in range(0, len(lines), 400):
        open(os.path.join(out, 'ds_%03d.tsv' % (k // 400 + 1)), 'w', encoding='utf-8', newline='\n').write(head + ''.join(lines[k:k + 400]))
    mf = os.path.join(ROOT, 'my files', 'tsv'); os.makedirs(mf, exist_ok=True)   # 하스피 지시(«tsv는 마이파일스에 18kb단위») 자리
    done_tr = sum(1 for f in glob.glob(os.path.join(mf, 'ds_*.tsv')) for l in open(f, encoding='utf-8').read().splitlines()[1:]
                  if len(l.split('	')) > 7 and l.split('	')[7].strip())
    if done_tr: raise SystemExit('my files/tsv 에 번역 %d 줄 — 덮어쓰지 않음(새 줄만 따로 내보낼 것)' % done_tr)
    for f in glob.glob(os.path.join(mf, 'ds_*.tsv')): os.remove(f)
    cap = 18 * 1024; part = []; size = len(head.encode()); nf = 0
    for l in lines:
        n = len(l.encode())
        if size + n > cap and part:
            nf += 1; open(os.path.join(mf, 'ds_%03d.tsv' % nf), 'w', encoding='utf-8', newline='\n').write(head + ''.join(part))
            part = []; size = len(head.encode())
        part.append(l); size += n
    if part:
        nf += 1; open(os.path.join(mf, 'ds_%03d.tsv' % nf), 'w', encoding='utf-8', newline='\n').write(head + ''.join(part))
    print('my files/tsv %d개 (18 KB 단위)' % nf)
    c = collections.Counter(r[1] for r in rows); ch = collections.Counter()
    for r in rows: ch[r[1]] += sum(1 for x in r[4] if x not in '{}' )
    byf = collections.Counter(r[0] for r in rows)
    print('줄', len(rows), dict(c)); print('파일', len(byf), byf.most_common(30))


if __name__ == '__main__':
    main()
