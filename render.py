# -*- coding: utf-8 -*-
"""Dựng một video từ job.json (chạy trên máy GitHub Actions).

python render.py job.json out_dir
Kết quả: out_dir/video.mp4 và out_dir/info.json
"""
import json, os, re, sys, time, traceback, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'engine'))
import engine as E  # noqa: E402


def slug(s):
    s = unicodedata.normalize('NFD', s or '')
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').replace('đ', 'd').replace('Đ', 'D')
    s = re.sub(r'[^A-Za-z0-9]+', '_', s).strip('_')
    return (s or 'video')[:60]


def lv_logo(lv, lvc, out_dir):
    """Logo riêng của lĩnh vực: chỉ nhận assets/lv/<lv>/logo.png hợp lệ (tuyệt đối không dùng logo Du Học Hải Dương / Ngói Nano One)."""
    if not lv or lv in ('none', 'khong', 'duhoc', 'ngoi'):
        return None
    p = os.path.join(HERE, 'engine', 'assets', 'lv', lv, 'logo.png')
    return p if os.path.exists(p) else None


def log(msg, frac=None):
    pct = '' if frac is None else ' (%d%%)' % int(frac * 100)
    print('>> %s%s' % (msg, pct), flush=True)


def _resolve_input_path(p, job_dir):
    if not p:
        return ''
    if os.path.isabs(p) and os.path.exists(p):
        return p
    for base in (job_dir, HERE):
        cand = os.path.join(base, p)
        if os.path.exists(cand):
            return cand
    return os.path.join(job_dir, p)


