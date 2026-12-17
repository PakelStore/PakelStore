# =====================================================================================
#  SHARED CORE — dipakai bersama oleh bot (pakeltest.py), API (apk_api.py), dan main.py
#
#  1. Semua lock (RLock, supaya fungsi yang saling memanggil di thread yang sama tidak deadlock).
#     Urutan lock (hindari deadlock):  orders_lock -> points_lock -> stocks_lock -> lainnya.
#     Jangan pernah mengambil orders_lock saat sedang memegang points_lock.
#  2. Helper DATA_DIR, self-healing storage, backup ZIP, restore aman, dan wishlist restock.
# =====================================================================================
import io
import os
import re
import time
import json
import shutil
import threading
import zipfile

orders_lock = threading.RLock()
points_lock = threading.RLock()
stocks_lock = threading.RLock()
vouchers_lock = threading.RLock()
user_voucher_lock = threading.RLock()
coupons_lock = threading.RLock()
referrals_lock = threading.RLock()
users_lock = threading.RLock()
spin_lock = threading.RLock()
sessions_lock = threading.RLock()
accounts_lock = threading.RLock()
chat_lock = threading.RLock()
social_lock = threading.RLock()      # likes / favorites / cart / checkin
config_lock = threading.RLock()
usermap_lock = threading.RLock()
restore_lock = threading.RLock()

# Urutan pengambilan lock saat RESTORE (semua dikunci supaya tidak ada tulis-tindih)
_RESTORE_ORDER = [orders_lock, points_lock, stocks_lock, vouchers_lock, user_voucher_lock, coupons_lock,
                  referrals_lock, users_lock, spin_lock, sessions_lock, accounts_lock, chat_lock,
                  social_lock, config_lock, usermap_lock]


def log_shared(msg):
    print('[SHARED] ' + str(msg), flush=True)


# =====================================================================================
#  DATA_DIR
# =====================================================================================
def resolve_data_dir():
    """Pilih DATA_DIR yang writable. /data (volume Railway) -> kalau tidak bisa, fallback ./data_store."""
    want = os.environ.get('DATA_DIR') or '/data'
    for path in [want, os.path.join(os.getcwd(), 'data_store')]:
        try:
            os.makedirs(path, exist_ok=True)
            probe = os.path.join(path, '.write_probe_' + str(os.getpid()))
            with open(probe, 'w', encoding='utf-8') as f:
                f.write('ok')
            os.remove(probe)
            os.environ['DATA_DIR'] = path
            if path != want:
                log_shared('DATA_DIR ' + want + ' tidak writable -> fallback ' + path)
            return path
        except Exception as e:
            log_shared('DATA_DIR ' + path + ' gagal: ' + str(e))
    raise RuntimeError('Tidak ada DATA_DIR yang writable')


def data_dir():
    return os.environ.get('DATA_DIR', '.')


# =====================================================================================
#  SELF-HEALING STORAGE
# =====================================================================================
# nama file -> (jumlah kolom minimum, harus tepat?, kolom-0 wajib angka?)
_SCHEMAS = {
    'orders.txt': (8, False, True),
    'points.txt': (2, True, True),
    'users.txt': (1, False, False),
    'stocks.txt': (2, False, False),
    'vouchers.txt': (4, False, False),
    'coupons.txt': (2, True, True),
    'referrals.txt': (4, True, True),
    'custom_paket.txt': (7, True, False),
    'user_voucher.txt': (3, False, True),
    'sessions.txt': (8, False, True),
    'accounts.txt': (5, False, True),
    'likes.txt': (3, False, True),
    'favorites.txt': (3, False, True),
    'cart.txt': (3, False, True),
    'checkin.txt': (4, False, True),
    'user_map.txt': (4, False, True),
    'chat_messages.txt': (9, False, False),
    'chat_state.txt': (5, False, False),
    'spin_log.txt': (2, False, True),
    'inbox.txt': (5, False, True),
    'testimoni.txt': (6, False, True),
    'otp_history.txt': (2, True, True),
    'order_notif_seen.txt': (2, False, True),
}
_ALL_FILES = list(_SCHEMAS.keys()) + ['banned.txt', 'admins.txt', 'blacklist_paket.txt', 'paket_override.txt',
                                      'reviews.txt', 'restock_log.txt', 'point_log.txt', 'testimoni_grup.txt',
                                      'last_tier.txt', 'last_seen.txt', 'used_proofs.txt']
