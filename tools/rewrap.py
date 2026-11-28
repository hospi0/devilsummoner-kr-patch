# -*- coding: utf-8 -*-
r"""창 넘침 자동 다시 접기 (2026-11-28, 하스피 «자동처리»)
  넘치는 쪽({8002} 사이)만: 그 쪽 줄({8001})을 이어 어절·문장부호 뒤에서 창 폭에 꽉 채워 다시 접고,
  줄 수가 창 줄 수를 넘으면 {8002}(새 쪽)로 나눔. 맞는 쪽은 손대지 않음. 한도·끼우기 폭 = tools/check_lines.py(받은 스샷 실측).
  대사창 EVE 20칸×3줄 · BTL_SRF 11칸×2줄 · BUTU_SRF 20칸×2줄 (MDT 는 쪽 넘김 코드가 원문에 없어 2줄 안에 안 들면 못 고침)
  선택지(한 줄)·제자리(FIX·REC2)는 대상 아님."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import check_lines as C

PUNCT_SP = re.compile(r'([,.!?:;)\]、。，．！？：；）］｝」』…‥・～〜♪♡]) +')
BRK_AFTER = set(',.!?、。，．！？…‥～~♪♡」』）)')
TOKRE = re.compile(r'\{[0-9A-F]{3,4}\}')
NL = chr(10)
SPC = ' ' + chr(0x3000) + NL
INS = {'{8007}', '{8006}', '{801C}', '{801B}', '{8012}', '{801F}', '{8010}', '{8019}', '{8013}', '{8014}', '{8015}', '{8016}', '{8017}', '{8018}'}   # 이름 끼우기(폭 있음, check_lines 끼우기 폭)


def squeeze(t): return PUNCT_SP.sub(r'\1', t)


def atoms(text):
    """'\n' = 원래 줄 이음. → [[낱말, 앞 구분자]] 구분자 = ' '·'　'·''(문장부호 뒤 — 빌더가 부호 뒤 공백을 지우므로)"""
    out = []; cur = ''; pend = ''; i = 0

    def push():
        nonlocal cur
        out.append([cur, pend]); cur = ''
    while i < len(text):
        m = TOKRE.match(text, i)
        if m: cur += m.group(0); i = m.end(); continue
        ch = text[i]; i += 1
        if ch in SPC:
            if cur:
                ends_p = TOKRE.sub(lambda m: m.group(0) if m.group(0) in INS else '', cur)[-1:] in BRK_AFTER   # 끝이 이름 끼우기 코드({8007} 등)면 부호 아님 — «……{8007} {8006}» 공백 살림 · 대기 코드({8003}{8004})는 건너봄
                push(); pend = '' if ends_p else (' ' if ch == NL else ch)
            continue
        cur += ch
        if ch in BRK_AFTER and i < len(text) and text[i] not in SPC and text[i] not in BRK_AFTER and text[i] != '{':
            push(); pend = ''
    if cur: push()
    if out: out[0][1] = ''
    return out


def fill(at, lim, W):
    lines = []; cur = ''; cw = 0
    for word, sep in at:
        w = C.width(word, W); sw = len(sep or '')
        if cur and cw + sw + w <= lim:
            cur += (sep or '') + word; cw += sw + w; continue
        if cur: lines.append(cur); cur = ''; cw = 0
        while w > lim:                                    # 한 낱말이 창보다 길면 글자 단위로
            k = 0; acc = 0; parts = re.findall(r'\{[0-9A-F]{3,4}\}|.', word)
            take = ''
            for p in parts:
                pw = C.width(p, W)
                if acc + pw > lim: break
                take += p; acc += pw; k += 1
            lines.append(take); word = ''.join(parts[k:]); w = C.width(word, W)
        cur = word; cw = w
    if cur: lines.append(cur)
    return lines


def carry_wrap(ls, lim, W):
    """원래 줄({8001})은 살림. 넘치는 줄은 창 폭에서 접고 남은 꼬리를 다음 줄 앞에 붙임(붙여도 넘치면 또 접음 — 넘침이 이어질 때만)"""
    out = []; carry = None
    for l in ls:
        if carry is None and C.width(l, W) <= lim:
            out.append(l); continue                     # 맞는 줄은 그대로(들여쓰기 포함)
        at = atoms(l)
        if carry:
            if at:
                at[0][1] = '' if TOKRE.sub('', carry[-1][0])[-1:] in BRK_AFTER else ' '
            at = carry + at; carry = None
        pieces = fill(at, lim, W)
        if len(pieces) <= 1:
            out += pieces; continue
        out += pieces[:-1]; carry = atoms(pieces[-1])
    if carry: out += fill(carry, lim, W)
    return out


SENT_END = set('.!?。！？…‥」』~～♪♡')
SOFT_END = set(',、，')


CONN = ('고', '며', '서', '는데', '은데', '인데', '지만', '면', '니까', '니', '도록', '려고', '듯', '거나', '든지', '든가', '어도', '아도', '해도')
PART = ('은', '는', '이', '가', '을', '를', '에', '에서', '에게', '의', '와', '과', '으로', '도', '만', '까지', '부터', '에는', '에도')


AUX = ('있', '없', '싶', '말', '않', '못', '버리', '두', '놓', '보', '주', '하고', '해', '했', '할', '한다')


def brk_cost(word):
    """문장 가운데서 쪽을 끊을 때 — 끝 낱말 꼴로 비용(짐작 규칙, 형태소 분석 아님): 문장 끝 0 · 쉼표 30 · 연결 어미 40 · 조사 70 · 그 밖(맨 명사 «야마시로 ‖ 의원은») 120"""
    w = TOKRE.sub('', word)
    last = w[-1:]
    if last in SENT_END: return 0
    if last in SOFT_END: return 30
    if w.endswith(CONN): return 40
    if w.endswith(PART): return 70
    return 120


def paginate(ls, lim, nl, W):
    """넘친 쪽을 여러 쪽으로 — 어절 단위 DP(2026-11-29, 하스피 «한편» 한 낱말만 새 쪽 지적).
    비용: 쪽 수(가장 큼) > 짧은 쪽(한두 낱말) > 문장 끝 아닌 곳에서 끊김. 쪽마다 fill 줄 수 ≤ 창 줄 수."""
    at = atoms(NL.join(ls))
    lead = re.match('[ 　]*', ls[0]).group(0) if ls else ''
    n = len(at)
    if n == 0: return None
    INF = float('inf')
    best = [INF] * (n + 1); prev = [None] * (n + 1); lines_of = {}
    best[0] = 0
    for j in range(n):
        if best[j] == INF: continue
        for k in range(j + 1, n + 1):
            seg = [list(a) for a in at[j:k]]; seg[0][1] = ''
            ln = fill(seg, lim, W)
            if j == 0 and lead and ln:
                ln = carry_wrap([lead + ln[0]] + ln[1:], lim, W)
            if len(ln) > nl: break
            cost = 1000
            tw = sum(C.width(l, W) for l in ln)
            if (k < n or j > 0) and tw <= lim // 2: cost += 500       # 한두 낱말 쪽(«한편»·«말했습니다.» 홀로) — 여러 쪽일 때만
            if len(ln) == 1 and (k < n or j > 0): cost += 20            # 한 줄짜리 쪽 — 문장 끝에서 끊는 3+1 은 두되, 문장 가운데 3+1 보다 2+2
            if k < n:
                cost += (nl - len(ln)) * 5                             # 같은 값이면 앞쪽을 창 줄 수만큼 채움(하스피 «3줄인데 2줄»)
                cost += brk_cost(at[k - 1][0])
                nxt = TOKRE.sub('', at[k][0])
                if nxt in PART or nxt[:1] in '」』）)': cost += 200            # 새 쪽이 조사 홀로(«문명론」 ‖ 에»·«관계자 ‖ 의»)로 시작
                elif nxt.startswith(AUX): cost += 80                         # 보조 용언 앞(«하고 ‖ 있지만»·«부수게 ‖ 하고»)
            if best[j] + cost < best[k]:
                best[k] = best[j] + cost; prev[k] = j; lines_of[k] = ln
    if best[n] == INF: return None
    out = []; k = n
    while k: out.append(lines_of[k]); k = prev[k]
    out = out[::-1]
    for i in range(1, len(out)):                                       # 새 쪽 첫머리의 {8003}(키 대기)은 앞 쪽 끝으로 — {8002}{8003} 이면 빈 창에서 기다림
        m = re.match(r'(?:\{8003\})+', out[i][0])
        if m: out[i - 1][-1] += m.group(0); out[i][0] = out[i][0][m.end():]
    return out


def rewrap_row(r, ch, W):
    lim, nl, kind = C.limits(r, ch)
    if lim is None or nl == 1: return None, None
    Wr = W if r['종류'] == 'EVE' else {}
    t = squeeze(r['번역'])
    ja_pages = C.pages(r['원문'])
    ja_w = max(C.width(l, Wr) for p in ja_pages for l in p)
    ja_nl = max(len(p) for p in ja_pages)
    cap_w = max(lim, ja_w) if ja_w > lim else lim
    out_pages = []; changed = False; fail = None
    for p in t.split('{8002}'):
        ls = p.split('{8001}')
        bad = len(ls) > max(nl, ja_nl) or any(C.width(l, Wr) > lim and C.width(l, Wr) > ja_w for l in ls)
        if not bad: out_pages.append(p); continue
        new = carry_wrap(ls, lim, Wr)
        if len(new) > nl:                                            # 원래 줄 유지로 쪽이 늘면, 쪽 안을 다시 흘려 채운 쪽이 쪽 수가 적을 때 그걸로(한 단어만 넘어가는 쪽 줄이기)
            alt = fill(atoms('\n'.join(ls)), lim, Wr)
            lead = re.match('[ 　]*', ls[0]).group(0)               # 첫 줄 들여쓰기(메일 등) 살림
            if lead and alt: alt = carry_wrap([lead + alt[0]] + alt[1:], lim, Wr)
            if -(-len(alt) // nl) < -(-len(new) // nl): new = alt
        if r['종류'] == 'MDT' and len(new) > nl:
            fail = '%s %d줄 필요(창 %d줄, 쪽 넘김 없음)' % (kind, len(new), nl); out_pages.append(p); continue
        if len(new) > nl:
            groups = paginate(ls, lim, nl, Wr) or [new[i:i + nl] for i in range(0, len(new), nl)]
        else:
            groups = [new]
        brk = '{8003}{8002}' if r['파일'] in WAIT32 else '{8002}'     # 스토리 대사(EVFILE·MESFILE·SHOPSMP)는 원문이 {8003}{8002} — {8002} 만 넣으면 버튼 없이 넘어감(하스피 실기 11-28)
        pg = [('{8001}'.join(g)) for g in groups]
        if brk == '{8002}':                                           # 전투 대화 등(원문 «なる程。{8002}» — {8002} 가 키 대기 겸함): 쪽 끝 {8003} 은 빼서 두 번 누르기 막음
            pg = [x[:-6] if k < len(pg) - 1 and x.endswith('{8003}') else x for k, x in enumerate(pg)]
        out_pages.append(''.join(x + (brk if k < len(pg) - 1 and not (brk.startswith('{8003}') and x.endswith('{8003}')) else ('{8002}' if k < len(pg) - 1 else '')) for k, x in enumerate(pg))); changed = True
    if not changed: return None, fail
    return '{8002}'.join(out_pages), (fail or kind)


WAIT32 = set()


def rewrap_all(rows):
    from collections import Counter
    c = Counter()
    for r in rows:
        for m in re.finditer(r'\{8002\}', r['원문']):
            c[(r['파일'], r['원문'][max(0, m.start() - 6):m.start()] == '{8003}')] += 1
    WAIT32.clear(); WAIT32.update(f for (f, w), n in c.items() if w and n > c[(f, False)])
    ch = C.choice_ids(); W = C.ins_widths(rows); res = []; fails = []
    for r in rows:
        if not r.get('번역') or r['번역'] == r['원문']: continue
        new, why = rewrap_row(r, ch, W)
        if new and new != r['번역']: res.append((r, new, why))
        elif why: fails.append((r['id'], why))
    if fails:
        print('자동으로 못 접은 줄 %d (MDT 2줄 넘음):' % len(fails), ' '.join(i for i, _ in fails))
    return res
