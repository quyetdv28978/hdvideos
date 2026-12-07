# -*- coding: utf-8 -*-
"""Self-check cho cổng WAV input ngoài + auto-compressor #3323 + lĩnh vực Bóng Đá (#3849)."""
import json, os, shutil, sys, tempfile, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'engine'))

import amthanh as A  # noqa: E402
import engine as E   # noqa: E402
import hinhve as HV  # noqa: E402
import posts as P    # noqa: E402


def _write_wav(path, samples_f32, sr=48000):
    pcm = np.clip(samples_f32 * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def main():
    tmp = tempfile.mkdtemp(prefix='test_hdv_3849_')
    try:
        sr = 48000
        durs_in = [2.0, 3.0, 2.5]
        seg_files, parts = [], []
        for idx, d in enumerate(durs_in):
            t = np.arange(int(d * sr)) / sr
            sig = 0.22 * np.sin(2 * np.pi * (220 + idx * 40) * t)
            p = os.path.join(tmp, f'b{idx}.wav')
            _write_wav(p, sig, sr=sr)
            seg_files.append(p)
            parts.append(sig)
            if idx < 2:
                parts.append(np.zeros(int(0.35 * sr), dtype=np.float32))
        full_wav = os.path.join(tmp, 'full.wav')
        _write_wav(full_wav, np.concatenate(parts), sr=sr)

        scenes = [
            {'say': ['Một hai ba bốn năm sáu bảy tám chín mười.']},
            {'say': ['Một hai ba bốn năm sáu bảy tám chín mười mười một mười hai mười ba mười bốn.']},
            {'say': ['Một hai ba bốn năm sáu bảy tám chín mười mười một mười hai.']},
        ]
        d_list = os.path.join(tmp, 't_list'); os.makedirs(d_list)
        got_list = E._load_wav_input(seg_files, scenes, [0, 1, 2], d_list)
        assert set(got_list.keys()) == {0, 1, 2}
        for i, d_exp in enumerate(durs_in):
            with wave.open(got_list[i]) as w:
                assert w.getframerate() == 44100 and w.getnchannels() == 2
            assert abs(E.wav_dur(got_list[i]) - d_exp) < 0.08, (i, E.wav_dur(got_list[i]), d_exp)

        # 1b) Single WAV tự tách theo khoảng lặng
        d_single = os.path.join(tmp, 't_single'); os.makedirs(d_single)
        got_single = E._load_wav_input(full_wav, scenes, [0, 1, 2], d_single)
        assert abs(E.wav_dur(got_single[0]) - 2.18) < 0.35, E.wav_dur(got_single[0])
        assert abs(E.wav_dur(got_single[1]) - 3.35) < 0.35, E.wav_dur(got_single[1])
        assert abs(E.wav_dur(got_single[2]) - 2.68) < 0.35, E.wav_dur(got_single[2])

        # 1c) Bắt lỗi lệch số lượng file / thiếu file
        for bad in (seg_files[:2], '/khong/ton/tai.wav'):
            try:
                E._load_wav_input(bad, scenes, [0, 1, 2], d_single)
                raise AssertionError('Phải báo VideoError cho input lỗi: %r' % (bad,))
            except E.VideoError:
                pass

        # 2) Auto-compressor #3323: tín hiệu crest thấp -> không kích; crest > 15.5 dB -> tự kích acompressor
        ff = E.ffmpeg_exe()
        t6 = np.arange(6 * sr) / sr
        low_crest = 0.25 * np.sin(2 * np.pi * 300 * t6)
        low_in, low_out = os.path.join(tmp, 'low_in.wav'), os.path.join(tmp, 'low_out.wav')
        _write_wav(low_in, low_crest, sr=sr)
        assert A.loudnorm(ff, low_in, low_out, lufs=-14.0, tp=-2.0, compress='auto')
        assert A.LAST_AUDIO.get('compressor') is False, A.LAST_AUDIO

        high_crest = 0.08 * np.sin(2 * np.pi * 260 * t6)
        for pk_s in (0.8, 2.2, 3.8, 5.1):
            k0 = int(pk_s * sr)
            high_crest[k0:k0 + 240] = 0.98 * np.sin(2 * np.pi * 600 * np.arange(240) / sr)
        hi_in, hi_out = os.path.join(tmp, 'hi_in.wav'), os.path.join(tmp, 'hi_out.wav')
        _write_wav(hi_in, high_crest, sr=sr)
        assert A.loudnorm(ff, hi_in, hi_out, lufs=-14.0, tp=-2.0, compress='auto')
        assert A.LAST_AUDIO.get('compressor') is True, A.LAST_AUDIO
        j_post = A._probe_loudnorm(ff, hi_out, -14.0, -1.0)
        assert -15.0 <= float(j_post['input_i']) <= -13.0, j_post
        assert float(j_post['input_tp']) <= -1.0, j_post

        # 3) Lĩnh vực bongda: bút trắng không chữ, không duhoc hashtag, đủ 3 hình vẽ tay
        lvs = json.load(open(os.path.join(ROOT, 'engine', 'linhvuc.json'), encoding='utf-8'))
        bd = lvs['bongda']
        assert bd['but'] == '' and 'duhoc' not in json.dumps(bd, ensure_ascii=False).lower()
        posts = P.make_posts('Phút 94 Mỹ Đình || Công Vinh đánh đầu ngược.\nVô địch AFF Cup 2008 || Bạn xem ở đâu?',
                             'Phút 94 Mỹ Đình', '', '', 'doc', bd)
        blob = json.dumps(posts, ensure_ascii=False).lower()
        assert 'duhoc' not in blob and '#chuyenbongdaviet' in blob, posts
        for diagram in ('sân mỹ đình phút 94', 'công vinh đánh đầu ngược', 'cúp vàng mỹ đình'):
            assert HV.has(diagram), diagram
        print('ALL_3849_TESTS_OK')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
