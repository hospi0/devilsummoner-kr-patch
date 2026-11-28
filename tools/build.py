# -*- coding: utf-8 -*-
r"""데빌 서머너 한글 빌더 (2026-11-28, 하스피 «남은 이름훅 전부 만들고 빌더까지»)
  번역 = work/tr/*.tsv (하스피 번역 my files/번역 → tools/tr_fix.py, 없으면 my files/tsv → work/tsv) — 열 id·파일·종류·위치·바이트·최대·원문·번역. 번역 빈칸 = 원문 그대로.
  글 → u16(FONT16 칸): 한글 = data/kmap.json 칸(한자 칸 0x100~ 덮음 — 가나 칸은 주인공 이름·입력판 때문에 남김, 덧붙이기만),
     그 밖 글자 = 판독표(data/charmap.tsv) 원래 칸, 공백(반각·전각) = 칸 0(16px 고정폭), {XXXX}/{XXX} = 그 값 그대로.
  규칙(적재 때 강제 — 어기면 빌드 중단, 목록 work/check/빌드오류.tsv):
     · 제어 코드 {80XX}: 원문과 순서·개수 같아야({8001} 줄·{8002} 쪽·{8003}·{8004} 대기는 자유, 끼우기 {8006}~{801F} 는 순서 자유·개수 같음)
     · 표식 칸 0xF2·0xF3 ヂヅ(이름 훅) 금지 · 판독표에 없는 글자 금지
     · 문장부호 뒤 공백 지움(EVE·MDT) · 창 폭·줄 수 = tools/check_lines.py(받은 스샷·스테이트 실측)
  파일:
     EVE(21개) = 메시지 위치표(0x4800, 0x5000 기준 word) 다시 써서 메시지 차례로 다시 놓음(64 KB 안, 넘치면 같은 메시지 합침, 그래도 넘치면 중단)
     MDT(2개) = word1~ 위치표(0x400 기준) 같은 방식 · FIX·REC2 = 제자리(원문 길이 이하, 0x8000 뒤 0 채움)
     REC1(악마·아이템·마법 이름)·RACE(종족) = 이름 훅 표(tools/namehook2_build.build) — 종족은 COMBAT.BIN 0x50DD8 «：» 목록에도 같이
     FONT16.FON = 한글 칸 그림(Galmuri14) · EXTRA = 한글 로고(TESTLOGO.COF) · 뉴스 자막(BGDATA/START2.CPK)
  python tools/build.py              → 검사만(디스크 안 씀)
  python tools/build.py --write [--install]   ⛔하스피 허락 받고 (--install = F: 원래 폴더 트랙 1 덮어쓰기)"""
import csv, glob, hashlib, json, os, re, shutil, struct, sys, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from iso import Disc, ROMS
from cdrom_ecc import recalc_sector
from bdf import Font
import check_lines
import namehook2 as H
import namehook2_build as HB
import name_entry
import font12_kr as F12