def main():
    job_file, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    with open(job_file, encoding='utf-8') as fh:
        job = json.load(fh)
    if job.get('kind') == 'tin':          # video điểm tin (tintuc.py), luôn ghi nguồn
        import tintuc
        tintuc.main(job, out_dir, slug)
        return
    if job.get('kind') == 'ngam':         # cấm dùng nhân vật ông Tư / bé Bin mặc định (#3478)
        with open(os.path.join(out_dir, 'info.json'), 'w', encoding='utf-8') as fh:
            json.dump({'ok': False, 'error': 'Đã khoá chế độ Ngẫm mặc định (cấm dùng nhân vật ông Tư/bé Bin theo #3478).'}, fh, ensure_ascii=False)
        raise SystemExit(1)
    if job.get('kind') == 'bantin':       # bản tin nhiều tin (ngang hoặc dọc)
        import bantin
        bantin.main(job, out_dir, slug)
        return
    name = (job.get('name') or '').strip() or 'Video %s' % time.strftime('%d-%m %H:%M')
    info = {'ok': False, 'name': name, 'file': slug(name) + '.mp4', 'created': int(time.time()),
            'by': job.get('by', ''), 'script': job.get('script', '')[:3000],
            'tpl': job.get('tpl', ''), 'ab': job.get('ab', ''), 'abg': job.get('abg', ''), 'batch': job.get('batch', '')}

    # ---- lĩnh vực (mặc định: moxe / không logo; cấm logo Du Học Hải Dương, Ngói Nano One và ảnh thật)
    raw_lv = re.sub(r'[^a-z0-9_]', '', job.get('lv') or '')
    lv = 'moxe' if raw_lv in ('', 'none', 'khong', 'duhoc', 'ngoi') else raw_lv
    try:
        lvs = json.load(open(os.path.join(HERE, 'engine', 'linhvuc.json'), encoding='utf-8'))
    except Exception:
        lvs = {}
    lvc = lvs.get(lv) or lvs.get('moxe') or {}
    info['lv'] = lv
    E.PEN_TEXT = (lvc.get('but') or '').strip()
    E.KHO_LV = None
    E.CHAR_LV = None
    E.KHO_TRUONG = None
    E.CHAR_OVERRIDE = None
    info['truong'] = ''
    if lv not in ('duhoc', 'ngoi') and os.path.isdir(os.path.join(HERE, 'engine', 'assets', 'lv', lv, 'nhanvat')):
        E.CHAR_LV = os.path.join(HERE, 'engine', 'assets', 'lv', lv, 'nhanvat')
    kho_name = re.sub(r'[^a-z0-9_]', '', lvc.get('kho') or '')
    if kho_name and kho_name not in ('kho', 'kho_ngoi'):
        E.KHO_LV = os.path.join(HERE, 'engine', 'assets', kho_name)

    voice = job.get('voice') or 'vieneu_nam'
    character = job.get('character') or 'auto'
    opts = {'rate': int(job.get('rate') or 0), 'auto': bool(job.get('auto', True)),
            'label': (job.get('label') or '').strip() or None,
            'hotline': (job.get('hotline') or '').strip() or (lvc.get('hotline') or '').strip() or None,
            'logo': lv_logo(lv, lvc, out_dir) if job.get('logo', False) else None,
            'out_path': os.path.join(out_dir, 'video.mp4'), 'cover_path': os.path.join(out_dir, 'bia.jpg')}
    E.STROKE = job.get('stroke', True) is not False
    E.REVEAL = job.get('reveal') if job.get('reveal') in ('quet', 'loang') else 'net'
    E.CharItem._cache.clear()
    fmt = job.get('fmt') or 'doc'
    E.set_format(fmt if fmt in E.FORMATS else 'doc')
    info['fmt'] = fmt
    bg = job.get('bg') or 'trang'
    opts['bg'] = bg if bg in dict(E.BG_STYLES) else 'trang'
    sv = job.get('subs', False)
    opts['subs'] = 'noibat' if sv == 'noibat' else bool(sv)
    for k in ('sfx', 'punch', 'emph', 'pop'):            # hiệu ứng bật/tắt, mặc định bật
        E.FX[k] = job.get(k, True) is not False
    ts = job.get('tsnd') or 'giay'
    E.TRANS_SND = ts if ts in ('giay', 'vut', 'tat') else 'giay'
    tr = job.get('trans') or 'xoa'
    opts['trans'] = tr if tr in ('xoa', 'lia', 'xen', 'bang', 'bay') else 'xoa'
    opts['hook'] = job.get('hook', True) is not False
    opts['cam'] = job.get('cam', True) is not False
    pen = job.get('pen', 1)
    pen = {True: 1.0, False: 0.0}.get(pen, pen)
    try:
        pen = max(0.0, min(3.0, float(pen)))
    except (TypeError, ValueError):
        pen = 1.0
    opts['pen_sound'] = pen > 0
    opts['pen_vol'] = pen
    music = os.path.basename(job.get('music') or '')
    if music and os.path.exists(os.path.join(HERE, 'engine', 'assets', 'nhac', music)):
        opts['music'] = os.path.join(HERE, 'engine', 'assets', 'nhac', music)
        opts['music_vol'] = max(0, min(40, int(job.get('music_vol') or 12)))
        info['music'] = music
        try:
            meta = json.load(open(os.path.join(HERE, 'engine', 'assets', 'nhac', '_danh_sach.json'), encoding='utf-8')).get(music, {})
            if str(meta.get('mo_ta', '')).startswith('Nhạc:'):
                info['credit'] = meta['mo_ta']
        except Exception:
            pass
    clone = os.path.basename(job.get('clone') or '')
    clone_src = os.path.join(HERE, 'engine', 'assets', 'giong', clone) if clone else ''

    gender = 'chi' if voice in ('vieneu_nu', 'hoaimy') else 'anh'
    if voice.startswith('vieneu') and job.get('vieneu_voice'):
        lab = E.norm(job['vieneu_voice'])
        tail = lab.split('—')[-1] if '—' in lab else lab
        if tail.replace('·', ' ').split()[:1] == ['nu']:
            gender = 'chi'
    if voice == 'clone' and re.search(r'(^|_)(chi|nu|co|nu_)', os.path.splitext(clone)[0]):
        gender = 'chi'
    if lv in ('bongda', 'bongdaviet', 'bong_da_vi') and character == 'auto' and not E.CHAR_LV:
        opts['character'] = 'none'
    else:
        opts['character'] = gender if character == 'auto' else character
    opts['compressor'] = job.get('compressor', True if lv in ('bongda', 'bongdaviet', 'bong_da_vi') else 'auto')
    job_dir = os.path.dirname(os.path.abspath(job_file))

    if voice == 'wav' or job.get('wav_files') or job.get('wav_path') or job.get('wav'):
        opts['voice'] = 'wav'
        if job.get('wav_files'):
            opts['wav_files'] = [_resolve_input_path(p, job_dir) for p in job['wav_files']]
        else:
            opts['wav_path'] = _resolve_input_path(job.get('wav_path') or job.get('wav'), job_dir)
    elif voice == 'clone' and clone_src and os.path.exists(clone_src):
        ref = os.path.join(out_dir, 'giong_mau.wav')
        E.run_ff(['-i', clone_src, '-ac', '1', '-ar', '24000', '-t', '20', ref])
        opts['voice'] = 'vieneu'
        opts['vieneu_ref'] = ref
        info['clone'] = clone
    elif voice.startswith('vieneu'):
        opts['voice'] = 'vieneu'
        opts['vieneu_voice'] = job.get('vieneu_voice') or ('auto:nu' if voice == 'vieneu_nu' else 'auto:nam')
    else:
        opts['voice'] = voice if voice in ('namminh', 'hoaimy', 'none', '_test') else 'namminh'

    t0 = time.time()
    if job.get('preview'):
        try:
            data = E.preview_scenes(job.get('script', ''), opts, out_dir)
            info.update(ok=True, preview=True, **data)
        except E.VideoError as e:
            info['error'] = str(e)
        except Exception as e:
            info['error'] = 'Lỗi khi xem trước: %s' % e
            traceback.print_exc()
        with open(os.path.join(out_dir, 'info.json'), 'w', encoding='utf-8') as fh:
            json.dump(info, fh, ensure_ascii=False)
        print('preview', info.get('ok'), len(info.get('scenes', [])))
        return
    try:
        try:
            E.render(job.get('script', ''), opts, log)
            used = opts['voice']
        except Exception as e:
            if opts['voice'] != 'vieneu':
                raise
            # VieNeu lỗi -> dùng giọng Microsoft để vẫn ra video
            info['fallback'] = 'VieNeu lỗi, đã dùng giọng Microsoft thay thế: %s' % str(e)[-300:]
            log(info['fallback'])
            opts['voice'] = 'hoaimy' if gender == 'chi' else 'namminh'
            E.render(job.get('script', ''), opts, log)
            used = opts['voice']
        if used == 'wav':
            wav_ref = opts.get('wav_path') or (opts.get('wav_files') or [''])[0]
            info['voice'] = 'WAV ngoài: ' + (job.get('voice_label') or os.path.basename(str(wav_ref)))
        elif used == 'vieneu' and opts.get('vieneu_ref'):
            info['voice'] = 'Giọng nhân bản: ' + os.path.splitext(clone)[0].replace('_', ' ')
        elif used == 'vieneu':
            info['voice'] = 'VieNeu: ' + (E.LAST_VIENEU.get('picked') or opts.get('vieneu_voice') or '')
        else:
            info['voice'] = {'namminh': 'Microsoft Nam Minh', 'hoaimy': 'Microsoft Hoài My'}.get(used, used)
        if getattr(E._amthanh, 'LAST_AUDIO', None):
            info['audio'] = dict(E._amthanh.LAST_AUDIO)
        if E.LAST_VIENEU.get('voices'):
            info['voices'] = E.LAST_VIENEU['voices']
        info['ok'] = True
        try:
            from posts import make_posts
            info['posts'] = make_posts(job.get('script', ''), name, (job.get('hotline') or lvc.get('hotline') or ''), info.get('credit', ''), info.get('fmt', 'doc'), lvc or None)
        except Exception as e:
            print('Không soạn được bài đăng:', e)
        info['seconds'] = int(time.time() - t0)
        info['size'] = os.path.getsize(opts['out_path'])
    except E.VideoError as e:
        info['error'] = str(e)
    except Exception as e:
        info['error'] = 'Lỗi khi dựng video: %s' % e
        traceback.print_exc()
    try:   # câu không có hình hợp trong Kho -> trang web gom lại thành danh sách 'hình còn thiếu'
        seen, miss = set(), []
        for t in E.MISSING:
            t = ' '.join(str(t).replace('*', '').split())[:80]
            if t and t.lower() not in seen:
                seen.add(t.lower()); miss.append(t)
        if miss:
            info['thieu_hinh'] = miss[:30]
    except Exception:
        pass
    if E.LAST_VIENEU.get('voices') and 'voices' not in info:
        info['voices'] = E.LAST_VIENEU['voices']
    with open(os.path.join(out_dir, 'info.json'), 'w', encoding='utf-8') as fh:
        json.dump(info, fh, ensure_ascii=False)
    print(json.dumps({k: v for k, v in info.items() if k not in ('script', 'voices')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
