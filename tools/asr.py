# -*- coding: utf-8 -*-
r"""받아쓰기 (2026-11-28, D의 식탁 tools/asr.py 바탕) — work/audio/<이름>.wav → work/asr/<이름>.json + .txt
  faster_whisper large-v3 · 일본어 · VAD 끔(짧은 말 버림 방지) · 프롬프트 없음(되뇌는 환청 방지) · 낱말 시각
  C:\claude\utils\whisper-venv\Scripts\python.exe tools/asr.py [이름 …]   (기본 OPENING)"""
import json, os, sys, wave
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'work', 'audio'); OUT = os.path.join(ROOT, 'work', 'asr')


def load(p):
    w = wave.open(p, 'rb'); return np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    from faster_whisper import WhisperModel
    m = WhisperModel('large-v3', device='cuda', compute_type='float16')
    os.makedirs(OUT, exist_ok=True)
    for name in sys.argv[1:] or ['OPENING']:
        a = load(os.path.join(SRC, name + '.wav'))
        segs, info = m.transcribe(a, language='ja', beam_size=5, condition_on_previous_text=False, vad_filter=False,
                                  word_timestamps=True)
        out = []
        for s in segs:
            out.append(dict(start=round(s.start, 2), end=round(s.end, 2), text=s.text.strip(), no_speech=round(s.no_speech_prob, 3),
                            logprob=round(s.avg_logprob, 3)))
            print('%6.2f~%6.2f  %s  (무음 %.2f, 확신 %.2f)' % (s.start, s.end, s.text.strip(), s.no_speech_prob, s.avg_logprob), flush=True)
        json.dump(out, open(os.path.join(OUT, name + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        open(os.path.join(OUT, name + '.txt'), 'w', encoding='utf-8').write(
            '\n'.join('%6.2f\t%6.2f\t%s' % (s['start'], s['end'], s['text']) for s in out) + '\n')


if __name__ == '__main__':
    main()