_FOLDERS = ['proofs', 'avatars', 'user_avatars', 'chat_media', 'backup_data', 'restore_snapshots']


def repair_file(path, min_cols, exact, numeric_first):
    """Buang baris korup (kolom kurang / id bukan angka). Asli di-backup ke .corrupt kalau ada yang dibuang."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return 0
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        lines = f.read().splitlines()
    keep, dropped = [], 0
    for ln in lines:
        if not ln.strip():
            continue
        p = ln.split('|')
        ok = len(p) >= min_cols and (len(p) == min_cols if exact else True)
        if ok and numeric_first:
            ok = p[0].strip().lstrip('-').isdigit()
        if ok:
            keep.append(ln)
        else:
            dropped += 1
    if dropped:
        try:
            shutil.copy2(path, path + '.corrupt')
        except Exception as e:
            log_shared('backup .corrupt gagal: ' + str(e))
        tmp = path + '.tmp.heal'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write('\n'.join(keep) + ('\n' if keep else ''))
        os.replace(tmp, path)
    return dropped


def self_heal(path=None):
    """Buat semua folder & file database yang dibutuhkan + perbaiki baris korup. Tidak pernah melempar error."""
    path = path or data_dir()
    report = {'created': [], 'repaired': {}, 'errors': []}
    for d in _FOLDERS:
        try:
            os.makedirs(os.path.join(path, d), exist_ok=True)
        except Exception as e:
            report['errors'].append(d + ': ' + str(e))
    for name in _ALL_FILES:
        fp = os.path.join(path, name)
        try:
            if not os.path.exists(fp):
                open(fp, 'a', encoding='utf-8').close()
                report['created'].append(name)
        except Exception as e:
            report['errors'].append(name + ': ' + str(e))
    for name, (cols, exact, numeric) in _SCHEMAS.items():
        try:
            n = repair_file(os.path.join(path, name), cols, exact, numeric)
            if n:
                report['repaired'][name] = n
        except Exception as e:
            report['errors'].append('repair ' + name + ': ' + str(e))
    cfg = os.path.join(path, 'app_config.json')
    try:
        if os.path.exists(cfg):
            with open(cfg, 'r', encoding='utf-8') as f:
                json.load(f)
    except Exception as e:
        try:
            shutil.copy2(cfg, cfg + '.corrupt')
            os.remove(cfg)
            report['repaired']['app_config.json'] = 1
        except Exception as e2:
            report['errors'].append('app_config.json: ' + str(e2))
        report['errors'].append('app_config.json korup, direset: ' + str(e))
    return report


# =====================================================================================
#  BACKUP & RESTORE
# =====================================================================================
_NO_BACKUP_NAMES = {'admin_token.txt', 'admin_block.txt'}
_SAFE_NAME = re.compile(r'^[A-Za-z0-9_\-]+\.(txt|json)$')
_SAFE_MEDIA = re.compile(r'^[A-Za-z0-9_\-\.]{1,120}$')


def list_backup_files(include_media=True):
    """Daftar (path_absolut, nama_di_zip). File 0 byte dan file sementara/lock/rahasia dilewati."""
    base = data_dir()
    out = []
    try:
        for name in sorted(os.listdir(base)):
            fp = os.path.join(base, name)
            if not os.path.isfile(fp):
                continue
            low = name.lower()
            if name.startswith('.') or '.tmp' in low or low.endswith(('.lock', '.bak', '.corrupt')) or name in _NO_BACKUP_NAMES:
                continue
            if not (low.endswith('.txt') or low.endswith('.json')):
                continue
            if os.path.getsize(fp) == 0:
                continue
            out.append((fp, name))
        media = os.path.join(base, 'chat_media')
        if include_media and os.path.isdir(media):
            for name in sorted(os.listdir(media)):
                fp = os.path.join(media, name)
                if os.path.isfile(fp) and os.path.getsize(fp) > 0:
                    out.append((fp, 'chat_media/' + name))
        uav = os.path.join(base, 'user_avatars')
        if include_media and os.path.isdir(uav):
            for name in sorted(os.listdir(uav)):
                fp = os.path.join(uav, name)
                if os.path.isfile(fp) and os.path.getsize(fp) > 0 and name.endswith('.jpg'):
                    out.append((fp, 'user_avatars/' + name))
    except Exception as e:
        log_shared('list_backup_files error: ' + str(e))
    return out


def build_backup_zips(max_bytes=44 * 1024 * 1024, include_media=True, label=''):
    """Kembalikan list (nama_zip, bytes). Dipecah otomatis kalau melewati batas upload Telegram (50 MB)."""
    stamp = time.strftime('%d-%m-%Y', time.gmtime(time.time() + 7 * 3600)) + (('_' + label) if label else '')
    parts = []
    state = {'buf': None, 'zf': None}

    def _close():
        state['zf'].close()
        parts.append(['Backup_PakelStore_' + stamp + '_part' + str(len(parts) + 1) + '.zip', state['buf'].getvalue()])
        state['zf'] = None

    for fp, arc in list_backup_files(include_media):
        try:
            with open(fp, 'rb') as f:
                data = f.read()
        except Exception as e:
            log_shared('backup skip ' + arc + ': ' + str(e))
            continue
        if state['zf'] is None:
            state['buf'] = io.BytesIO()
            state['zf'] = zipfile.ZipFile(state['buf'], 'w', zipfile.ZIP_DEFLATED)
        state['zf'].writestr(arc, data)
        if state['buf'].tell() > max_bytes * 0.85:
            _close()
    if state['zf'] is not None:
        _close()
    if len(parts) == 1:
        parts[0][0] = parts[0][0].replace('_part1.zip', '.zip')
    return [(n, b) for n, b in parts]


def _atomic_write_bytes(path, data):
    tmp = path + '.tmp.restore'
    with open(tmp, 'wb') as f:
        f.write(data)
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError:
            pass
    os.replace(tmp, path)


def snapshot_before_restore():
    """Salin file data saat ini ke restore_snapshots/<stamp>/ supaya restore selalu bisa dibatalkan."""
    base = data_dir()
    stamp = time.strftime('%Y%m%d_%H%M%S', time.gmtime())
    root = os.path.join(base, 'restore_snapshots')
    dst = os.path.join(root, stamp)
    os.makedirs(dst, exist_ok=True)
    for fp, arc in list_backup_files(include_media=False):
        try:
            shutil.copy2(fp, os.path.join(dst, arc))
        except Exception as e:
            log_shared('snapshot skip ' + arc + ': ' + str(e))
    for old in sorted(os.listdir(root))[:-5]:
        shutil.rmtree(os.path.join(root, old), ignore_errors=True)
    return dst


def restore_files(items):
    """items: list (nama, bytes). Nama harus 'file.txt|json' atau 'chat_media/xxx'. Semua dikunci, ditulis atomik."""
    base = data_dir()
    clean, rejected = [], []
    for name, data in items:
        name = str(name).replace('\\', '/')
        if '..' in name or name.startswith('/'):
            rejected.append(name + ' (path berbahaya)')
            continue
        if name.startswith('chat_media/'):
            sub = name.split('/', 1)[1]
            if _SAFE_MEDIA.match(sub) and len(data) <= 25 * 1024 * 1024:
                clean.append((os.path.join(base, 'chat_media', sub), data, name))
            else:
                rejected.append(name + ' (nama/ukuran media tidak valid)')
        elif name.startswith('user_avatars/'):
            sub = name.split('/', 1)[1]
            if re.match(r'^\d{8,15}\.jpg$', sub) and len(data) <= 3 * 1024 * 1024:
                clean.append((os.path.join(base, 'user_avatars', sub), data, name))
            else:
                rejected.append(name + ' (nama/ukuran avatar tidak valid)')
        elif _SAFE_NAME.match(name) and name not in _NO_BACKUP_NAMES:
            clean.append((os.path.join(base, name), data, name))
        else:
            rejected.append(name + ' (tipe/nama tidak diizinkan)')
    if not clean:
        return [], rejected
    restored = []
    with restore_lock:
        acquired = []
        try:
            for lk in _RESTORE_ORDER:
                lk.acquire()
                acquired.append(lk)
            snapshot_before_restore()
            os.makedirs(os.path.join(base, 'chat_media'), exist_ok=True)
            os.makedirs(os.path.join(base, 'user_avatars'), exist_ok=True)
            for fp, data, name in clean:
                _atomic_write_bytes(fp, data)
                restored.append(name)
        finally:
            for lk in reversed(acquired):
                lk.release()
    return restored, rejected


def restore_from_zip_bytes(data):
    items = []
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        total = 0
        for info in zf.infolist():
            if info.is_dir():
                continue
            total += info.file_size
            if total > 300 * 1024 * 1024 or info.file_size > 25 * 1024 * 1024:
                raise ValueError('ZIP terlalu besar')
            items.append((info.filename, zf.read(info)))
    return restore_files(items)


# =====================================================================================
#  WISHLIST: user yang memfavoritkan paket yang baru restock dari 0
# =====================================================================================
def favorite_users_of(kode):
    users = []
    try:
        with open(os.path.join(data_dir(), 'favorites.txt'), 'r', encoding='utf-8') as f:
            for ln in f:
                p = ln.strip().split('|')
                if len(p) >= 3 and p[1] == kode:
                    users.append(p[0])
    except FileNotFoundError:
        pass
    return users


def stocks_restocked_from_zero(old, new):
    """old/new: dict kode->stok. Return list kode yang naik dari 0 (atau habis) ke >0."""
    return [k for k, v in new.items() if v > 0 and int(old.get(k, 1)) <= 0]


# =====================================================================================
#  STRUK ANTI-PALSU (HMAC) — dipakai bersama bot & API supaya tanda tangan selalu cocok
# =====================================================================================
import hmac as _hmac
import hashlib as _hashlib


def _receipt_secret():
    s = os.environ.get('RECEIPT_SECRET')
    if s:
        return s.encode()
    return _hashlib.sha256(((os.environ.get('TELEGRAM_TOKEN') or 'pakel') + ':receipt-v1').encode()).hexdigest().encode()


def receipt_sig(resi, chat_id, paket, harga):
    msg = '|'.join([str(resi).strip().upper(), str(chat_id).strip(), str(paket).strip(), ''.join(ch for ch in str(harga) if ch.isdigit())])
    return _hmac.new(_receipt_secret(), msg.encode('utf-8'), _hashlib.sha256).hexdigest()[:12].upper()


# =====================================================================================
#  AUDIT LOG + PAKET PINTAR (dipakai bot & API)
# =====================================================================================
import random as _random
_audit_lock = threading.Lock()


def audit_log(event, chat='', detail=''):
    """Catatan audit append-only (audit_log.txt). Tidak pernah melempar error. Rotasi otomatis > 5 MB."""
    try:
        path = os.path.join(data_dir(), 'audit_log.txt')
        clean = lambda s: str(s).replace('|', '/').replace('\n', ' ').replace('\r', ' ')[:300]
        with _audit_lock:
            if os.path.exists(path) and os.path.getsize(path) > 5 * 1024 * 1024:
                os.replace(path, path + '.1')
            with open(path, 'a', encoding='utf-8') as f:
                f.write(str(int(time.time())) + '|' + clean(event) + '|' + clean(chat) + '|' + clean(detail) + '\n')
    except Exception as e:
        log_shared('audit_log gagal: ' + str(e))


def detect_kategori(nama, harga):
    n = str(nama).lower()
    if any(w in n for w in ('semi', 'light', 'drone', 'harian', 'hemat', 'murah', '14 hari', '7 hari')):
        return 'murah'
    if any(w in n for w in ('safe', 'natural', 'aman', 'anti ban', 'anti-ban')):
        return 'safe'
    if any(w in n for w in ('sultan', 'permanent', 'legend', '100%', 'dewa', 'mega')):
        return 'sultan'
    if any(w in n for w in ('pro', 'vip', '80%')):
        return 'pro'
    h = int(harga)
    return 'sultan' if h >= 140000 else ('pro' if h >= 100000 else 'murah')


def suggest_poin(harga):
    return max(10, int(round(int(harga) / 2700.0)))


def suggest_stok(harga):
    h = int(harga)
    if h < 100000:
        return _random.randint(150, 250)
    if h < 180000:
        return _random.randint(80, 150)
    return _random.randint(30, 80)


# =====================================================================================
#  LUCKY DRAW 1 DATABASE (Bot /draw + APK) — draw_cooldown.txt  (chat_id|ts|device)
# =====================================================================================
DRAW_COOLDOWN = 24 * 3600
_BULAN = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']
_HARI = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']


def wib_long(ts):
    """Return (hari_tanggal, jam) WIB. Contoh: ('Rabu, 02 Desember 2026', '18:25:10 WIB')."""
    t = time.gmtime(float(ts) + 7 * 3600)
    wd = _HARI[(time.gmtime(float(ts) + 7 * 3600).tm_wday)]
    return '%s, %02d %s %d' % (wd, t.tm_mday, _BULAN[t.tm_mon - 1], t.tm_year), '%02d:%02d:%02d WIB' % (t.tm_hour, t.tm_min, t.tm_sec)


def draw_path():
    return os.path.join(data_dir(), 'draw_cooldown.txt')


def migrate_draw_file():
    """Pindahkan riwayat spin lama (spin_log.txt) ke draw_cooldown.txt sekali saja."""
    try:
        new, old = draw_path(), os.path.join(data_dir(), 'spin_log.txt')
        if not os.path.exists(new) and os.path.exists(old):
            shutil.copy2(old, new)
            log_shared('spin_log.txt dimigrasi ke draw_cooldown.txt')
    except Exception as e:
        log_shared('migrate_draw_file gagal: ' + str(e))


def draw_last(chat_id):
    last = 0
    try:
        with open(draw_path(), 'r', encoding='utf-8') as f:
            for ln in f:
                p = ln.strip().split('|')
                if len(p) >= 2 and p[0] == str(chat_id) and p[1].isdigit():
                    last = max(last, int(p[1]))
    except FileNotFoundError:
        pass
    return last


def draw_record(chat_id, device='-'):
    with spin_lock:
        with open(draw_path(), 'a', encoding='utf-8') as f:
            f.write(str(chat_id) + '|' + str(int(time.time())) + '|' + str(device) + '\n')


def draw_status_text(chat_id):
    """(boleh_spin, teks). Teks memuat timer hitung mundur + waktu spin terakhir (WIB)."""
    last = draw_last(chat_id)
    sisa = int(DRAW_COOLDOWN - (time.time() - last)) if last else 0
    if sisa <= 0:
        return True, 'Siap spin sekarang!'
    h, m, s = sisa // 3600, (sisa % 3600) // 60, sisa % 60
    tgl, jam = wib_long(last)
    return False, '⏳ Sudah Spin! Tunggu %d Jam %d Menit %d Detik lagi\n🗓 Terakhir spin: %s • %s' % (h, m, s, tgl, jam)


# =====================================================================================
#  MESIN STRUK GAMBAR HD (Pillow) — tema Royal Cyber-Gaming
#  Dipakai bot & API lewat 1 fungsi: make_receipt_png(data, censor)
# =====================================================================================
import textwrap as _tw
import hashlib as _hl

_FONT_BOLD = ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf']
_FONT_REG = ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/dejavu/DejaVuSans.ttf']
_font_cache = {}


def _load_font(bold, size):
    """TrueType besar & tajam. Urutan: DejaVu -> scan .ttf di /usr/share/fonts -> load_default(size). Tidak pernah crash."""
    from PIL import ImageFont
    key = (bold, size)
    if key in _font_cache:
        return _font_cache[key]
    f = None
    for p in (_FONT_BOLD if bold else _FONT_REG):
        try:
            if os.path.exists(p):
                f = ImageFont.truetype(p, size)
                break
        except Exception as e:
            log_shared('font ' + p + ' gagal: ' + str(e))
    if f is None:
        try:
            want = 'bold' if bold else ''
            cands = []
            for root, _d, files in os.walk('/usr/share/fonts'):
                for fn in files:
                    if fn.lower().endswith('.ttf') and ('[' not in fn):
                        cands.append(os.path.join(root, fn))
            cands.sort(key=lambda x: (want not in x.lower(), 'dejavu' not in x.lower(), len(x)))
            for p in cands[:8]:
                try:
                    f = ImageFont.truetype(p, size)
                    break
                except Exception:
                    continue
        except Exception as e:
            log_shared('scan font gagal: ' + str(e))
    if f is None:
        try:
            f = ImageFont.load_default(size=size)
        except TypeError:
            f = ImageFont.load_default()
    _font_cache[key] = f
    return f


def ascii_clean(s, default='User'):
    """Buang emoji/simbol non-ASCII supaya tidak muncul kotak [] di gambar."""
    s = ''.join(ch if (32 <= ord(ch) < 127) else ' ' for ch in str(s or ''))
    s = ' '.join(s.split())
    return s or default


def censor_name(name):
    n = ascii_clean(name, 'User')
    return (n[:5] if len(n) > 5 else n[:max(2, len(n) // 2)]) + '***'


def censor_id(cid):
    c = ''.join(ch for ch in str(cid) if ch.isdigit())
    return (c[:6] + '***') if len(c) > 6 else (c[:3] + '***')


def _barcode_bars(resi):
    """Barcode garis hitam-putih unik per resi (deterministik dari SHA-256)."""
    bits = bin(int(_hl.sha256(str(resi).upper().encode()).hexdigest(), 16))[2:].zfill(256)
    bars, i = [(1, 2), (0, 1), (1, 1), (0, 1)], 0       # start pattern
    while i < 120:
        w = 1 + int(bits[i]) + 2 * int(bits[i + 1])
        bars.append((1 if (i // 2) % 2 == 0 else 0, w))
        i += 2
    bars += [(1, 1), (0, 1), (1, 2)]                    # stop pattern
    return bars


def make_receipt_png(d, censor=False):
    """
    d: resi, status(BERHASIL|DITOLAK), ts, nama, username, chat_id, paket, poin_bonus, metode(TRANSFER|QRIS|POIN),
       total_text, sig, catatan(opsional). censor=True -> nama & ID disensor (versi grup publik).
    Return bytes PNG.
    """
    from PIL import Image, ImageDraw
    import io as _io
    ok = str(d.get('status')) == 'BERHASIL'
    W = 820
    nama = censor_name(d.get('nama')) if censor else ascii_clean(d.get('nama'))
    cid = censor_id(d.get('chat_id')) if censor else ''.join(ch for ch in str(d.get('chat_id', '')) if ch.isdigit())
    uname = ('@' + ascii_clean(d.get('username'), '').replace(' ', '')) if (d.get('username') and not censor) else ('-' if censor else '-')
    if uname == '@':
        uname = '-'
    paket_lines = _tw.wrap(ascii_clean(d.get('paket'), '-'), width=30) or ['-']
    metode = str(d.get('metode', 'TRANSFER')).upper()
    metode_txt = {'TRANSFER': 'TRANSFER DANA/GOPAY', 'QRIS': 'QRIS', 'POIN': 'POIN LOYALITAS'}.get(metode, metode)
    if ok:
        bayar = 'TUKAR POIN LUNAS' if metode == 'POIN' else 'LUNAS'
    else:
        bayar = 'DITOLAK'
    hari_tgl, jam = wib_long(d.get('ts') or time.time())
    f_t, f_h, f_l, f_v, f_b, f_s = _load_font(True, 40), _load_font(True, 30), _load_font(False, 21), _load_font(True, 25), _load_font(True, 58), _load_font(False, 18)
    H = 1700
    img = Image.new('RGB', (W, H), (5, 11, 31))
    px = ImageDraw.Draw(img)
    for y in range(H):                                       # gradient abyssal
        t = y / H
        px.line([(0, y), (W, y)], fill=(int(5 + 14 * t), int(11 + 30 * t), int(31 + 55 * t)))
    # header
    px.polygon([(W // 2, 52), (W // 2 + 34, 70), (W // 2 + 34, 108), (W // 2, 126), (W // 2 - 34, 108), (W // 2 - 34, 70)], outline=(245, 197, 66), width=4)
    px.text((W // 2, 89), 'P', font=f_h, fill=(255, 216, 122), anchor='mm')
    px.text((W // 2, 160), 'PAKELSTORE', font=f_t, fill=(255, 216, 122), anchor='mm')
    px.text((W // 2, 198), 'OFFICIAL MLBB VIP STORE', font=f_s, fill=(159, 183, 232), anchor='mm')
    # badge status
    col = (16, 185, 129) if ok else (239, 68, 68)
    px.rounded_rectangle([60, 232, W - 60, 306], radius=18, fill=col)
    cx, cy = 112, 269
    if ok:
        px.line([(cx - 16, cy), (cx - 4, cy + 13), (cx + 18, cy - 14)], fill=(255, 255, 255), width=7, joint='curve')
        label = 'TRANSAKSI BERHASIL (DI-ACC)'
    else:
        px.line([(cx - 14, cy - 14), (cx + 14, cy + 14)], fill=(255, 255, 255), width=7)
        px.line([(cx + 14, cy - 14), (cx - 14, cy + 14)], fill=(255, 255, 255), width=7)
        label = 'TRANSAKSI DITOLAK'
    px.text((W // 2 + 24, 269), label, font=f_h, fill=(255, 255, 255), anchor='mm')
    y = 340

    def row(lbl, val, fv=f_v, color=(255, 255, 255), gap=62):
        nonlocal y
        px.text((60, y), lbl, font=f_l, fill=(159, 183, 232))
        lines = val if isinstance(val, list) else [val]
        for i, ln in enumerate(lines):
            px.text((60, y + 26 + i * 34), ln, font=fv, fill=color)
        y += gap + 34 * (len(lines) - 1)

    def sep():
        nonlocal y
        px.line([(60, y - 8), (W - 60, y - 8)], fill=(60, 90, 160), width=1)
        y += 8

    row('NOMOR RESI', str(d.get('resi', '-')).upper(), color=(255, 216, 122))
    row('WAKTU TRANSAKSI', hari_tgl + ' • ' + jam, f_v)
    sep()
    row('PEMBELI', nama)
    row('USERNAME', uname)
    row('CHAT ID', cid or '-')
    sep()
    row('PRODUK', paket_lines, f_v)
    bonus = d.get('poin_bonus')
    row('BONUS POIN', ('+' + str(bonus) + ' Poin') if (ok and bonus) else '-', color=(103, 232, 249))
    row('METODE PEMBAYARAN', metode_txt)
    row('STATUS BAYAR', bayar, color=col)
    sep()
    px.text((60, y), 'TOTAL BAYAR', font=f_l, fill=(159, 183, 232))
    px.text((W // 2, y + 66), str(d.get('total_text', '-')), font=f_b, fill=(245, 197, 66), anchor='mm')
    y += 124
    if not ok:
        px.rounded_rectangle([60, y, W - 60, y + 78], radius=14, outline=(239, 68, 68), width=2, fill=(60, 14, 22))
        for i, ln in enumerate(_tw.wrap('Catatan: ' + ascii_clean(d.get('catatan') or 'Bukti transfer tidak valid / mutasi belum masuk', 'Bukti transfer tidak valid / mutasi belum masuk'), 44)[:2]):
            px.text((78, y + 14 + i * 28), ln, font=f_l, fill=(252, 165, 165))
        y += 96
    # barcode + HMAC
    y += 14
    px.text((W // 2, y), 'KODE VERIFIKASI STRUK (ANTI-PALSU)', font=f_s, fill=(159, 183, 232), anchor='mm')
    px.text((W // 2, y + 36), str(d.get('sig') or '-'), font=f_h, fill=(255, 255, 255), anchor='mm')
    y += 70
    bars = _barcode_bars(d.get('resi', ''))
    total_w = sum(w for _c, w in bars) * 3
    px.rectangle([W // 2 - total_w // 2 - 14, y, W // 2 + total_w // 2 + 14, y + 112], fill=(255, 255, 255))
    x = W // 2 - total_w // 2
    for c, w in bars:
        if c:
            px.rectangle([x, y + 10, x + w * 3 - 1, y + 92], fill=(0, 0, 0))
        x += w * 3
    px.text((W // 2, y + 102), str(d.get('resi', '')).upper(), font=f_s, fill=(0, 0, 0), anchor='mm')
    y += 134
    px.text((W // 2, y + 16), '@Pakel_Mlbb_Store_bot', font=f_v, fill=(255, 216, 122), anchor='mm')
    px.text((W // 2, y + 50), 'Struk digital resmi — verifikasi: /cekstruk RESI KODE', font=f_s, fill=(120, 140, 190), anchor='mm')
    FH = min(H, y + 82)
    img = img.crop((0, 0, W, FH))
    px = ImageDraw.Draw(img)
    px.rounded_rectangle([14, 14, W - 14, FH - 14], radius=26, outline=(245, 197, 66), width=4)
    px.rounded_rectangle([26, 26, W - 26, FH - 26], radius=20, outline=(60, 90, 160), width=1)
    buf = _io.BytesIO()
    img.save(buf, format='PNG', optimize=True)
    return buf.getvalue()


# =====================================================================================
#  PANDUAN PEMASANGAN PER PAKET  (paket_panduan.txt: kode|teks)
# =====================================================================================
DEFAULT_PANDUAN = ("📥 PANDUAN PEMASANGAN SCRIPT\n"
                   "1. Admin akan mengirim file / link script lewat menu Chat di APK (atau DM bot ini).\n"
                   "2. Unduh file, lalu ikuti petunjuk instalasi dari admin.\n"
                   "3. Buka game, aktifkan script, selamat bermain!\n\n"
                   "Butuh bantuan? Chat admin langsung di APK atau @PakelMlbbOfficial.")


def panduan_path():
    return os.path.join(data_dir(), 'paket_panduan.txt')


def panduan_get(kode):
    try:
        with open(panduan_path(), 'r', encoding='utf-8') as f:
            for ln in f:
                p = ln.rstrip('\n').split('|', 1)
                if len(p) == 2 and p[0] == kode:
                    return p[1].replace('\\n', '\n').replace('\\p', '|').replace('\\\\', '\\') or DEFAULT_PANDUAN
    except FileNotFoundError:
        pass
    return DEFAULT_PANDUAN


def panduan_set(kode, teks):
    teks = str(teks).strip()[:1500]
    enc = teks.replace('\\', '\\\\').replace('\n', '\\n').replace('|', '\\p')
    path = panduan_path()
    with config_lock:
        lines = []
        try:
            with open(path, 'r', encoding='utf-8') as f:
                lines = [ln.rstrip('\n') for ln in f if ln.strip() and not ln.startswith(kode + '|')]
        except FileNotFoundError:
            pass
        if teks:
            lines.append(kode + '|' + enc)
        tmp = path + '.tmp.pnd'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + ('\n' if lines else ''))
        os.replace(tmp, path)