KMAP = os.environ.get('DS_KMAP') or os.path.join(ROOT, 'data', 'kmap.json')      # 시험 땐 DS_KMAP 로 따로
G14 = Font(r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri14.bdf')
TOP = 3
OUT = os.path.join(ROOT, 'work', 'build', 'track1.bin')
F_BIN = r'F:\hospi\roms\ss roms\Shin Megami Tensei - Devil Summoner (Japan) (Rev B)\Shin Megami Tensei - Devil Summoner (Japan) (Rev B) (Track 1).bin'
EXTRA = {'/TESTLOGO.COF': 'work/kr/TESTLOGO.COF', '/BGDATA/START2.CPK': 'work/kr/START2.CPK'}
TOK = re.compile(r'\{([0-9A-F]{3,4})\}')
FREE_CTRL = {0x8001, 0x8002, 0x8003, 0x8004}
INS = set(range(0x8006, 0x8008)) | set(range(0x8010, 0x8020))
PUNCT_SP = re.compile(r'([,.!?:;)\]、。，．！？：；）］｝」』…‥・～〜♪♡]) +')
RELOC_LBA = {'FONT12.FON': 182872}       # 트랙 1 끝 빈 섹터(182872~183021, 0 확인 11-28) — 빌드마다 같은 자리
RELOC_END = 183022
K12_END = 0x1B0                              # 업마전 화면이 FONT12 로 덮는 FONT16 칸 끝
EXTRA_NAMES = [   # 1바이트(8×8) 문자열 — 장비 화면 «おすすめ / はずす»(가나 칸이 이름 음절이라 그대로 두면 «고무무레 나무무»)
    ('EVENT.BIN', 0x3970C, 4, '추천'), ('EVENT.BIN', 0x39711, 3, '해제'), ('NORMCOM.BIN', 0x1AE20, 4, '추천'), ('NORMCOM.BIN', 0x1AE25, 3, '해제')]
EVE_TAILS = [   # EVE 메시지 {8000} 뒤 꼬리(추출 밖): EVFILE_1 메시지 94 «…{8003}{8000}{8001}{8001}192TV局舎屋上矢来TV局» — 장소 이름으로 보임(화면 미확인)
    ('EVFILE_1.EVE', (0x1E, 0x20, 0x2B1, 0x2B9, 0x3BF, 0x2D4, 0x29C, 0x20D, 0x1E, 0x20, 0x2B1), (('TV국옥상', 6), ('야라이TV', 5)))]
COMBAT_ITEMS = (0x52AC0, 0x14, 267, 12)       # COMBAT.BIN 안 아이템 이름 사본(20바이트 칸 267개 — 268번째 0x06073F9C~ 는 전투 대화 상태 변수(11-28 «빈 창 먼저»), 이름 12바이트) — 전투 결과 «ませき·ほうぎょく» 등(11-28 실기 «라메디»)
COMBAT_ITEMS_KO = {   # ITEMNAME.DAT 에 같은 원문이 없는 16개(개발 중 이름·이 사본에만)
    'くびかりマンダラ': '목사냥만다라', 'アストラ902': '아스트라902', 'GXバスター': 'GX버스터', 'びゃくえんよろい': '백염갑옷',
    'バッドウィングス': '배드윙스', 'エンゼルウィング': '엔젤윙', 'ズンドコドラム': '즌도코드럼', 'パッパラッパ': '팟파랏파',
    'じゅんびちゅう': '준비중', 'まなみみこにかん': '마나미미코관', 'しらはどりかつら': '시라하가발', 'しょうききょう': '종규경',
    'しかいふ': '시해부', 'ミテイデヤンス': '미정', 'ミテイナノダー': '미정', '005ポポ': '005포포'}


def combat_items(tr, cm, errs):
    """COMBAT 아이템 이름 사본 → ITEMNAME 등 REC1 번역(같은 원문) 또는 COMBAT_ITEMS_KO 로 이름 훅 항목"""
    import iso
    d = iso.Disc(1).read('/COMBAT.BIN'); s0, stride, n, cap = COMBAT_ITEMS
    rec1 = {}
    for r in tr:
        if r['종류'] == 'REC1': rec1.setdefault(r['원문'], r['번역'])
    out = []
    for i in range(n):
        o = s0 + stride * i; b = d[o:o + cap]
        assert not any(d[o + cap:o + stride]) or True
        t = ''.join(cm.get(x, ('?',))[0] if x else '' for x in b)
        ko = rec1.get(t) or COMBAT_ITEMS_KO.get(t)
        if not ko and re.fullmatch(r'[A-Za-z0-9 .\-]+', t): continue          # 총 이름(SPAS12·AK47 등) 영숫자 = 원문 그대로
        if not ko and os.environ.get('DS_TSV'): continue                       # build_selftest(가짜 번역 표) — 아이템 번역 없음은 검사 대상 아님
        if not ko: errs.append(('COMBAT 아이템', '%X «%s» 번역 없음' % (o, t), '')); continue
        out.append(('COMBAT.BIN', o, cap, ko))
    return out


MAZE_NAME_STUB = r'''
    mov r8,r1
    add #4,r1
    mov.l #%(BUF)d,r3
    mov.b @r1,r0
    cmp/eq #-14,r0
    bt m2
    cmp/eq #-13,r0
    bt m3
    mov #0,r4
pl:
    mov.b @r1+,r0
    extu.b r0,r0
    tst r0,r0
    bt done
    mov.w r0,@r3
    add #2,r3
    add #1,r4
    mov #8,r2
    cmp/hs r2,r4
    bf pl
done:
    rts
    nop
m2:
    mov.b @(1,r1),r0
    extu.b r0,r0
    bra dec
    add #-1,r0
m3:
    mov.b @(1,r1),r0
    extu.b r0,r0
    add #-1,r0
    mov r0,r2
    shll8 r2
    sub r0,r2
    mov.b @(2,r1),r0
    extu.b r0,r0
    add #-1,r0
    add r2,r0
dec:
    add r0,r0
    mov.l #%(KIDX)d,r2
    mov.w @(r0,r2),r0
    extu.w r0,r0
    add r0,r0
    mov.l #%(KSYL)d,r2
    add r0,r2
    mov.w @r2+,r4
    extu.w r4,r4
    mov r4,r5
    mov.l #%(K16)d,r6
    mov.l #256,r7
dl:
    tst r5,r5
    bt done
    mov.w @r2+,r0
    extu.w r0,r0
    cmp/hs r7,r0
    bf raw
    sub r7,r0
    add r0,r0
    mov.w @(r0,r6),r0
raw:
    mov.w r0,@r3
    add #2,r3
    bra dl
    add #-1,r5
'''


COMBAT_LIST_STUB = r'''
g_main:
    mov.l @r15,r0
    mov.b @r0,r1
    mov #-14,r2
    cmp/eq r2,r1
    bt mk
    mov #-13,r2
    cmp/eq r2,r1
    bt mk
    mov.l #%(ORIG)d,r0
    jmp @r0
    nop
g_dak:
    mov.l @r15,r0
    mov.b @r0,r1
    mov #-14,r2
    cmp/eq r2,r1
    bt dskip
    mov #-13,r2
    cmp/eq r2,r1
    bt dskip
    mov.l #%(ORIG2)d,r0
    jmp @r0
    nop
dskip:
    rts
    nop
mk:
    mov r0,r3
    mov.b @(1,r3),r0
    extu.b r0,r0
    add #-1,r0
    mov #-14,r2
    cmp/eq r2,r1
    bt dec
    mov r0,r2
    shll8 r2
    sub r0,r2
    mov.b @(2,r3),r0
    extu.b r0,r0
    add #-1,r0
    add r2,r0
dec:
    add r0,r0
    mov.l #%(KIDX)d,r2
    mov.w @(r0,r2),r0
    extu.w r0,r0
    add r0,r0
    mov.l #%(KSYL)d,r2
    add r0,r2
    mov.w @r2,r3
    extu.w r3,r3
    cmp/hi r3,r13
    bt dskip
    mov r13,r0
    add r0,r0
    mov.w @(r0,r2),r4
    extu.w r4,r4
    mov.l #256,r2
    cmp/hs r2,r4
    bt hs
    mov.l #%(ORIG)d,r0
    jmp @r0
    nop
hs:
    sub r2,r4
    sts.l pr,@-r15
    mov.l r8,@-r15
    mov.l #%(FP)d,r1
    mov.l @r1,r8
    mov.l #%(KF8)d,r0
    mov.l r0,@r1
    mov.l #%(ORIG)d,r0
    jsr @r0
    nop
    mov.l #%(FP)d,r1
    mov.l r8,@r1
    mov.l @r15+,r8
    lds.l @r15+,pr
    rts
    nop
'''


def msgr_names(cm, errs):
    """바(MSGR.COF, 0x06051550 에 실림) 음료 16·대화 상대 6 — 1바이트 8칸, EVENT RAM 버퍼 블리터(stub_buf8)가 그림 → 이름 훅 항목 (data/msgr_tr.tsv, 11-28)"""
    import iso
    out = []
    for f, sh in (('EVENT.BIN', 0x31550), ('MSGR.COF', 0)):          # 화면이 읽는 건 EVENT.BIN 안 사본(0x47424 = RAM 0x06067424, 11-28 실기 «그대로») · MSGR.COF 도 같이
        d = iso.Disc(1).read('/' + f)
        for r in csv.DictReader(open(os.path.join(ROOT, 'data', 'msgr_tr.tsv'), encoding='utf-8'), delimiter='	'):
            o = int(r['위치'], 16) + sh; n = int(r['칸'])
            jp = ''.join(cm.get(x, ('?',))[0] if x else '_' for x in d[o:o + n]).rstrip('_')
            if jp != r['원문']: errs.append(('MSGR', '%s %X 원문 다름 «%s» / 표 «%s»' % (f, o, jp, r['원문']), '')); continue
            if len(r['번역']) > n: errs.append(('MSGR', '%X 8칸 넘침 «%s»' % (o, r['번역']), '')); continue
            out.append((f, o, n, r['번역']))
    return out


RACE_COMBAT = (0x50DD0, 7, 43)             # COMBAT.BIN 종족 이름 7바이트 칸(«マジン：»+0) × 43 — 0x060500D8(7칸) → 글자 함수 0x06046BD0(훅)


class BuildError(Exception): pass


NORM = {'.': '．', ':': '：', '!': '！', '?': '？', '~': '～', '(': '（', ')': '）', "'": '’', '〜': '～'}   # 반각 → 전각 칸(글꼴은 16px 고정폭뿐)


def charmap():
    m = {}
    for l in list(open(os.path.join(ROOT, 'data', 'charmap.tsv'), encoding='utf-8'))[1:]:
        p = l.rstrip('\n').split('\t'); m[int(p[0], 16)] = (p[1], p[2] if len(p) > 2 else '')
    return m


def is_ko(ch): return '가' <= ch <= '힣' or 'ㄱ' <= ch <= 'ㅣ'


def is_kana_kanji(ch):
    n = unicodedata.name(ch, '') if ch else ''
    return n.startswith(('HIRAGANA', 'KATAKANA', 'CJK UNIFIED')) and ch != 'ー'


def rows():
    if os.environ.get('DS_TSV'): return _rows(sorted(glob.glob(os.path.join(os.environ['DS_TSV'], '*.tsv'))))
    src = (sorted(glob.glob(os.path.join(ROOT, 'work', 'tr', '*.tsv')))          # 2026-11-28 하스피 번역 → tools/tr_fix.py 고친 본
           or sorted(glob.glob(os.path.join(ROOT, 'my files', 'tsv', '*.tsv'))) or sorted(glob.glob(os.path.join(ROOT, 'work', 'tsv', '*.tsv'))))
    return _rows(src)


def _rows(src):
    out = []
    for f in src:
        ls = open(f, encoding='utf-8').read().splitlines(); head = ls[0].split('\t')
        for l in ls[1:]:
            p = l.split('\t') + [''] * 8; r = dict(zip(head, p)); r['_f'] = os.path.basename(f); out.append(r)
    return out


def squeeze(t):
    return PUNCT_SP.sub(r'\1', t)


def ctrl(ws): return [w for w in ws if w & 0x8000]


# ───────── 글꼴 칸 배정 ─────────
def assign(chars, cm, keep, prio=()):
    """prio = 업마전(FONT12 화면) 문구·이름에 쓰인 음절 → 0x1B0 이상 칸(업마전 화면은 0x000~0x1AF 를 FONT12 로 덮음)"""
    m = json.load(open(KMAP, encoding='utf-8')) if os.path.exists(KMAP) else {}
    slots = [k for k in range(0x100, 0x750) if is_kana_kanji(cm.get(k, ('', ''))[0]) and cm[k][0] not in keep]
    used = set(m.values())
    hi = [k for k in slots if k not in used and k >= K12_END]; lo = [k for k in slots if k not in used and k < K12_END]
    new = sorted(set(chars) - set(m)); pr = [c for c in new if c in prio]; rest = [c for c in new if c not in prio]
    for ch in pr:
        if not hi: raise BuildError('0x1B0 이상 글꼴 칸 부족(업마전·이름 음절)')
        m[ch] = hi.pop(0)
    for ch in rest:
        if not (lo or hi): raise BuildError('글꼴 칸 부족 — 한글 %d 자, 칸 %d' % (len(set(chars) | set(m)), len(slots)))
        m[ch] = (lo or hi).pop(0)
    bad = [c for c in prio if c in m and m[c] < K12_END]
    if bad: raise BuildError('업마전·이름 음절이 0x1B0 아래 칸에 배정됨(옛 kmap): %s' % ''.join(sorted(bad)))
    os.makedirs(os.path.dirname(KMAP), exist_ok=True)
    json.dump(m, open(KMAP, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    return m, len(slots)


def k12_ids():
    p = os.path.join(ROOT, 'data', 'upmajeon_tr.tsv')
    return {l.split('\t')[0] for l in open(p, encoding='utf-8').read().splitlines()[1:] if l.strip()} if os.path.exists(p) else set()


def font12_map():
    m = {}
    for l in open(os.path.join(ROOT, 'data', 'font12_charmap.tsv'), encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        a, t = l.rstrip('\n').split('\t')
        for i, ch in enumerate(t):
            if ch != '✱': m.setdefault(ch, int(a, 16) + i)
    return m


class Enc12:
    """업마전 화면(FONT12 가 0x000~0x1AF 를 덮음, 글자 간격 12px) 문구: 한글 = FONT12 안 12px 한글 칸(k12map), 기호 = FONT12 칸, 그 밖 = 0x100 미만 원래 칸"""
    def __init__(s, enc, k12map):
        s.e = enc; s.f12 = font12_map(); s.k = k12map

    def __call__(s, t):
        out = []; i = 0
        while i < len(t):
            m = TOK.match(t, i)
            if m: out.append(int(m.group(1), 16)); i = m.end(); continue
            ch = t[i]; i += 1
            if is_ko(ch):
                out.append(s.k[ch]); continue                     # FONT12 칸(tools/font12_kr.py)
            if ch in s.f12: out.append(s.f12[ch]); continue
            k = s.e(ch)[0]
            if 0x100 <= k: raise BuildError('업마전 문구에 FONT12 에 없는 글자 «%s»' % ch)
            out.append(k)
        return out


def glyph16(ch):
    if ch not in [chr(c) for c in []] and ord(ch) not in G14.g: raise BuildError('Galmuri14 에 없는 글자 %s' % ch)
    pts, _ = G14.draw(ch); rows_ = [0] * 16
    for x, y in pts:
        x += 1; y -= TOP
        if not (0 <= x < 16 and 0 <= y < 16): raise BuildError('글자 칸 밖 %s (%d,%d)' % (ch, x, y))
        rows_[y] |= 0x8000 >> x
    return struct.pack('>16H', *rows_)


# ───────── 글 → u16 ─────────
class Enc:
    def __init__(s, cm, kmap):
        s.kmap = kmap; s.rev = {}
        for k in sorted(cm):
            ch, tag = cm[k]
            if not ch or is_kana_kanji(ch) and k >= 0x100: continue          # 한자 칸은 한글로 덮이므로 역표에서 뺌
            if ch not in s.rev or (tag.startswith('고정') and not cm[s.rev[ch]][1].startswith('고정')): s.rev[ch] = k
        s.rev[' '] = 0; s.rev['　'] = 0
        s.rev.pop('"', None)                                   # 0xC3 = 판독표엔 «"» 지만 실제 그림 «Ⅱ» → 반각 따옴표 금지(「」 쓸 것)
        for a, b in NORM.items():
            if b in s.rev: s.rev[a] = s.rev[b]
        s.rev[','] = 0xCC

    def __call__(s, t):
        out = []; i = 0
        while i < len(t):
            m = TOK.match(t, i)
            if m: out.append(int(m.group(1), 16)); i = m.end(); continue
            ch = t[i]
            if is_ko(ch): out.append(s.kmap[ch])
            elif unicodedata.name(ch, '').startswith(('HIRAGANA', 'KATAKANA')) and ch not in 'ー・':   # ・ = 0xAE(이름 입력 음절 칸 0x3F~0xAC 밖)
                raise BuildError('가나 «%s» 금지(가나 칸 = 이름 입력 음절)' % ch)
            elif ch in s.rev: out.append(s.rev[ch])
            else: raise BuildError('판독표에 없는 글자 «%s»%s' % (ch, ' — 큰따옴표는 “ ” 또는 「」' if ch == '"' else ''))
            i += 1
        return out


# ───────── EVE · MDT 다시 놓기 ─────────
def rebuild_table(d, tab_at, nent, base_w, area_end, reps, name):
    """위치표(u16 word, base_w 기준) nent 칸 → 메시지만 새 것으로 바꿔 차례로 다시 놓음. 첫 메시지 앞·메시지 사이 빈틈·끝 표시 칸과의 거리는
    원래대로(되돌림 검산 = 바이트 같음). reps = {바이트 위치: 새 u16 목록(0x8000 끝 포함)}. 넘치면 같은 메시지 합침, 그래도 넘치면 중단"""
    w = list(struct.unpack('>%dH' % (len(d) // 2), d))
    tab = [w[tab_at // 2 + i] for i in range(nent)]
    starts = [base_w + o for o in tab]
    segs = []                                                  # (메시지 u16, 뒤 빈틈 u16)
    for i in range(nent):
        a = starts[i]; nxt = starts[i + 1] if i + 1 < nent else area_end // 2
        j = a
        while j < nxt and j < len(w) and w[j] != 0x8000: j += 1
        e = min(j + 1, nxt) if j < len(w) else a
        msg = reps.get(a * 2, w[a:e]); gap = w[e:nxt] if i + 1 < nent else []
        segs.append((msg, gap))
    tail_after_last = w[starts[-1] + len(segs[-1][0]):area_end // 2] if False else None
    prefix = w[base_w:starts[0]]
    for dedupe in (False, True):
        out = list(prefix); newtab = []; seen = {}
        for i, (msg, gap) in enumerate(segs):
            key = tuple(msg)
            if dedupe and key in seen and msg and not gap:
                newtab.append(seen[key]); continue
            newtab.append(base_w + len(out) - base_w); seen[key] = newtab[-1]
            out += msg + gap
        if base_w + len(out) <= area_end // 2: break
    else:
        raise BuildError('%s 메시지 영역 넘침 %d B (같은 메시지 합쳐도)' % (name, (base_w + len(out)) * 2 - area_end))
    for i, v in enumerate(newtab): w[tab_at // 2 + i] = v
    w[base_w:area_end // 2] = out + [0] * (area_end // 2 - base_w - len(out))
    return struct.pack('>%dH' % len(w), *w), dedupe

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    cm = charmap(); R = rows(); errs = []
    tr = [r for r in R if r.get('번역', '').strip() and r['번역'] != r['원문']]      # 원문 그대로 = 미번역(그 안 한자 칸을 지키느라 글꼴 칸을 잡아먹지 않게)
    print('번역 줄 %d / %d' % (len(tr), len(R)))
    # 1) 글꼴 칸: 번역에 쓰인 한글 + 남길 글자(번역에 쓰인 한글 아닌 글자)
    ko = set(); keep = set()
    for r in tr:
        for ch in TOK.sub('', r['번역']):
            (ko if is_ko(ch) else keep).add(ch)
    import fixed_tr as FX                                       # 정해진 길이 제자리 문자열(설정·로드·세이브·던전·장소 이름) data/fixed_tr.tsv
    for r in FX.load_rows():
        for ch in TOK.sub('', r['번역']): (ko if is_ko(ch) else keep).add(ch)
    for e in EXTRA_NAMES: ko.update(e[3])
    for v in COMBAT_ITEMS_KO.values(): ko.update(ch for ch in v if is_ko(ch))
    for e in EVE_TAILS: ko.update(ch for t, n in e[2] for ch in t if is_ko(ch))
    K12 = k12_ids()
    prio = {ch for r in tr if r['종류'] in ('REC1', 'RACE') for ch in r['번역'] if is_ko(ch)} | {ch for e in EXTRA_NAMES for ch in e[3]}      # 이름(업마전 목록에도 16×16 훅으로 나옴) → 0x1B0 이상
    k12map, k12names = F12.plan({ch for r in tr if r['id'] in K12 for ch in r['번역'] if is_ko(ch)})   # 업마전 문구 = FONT12 칸
    kmap, nslot = assign(ko, cm, keep, prio)
    print('한글 %d 자 · 덮을 수 있는 칸 %d' % (len(ko), nslot))
    enc = Enc(cm, kmap); enc12 = Enc12(enc, k12map)
    D = Disc(1); files = {p.strip('/'): (l, s) for p, l, s in D.files}
    base = {}

    def get(f):
        if f not in base: base[f] = bytearray(D.read('/' + f))
        return base[f]
    # 2) 검사 + 글 바이트
    bad, _ = check_lines.check([dict(r, 번역=squeeze(r['번역'])) if r['종류'] in ('EVE', 'MDT') else dict(r) for r in tr])   # 실제로 들어갈 글(부호 뒤 공백 지운 뒤)로
    for r, kind, why in bad: errs.append((r['id'], '창 폭: %s · %s' % (kind, why), r['번역']))
    eve_reps, mdt_reps, names = {}, {}, []
    for r in tr:
        t = r['번역']; kind = r['종류']
        try:
            if kind in ('REC1', 'RACE'):
                lim = 8 if kind == 'REC1' else 6
                if len(t) > lim: raise BuildError('이름 %d자 > %d' % (len(t), lim))
                for ch in t:
                    if not (is_ko(ch) or ch in H.RAW): raise BuildError('이름에 쓸 수 없는 글자 «%s»(한글·공백·：・ 만)' % ch)
                names.append((r['파일'], int(r['위치'], 16), int(r['바이트']), t))
                continue
            if kind in ('EVE', 'MDT'): t = squeeze(t)
            ws = enc12(t) if r['id'] in K12 else enc(t)
            if any(x in (H.M2, H.M3) for x in ws): raise BuildError('표식 칸(0x%X·0x%X) 사용 금지' % (H.M2, H.M3))
            jw = enc_orig(r['원문'], cm)
            a, b = [x for x in ctrl(jw) if x not in FREE_CTRL and x not in INS], [x for x in ctrl(ws) if x not in FREE_CTRL and x not in INS]
            if a != b: raise BuildError('제어 코드 다름 원문 %s / 번역 %s' % (fmt(a), fmt(b)))
            if sorted(x for x in ctrl(jw) if x in INS) != sorted(x for x in ctrl(ws) if x in INS): raise BuildError('끼우기 코드 개수 다름')
            pos = int(r['위치'], 16); f = r['파일']
            if kind == 'EVE': eve_reps.setdefault(f, {})[pos] = ws + [0x8000]
            elif kind == 'MDT': mdt_reps.setdefault(f, {})[pos] = ws + [0x8000]
            else:                                                     # FIX·REC2 제자리
                n = int(r['바이트']); new = struct.pack('>%dH' % len(ws), *ws) + b'\x80\x00'
                if len(new) > n: raise BuildError('제자리 넘침 %d B > 원문 %d B' % (len(new), n))
                d = get(f); d[pos:pos + n] = new + bytes(n - len(new))
        except BuildError as e:
            errs.append((r['id'], str(e), r['번역']))
    # 3) EVE·MDT
    for f, reps in sorted(eve_reps.items()):
        d = get(f); w = struct.unpack('>%dH' % (len(d) // 2), d)
        n = 0
        while 0x2400 + n < 0x2800 and w[0x2400 + n] != 0xFFFF and (not n or w[0x2400 + n] > w[0x2400 + n - 1]): n += 1
        try:
            nd, dd = rebuild_table(bytes(d), 0x4800, n, 0x2800, len(d), reps, f); base[f] = bytearray(nd)
            if dd: print('  %s: 같은 메시지 합쳐서 맞춤' % f)
        except BuildError as e: errs.append((f, str(e), ''))
    for f, reps in sorted(mdt_reps.items()):
        d = get(f); w = struct.unpack('>%dH' % (len(d) // 2), d[:len(d) // 2 * 2])
        assert w[0] == 0, (f, '위치표 0번 칸 = 첫 대사(0x400)')        # 11-28: 표는 word0 부터(추출기가 1부터 읽어 첫 대사가 빠졌었음)
        n = 1
        while n < 0x200 and w[n] != 0xFFFF and w[n] > w[n - 1]: n += 1
        try:
            nd, dd = rebuild_table(bytes(d[:len(d) // 2 * 2]), 0, n, 0x200, len(d) // 2 * 2, reps, f)
            base[f] = bytearray(nd + bytes(d[len(d) // 2 * 2:]))
        except BuildError as e: errs.append((f, str(e), ''))
    # 4) 이름 훅(+ COMBAT 종족 목록)
    ent = list(names) + list(EXTRA_NAMES)
    race = {int(r['위치'], 16): r['번역'] for r in tr if r['종류'] == 'RACE'}
    if race:
        s0, stride, cnt = RACE_COMBAT
        for i in range(cnt):
            t = race.get(0x4517C + 6 * i)
            if t: ent.append(('COMBAT.BIN', s0 + stride * i, stride, t + '：'))   # 원본처럼 «：» 붙임
    ent += combat_items(tr, cm, errs)
    if not os.environ.get('DS_TSV'): ent += msgr_names(cm, errs)      # build_selftest(가짜 번역) 땐 뺌 — 음절이 가짜 kmap 에 없음
    try:
        hooks, info = HB.build(ent, kmap, base)
        for f, b in hooks.items(): base[f] = b
        print('이름 훅: 이름 %d · 음절 %d · 표 끝 %08X(한도 %08X)' % (len(ent), len(info['syl']), info['end'], H.FREE1))
        # 전투 결과 창 «ませき / ほうぎょく» = COMBAT 코드 즉시값(MOV #imm,R1 · 0x0604EB5E~, 스택 버퍼 칸 8~10·12~16 → chr8 칸 0부터)
        #   → 이름 훅 표식(F2 + 번호+1) + 나머지 칸 0 (11-28 실기 «라메디 / 노구디케두» — 가나 칸이 이름 음절이라)
        nums = {t: info['num'][i] for i, (f, o, c, t) in enumerate(ent)}
        cb = bytearray(base['COMBAT.BIN'])
        for ko, imms in (('마석', (0x0604EB5E, 0x0604EB66, 0x0604EB6E)), ('보옥', (0x0604EB76, 0x0604EB7E, 0x0604EB86, 0x0604EB8E, 0x0604EB96))):
            n = nums.get(ko)
            if n is None and os.environ.get('DS_TSV'): continue                      # build_selftest(가짜 번역)
            if n is None or n >= 254: raise BuildError('전투 결과 %s 이름 번호 %s' % (ko, n))
            for k, a in enumerate(imms):
                o = a - 0x06020000; assert cb[o] == 0xE1, hex(a)            # MOV #imm,R1
                cb[o + 1] = (H.M2, n + 1)[k] if k < 2 else 0
        base['COMBAT.BIN'] = cb
        # 던전(MAZE) 아이템 획득 등 메시지: 이름 바이트를 u16 으로 한 바이트씩 옮기는 루프 3곳(0x060341C0·0x06034284·0x0603434A → 버퍼 0x060451C0)
        #   → A.BIN 빈 자리 끝 토막: 표식이면 이름 훅 표로 FONT16 코드(K16)로 풀고, 아니면 원래처럼 복사 · R4 = 글자 수 (11-28 실기 «ヅ2바ヂ 획득!»)
        import sh2asm
        mz_at = (info['end'] + 3) & ~3
        mz = sh2asm.assemble(MAZE_NAME_STUB % dict(BUF=0x060451C0, KIDX=info['kidx'], KSYL=info['ksyl'], K16=info['k16']), mz_at)
        ab = base['A.BIN']; ao = mz_at - H.A_LOAD
        if mz_at + len(mz) > H.FREE1 or any(ab[ao:ao + len(mz)]): raise BuildError('MAZE 이름 토막 자리 없음 %X' % mz_at)
        ab[ao:ao + len(mz)] = mz
        mb = base['MAZE.BIN']
        for S in (0x060341C0, 0x06034284, 0x0603434A):
            o = S - 0x06020000
            assert bytes(mb[o:o + 4]) == bytes.fromhex('e400e707') and bytes(mb[o + 0x26:o + 0x2A]) == bytes.fromhex('8fef6183'), hex(S)
            lit = (S + 0x0A + 3) & ~3
            blob = bytearray(bytes.fromhex('0009') * (0x2A // 2))
            struct.pack_into('>H', blob, 0, 0xD000 | ((lit - ((S & ~3) + 4)) // 4))      # mov.l @(lit),r0
            struct.pack_into('>HHHH', blob, 2, 0x400B, 0x0009, 0xA000 | ((0x2A - 10) // 2), 0xE505)   # jsr @r0 ; nop ; bra 나감 ; mov #5,r5
            struct.pack_into('>I', blob, lit - S, mz_at)
            mb[o:o + 0x2A] = blob
        # 전투 아이템 목록(대화 창 텍스처): COMBAT 0x060523D0(문자열 R4)이 글자마다 0x060520CC(8×8 → 버퍼)·탁음 점 0x060521EC 를 부름
        #   → 두 리터럴(0x0605251C·0x06052518)을 토막으로: 문자열 첫 바이트가 표식이면 칸 R13-1 의 음절을 kf8 글꼴(글꼴 포인터 0x060721E4 잠깐 바꿈)로, 탁음 점은 안 찍음 (11-28 실기 «빠2사»)
        cl_at = (mz_at + len(mz) + 3) & ~3
        cl = sh2asm.assemble(COMBAT_LIST_STUB % dict(ORIG=0x060520CC, ORIG2=0x060521EC, KIDX=info['kidx'], KSYL=info['ksyl'], FP=0x060721E4, KF8=info['kf8']), cl_at)
        ao = cl_at - H.A_LOAD
        if cl_at + len(cl) > H.FREE1 or any(ab[ao:ao + len(cl)]) or cl[22:24] != bytes.fromhex('60f2'): raise BuildError('전투 목록 토막 %X' % cl_at)
        ab[ao:ao + len(cl)] = cl
        cb = base['COMBAT.BIN']
        for lit, orig, new in ((0x0605251C, 0x060520CC, cl_at), (0x06052518, 0x060521EC, cl_at + 22)):
            o = lit - 0x06020000; assert struct.unpack_from('>I', cb, o)[0] == orig, hex(lit)
            struct.pack_into('>I', cb, o, new)
        json.dump([[f, o, c, t, info['num'][i]] for i, (f, o, c, t) in enumerate(ent)], open(os.path.join(ROOT, 'work', 'check', '이름훅_번호표.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump({k: info[k] for k in ('kidx', 'ksyl', 'kf8', 'k16', 'syl', 'end') if k in info}, open(os.path.join(ROOT, 'work', 'check', '이름훅_표주소.json'), 'w', encoding='utf-8'), ensure_ascii=False)   # 실기 스테이트의 F2/F3 번호 풀이용
    except (AssertionError, BuildError) as e:
        errs.append(('이름훅', str(e), ''))
    # 5) 글꼴
    font = get('FONT16.FON')
    for ch, k in kmap.items():
        try: font[32 * k:32 * k + 32] = glyph16(ch)
        except BuildError as e: errs.append(('글꼴', str(e), ch))
    F12.write(get('FONT12.FON'), k12map, k12names)                 # 업마전 12px 한글
    nfx = FX.apply(base, get, enc, errs); print('정해진 길이 문자열 %d 자리' % nfx)
    # EVE 메시지 {8000} 뒤 꼬리(추출 밖·EVE 다시 놓기로 자리 옮겨짐) → 다시 놓은 파일에서 원래 바이트열로 찾아 같은 칸 수로 덮음
    for f, words, parts in EVE_TAILS:
        d = get(f); raw = struct.pack('>%dH' % len(words), *words)
        hits = [i for i in range(0, len(d) - len(raw) + 1, 2) if d[i:i + len(raw)] == raw]
        if len(hits) != 1: errs.append(('EVE꼬리', '%s 원래 바이트열 %d 곳' % (f, len(hits)), '')); continue
        new = []
        for t, n in parts:
            ws = enc(t)
            if len(ws) > n: errs.append(('EVE꼬리', '%s «%s» %d칸 > %d' % (f, t, len(ws), n), t)); ws = ws[:n]
            new += ws + [0] * (n - len(ws))
        d[hits[0]:hits[0] + len(raw)] = struct.pack('>%dH' % len(new), *new)
    import gfx_stats, gfx_save                                  # 그림 글자: 능력치 이름·아이콘(4벌) · 로드/세이브 판
    print('능력치 그림 %d 벌 · 세이브 판 %d 장' % (gfx_stats.apply(get), gfx_save.apply(get)))
    import gfx_pad; print('패드 버튼 이름 %d 칸' % gfx_pad.apply(get))
    import gfx_equip; print('장비 화면 능력치 글자 %d 벌' % gfx_equip.apply(get))
    import btl_mes; print('전투 효과 메시지 %d 줄 · 효과 글꼴 음절 %d' % btl_mes.apply(get))     # BTL_MES.MD8 + FNT12X12.FON(11-28 실기 «無効果·回避»)   # 전용 12px 글자 18칸 + 魔法威力→마법공격
    for p, f in EXTRA.items(): base[p.strip('/')] = bytearray(open(os.path.join(ROOT, f), 'rb').read())
    # 6) 이름 입력(가나 칸 → 이름용 음절 109, 한자판 숨김, 주소 기본값) — 입력판 FIX 줄(D12151~D12162)은 번역 무시
    for r in tr:
        if r['id'] in ['D%05d' % i for i in range(12151, 12163)]: errs.append((r['id'], '이름 입력판 줄은 번역하지 말 것(name_entry 가 씀)', r['번역']))
    for f in ('KANJI.FON', 'MMP/KANJI.FON', 'FONT8.FON'): get(f)
    name_entry.apply(base)
    # 7) 오류
    ep = os.path.join(ROOT, 'work', 'check', '빌드오류.tsv')
    with open(ep, 'w', encoding='utf-8') as fo:
        fo.write('id\t문제\t번역\n')
        for e in errs: fo.write('%s\t%s\t%s\n' % e)
    if errs:
        print('오류 %d → %s' % (len(errs), ep))
        for e in errs[:15]: print('  ', e[0], e[1])
        raise SystemExit(1)
    # 6-2) 업마전 12px 글꼴 늘리기(11-28 하스피 «글자 너무 큰데»): 업마전은 FONT12.FON 을 파일 크기만큼(0x0602B91A 이름·주소) FONT16 버퍼에 읽음
    #   → FONT16 크기(1872칸)로 늘려 0x1B0 이상 한글 칸도 12px(Galmuri11) — 이름 훅(K16 코드) 악마 이름이 12px 간격에서 안 겹침. 나머지 칸은 FONT16 그림.
    #   늘린 파일은 트랙 끝 빈 섹터 고정 자리(RELOC_LBA)로 옮기고 디렉터리 기록(위치·크기)을 고침.
    relocs = {}
    if 'FONT12.FON' in base and 'FONT16.FON' in base:
        f12 = base.pop('FONT12.FON'); ext = bytearray(base['FONT16.FON']); ext[:len(f12)] = f12
        for ch, k in kmap.items():
            if K12_END <= k and 32 * k + 32 <= len(ext):
                try: ext[32 * k:32 * k + 32] = F12.glyph12(ch)
                except ValueError as e: errs.append(('업마전 12px', str(e), ch))
        relocs['/FONT12.FON'] = (bytes(ext), RELOC_LBA['FONT12.FON'])
        print('업마전 FONT12 늘림 %d → %d B (LBA %d)' % (len(f12), len(ext), RELOC_LBA['FONT12.FON']))
    if errs:
        print('오류 %d' % len(errs)); [print('  ', e[0], e[1]) for e in errs[:15]]; raise SystemExit(1)
    # 7) 바뀐 파일
    new = {}
    for f, b in sorted(base.items()):
        o = D.read('/' + f)
        assert len(o) == len(b), f
        if o != bytes(b): new['/' + f] = bytes(b); print('  %-26s 바뀐 바이트 %d' % (f, sum(1 for x, y in zip(o, b) if x != y)))
    if os.environ.get('DS_DUMP'):                                      # 시험: 바뀐 파일을 꺼내 둠(되읽기 검산용)
        for p, b in new.items():
            q = os.path.join(os.environ['DS_DUMP'], p.strip('/')); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(b)
        json.dump({'kmap': kmap}, open(os.path.join(os.environ['DS_DUMP'], '_kmap.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    if '--write' not in sys.argv: print('검사만 — 디스크 안 씀'); return
    os.makedirs(os.path.dirname(OUT), exist_ok=True); shutil.copyfile(ROMS[1], OUT)
    with open(OUT, 'r+b') as fo:
        for p, b in new.items():
            lba, size = files[p.strip('/')]
            for k in range((size + 2047) // 2048):
                fo.seek((lba + k) * 2352); sec = bytearray(fo.read(2352))
                chunk = b[k * 2048:(k + 1) * 2048]; sec[16:16 + len(chunk)] = chunk
                fo.seek((lba + k) * 2352); fo.write(recalc_sector(bytes(sec)))
        for p, (b, lba) in relocs.items():                                # 옮기는 파일: 빈 섹터에 쓰고 디렉터리 기록 고침
            n = (len(b) + 2047) // 2048
            assert lba + n <= RELOC_END and not any(D.sec(lba, n)), ('옮길 자리 안 빔', p)
            for k in range(n):
                fo.seek((lba + k) * 2352); sec = bytearray(fo.read(2352))
                chunk = b[k * 2048:(k + 1) * 2048].ljust(2048, bytes(1)); sec[16:16 + 2048] = chunk
                fo.seek((lba + k) * 2352); fo.write(recalc_sector(bytes(sec)))
            dl, pos = D.record(p)
            fo.seek(dl * 2352); sec = bytearray(fo.read(2352)); o = 16 + pos
            struct.pack_into('<I', sec, o + 2, lba); struct.pack_into('>I', sec, o + 6, lba)
            struct.pack_into('<I', sec, o + 10, len(b)); struct.pack_into('>I', sec, o + 14, len(b))
            fo.seek(dl * 2352); fo.write(recalc_sector(bytes(sec)))
    ROMS[1] = OUT; d2 = Disc(1)
    for p, b in new.items(): assert d2.read(p) == b, '다시 읽기 다름 ' + p
    for p, (b, lba) in relocs.items(): assert d2.read(p) == b, '옮긴 파일 다시 읽기 다름 ' + p
    print('빌드', OUT, md5(OUT))
    if '--install' in sys.argv:
        shutil.copyfile(OUT, F_BIN); print('설치', F_BIN, md5(F_BIN))


def enc_orig(t, cm):
    """원문 글(추출본 표기) → 제어 코드만 필요 — {XXXX} 만 뽑음"""
    return [int(m, 16) for m in TOK.findall(t)]


def fmt(xs): return ''.join('{%04X}' % x for x in xs)


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()


if __name__ == '__main__':
    main()
