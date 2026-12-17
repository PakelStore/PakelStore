# =====================================================================================
#  PAKEL MLBBSTORE — APK API SERVER (v7 — FULL FITUR + POIN + CUSTOM PAKET + RESTOCK)
# =====================================================================================

from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import json
import random
import time
import requests as req
import threading
import hashlib
import secrets
from datetime import datetime, timezone, timedelta
import sys
import shutil
import html
import hmac
import re
import contextlib
import functools
from werkzeug.exceptions import HTTPException
try:
    import fcntl
except ImportError:  # Windows / lokal
    fcntl = None

# LOCK GLOBAL — dipakai BERSAMA dengan bot (lihat shared_locks.py).
# Dulu bot & API bikin Lock sendiri-sendiri sehingga tidak saling mengunci.
from shared_locks import (orders_lock, vouchers_lock, points_lock, stocks_lock,
                          coupons_lock, user_voucher_lock, spin_lock, referrals_lock)

# =====================================================================================
#  KONFIGURASI
# =====================================================================================
WIB = timezone(timedelta(hours=7))
DATA_DIR = os.environ.get('DATA_DIR', '.')
TELEGRAM_TOKEN = os.environ.get('TELEGRAM_TOKEN', '')

F_USERS = os.path.join(DATA_DIR, "users.txt")
F_ORDERS = os.path.join(DATA_DIR, "orders.txt")
F_POINTS = os.path.join(DATA_DIR, "points.txt")
F_POINTLOG = os.path.join(DATA_DIR, "point_log.txt")
F_VOUCHERS = os.path.join(DATA_DIR, "vouchers.txt")
F_USER_VOUCHER = os.path.join(DATA_DIR, "user_voucher.txt")
F_STOCKS = os.path.join(DATA_DIR, "stocks.txt")
F_FLASHSALE = os.path.join(DATA_DIR, "flashsale.txt")
F_COUPONS = os.path.join(DATA_DIR, "coupons.txt")
F_REFERRALS = os.path.join(DATA_DIR, "referrals.txt")
F_SPINLOG = os.path.join(DATA_DIR, "draw_cooldown.txt")   # 1 database dengan bot (/draw)
F_PROOFS = os.path.join(DATA_DIR, "proofs")
F_LASTTIER = os.path.join(DATA_DIR, "last_tier.txt")
# ---- FILE BARU v7 ----
F_CUSTOM_PAKET = os.path.join(DATA_DIR, "custom_paket.txt")
F_PAKET_OVERRIDE = os.path.join(DATA_DIR, "paket_override.txt")
F_BLACKLIST = os.path.join(DATA_DIR, "blacklist_paket.txt")
F_RESTOCK_LOG = os.path.join(DATA_DIR, "restock_log.txt")
F_TESTIMONI = os.path.join(DATA_DIR, "testimoni.txt")
F_TESTIMONI_GRUP = os.path.join(DATA_DIR, "testimoni_grup.txt")
F_INBOX = os.path.join(DATA_DIR, "inbox.txt")
F_ERROR_LOG_API = os.path.join(DATA_DIR, "client_errors.txt")
F_ADMIN_TOKEN = os.path.join(DATA_DIR, "admin_token.txt")
F_ADMIN_BLOCK = os.path.join(DATA_DIR, "admin_block.txt")
F_BANNED = os.path.join(DATA_DIR, "banned.txt")
# Disarankan: set ADMIN_PWD_HASH & ADMIN_CHAT_ID di Railway Variables (default = nilai lama biar gak putus)
ADMIN_PWD_HASH = os.environ.get("ADMIN_PWD_HASH", "16037969cfec40370e94a0c898de69f5ad348de642c69794875f89b8ad718136")
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "8772023108")
ADMIN_TOKEN_EXPIRE = 604800  # 7 hari
if not os.environ.get("ADMIN_PWD_HASH"):
    print("[API][SECURITY] WARNING: ADMIN_PWD_HASH belum diset di env Railway, pakai hash bawaan. Segera set!")
F_SPAM_LOG = os.path.join(DATA_DIR, "spam_log.txt")
F_ORDER_SEEN = os.path.join(DATA_DIR, "order_notif_seen.txt")   # chat_id|resi|ts — notif ACC/TOLAK yang sudah dilihat user

ADMIN_TELEGRAM_ID = 8772023108
GROUP_PAY_ID = "@Paysukses"
GROUP_PAY_TOPIC_ID = 5

# =====================================================================================
#  KONFIGURASI LUCKY DRAW
# =====================================================================================
LUCKY_DRAW_COOLDOWN_JAM = 24
LUCKY_DRAW_HADIAH = [
    ("🪙 +2 Poin",      "poin",  2,  40),
    ("🪙 +5 Poin",      "poin",  5,  30),
    ("🪙 +10 Poin",     "poin",  10, 15),
    ("🪙 +15 Poin",     "poin",  15, 8),
    ("🪙 +25 Poin",     "poin",  25, 4),
    ("🎁 Diskon 5%",    "diskon", 5,  2),
    ("🎁 Diskon 10%",   "diskon", 10, 0.8),
    ("💎 Paket Semi-Safe GRATIS", "paket_gratis", 0, 0.2),
]

# =====================================================================================
#  DATA PAKET DEFAULT
# =====================================================================================
MASTER_PAKET = {
    'buy_natural': ("Natural Balance (30 Hari)", 120000, "Rp 120.000", 45, "🎯 Damage disesuaikan, aman & senyap."),
    'buy_light': ("Light VIP + Drone (30 Hari)", 95000, "Rp 95.000", 35, "🎯 Damage wajar + pandangan luas."),
    'buy_semisafe': ("Semi-Safe 14 Hari", 75000, "Rp 75.000", 25, "🎯 Paket harian terjangkau."),
    'buy_lifetimesafe': ("Lifetime Safe Permanent", 200000, "Rp 200.000", 75, "🎯 Solusi hemat jangka panjang."),
    'buy_sultan': ("Sultan One Hit 100% (30 Hari)", 150000, "Rp 150.000", 55, "🎯 Damage tembus batas, instant kill."),
    'buy_pro': ("VIP Pro One Hit 80% (30 Hari)", 100000, "Rp 100.000", 40, "🎯 Damage sakit, skin kebuka."),
    'buy_semiprivate': ("Semi-Private 14 Hari", 75000, "Rp 75.000", 25, "🎯 Performa stabil, anti patah-patah."),
    'buy_permanent': ("Permanent Legend (Lifetime)", 250000, "Rp 250.000", 90, "🎯 Sekali bayar, update seumur hidup."),
}

DEFAULT_STOK = {
    'buy_sultan': 8, 'buy_pro': 45, 'buy_permanent': 12, 'buy_natural': 35,
    'buy_lifetimesafe': 20, 'buy_light': 60, 'buy_semisafe': 75, 'buy_semiprivate': 70,
}

KATEGORI_MAP = {
    'buy_sultan': 'sultan', 'buy_pro': 'pro', 'buy_permanent': 'sultan',
    'buy_natural': 'safe', 'buy_lifetimesafe': 'safe',
    'buy_light': 'murah', 'buy_semisafe': 'murah', 'buy_semiprivate': 'murah'
}

app = Flask(__name__)
CORS(app)
app.config['MAX_CONTENT_LENGTH'] = 22 * 1024 * 1024   # 22 MB (bukti transfer & lampiran chat maks 20 MB)

VALID_PAYMENT_METHODS = {'TRANSFER', 'QRIS', 'POIN', 'DANA', 'GOPAY', 'SAWERIA'}
# Fake testimoni: default tetap ON (perilaku lama). Set FAKE_TESTIMONI=0 di env untuk mematikan.
FAKE_TESTIMONI = os.environ.get('FAKE_TESTIMONI', '1') == '1'


# =====================================================================================
#  HELPER UMUM (v8.1 — hasil audit)
# =====================================================================================
_rate_buckets = {}
_rate_lock = threading.Lock()


def _client_ip():
    xf = request.headers.get('X-Forwarded-For', '')
    ip = xf.split(',')[0].strip() if xf else ''
    return ip or (request.remote_addr or 'unknown')


def _rate_ok(name, limit, window):
    # Rate limit sederhana in-memory per IP. True = boleh lanjut.
    key = name + '|' + _client_ip()
    now = time.time()
    with _rate_lock:
        arr = [t for t in _rate_buckets.get(key, []) if now - t < window]
        if len(arr) >= limit:
            _rate_buckets[key] = arr
            return False
        arr.append(now)
        _rate_buckets[key] = arr
        if len(_rate_buckets) > 5000:
            for k in list(_rate_buckets.keys())[:2500]:
                _rate_buckets.pop(k, None)
    return True


def _user_registered(chat_id):
    return str(chat_id) in _read_user_ids()


# =====================================================================================
#  AUTH v1 — LOGIN OTP 6 DIGIT + SESI 1 AKUN = 1 PERANGKAT
#  - Kode acak (secrets), dihash, berlaku 5 menit, sekali pakai, maks 5x salah.
#  - Kirim ulang kode: jeda 60 detik (dipaksa di server, bukan cuma di tampilan).
#  - Sesi disimpan di sessions.txt (hash token). 1 akun hanya boleh aktif di 1 perangkat.
#  - Pemilik bisa membuka kunci lewat /logoutapk di bot (atau admin: /kick).
#  - Semua endpoint data user wajib header X-Session + X-Device (decorator _user_auth).
# =====================================================================================
import ipaddress
from flask import g
from shared_locks import sessions_lock

F_SESSIONS = os.path.join(DATA_DIR, "sessions.txt")
OTP_TTL = 300             # kode berlaku 5 menit
OTP_RESEND = 60           # jeda kirim ulang 1 menit
OTP_MAX_TRIES = 5         # salah maksimal per kode
OTP_MAX_SEND_PER_HOUR = 5
SESSION_TTL = 7 * 86400   # sesi mati kalau 7 hari tidak dipakai
_SERVER_SECRET = secrets.token_hex(32)
_otp = {}                 # chat_id -> {h, exp, sent, tries, dev}
_otp_sends = {}           # chat_id -> [timestamp kirim]
_otp_verify = {}          # chat_id -> [timestamp verifikasi]
_otp_lock = threading.RLock()
_sess_cache = {'sig': None, 'rows': []}
_geo_cache = {}
_notify_cool = {}


def _otp_hash(chat_id, code):
    return hashlib.sha256((_SERVER_SECRET + ':' + str(chat_id) + ':' + str(code)).encode()).hexdigest()


def _tok_hash(token):
    return hashlib.sha256(str(token).encode()).hexdigest()


F_OTP_HIST = os.path.join(DATA_DIR, "otp_history.txt")
_otp_used = None          # chat_id -> set hash kode yang PERNAH dipakai (permanen, tahan restart)


def _otp_used_load():
    global _otp_used
    if _otp_used is None:
        used = {}
        try:
            with open(F_OTP_HIST, 'r', encoding='utf-8') as f:
                for line in f:
                    p = line.strip().split('|')
                    if len(p) == 2:
                        used.setdefault(p[0], set()).add(p[1])
        except FileNotFoundError:
            pass
        _otp_used = used
    return _otp_used


def _gen_code(chat_id, key=None):
    # Kode 6 digit acak kriptografis. Satu akun TIDAK PERNAH mendapat kode yang sama dua kali
    # (riwayat permanen di otp_history.txt) dan pola lemah ditolak.
    with _otp_lock:
        used = _otp_used_load().setdefault(chat_id, set())
        for _ in range(500):
            code = '%06d' % secrets.randbelow(1000000)
            if len(set(code)) == 1 or code in ('123456', '654321', '012345', '123123', '121212'):
                continue
            hh = hashlib.sha256(('otphist:' + chat_id + ':' + code).encode()).hexdigest()[:16]
            if hh in used:
                continue
            used.add(hh)
            try:
                with _safe_lock('otp_history'):
                    with open(F_OTP_HIST, 'a', encoding='utf-8') as f:
                        f.write(chat_id + '|' + hh + '\n')
            except Exception as e:
                print('[API] gagal tulis otp_history: ' + str(e))
            return code, _otp_hash(key or chat_id, code)
    raise RuntimeError('gagal membuat kode unik')


def _short_ua(ua):
    ua = ua or ''
    m = re.search(r'Android\s([\d.]+);\s*([^;)]+)', ua)
    if m:
        return 'Android ' + m.group(1) + ' - ' + m.group(2).strip()[:30]
    if 'iPhone' in ua or 'iPad' in ua:
        return 'iPhone/iPad (iOS)'
    if 'Windows' in ua:
        return 'Windows PC'
    if 'Macintosh' in ua:
        return 'Mac'
    if 'Linux' in ua:
        return 'Linux'
    return 'Perangkat tidak dikenal'


def _geo_lookup(ip):
    # Perkiraan lokasi dari IP (ip-api.com, timeout singkat, di-cache 1 jam). Tidak pernah melempar error.
    try:
        if not ip or ip == 'unknown':
            return 'Tidak diketahui'
        a = ipaddress.ip_address(ip)
        if a.is_private or a.is_loopback:
            return 'Jaringan lokal'
        c = _geo_cache.get(ip)
        if c and time.time() - c[0] < 3600:
            return c[1]
        r = req.get('http://ip-api.com/json/' + ip, params={'fields': 'status,country,regionName,city,isp', 'lang': 'id'}, timeout=2.5)
        d = r.json()
        if d.get('status') == 'success':
            txt = ', '.join([x for x in (d.get('city'), d.get('regionName'), d.get('country')) if x])
            if d.get('isp'):
                txt += ' (' + d['isp'] + ')'
        else:
            txt = 'Tidak diketahui'
        if len(_geo_cache) > 2000:
            _geo_cache.clear()
        _geo_cache[ip] = (time.time(), txt)
        return txt
    except Exception as e:
        print('[API] geo lookup gagal: ' + str(e))
        return 'Tidak diketahui'


def _tg_get_chat(chat_id):
    try:
        if not TELEGRAM_TOKEN:
            return None
        r = req.get('https://api.telegram.org/bot' + TELEGRAM_TOKEN + '/getChat', params={'chat_id': chat_id}, timeout=4)
        d = r.json()
        if d.get('ok'):
            return d.get('result', {})
    except Exception as e:
        print('[API] getChat gagal: ' + str(e))
    return None


def _tg_name(chat):
    if not chat:
        return 'User'
    nama = ' '.join(filter(None, [chat.get('first_name'), chat.get('last_name')])) or chat.get('title') or 'User'
    return nama.strip()


# ---------- sesi (file sessions.txt: chat|tokenhash|device|created|last|ip|country|ua) ----------
def _sess_sig():
    try:
        st = os.stat(F_SESSIONS)
        return (st.st_mtime_ns, st.st_size)
    except FileNotFoundError:
        return None


def _sess_load():
    with sessions_lock:
        sig = _sess_sig()
        if sig == _sess_cache['sig']:
            return _sess_cache['rows']
        rows = []
        if sig is not None:
            with open(F_SESSIONS, 'r', encoding='utf-8') as f:
                for line in f:
                    p = line.rstrip('\n').split('|')
                    if len(p) < 8:
                        continue
                    try:
                        rows.append({'chat': p[0], 'th': p[1], 'dev': p[2], 'created': int(p[3]), 'last': int(p[4]),
                                     'ip': p[5], 'country': p[6], 'ua': p[7]})
                    except ValueError as e:
                        print('[API] baris sessions.txt rusak dilewati: ' + str(e))
        _sess_cache['sig'] = sig
        _sess_cache['rows'] = rows
        return rows


def _sess_save(rows):
    text = ''.join('|'.join([r['chat'], r['th'], r['dev'], str(r['created']), str(r['last']), r['ip'], r['country'], r['ua']]) + '\n' for r in rows)
    with sessions_lock:
        with _safe_lock('sessions'):
            _write_atomic(F_SESSIONS, text)
        _sess_cache['sig'] = _sess_sig()
        _sess_cache['rows'] = rows


def _active_session(chat_id):
    now = int(time.time())
    for r in _sess_load():
        if r['chat'] == str(chat_id) and now - r['last'] < SESSION_TTL:
            return r
    return None


def _kick_sessions(chat_id):
    with sessions_lock:
        rows = _sess_load()
        keep = [r for r in rows if r['chat'] != str(chat_id)]
        removed = len(rows) - len(keep)
        if removed:
            _sess_save(keep)
        return removed


def _auth_session():
    tok = request.headers.get('X-Session', '').strip()
    dev = request.headers.get('X-Device', '').strip()
    if not tok or not dev or len(tok) > 128 or len(dev) > 64:
        return None
    th = _tok_hash(tok)
    now = int(time.time())
    with sessions_lock:
        for r in _sess_load():
            if hmac.compare_digest(r['th'], th):
                if now - r['last'] >= SESSION_TTL:
                    return None
                if not hmac.compare_digest(r['dev'], dev):
                    return None
                if is_user_banned(r['chat']):
                    return None
                if now - r['last'] > 1800:   # perpanjang sesi, tulis file jarang-jarang
                    r['last'] = now
                    _sess_save(list(_sess_cache['rows']))
                return r
    return None


def _user_auth(fn):
    @functools.wraps(fn)
    def wrapper(*a, **k):
        r = _auth_session()
        if r is None:
            return jsonify({"status": "ERROR", "code": "SESSION_INVALID",
                            "message": "Sesi login berakhir atau tidak valid. Silakan login ulang."}), 401
        supplied = request.args.get('chat_id') or request.form.get('chat_id') or _get_json().get('chat_id')
        if supplied and str(supplied).strip() != r['chat']:
            return jsonify({"status": "ERROR", "code": "SESSION_MISMATCH",
                            "message": "ID tidak sesuai dengan akun yang sedang login."}), 403
        g.session = r
        return fn(*a, **k)
    return wrapper


# ---------- notifikasi Telegram ----------
def _wib_now():
    return datetime.now(WIB).strftime('%d-%m-%Y %H:%M:%S WIB')


_HARI = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']


def _wib_fmt(ts):
    d = datetime.fromtimestamp(ts, WIB)
    return _HARI[d.weekday()] + ', ' + d.strftime('%d-%m-%Y %H:%M:%S WIB')


def _notify_login_ok(chat_id, ip, ua):
    try:
        geo = _geo_lookup(ip)
        text = ("✅ <b>AKUNMU LOGIN DI APK PAKEL STORE</b>\n\n"
                "📱 Perangkat: <b>" + _esc(_short_ua(ua)) + "</b>\n"
                "🌐 IP: <code>" + _esc(ip) + "</code>\n"
                "📍 Lokasi (perkiraan): " + _esc(geo) + "\n"
                "🕐 Waktu: " + _esc(_wib_now()) + "\n\n"
                "Kalau ini <b>bukan kamu</b>, tekan tombol di bawah atau ketik /logoutapk untuk mengeluarkan semua perangkat.")
        markup = {"inline_keyboard": [[{"text": "🚪 Bukan saya - keluarkan semua perangkat", "callback_data": "apk_kick"}]]}
        send_message_with_buttons_to_telegram(chat_id, text, markup)
    except Exception as e:
        print('[API] notif login gagal: ' + str(e))


def _notify_device_blocked(chat_id, ip, ua):
    try:
        now = time.time()
        if now - _notify_cool.get(chat_id, 0) < 600:
            return
        _notify_cool[chat_id] = now
        if len(_notify_cool) > 5000:
            _notify_cool.clear()
        geo = _geo_lookup(ip)
        text = ("🚫 <b>PERCOBAAN LOGIN DITOLAK</b>\n\n"
                "Ada yang mencoba login ke akunmu dari perangkat lain, tapi akunmu sedang aktif di perangkat yang lain, jadi ditolak.\n\n"
                "📱 Perangkat: <b>" + _esc(_short_ua(ua)) + "</b>\n"
                "🌐 IP: <code>" + _esc(ip) + "</code>\n"
                "📍 Lokasi (perkiraan): " + _esc(geo) + "\n"
                "🕐 Waktu: " + _esc(_wib_now()) + "\n\n"
                "Kalau itu kamu dan mau pindah HP, ketik /logoutapk lalu login lagi di HP baru.")
        send_message_to_telegram(chat_id, text)
    except Exception as e:
        print('[API] notif blokir perangkat gagal: ' + str(e))


_LOCK_MSG = ("Akun ini sedang login di perangkat lain. Logout dulu dari perangkat tersebut, "
             "atau kirim /logoutapk ke bot Telegram untuk mengeluarkan semua perangkat.")


def _auth_fail(code, msg, status, **extra):
    d = {"status": "ERROR", "code": code, "message": msg}
    d.update(extra)
    return jsonify(d), status


# =====================================================================================
#  BLOK B — AKUN + PASSWORD, 5 JENIS KODE (login/register/reset/reset_confirm/logout)
# =====================================================================================
F_ACCOUNTS = os.path.join(DATA_DIR, "accounts.txt")
PBKDF2_ITER = 120000
_acc_cache = {'sig': None, 'rows': {}}
_pw_ok = {}          # "chat:device" -> expiry (password sudah benar, boleh minta kode login)
_reset_tok = {}      # chat -> {tok, dev, exp}
_lock_until = {}     # kunci sementara 5 menit (key bebas)
_pw_fail = {}        # "chat|ip" -> [timestamp gagal]
_pw_fail_chat = {}   # chat -> [timestamp gagal]
_pw_alert_cool = {}

_PURPOSE_TXT = {
    'login': ("🔐 <b>KODE LOGIN PAKEL STORE</b>", "<b>masuk (login)</b> ke APK Pakel Store"),
    'logout': ("🚨 <b>KODE LOGOUT PERANGKAT LAIN</b>", "<b>mengeluarkan perangkat lain</b> dari akunmu di APK Pakel Store"),
    'register': ("🆕 <b>KODE DAFTAR AKUN PAKEL STORE</b>", "<b>membuat akun baru</b> di APK Pakel Store"),
    'reset': ("🔑 <b>KODE LUPA PASSWORD</b>", "<b>memverifikasi permintaan reset password</b> akunmu"),
    'reset_confirm': ("✅ <b>KODE KONFIRMASI UBAH PASSWORD</b>", "<b>mengonfirmasi perubahan password</b> akunmu"),
}
_PW_RE = re.compile(r'^[\x21-\x7E]{6,64}$')


def pw_level(pw):
    """0 = Lemah/tidak valid, 1 = Sedang, 2 = Kuat. Wajib: 6-64 karakter, huruf besar + huruf kecil + angka + simbol."""
    pw = str(pw or '')
    if not _PW_RE.match(pw):
        return 0
    if not (re.search(r'[A-Z]', pw) and re.search(r'[a-z]', pw) and re.search(r'\d', pw) and re.search(r'[^A-Za-z0-9]', pw)):
        return 0
    return 2 if len(pw) >= 10 else 1


PW_MSG = 'Password minimal 6 karakter, wajib huruf besar, huruf kecil, angka, dan simbol.'
_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 ._\-]{2,19}$')


def valid_account_name(n):
    n = str(n or '')
    return bool(_NAME_RE.match(n)) and n == n.strip() and not n.isdigit() and '  ' not in n


def _acc_load():
    with accounts_lock:
        try:
            st = os.stat(F_ACCOUNTS)
            sig = (st.st_mtime_ns, st.st_size)
        except FileNotFoundError:
            sig = None
        if sig != _acc_cache['sig']:
            rows = {}
            if sig is not None:
                with open(F_ACCOUNTS, 'r', encoding='utf-8') as f:
                    for ln in f:
                        p = ln.rstrip('\n').split('|')
                        if len(p) >= 5 and p[0].isdigit():
                            rows[p[0]] = {'salt': p[1], 'hash': p[2], 'created': p[3], 'updated': p[4], 'name': (p[5] if len(p) > 5 else '')}
            _acc_cache['sig'] = sig
            _acc_cache['rows'] = rows
        return _acc_cache['rows']


def _acc_hash(pw, salt_hex):
    return hashlib.pbkdf2_hmac('sha256', pw.encode('utf-8'), bytes.fromhex(salt_hex), PBKDF2_ITER).hex()


def _acc_set(chat_id, pw, name=None):
    with accounts_lock:
        rows = dict(_acc_load())
        salt = secrets.token_hex(16)
        now = str(int(time.time()))
        old = rows.get(chat_id)
        nm = name if name is not None else (old.get('name', '') if old else '')
        rows[chat_id] = {'salt': salt, 'hash': _acc_hash(pw, salt), 'created': old['created'] if old else now, 'updated': now, 'name': nm}
        text = ''.join(k + '|' + v['salt'] + '|' + v['hash'] + '|' + v['created'] + '|' + v['updated'] + '|' + v.get('name', '') + '\n' for k, v in rows.items())
        _write_atomic(F_ACCOUNTS, text)
        _acc_cache['sig'] = None


def acc_name_owner(name):
    """chat_id pemilik nama akun (tanpa peduli huruf besar/kecil) atau None."""
    low = str(name or '').strip().lower()
    if not low:
        return None
    for cid, r in _acc_load().items():
        if r.get('name', '').lower() == low:
            return cid
    return None


def _acc_verify(chat_id, pw):
    row = _acc_load().get(chat_id)
    if not row or not _PW_RE.match(str(pw or '')):
        # tetap hitung hash supaya waktu respons tidak membocorkan keberadaan akun
        _acc_hash('Dummy0000', '00' * 16)
        return False
    return hmac.compare_digest(row['hash'], _acc_hash(pw, row['salt']))


def _pw_ok_valid(chat_id, dev):
    return _pw_ok.get(chat_id + ':' + dev, 0) > time.time()


def _notify_intruder(chat_id, ip, ua, count):
    try:
        now = time.time()
        if now - _pw_alert_cool.get(chat_id, 0) < 600:
            return
        _pw_alert_cool[chat_id] = now
        geo = _geo_lookup(ip)
        text = ("⚠️ <b>PERINGATAN KEAMANAN</b>\n\n"
                "Ada <b>" + str(count) + "x percobaan login GAGAL</b> (password salah) ke akunmu di APK Pakel Store.\n\n"
                "📱 Perangkat: <b>" + _esc(_short_ua(ua)) + "</b>\n"
                "🌐 IP: <code>" + _esc(ip) + "</code>\n"
                "📍 Lokasi (perkiraan): " + _esc(geo) + "\n"
                "🕐 " + _esc(_wib_now()) + "\n\n"
                "Kalau itu bukan kamu: ganti password lewat <b>Lupa Password</b> di APK, atau ketik /logoutapk. "
                "Jangan pernah membagikan kode verifikasi ke siapa pun.")
        send_message_to_telegram(chat_id, text)
    except Exception as e:
        print('[API] notif intruder gagal: ' + str(e))


def _lock_msg(secs):
    return 'Terlalu banyak percobaan. Coba lagi dalam ' + str(max(1, int(secs // 60) + (1 if secs % 60 else 0))) + ' menit.'


@app.route('/api/auth/lookup', methods=['GET'])
def api_auth_lookup():
    try:
        if not _rate_ok('auth_lookup', 60, 60):
            return _auth_fail('RATE_LIMIT', 'Terlalu banyak permintaan. Coba sebentar lagi.', 429)
        q = request.args.get('q', '').strip()
        chat_id, row = None, None
        if re.fullmatch(r'\d{8,15}', q):
            chat_id = q
            row = user_map_get(q)
            if not row:
                chat = _tg_get_chat(q)
                if chat:
                    user_map_update(q, chat.get('username'), _tg_name(chat), force=True)
                    row = user_map_get(q)
        elif q.startswith('@') and re.fullmatch(r'@[A-Za-z][A-Za-z0-9_]{4,31}', q):
            chat_id, row = user_map_find_username(q)
        elif re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._\-]{2,31}", q):
            owner = acc_name_owner(q)                     # 1) Nama Akun yang didaftarkan user
            if owner:
                chat_id, row = owner, (user_map_get(owner) or {'nama': '', 'username': ''})
            elif re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{4,31}', q):
                chat_id, row = user_map_find_username(q)   # 2) username Telegram tanpa @
        else:
            return _auth_fail('BAD_ID', 'Masukkan Username / Nama Akun / ID Telegram.', 400)
        if not row:
            return jsonify({"status": "OK", "found": False, "chat_id": chat_id or '', "registered": False, "has_account": False})
        acc = _acc_load().get(chat_id)
        return jsonify({"status": "OK", "found": True, "chat_id": chat_id, "nama": row.get('nama') or 'User',
                        "username": row.get('username', ''), "registered": _user_registered(chat_id),
                        "has_account": bool(acc), "account_name": (acc or {}).get('name', '')})
    except Exception as e:
        print('[API] lookup error: ' + str(e))
        return _auth_fail('SERVER', 'Terjadi kesalahan server, coba lagi.', 500)


@app.route('/api/auth/check-name', methods=['GET'])
def api_auth_check_name():
    if not _rate_ok('auth_name', 60, 60):
        return _auth_fail('RATE_LIMIT', 'Terlalu banyak permintaan.', 429)
    n = request.args.get('name', '').strip()
    if not valid_account_name(n):
        return jsonify({"status": "OK", "valid": False, "available": False, "message": "Nama 3-20 karakter: huruf, angka, spasi, titik, strip. Tidak boleh angka saja."})
    taken = acc_name_owner(n)
    me = str(request.args.get('chat_id', ''))
    ok = (not taken) or (taken == me)
    return jsonify({"status": "OK", "valid": True, "available": ok, "message": "Nama tersedia" if ok else "Nama sudah dipakai, pilih yang lain"})


@app.route('/api/auth/check-password', methods=['POST'])
def api_auth_check_password():
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        dev = str(data.get('device_id', '')).strip()
        pw = str(data.get('password', ''))
        if not re.fullmatch(r'\d{8,15}', chat_id) or not re.fullmatch(r'[A-Za-z0-9_\-]{16,64}', dev):
            return _auth_fail('BAD_ID', 'Data tidak valid.', 400)
        if not _rate_ok('pw_ip', 40, 600):
            return _auth_fail('RATE_LIMIT', 'Terlalu banyak percobaan dari jaringan ini. Coba lagi nanti.', 429)
        ip = _client_ip()
        ua = request.headers.get('User-Agent', '')[:200]
        now = time.time()
        fk = chat_id + '|' + ip
        if _lock_until.get('pw:' + fk, 0) > now:
            return _auth_fail('LOCKED', _lock_msg(_lock_until['pw:' + fk] - now), 429, retry_after=int(_lock_until['pw:' + fk] - now))
        ch = [t for t in _pw_fail_chat.get(chat_id, []) if now - t < 3600]
        _pw_fail_chat[chat_id] = ch
        if len(ch) >= 20:
            return _auth_fail('LOCKED', 'Akun ini terlalu sering salah password. Coba lagi dalam 1 jam atau pakai Lupa Password.', 429, retry_after=3600)
        if is_user_banned(chat_id):
            return _auth_fail('BANNED', 'Akun kamu diblokir. Hubungi admin.', 403)
        if chat_id not in _acc_load():
            return _auth_fail('NO_ACCOUNT', 'Akun belum dibuat. Silakan tekan Buat Akun.', 400)
        if _acc_verify(chat_id, pw):
            _pw_fail.pop(fk, None)
            _pw_ok[chat_id + ':' + dev] = now + 600
            return jsonify({"status": "OK", "message": "Password benar."})
        arr = [t for t in _pw_fail.get(fk, []) if now - t < 300]
        arr.append(now)
        _pw_fail[fk] = arr
        ch.append(now)
        if len(arr) >= 3:
            threading.Thread(target=_notify_intruder, args=(chat_id, ip, ua, len(arr)), daemon=True).start()
        if len(arr) >= 5:
            _lock_until['pw:' + fk] = now + 300
            _pw_fail.pop(fk, None)
            return _auth_fail('LOCKED', 'Terlalu banyak password salah. Dikunci 5 menit.', 429, retry_after=300)
        return _auth_fail('PASSWORD_WRONG', 'Password salah, silahkan coba lagi.', 400, remaining=5 - len(arr))
    except Exception as e:
        print('[API] check-password error: ' + str(e))
        return _auth_fail('SERVER', 'Terjadi kesalahan server, coba lagi.', 500)


@app.route('/api/auth/send-code', methods=['POST'])
def api_auth_send_code():
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        dev = str(data.get('device_id', '')).strip()
        purpose = str(data.get('purpose', 'login')).strip().lower()
        if purpose not in _PURPOSE_TXT:
            return _auth_fail('BAD_PURPOSE', 'Tujuan kode tidak valid.', 400)
        key = chat_id + ':' + purpose
        if not re.fullmatch(r'\d{8,15}', chat_id):
            return _auth_fail('BAD_ID', 'ID Telegram tidak valid.', 400)
        if not re.fullmatch(r'[A-Za-z0-9_\-]{16,64}', dev):
            return _auth_fail('BAD_DEVICE', 'Perangkat tidak dikenali, muat ulang aplikasi.', 400)
        if not _rate_ok('otp_send_ip', 12, 3600):
            return _auth_fail('RATE_LIMIT', 'Terlalu banyak permintaan dari jaringan ini. Coba lagi nanti.', 429)
        if is_user_banned(chat_id):
            return _auth_fail('BANNED', 'Akun kamu diblokir. Hubungi admin.', 403)
        if not _user_registered(chat_id):
            return _auth_fail('NOT_REGISTERED', 'ID belum terdaftar. Buka @Pakel_Mlbb_Store_bot lalu tekan /start dulu.', 403)
        now = time.time()
        lk = _lock_until.get(key, 0)
        if lk > now:
            return _auth_fail('LOCKED', _lock_msg(lk - now), 429, retry_after=int(lk - now))
        ip = _client_ip()
        ua = request.headers.get('User-Agent', '')[:200]
        has_acc = chat_id in _acc_load()
        act = _active_session(chat_id)
        if purpose == 'register' and has_acc:
            return _auth_fail('ACCOUNT_EXISTS', 'Akun ini sudah dibuat. Silakan login atau pakai Lupa Password.', 409)
        if purpose in ('login', 'reset', 'reset_confirm') and not has_acc:
            return _auth_fail('NO_ACCOUNT', 'Akun belum dibuat. Silakan tekan Buat Akun.', 400)
        if purpose == 'login':
            if not _pw_ok_valid(chat_id, dev):
                return _auth_fail('PASSWORD_REQUIRED', 'Masukkan password yang benar dulu.', 400)
            if act and not hmac.compare_digest(act['dev'], dev):
                _notify_device_blocked(chat_id, ip, ua)
                return _auth_fail('DEVICE_LOCKED', _LOCK_MSG, 409, device=act['ua'])
        if purpose == 'logout' and not act:
            return _auth_fail('NO_ACTIVE_DEVICE', 'Tidak ada perangkat lain yang sedang login. Kamu bisa langsung login.', 400)
        if purpose == 'reset_confirm':
            rt = _reset_tok.get(chat_id)
            if not rt or rt['exp'] < now or not hmac.compare_digest(rt['dev'], dev):
                return _auth_fail('RESET_REQUIRED', 'Sesi reset habis. Ulangi dari awal (Lupa Password).', 400)
        with _otp_lock:
            rec = _otp.get(key)
            if rec and now - rec['sent'] < OTP_RESEND:
                wait = int(OTP_RESEND - (now - rec['sent'])) + 1
                return _auth_fail('COOLDOWN', 'Tunggu ' + str(wait) + ' detik untuk kirim ulang kode.', 429,
                                  retry_after=wait, expires_in=max(0, int(rec['exp'] - now)))
            sends = [t for t in _otp_sends.get(chat_id, []) if now - t < 3600]
            if len(sends) >= OTP_MAX_SEND_PER_HOUR:
                _lock_until[key] = now + 300
                return _auth_fail('LOCKED', 'Terlalu sering meminta kode. Dikunci 5 menit.', 429, retry_after=300)
            code, h = _gen_code(chat_id, key)
            old = _otp.get(key)
            _otp[key] = {'h': h, 'exp': now + OTP_TTL, 'sent': now, 'tries': 0, 'dev': dev}
            sends.append(now)
            _otp_sends[chat_id] = sends
            if len(_otp) > 5000:
                for k in [k for k, v in _otp.items() if v['exp'] < now]:
                    _otp.pop(k, None)
        geo = _geo_lookup(ip)
        judul, tujuan = _PURPOSE_TXT[purpose]
        text = (judul + "\n\nKode ini dipakai untuk " + tujuan + ".\n\n"
                "Kode verifikasi kamu:\n<code>" + code + "</code>\n\n"
                "⏳ Berlaku <b>5 menit</b> (sampai <b>" + _esc(_wib_fmt(now + OTP_TTL)) + "</b>) dan hanya bisa dipakai <b>1 kali</b>.\n\n"
                "📲 Permintaan dari APK:\n"
                "📱 Perangkat: " + _esc(_short_ua(ua)) + "\n"
                "🌐 IP: <code>" + _esc(ip) + "</code>\n"
                "📍 Lokasi (perkiraan): " + _esc(geo) + "\n"
                "🕐 " + _esc(_wib_now()) + "\n\n"
                "⚠️ <b>JANGAN bagikan kode ini ke siapa pun</b>, termasuk admin. Admin tidak pernah meminta kode.\n"
                "Bukan kamu yang minta? Abaikan pesan ini, akunmu tetap aman.")
        if not send_message_to_telegram(chat_id, text):
            with _otp_lock:
                if _otp.get(key, {}).get('h') == h:
                    if old:
                        _otp[key] = old
                    else:
                        _otp.pop(key, None)
                    if _otp_sends.get(chat_id):
                        _otp_sends[chat_id].pop()
            return _auth_fail('SEND_FAILED', 'Gagal mengirim kode ke Telegram. Pastikan kamu sudah /start bot dan tidak memblokirnya.', 502)
        chat = _tg_get_chat(chat_id)
        if chat:
            user_map_update(chat_id, chat.get('username'), _tg_name(chat))
        return jsonify({"status": "OK", "message": "Kode dikirim ke Telegram kamu.", "expires_in": OTP_TTL,
                        "cooldown": OTP_RESEND, "nama": _tg_name(chat), "expires_text": _wib_fmt(now + OTP_TTL)})
    except Exception as e:
        print('[API] send-code error: ' + str(e))
        _notify_admin_error('send-code', e)
        return _auth_fail('SERVER', 'Terjadi kesalahan server, coba lagi.', 500)


@app.route('/api/auth/verify', methods=['POST'])
def api_auth_verify():
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        dev = str(data.get('device_id', '')).strip()
        code = str(data.get('code', '')).strip()
        purpose = str(data.get('purpose', 'login')).strip().lower()
        if purpose not in _PURPOSE_TXT:
            return _auth_fail('BAD_PURPOSE', 'Tujuan kode tidak valid.', 400)
        key = chat_id + ':' + purpose
        if not re.fullmatch(r'\d{8,15}', chat_id) or not re.fullmatch(r'[A-Za-z0-9_\-]{16,64}', dev):
            return _auth_fail('BAD_ID', 'Data login tidak valid.', 400)
        if not re.fullmatch(r'\d{6}', code):
            return _auth_fail('BAD_CODE', 'Kode harus 6 digit angka.', 400)
        if not _rate_ok('otp_verify_ip', 25, 600):
            return _auth_fail('RATE_LIMIT', 'Terlalu banyak percobaan. Coba lagi beberapa menit lagi.', 429)
        now = time.time()
        pw_new = str(data.get('password', '')) if purpose == 'register' else str(data.get('new_password', ''))
        rtok = str(data.get('reset_token', ''))
        check_only = bool(data.get('check_only')) and purpose in ('register', 'reset_confirm')
        # validasi syarat tujuan SEBELUM kode dikonsumsi
        if purpose == 'register' and pw_level(pw_new) == 0:
            return _auth_fail('BAD_PASSWORD', PW_MSG, 400)
        ref_ok, ref_msg, ref_by = True, '', None
        acc_name = str(data.get('account_name', '')).strip()
        if purpose == 'register':
            if not valid_account_name(acc_name):
                return _auth_fail('BAD_NAME', 'Nama akun 3-20 karakter: huruf, angka, spasi, titik, strip (tidak boleh angka saja).', 400)
            if acc_name_owner(acc_name):
                return _auth_fail('NAME_TAKEN', 'Nama akun sudah dipakai, pilih nama lain.', 400)
            ref_ok, ref_msg, ref_by = ref_validate(data.get('ref_code', ''), chat_id, dev)
            if not ref_ok:
                return _auth_fail('BAD_REF', ref_msg, 400)
        if purpose == 'reset' and pw_new and pw_level(pw_new) == 0:
            return _auth_fail('BAD_PASSWORD', PW_MSG, 400)
        if purpose == 'reset_confirm':
            rt = _reset_tok.get(chat_id)
            if not rt or rt['exp'] < now or not hmac.compare_digest(rt['dev'], dev) or not hmac.compare_digest(rt['tok'], rtok):
                return _auth_fail('RESET_REQUIRED', 'Sesi reset habis. Ulangi dari awal (Lupa Password).', 400)
            if pw_level(pw_new) == 0:
                return _auth_fail('BAD_PASSWORD', PW_MSG, 400)
        if purpose == 'login' and not _pw_ok_valid(chat_id, dev):
            return _auth_fail('PASSWORD_REQUIRED', 'Masukkan password yang benar dulu.', 400)
        lk = _lock_until.get(key, 0)
        if lk > now:
            return _auth_fail('LOCKED', _lock_msg(lk - now), 429, retry_after=int(lk - now))
        with _otp_lock:
            tries = [t for t in _otp_verify.get(chat_id, []) if now - t < 3600]
            if len(tries) >= 25:
                return _auth_fail('RATE_LIMIT', 'Terlalu banyak percobaan untuk akun ini. Coba lagi 1 jam lagi.', 429)
            tries.append(now)
            _otp_verify[chat_id] = tries
            if len(_otp_verify) > 5000:
                _otp_verify.clear()
            rec = _otp.get(key)
            if not rec or now > rec['exp']:
                _otp.pop(key, None)
                return _auth_fail('CODE_EXPIRED', 'Kode sudah tidak berfungsi. Silakan kirim ulang kode.', 400)
            if not hmac.compare_digest(rec['dev'], dev):
                return _auth_fail('CODE_EXPIRED', 'Kode ini diminta dari perangkat lain. Kirim ulang kode dari perangkat ini.', 400)
            if not hmac.compare_digest(rec['h'], _otp_hash(key, code)):
                rec['tries'] += 1
                if rec['tries'] >= OTP_MAX_TRIES:
                    _otp.pop(key, None)
                    _lock_until[key] = now + 300
                    return _auth_fail('LOCKED', 'Terlalu banyak kode salah. Permintaan kode dikunci 5 menit.', 429, retry_after=300)
                return _auth_fail('CODE_WRONG', 'Mohon maaf kode salah, silahkan coba lagi.', 400,
                                  remaining=OTP_MAX_TRIES - rec['tries'])
            if not check_only:
                _otp.pop(key, None)   # sekali pakai: langsung hangus
        if check_only:
            return jsonify({"status": "OK", "checked": True, "message": "Kode benar."})
        ip = _client_ip()
        ua = request.headers.get('User-Agent', '')[:200]
        if purpose == 'logout':
            removed = _kick_sessions(chat_id)
            threading.Thread(target=send_message_to_telegram, args=(chat_id, "🚪 <b>PERANGKAT LAIN DIKELUARKAN</b>\n\nSemua perangkat yang login ke akunmu di APK sudah dikeluarkan (" + str(removed) + " sesi). Sekarang kamu bisa login di perangkat baru.\n🕐 " + _esc(_wib_now())), daemon=True).start()
            audit('LOGOUT_REMOTE', chat_id, ip)
            return jsonify({"status": "OK", "message": "Perangkat lain berhasil dikeluarkan.", "removed": removed})
        if purpose == 'register':
            if chat_id in _acc_load():
                return _auth_fail('ACCOUNT_EXISTS', 'Akun ini sudah dibuat.', 409)
            _acc_set(chat_id, pw_new, acc_name)
            audit('REGISTER', chat_id, ip)
            chat = _tg_get_chat(chat_id)
            if chat:
                user_map_update(chat_id, chat.get('username'), _tg_name(chat), force=True)
            if ref_by:
                ref_on_register(ref_by, chat_id, dev, _tg_name(chat) if chat else 'Pengguna baru')
            threading.Thread(target=send_message_to_telegram, args=(chat_id, "🆕 <b>AKUN PAKEL STORE BERHASIL DIBUAT</b>\n\nSekarang kamu bisa login di APK dengan ID + password + kode verifikasi.\n🕐 " + _esc(_wib_now())), daemon=True).start()
            return jsonify({"status": "OK", "message": "Akun berhasil dibuat.", "created": True, "account_name": acc_name})
        if purpose == 'reset' and pw_new:
            _acc_set(chat_id, pw_new)
            audit('PASSWORD_RESET', chat_id, ip)
            removed = _kick_sessions(chat_id)
            threading.Thread(target=send_message_to_telegram, args=(chat_id, "🔑 <b>PASSWORD BERHASIL DIUBAH</b>\n\nPassword akunmu di APK sudah diganti dan semua perangkat dikeluarkan (" + str(removed) + " sesi).\n🌐 IP: <code>" + _esc(ip) + "</code>\n🕐 " + _esc(_wib_now()) + "\n\nBukan kamu? Segera hubungi admin."), daemon=True).start()
            return jsonify({"status": "OK", "message": "Password berhasil diubah.", "reset_done": True, "kicked": removed})
        if purpose == 'reset':
            tok = secrets.token_urlsafe(24)
            _reset_tok[chat_id] = {'tok': tok, 'dev': dev, 'exp': now + 600}
            return jsonify({"status": "OK", "message": "Kode benar.", "reset_token": tok, "valid_for": 600})
        if purpose == 'reset_confirm':
            _acc_set(chat_id, pw_new)
            audit('PASSWORD_RESET', chat_id, ip)
            _reset_tok.pop(chat_id, None)
            _pw_ok.pop(chat_id + ':' + dev, None)
            removed = _kick_sessions(chat_id)
            threading.Thread(target=send_message_to_telegram, args=(chat_id, "🔑 <b>PASSWORD BERHASIL DIUBAH</b>\n\nPassword akunmu di APK sudah diganti dan semua perangkat dikeluarkan (" + str(removed) + " sesi).\n🌐 IP: <code>" + _esc(ip) + "</code>\n🕐 " + _esc(_wib_now()) + "\n\nBukan kamu? Segera hubungi admin."), daemon=True).start()
            return jsonify({"status": "OK", "message": "Password berhasil diubah.", "kicked": removed})
        # ---- login ----
        _pw_ok.pop(chat_id + ':' + dev, None)
        if is_user_banned(chat_id):
            return _auth_fail('BANNED', 'Akun kamu diblokir. Hubungi admin.', 403)
        with sessions_lock:
            rows = _sess_load()
            t_now = int(now)
            act = None
            for r in rows:
                if r['chat'] == chat_id and t_now - r['last'] < SESSION_TTL:
                    act = r
            locked = bool(act and not hmac.compare_digest(act['dev'], dev))
            if not locked:
                token = secrets.token_urlsafe(32)
                geo = _geo_cache.get(ip, (0, 'Tidak diketahui'))[1]
                keep = [r for r in rows if r['chat'] != chat_id and t_now - r['last'] < SESSION_TTL]
                keep.append({'chat': chat_id, 'th': _tok_hash(token), 'dev': dev, 'created': t_now, 'last': t_now,
                             'ip': _clean_field(ip, 45), 'country': _clean_field(geo, 60), 'ua': _clean_field(_short_ua(ua), 60)})
                _sess_save(keep)
        if locked:
            _notify_device_blocked(chat_id, ip, ua)
            return _auth_fail('DEVICE_LOCKED', _LOCK_MSG, 409, device=act['ua'])
        audit('LOGIN', chat_id, ip + ' ' + _short_ua(ua))
        threading.Thread(target=_notify_login_ok, args=(chat_id, ip, ua), daemon=True).start()
        chat = _tg_get_chat(chat_id)
        nama = _tg_name(chat)
        if chat:
            user_map_update(chat_id, chat.get('username'), nama, force=True)
        return jsonify({"status": "OK", "token": token, "chat_id": chat_id, "nama": nama, "account_name": _acc_load().get(chat_id, {}).get("name", "")})
    except Exception as e:
        print('[API] verify error: ' + str(e))
        _notify_admin_error('verify', e)
        return _auth_fail('SERVER', 'Terjadi kesalahan server, coba lagi.', 500)


@app.route('/api/auth/check', methods=['GET'])
@_user_auth
def api_auth_check():
    return jsonify({"status": "OK", "chat_id": g.session['chat'], "since": g.session['created']})


@app.route('/api/auth/logout', methods=['POST'])
def api_auth_logout():
    try:
        tok = request.headers.get('X-Session', '').strip()
        if tok:
            th = _tok_hash(tok)
            with sessions_lock:
                rows = _sess_load()
                keep = [r for r in rows if not hmac.compare_digest(r['th'], th)]
                if len(keep) != len(rows):
                    _sess_save(keep)
        return jsonify({"status": "OK"})
    except Exception as e:
        print('[API] logout error: ' + str(e))
        return _auth_fail('SERVER', 'Gagal logout.', 500)


def _get_json():

    """Body JSON aman: kalau kosong / bukan JSON / bukan object -> {} (bukan crash 500)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _esc(s):
    """Escape teks user sebelum masuk pesan Telegram parse_mode=HTML (cegah 'can't parse entities')."""
    return html.escape(str(s if s is not None else ''), quote=False)


def _clean_field(s, maxlen=200):
    """Bersihkan input user sebelum ditulis ke file berformat 'a|b|c' (pipa & newline merusak kolom)."""
    s = str(s if s is not None else '')
    for ch in ('|', '\r', '\n', '\t'):
        s = s.replace(ch, ' ' if ch != '|' else '/')
    return s.strip()[:maxlen]


def _rp(n):
    """12345 -> '12.345' (format Indonesia)."""
    try:
        return format(int(n), ',').replace(',', '.')
    except (ValueError, TypeError):
        return str(n)


@contextlib.contextmanager
def _safe_lock(name):
    """File lock lintas-proses; NAMA & FORMAT sama persis dengan _safe_lock di pakeltest.py
    sehingga bot & API saling mengunci file yang sama (stocks, custom_paket, dst)."""
    if fcntl is None:
        yield
        return
    lock_path = os.path.join(DATA_DIR, "." + name + ".lock")
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except Exception as _e:
        print("[API] ignored: " + str(_e))
    fd = open(lock_path, "w", encoding="utf-8")
    try:
        fcntl.flock(fd.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd.fileno(), fcntl.LOCK_UN)
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        try:
            fd.close()
        except Exception as _e:
            print("[API] ignored: " + str(_e))


def _write_atomic(path, text):
    """Tulis file secara atomik (tmp -> os.replace). Kalau proses mati di tengah, file lama tetap utuh."""
    tmp = path + ".tmp." + str(threading.get_ident())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError:
            pass
    os.replace(tmp, path)


def _order_resi_exists(resi):
    try:
        with open(F_ORDERS, "r", encoding="utf-8") as f:
            for line in f:
                p = line.split('|')
                if len(p) >= 7 and p[6].strip().upper() == resi:
                    return True
    except FileNotFoundError:
        pass
    return False


def _generate_resi():
    """Resi unik. Dulu random 5 digit tanpa cek -> bisa kembar (dan 'cek-resi' ambil order yang salah)."""
    for _ in range(50):
        resi = "PKL-MLBB-" + str(random.randint(10000, 99999))
        if not _order_resi_exists(resi):
            return resi
    return "PKL-MLBB-" + str(int(time.time()))[-7:]


def is_user_banned(chat_id):
    try:
        with open(F_BANNED, "r", encoding="utf-8") as f:
            return str(chat_id) in {ln.strip() for ln in f if ln.strip()}
    except FileNotFoundError:
        return False
    except Exception:
        return False


def _spawn_broadcast(user_ids, text, delay=0.06):
    """Kirim broadcast di background thread (jangan blokir request / thread Waitress)."""
    ids = list(user_ids)

    def _run():
        ok = 0
        for uid in ids:
            try:
                if send_message_to_telegram(uid, text):
                    ok += 1
            except Exception as _e:
                print("[API] ignored: " + str(_e))
            time.sleep(delay)
        print(f"[API] broadcast selesai: {ok}/{len(ids)}")

    threading.Thread(target=_run, daemon=True).start()


def _read_user_ids():
    ids = set()
    try:
        with open(F_USERS, "r", encoding="utf-8") as f:
            for ln in f:
                uid = ln.strip().split('|')[0].strip()
                if uid and not uid.startswith('-') and uid.lstrip('-').isdigit():
                    ids.add(uid)
    except FileNotFoundError:
        pass
    return ids


# Error handler JSON — frontend pakai safeJson(); kalau server balas HTML (413/404/500)
# customer cuma lihat "Endpoint belum tersedia" / "Response invalid" yang membingungkan.
@app.errorhandler(HTTPException)
def _handle_http_exc(e):
    if e.code == 413:
        return jsonify({"status": "ERROR", "message": "Ukuran file terlalu besar (maks 12 MB)"}), 413
    return jsonify({"status": "ERROR", "message": e.description or e.name}), e.code


@app.errorhandler(Exception)
def _handle_any_exc(e):
    print(f"[API] UNHANDLED {request.method} {request.path}: {e}")
    _notify_admin_error("500 " + request.path, e)
    import traceback
    traceback.print_exc()
    return jsonify({"status": "ERROR", "message": "Terjadi kesalahan server, coba lagi"}), 500

def _locked(lock):
    """Decorator: jalankan fungsi di dalam lock bersama."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **k):
            with lock:
                return fn(*a, **k)
        return wrapper
    return deco


_recent_uploads = {}   # resi -> timestamp (cegah bukti ganda akibat retry client)


def _bot_module():
    """Modul bot kalau sudah di-import oleh main.py (satu proses). None kalau API jalan sendiri."""
    return sys.modules.get('pakeltest')


def _write_stocks_dict(stocks):
    """Tulis stocks.txt atomik + file-lock (sama dengan yang dipakai bot)."""
    now_ts = int(time.time())
    text = "".join(f"{code}|{stok}|{now_ts}\n" for code, stok in stocks.items())
    with _safe_lock("stocks"):
        _write_atomic(F_STOCKS, text)


def _set_stock(kode, value):
    with stocks_lock:
        st = read_stocks()
        old = st.get(kode, 0)
        st[kode] = int(value)
        _write_stocks_dict(st)
        return old


def _adjust_stock(kode, delta):
    """Tambah/kurangi stok dengan aman (tidak pernah di bawah 0). Kalau kode belum ada di file,
    mulai dari stok default (dulu: stok TIDAK berkurang sama sekali kalau kode belum ada)."""
    with stocks_lock:
        st = read_stocks()
        cur = st.get(kode, DEFAULT_STOK.get(kode, 0))
        st[kode] = max(0, cur + int(delta))
        _write_stocks_dict(st)
        return st[kode]


# =====================================================================================
#  HELPER — BACA FILE
# =====================================================================================
def read_points(chat_id):
    try:
        with open(F_POINTS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) == 2 and parts[0] == str(chat_id):
                    return int(parts[1])
    except FileNotFoundError:
        pass
    return 0

def read_stocks():
    stocks = {}
    try:
        with open(F_STOCKS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 2:
                    try:
                        stocks[parts[0]] = int(parts[1])
                    except ValueError:
                        pass
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"[API] read_stocks error: {e}")
    return stocks

def get_stok(paket_kode):
    stocks = read_stocks()
    stok = stocks.get(paket_kode)
    if stok is None:
        return DEFAULT_STOK.get(paket_kode, 10)
    return stok

def read_flashsale():
    try:
        if not os.path.exists(F_FLASHSALE):
            return 0, 0
        with open(F_FLASHSALE, "r", encoding="utf-8") as f:
            line = f.read().strip()
        if not line:
            return 0, 0
        parts = line.split('|')
        if len(parts) != 2:
            return 0, 0
        diskon = int(parts[0])
        expired_ts = int(parts[1])
        now_ts = int(time.time())
        if now_ts >= expired_ts:
            return 0, 0
        return diskon, expired_ts - now_ts
    except Exception:
        return 0, 0

def read_vouchers():
    vouchers = {}
    try:
        with open(F_VOUCHERS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 4:
                    kode = parts[0]
                    try:
                        vouchers[kode] = {
                            'diskon': int(parts[1]),
                            'max': int(parts[2]),
                            'terpakai': int(parts[3]),
                            'expired': int(parts[4]) if len(parts) > 4 else 0,
                        }
                    except ValueError:
                        pass
    except FileNotFoundError:
        pass
    return vouchers

def get_user_tier(chat_id):
    total = count_user_success_orders(chat_id)
    if total >= 30:
        return "👑 Mythic VIP", 2.0, 15
    elif total >= 15:
        return "🥇 Gold", 1.5, 10
    elif total >= 5:
        return "🥈 Silver", 1.2, 5
    else:
        return "🥉 Bronze", 1.0, 0

def count_user_success_orders(chat_id):
    total = 0
    try:
        with open(F_ORDERS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 8 and parts[0] == str(chat_id) and parts[7].strip() == "BERHASIL":
                    total += 1
    except FileNotFoundError:
        pass
    return total

@_locked(coupons_lock)
def set_coupon_status_api(chat_id, status_baru):
    try:
        chat_id_str = str(chat_id)
        rows = []
        updated = False
        if os.path.exists(F_COUPONS):
            with open(F_COUPONS, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split('|')
                    if len(parts) == 2:
                        c_id, status = parts
                        if c_id == chat_id_str:
                            status = status_baru
                            updated = True
                        rows.append(f"{c_id}|{status}\n")
        if not updated:
            rows.append(f"{chat_id_str}|{status_baru}\n")
        _write_atomic(F_COUPONS, "".join(rows))
        print(f"[API] ✅ Coupon status {chat_id} → {status_baru}")
    except Exception as e:
        print(f"[API] set_coupon_status_api error: {e}")

@_locked(user_voucher_lock)
def consume_user_lucky_diskon_api(chat_id):
    try:
        if not os.path.exists(F_USER_VOUCHER):
            return
        with open(F_USER_VOUCHER, "r", encoding="utf-8") as f:
            rows = [ln.strip() for ln in f if ln.strip()]
        new_rows = []
        consumed = False
        for ln in rows:
            parts = ln.split('|')
            if len(parts) >= 2 and parts[0] == str(chat_id) and parts[1].startswith("DISKON"):
                consumed = True
                continue
            new_rows.append(ln)
        _write_atomic(F_USER_VOUCHER, "\n".join(new_rows) + ("\n" if new_rows else ""))
        print(f"[API] ✅ Lucky draw diskon {chat_id} consumed")
    except Exception as e:
        print(f"[API] consume_user_lucky_diskon_api error: {e}")

def get_coupon_status(chat_id):
    try:
        if not os.path.exists(F_COUPONS):
            return "AVAILABLE"
        with open(F_COUPONS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) == 2 and parts[0] == str(chat_id):
                    return parts[1]
    except FileNotFoundError:
        pass
    return "AVAILABLE"

def get_user_voucher_rupiah(chat_id):
    total = 0
    try:
        if not os.path.exists(F_USER_VOUCHER):
            return 0
        with open(F_USER_VOUCHER, "r", encoding="utf-8") as f:
            for ln in f:
                parts = ln.strip().split('|')
                if len(parts) >= 3 and parts[0] == str(chat_id):
                    if parts[1].startswith("VOUCHER_"):
                        try:
                            total += int(parts[2])
                        except ValueError:
                            pass
    except Exception as e:
        print(f"[API] get_user_voucher_rupiah error: {e}")
    return total

def get_user_lucky_diskon_persen(chat_id):
    total_persen = 0
    try:
        if not os.path.exists(F_USER_VOUCHER):
            return 0
        with open(F_USER_VOUCHER, "r", encoding="utf-8") as f:
            for ln in f:
                parts = ln.strip().split('|')
                if len(parts) >= 2 and parts[0] == str(chat_id):
                    if parts[1].startswith("DISKON"):
                        try:
                            persen = int(parts[1].replace("DISKON", ""))
                            total_persen += persen
                        except ValueError:
                            pass
    except Exception as e:
        print(f"[API] get_user_lucky_diskon_persen error: {e}")
    return total_persen

def get_user_voucher_list(chat_id):
    vouchers = []
    try:
        if not os.path.exists(F_USER_VOUCHER):
            return vouchers
        with open(F_USER_VOUCHER, "r", encoding="utf-8") as f:
            for ln in f:
                parts = ln.strip().split('|')
                if len(parts) >= 3 and parts[0] == str(chat_id):
                    if parts[1].startswith("VOUCHER_"):
                        kode = parts[1].replace("VOUCHER_", "")
                        try:
                            diskon = int(parts[2])
                        except ValueError:
                            diskon = 0
                        vouchers.append({"kode": kode, "diskon": diskon})
    except Exception as e:
        print(f"[API] get_user_voucher_list error: {e}")
    return vouchers

@_locked(user_voucher_lock)
def consume_user_voucher_api(chat_id):
    try:
        if not os.path.exists(F_USER_VOUCHER):
            return
        with open(F_USER_VOUCHER, "r", encoding="utf-8") as f:
            rows = [ln.strip() for ln in f if ln.strip()]
        new_rows = []
        consumed = False
        for ln in rows:
            parts = ln.split('|')
            if len(parts) >= 2 and parts[0] == str(chat_id) and parts[1].startswith("VOUCHER_"):
                consumed = True
                continue
            new_rows.append(ln)
        _write_atomic(F_USER_VOUCHER, "\n".join(new_rows) + ("\n" if new_rows else ""))
        print(f"[API] ✅ Voucher user {chat_id} consumed")
    except Exception as e:
        print(f"[API] consume_user_voucher_api error: {e}")

def user_has_voucher(chat_id, kode):
    kode_up = kode.upper().strip()
    try:
        if not os.path.exists(F_USER_VOUCHER):
            return False
        with open(F_USER_VOUCHER, "r", encoding="utf-8") as f:
            for ln in f:
                parts = ln.strip().split('|')
                if len(parts) >= 3 and parts[0] == str(chat_id):
                    if parts[1] == f"VOUCHER_{kode_up}":
                        return True
    except Exception as _e:
        print("[API] ignored: " + str(_e))
    return False

@_locked(user_voucher_lock)
def save_user_voucher(chat_id, kode, diskon):
    try:
        kode_up = kode.upper().strip()
        rows = []
        if os.path.exists(F_USER_VOUCHER):
            with open(F_USER_VOUCHER, "r", encoding="utf-8") as f:
                rows = [ln.strip() for ln in f if ln.strip()]
        for ln in rows:
            parts = ln.split('|')
            if len(parts) >= 2 and parts[0] == str(chat_id) and parts[1] == f"VOUCHER_{kode_up}":
                return
        rows.append(f"{chat_id}|VOUCHER_{kode_up}|{diskon}|{int(time.time())}")
        _write_atomic(F_USER_VOUCHER, "\n".join(rows) + "\n")
    except Exception as _e:
        print("[API] ignored: " + str(_e))

def get_order_by_resi(resi):
    try:
        with open(F_ORDERS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 8 and parts[6].strip().upper() == resi.upper():
                    return {
                        'chat_id': parts[0], 'tanggal': parts[1], 'hari': parts[2],
                        'jam': parts[3], 'paket': parts[4], 'harga': parts[5],
                        'resi': parts[6], 'status': parts[7],
                        'ts': int(parts[8]) if len(parts) > 8 and parts[8].strip().isdigit() else 0,
                        'metode': parts[9] if len(parts) > 9 else "TRANSFER"
                    }
    except FileNotFoundError:
        pass
    return None

def _read_seen_resi(chat_id):
    seen = set()
    try:
        with open(F_ORDER_SEEN, "r", encoding="utf-8") as f:
            for ln in f:
                p = ln.strip().split('|')
                if len(p) >= 2 and p[0] == str(chat_id):
                    seen.add(p[1].strip().upper())
    except FileNotFoundError:
        pass
    return seen


def get_user_orders_list(chat_id, limit=15):
    orders = []
    seen = _read_seen_resi(chat_id)
    try:
        with open(F_ORDERS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 8 and parts[0] == str(chat_id):
                    orders.append({
                        'tanggal': parts[1], 'hari': parts[2], 'jam': parts[3],
                        'paket': parts[4], 'harga': parts[5], 'resi': parts[6],
                        'status': parts[7],
                        'metode': parts[9] if len(parts) > 9 else "TRANSFER",
                        'ts': int(parts[8]) if len(parts) > 8 and parts[8].strip().isdigit() else 0,
                        'notif_seen': parts[6].strip().upper() in seen,
                    })
    except FileNotFoundError:
        pass
    return orders[-limit:]

def get_leaderboard(limit=10, viewer_id=None):
    stats = {}
    try:
        with open(F_ORDERS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 8 and parts[7].strip() == "BERHASIL":
                    cid = parts[0]
                    harga = parts[5]
                    pay = parts[9] if len(parts) > 9 else "TRANSFER"
                    nilai = 0 if pay == "POIN" else int(''.join(ch for ch in harga if ch.isdigit()) or 0)
                    if cid not in stats:
                        stats[cid] = {'total_order': 0, 'total_belanja': 0}
                    stats[cid]['total_order'] += 1
                    stats[cid]['total_belanja'] += nilai
    except FileNotFoundError:
        pass
    sorted_stats = sorted(stats.items(), key=lambda x: x[1]['total_order'], reverse=True)[:limit]
    result = []
    for cid, st in sorted_stats:
        if len(cid) > 4:
            masked = f"User***{cid[-4:]}"
        else:
            masked = "User***"
        result.append({
            'is_me': bool(viewer_id) and cid == str(viewer_id),
            'chat_id_masked': masked,
            'total_order': st['total_order'],
            'total_belanja': st['total_belanja']
        })
    return result

def get_referral_stats(chat_id):
    total, bonus_cair = 0, 0
    try:
        with open(F_REFERRALS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) == 4 and parts[0] == str(chat_id):
                    total += 1
                    if parts[3] == "SUDAH_BONUS":
                        bonus_cair += 1
    except FileNotFoundError:
        pass
    return total, bonus_cair

@_locked(referrals_lock)
def register_referral(referrer_id, referred_id):
    referrer_id, referred_id = str(referrer_id), str(referred_id)
    if referrer_id == referred_id:
        return False
    # Referral hanya untuk user BARU (belum pernah order) — cegah klaim bonus palsu untuk akun lama
    if get_user_orders_list(referred_id, limit=1):
        return False
    try:
        with open(F_REFERRALS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 2 and parts[1] == referred_id:
                    return False
    except FileNotFoundError:
        pass
    try:
        now = int(datetime.now(WIB).timestamp())
        with open(F_REFERRALS, "a", encoding="utf-8") as f:
            f.write(f"{referrer_id}|{referred_id}|{now}|BELUM_BONUS\n")
        return True
    except Exception as e:
        print(f"[API] register_referral error: {e}")
        return False

def get_last_spin_time(chat_id):
    last_time = 0
    try:
        with open(F_SPINLOG, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 2 and parts[0] == str(chat_id):
                    try:
                        t = int(parts[1])
                        if t > last_time:
                            last_time = t
                    except ValueError:
                        pass
    except FileNotFoundError:
        pass
    return last_time


def can_spin_now(chat_id):
    last = get_last_spin_time(chat_id)
    return (time.time() - last) >= (LUCKY_DRAW_COOLDOWN_JAM * 3600)

def save_spin(chat_id, device='-'):
    try:
        with open(F_SPINLOG, "a", encoding="utf-8") as f:
            f.write(f"{chat_id}|{int(time.time())}|{device}\n")
    except Exception as e:
        print(f"[API] save_spin error: {e}")

def roll_lucky_draw():
    pilihan = random.choices(LUCKY_DRAW_HADIAH, weights=[h[3] for h in LUCKY_DRAW_HADIAH], k=1)[0]
    return pilihan

@_locked(points_lock)
def add_user_points(chat_id, amount, alasan="Bonus"):
    try:
        current = read_points(chat_id)
        new_total = current + amount
        rows = []
        updated = False
        chat_id_str = str(chat_id)
        try:
            with open(F_POINTS, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split('|')
                    if len(parts) == 2:
                        c_id, pts = parts
                        if c_id == chat_id_str:
                            pts = str(new_total)
                            updated = True
                        rows.append(f"{c_id}|{pts}\n")
        except FileNotFoundError:
            pass
        if not updated:
            rows.append(f"{chat_id_str}|{new_total}\n")
        _write_atomic(F_POINTS, "".join(rows))
        try:
            now = datetime.now(WIB).strftime('%d-%m-%Y %H:%M:%S')
            with open(F_POINTLOG, "a", encoding="utf-8") as f:
                f.write(f"{chat_id}|{now}|{amount:+d}|{alasan}\n")
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        return new_total
    except Exception as e:
        print(f"[API] add_user_points error: {e}")
        return None

# =====================================================================================
#  HELPER BARU v7 — CUSTOM PAKET + BLACKLIST
# =====================================================================================
def read_custom_paket_api():
    paket = {}
    try:
        if not os.path.exists(F_CUSTOM_PAKET):
            return paket
        with open(F_CUSTOM_PAKET, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 7:
                    kode = parts[0]
                    try:
                        paket[kode] = {
                            'nama': parts[1],
                            'harga': int(parts[2]),
                            'poin': int(parts[3]),
                            'deskripsi': parts[4],
                            'kategori': parts[5],
                            'stok_default': int(parts[6]),
                        }
                    except ValueError:
                        pass
    except Exception as e:
        print(f"[API] read_custom_paket_api error: {e}")
    return paket

def read_blacklist_api():
    bl = set()
    try:
        if not os.path.exists(F_BLACKLIST):
            return bl
        with open(F_BLACKLIST, "r", encoding="utf-8") as f:
            for line in f:
                kode = line.strip()
                if kode:
                    bl.add(kode)
    except Exception as e:
        print(f"[API] read_blacklist_api error: {e}")
    return bl



def _get_all_paket_for_fake_api():
    """Ambil semua paket (default + custom + override) buat fake testimoni."""
    paket_list = []
    try:
        for kode, data in MASTER_PAKET.items():
            try:
                nama, harga, harga_str, poin, deskripsi = data
                paket_list.append((nama, harga_str, str(poin) + " Poin"))
            except Exception:
                continue
        try:
            custom = read_custom_paket_api()
            for kode, p in custom.items():
                try:
                    harga_str = "Rp " + format(p['harga'], ",").replace(",", ".")
                    paket_list.append((p['nama'], harga_str, str(p['poin']) + " Poin"))
                except Exception:
                    continue
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        try:
            ov = read_paket_override_api()
            for kode, vals in ov.items():
                for i, item in enumerate(paket_list):
                    nm = item[0]
                    if kode in MASTER_PAKET and MASTER_PAKET[kode][0] == nm:
                        new_hs = "Rp " + format(vals['harga'], ",").replace(",", ".")
                        paket_list[i] = (nm, new_hs, str(vals['poin']) + " Poin")
                        break
        except Exception as _e:
            print("[API] ignored: " + str(_e))
    except Exception as e:
        print("[API] _get_all_paket_for_fake_api error: " + str(e))
    return paket_list if paket_list else [
        ("Sultan One Hit 100% (30 Hari)", "Rp 150.000", "55 Poin")
    ]


def _api_write_testimoni_real(chat_id, paket, harga, metode):
    try:
        cid=str(chat_id)
        masked="User***"+cid[-4:] if len(cid)>4 else "User***"
        ts=int(time.time())
        line=cid+"|"+masked+"|"+str(paket).replace("|","/")+"|"+str(harga).replace("|","/")+"|"+str(ts)+"|"+str(metode).replace("|","/")+chr(10)
        with _safe_lock("testimoni"):
            with open(F_TESTIMONI,"a", encoding="utf-8") as f: f.write(line)
    except Exception as e: print("[API] testi err: "+str(e))

def _api_set_coupon_status(chat_id, status_baru):
    set_coupon_status_api(chat_id, status_baru)

def _api_write_inbox(chat_id, tipe, title, body):
    try:
        t = str(title).replace("|", "/").replace("\n", " ")[:80]
        b = str(body).replace("|", "/").replace("\n", " ")[:300]
        with _safe_lock("inbox"):
            with open(F_INBOX, "a", encoding="utf-8") as f:
                f.write(str(chat_id) + "|" + str(tipe) + "|" + t + "|" + b + "|" + str(int(time.time())) + "\n")
    except Exception as e:
        print("[API] inbox err: " + str(e))


def _api_get_tier_multiplier(chat_id):
    tot=count_user_success_orders(chat_id)
    if tot>=30: return 2.0
    if tot>=15: return 1.5
    if tot>=5: return 1.2
    return 1.0

def _api_add_points(chat_id, amount, alasan):
    # Dulu: duplikat add_user_points TANPA lock dan log jadi "+-5". Sekarang delegasi.
    add_user_points(chat_id, amount, alasan)

def _api_reduce_stock_by_name(nama_paket, jumlah):
    try:
        allp = get_all_paket_combined_api()
        kode = None
        for k, v in allp.items():
            if v["nama"] == nama_paket:
                kode = k
                break
        if not kode:
            return
        _adjust_stock(kode, -jumlah)
    except Exception as e:
        print("[API] stok err: " + str(e))


def read_paket_override_api():
    ov = {}
    try:
        if not os.path.exists(F_PAKET_OVERRIDE):
            return ov
        with open(F_PAKET_OVERRIDE, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) == 3:
                    try:
                        ov[parts[0]] = {'harga': int(parts[1]), 'poin': int(parts[2])}
                    except ValueError:
                        pass
    except Exception as e:
        print("[API] read_paket_override_api error: " + str(e))
    return ov


def get_all_paket_combined_api():
    """Gabung default + custom, minus blacklist. Apply override harga/poin."""
    bl = read_blacklist_api()
    ov = read_paket_override_api()
    hasil = {}
    for kode, data in MASTER_PAKET.items():
        if kode in bl:
            continue
        nama, harga, harga_str, poin, deskripsi = data
        if kode in ov:
            harga = ov[kode]['harga']
            poin = ov[kode]['poin']
            harga_str = "Rp " + format(harga, ",").replace(",", ".")
        hasil[kode] = {
            'nama': nama, 'harga': harga, 'harga_str': harga_str,
            'poin': poin, 'deskripsi': deskripsi,
            'kategori': KATEGORI_MAP.get(kode, 'all'),
            'is_custom': False,
        }
    custom = read_custom_paket_api()
    for kode, p in custom.items():
        if kode in bl:
            continue
        harga = p['harga']
        poin = p['poin']
        if kode in ov:
            harga = ov[kode]['harga']
            poin = ov[kode]['poin']
        harga_str = "Rp " + format(harga, ",").replace(",", ".")
        hasil[kode] = {
            'nama': p['nama'], 'harga': harga, 'harga_str': harga_str,
            'poin': poin, 'deskripsi': p['deskripsi'],
            'kategori': p['kategori'],
            'is_custom': True,
        }
    return hasil

# =====================================================================================
#  AUTO-CREATE FILES & FOLDER
# =====================================================================================
def ensure_stocks_file():
    """Pastikan stocks.txt ada & lengkap.
    FIX: dulu paket dengan stok 0 (HABIS) di-reset otomatis ke stok default setiap kali server restart
    ATAU setiap ada yang buka '/', sehingga 'Stok habis' tidak pernah bertahan dan customer bisa order
    paket yang sebenarnya sudah habis. Sekarang hanya paket yang BELUM ADA di file yang diisi default."""
    try:
        print(f"[API] DATA_DIR = {DATA_DIR}")
        print(f"[API] F_STOCKS = {F_STOCKS}")

        if DATA_DIR and DATA_DIR != '.':
            try:
                os.makedirs(DATA_DIR, exist_ok=True)
                print(f"[API] ✅ Folder {DATA_DIR} ready")
            except Exception as e:
                print(f"[API] ⚠️ Cannot create {DATA_DIR}: {e}")

        with stocks_lock:
            existing = read_stocks()
            changed = False
            for code, default_val in DEFAULT_STOK.items():
                if code not in existing:
                    existing[code] = default_val
                    changed = True
            custom = read_custom_paket_api()
            for code, p in custom.items():
                if code not in existing:
                    existing[code] = p.get('stok_default', 50)
                    changed = True

            if changed or not os.path.exists(F_STOCKS):
                _write_stocks_dict(existing)
                print(f"[API] ✅ WROTE stocks.txt at {F_STOCKS}")
            else:
                print(f"[API] ✅ stocks.txt OK ({len(existing)} paket)")
    except Exception as e:
        print(f"[API] ❌ Failed ensure_stocks_file: {e}")
        import traceback
        traceback.print_exc()

def ensure_proofs_folder():
    try:
        os.makedirs(F_PROOFS, exist_ok=True)
        return True
    except Exception as e:
        print(f"[API] ⚠️ Cannot create proofs folder: {e}")
        return False

# =====================================================================================
#  TELEGRAM SEND
# =====================================================================================
def send_photo_to_telegram(filepath, caption, reply_markup=None, chat_id=GROUP_PAY_ID, thread_id=GROUP_PAY_TOPIC_ID):
    try:
        if not TELEGRAM_TOKEN:
            print("[API] ❌ TELEGRAM_TOKEN kosong!")
            return False, "Token bot tidak tersedia"
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto"
        data = {'chat_id': chat_id, 'caption': caption, 'parse_mode': 'HTML'}
        if thread_id:
            data['message_thread_id'] = thread_id
        if reply_markup:
            data['reply_markup'] = json.dumps(reply_markup)
        with open(filepath, 'rb') as f:
            files = {'photo': f}
            r = req.post(url, files=files, data=data, timeout=30)
        if r.status_code == 200:
            print(f"[API] ✅ Photo sent to Telegram")
            return True, r.json()
        else:
            print(f"[API] ❌ Telegram error: {r.status_code} {r.text}")
            return False, r.text
    except Exception as e:
        print(f"[API] ❌ send_photo error: {e}")
        return False, str(e)

def send_message_to_telegram(chat_id, text):
    """Kirim pesan HTML. FIX: kalau Telegram menolak karena HTML tidak valid (mis. nama user ada '<')
    kirim ulang sebagai teks biasa; kalau kena rate-limit (429) tunggu sebentar lalu coba sekali lagi.
    Dulu pesan seperti itu hilang begitu saja (admin/customer tidak pernah menerima notifikasi)."""
    try:
        if not TELEGRAM_TOKEN:
            return False
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        r = req.post(url, data={'chat_id': chat_id, 'text': text, 'parse_mode': 'HTML'}, timeout=10)
        if r.status_code == 429:
            try:
                wait = int(r.json().get('parameters', {}).get('retry_after', 2))
            except Exception:
                wait = 2
            time.sleep(min(max(wait, 1), 10))
            r = req.post(url, data={'chat_id': chat_id, 'text': text, 'parse_mode': 'HTML'}, timeout=10)
        if r.status_code == 400 and 'parse' in r.text.lower():
            plain = re.sub(r'<[^>]+>', '', text)
            r = req.post(url, data={'chat_id': chat_id, 'text': plain}, timeout=10)
        return r.status_code == 200
    except Exception as e:
        print(f"[API] send_message error: {e}")
        return False

# =====================================================================================
#  API ENDPOINTS
# =====================================================================================
def send_message_with_buttons_to_telegram(chat_id, text, reply_markup=None, thread_id=None):
    try:
        if not TELEGRAM_TOKEN:
            return False
        url = "https://api.telegram.org/bot" + TELEGRAM_TOKEN + "/sendMessage"
        data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
        if thread_id:
            data["message_thread_id"] = thread_id
        if reply_markup:
            data["reply_markup"] = json.dumps(reply_markup)
        r = req.post(url, data=data, timeout=15)
        if r.status_code == 200:
            print("[API] Message+buttons sent to " + str(chat_id))
            return True
        else:
            print("[API] Telegram error: " + str(r.status_code) + " " + r.text[:200])
            return False
    except Exception as e:
        print("[API] send_message_with_buttons error: " + str(e))
        return False


@app.route('/', methods=['GET'])
def home():
    # health-check ringan (dulu memanggil ensure_stocks_file tiap hit)
    return jsonify({
        "status": "OK",
        "message": "Pakel MlbbStore APK API",
        "version": "7.0",
        "time": datetime.now(WIB).strftime('%d-%m-%Y %H:%M:%S WIB')
    })

@app.route('/api/paket', methods=['GET'])
def get_paket():
    flashsale_diskon, flashsale_sisa = read_flashsale()
    paket_list = []
    all_paket = get_all_paket_combined_api()

    for kode, data in all_paket.items():
        stok = get_stok(kode)
        harga_final = data['harga']
        if flashsale_diskon > 0:
            harga_final = int(harga_final * (100 - flashsale_diskon) / 100)
        paket_list.append({
            "kode": kode,
            "nama": data['nama'],
            "harga": data['harga'],
            "harga_str": data['harga_str'],
            "harga_final": harga_final,
            "harga_final_str": f"Rp {harga_final:,}".replace(",", "."),
            "poin": data['poin'],
            "stok": stok,
            "deskripsi": data['deskripsi'],
            "kategori": data['kategori'],
            "is_custom": data['is_custom'],
            "flashsale": flashsale_diskon > 0,
            "flashsale_diskon": flashsale_diskon
        })
    _enrich_paket_list(paket_list)
    return jsonify({"status": "OK", "paket": paket_list,
                    "flashsale_diskon": flashsale_diskon,
                    "flashsale_sisa": flashsale_sisa})

@app.route('/api/order', methods=['POST'])
@_user_auth
def create_order():
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        paket_kode = data.get('paket_kode')
        payment_method = str(data.get('payment_method') or 'TRANSFER').strip().upper()
        if payment_method not in VALID_PAYMENT_METHODS:
            payment_method = 'TRANSFER'
        _blocked = _pay_blocked(payment_method)
        if _blocked:
            return jsonify({"status": "ERROR", "code": "PAY_DOWN", "message": pay_down_msg(_blocked)}), 503

        if not chat_id or not chat_id.isdigit():
            return jsonify({"status": "ERROR", "message": "Chat ID tidak valid"}), 400
        if len(chat_id) < 8 or len(chat_id) > 15:
            return jsonify({"status": "ERROR", "message": "Chat ID harus 8-15 digit"}), 400
        if len(set(chat_id)) < 4:
            return jsonify({"status": "ERROR", "message": "Chat ID terdeteksi palsu"}), 400
        if chat_id in ['12345678', '123456789', '1234567890', '11111111', '00000000']:
            return jsonify({"status": "ERROR", "message": "Chat ID terdeteksi palsu"}), 400

        if is_user_banned(chat_id):
            return jsonify({"status": "ERROR", "message": "Akun kamu diblokir. Hubungi admin."}), 403
        if not _user_registered(chat_id):
            return jsonify({"status": "ERROR", "message": "Start bot @Pakel_Mlbb_Store_bot dulu sebelum order."}), 403
        _su = suspended_until(chat_id)
        if _su:
            return jsonify({"status": "ERROR", "message": "Akun disuspend sampai " + _wib_fmt(_su) + " karena pelanggaran."}), 403

        all_paket = get_all_paket_combined_api()
        if not isinstance(paket_kode, str) or paket_kode not in all_paket:
            return jsonify({"status": "ERROR", "message": "Paket tidak ditemukan"}), 400

        paket_data = all_paket[paket_kode]
        nama = paket_data['nama']
        harga = paket_data['harga']
        poin = paket_data['poin']

        stok = get_stok(paket_kode)
        if stok <= 0:
            return jsonify({"status": "ERROR", "message": "Stok habis"}), 400

        with orders_lock:
            try:
                with open(F_ORDERS, "r", encoding="utf-8") as f:
                    for line in f:
                        parts = line.strip().split('|')
                        if len(parts) >= 8 and parts[0] == chat_id and parts[7].strip() == "PENDING":
                            return jsonify({
                                "status": "ERROR",
                                "message": "Kamu masih punya pesanan PENDING (Resi: " + parts[6] + "). Selesaikan atau batalkan dulu!"
                            }), 400
            except FileNotFoundError:
                pass

            if payment_method == "POIN":
                poin_dibutuhkan = poin
                saldo_poin = read_points(chat_id)
                if saldo_poin < poin_dibutuhkan:
                    return jsonify({
                        "status": "ERROR",
                        "message": "Poin tidak cukup! Butuh " + str(poin_dibutuhkan) + " poin, saldo kamu " + str(saldo_poin) + " poin."
                    }), 400

                # FIX P2: JANGAN potong poin sekarang, tunggu admin ACC

                resi = _generate_resi()
                now = datetime.now(WIB)
                tanggal = now.strftime('%d-%m-%Y')
                hari_map = {'Mon':'Senin','Tue':'Selasa','Wed':'Rabu','Thu':'Kamis','Fri':'Jumat','Sat':'Sabtu','Sun':'Minggu'}
                hari = hari_map.get(now.strftime('%a'), now.strftime('%a'))
                jam = now.strftime('%H:%M:%S WIB')
                ts = int(now.timestamp())

                order_line = (str(chat_id) + "|" + tanggal + "|" + hari + "|" + jam + "|" + nama + "|" +
                              str(poin_dibutuhkan) + " POIN|" + resi + "|PENDING|" + str(ts) +
                              "|POIN|" + str(poin_dibutuhkan) + "|0\n")
                with open(F_ORDERS, "a", encoding="utf-8") as f:
                    f.write(order_line)

                try:
                    import threading as _th
                    _notif_text = (
                        "\U0001F1F5\U0001F1F7 <b>ORDER PAKAI POIN (PENDING)!</b>\n\n"
                        "Chat ID: <code>" + str(chat_id) + "</code>\n"
                        "Paket: <b>" + _esc(nama) + "</b>\n"
                        "Poin Dibutuhkan: <b>" + str(poin_dibutuhkan) + "</b>\n"
                        "Saldo User: " + str(saldo_poin) + " poin\n"
                        "Resi: <code>" + resi + "</code>\n"
                        "Waktu: " + hari + ", " + tanggal + " " + jam + "\n\n"
                        "<i>ACC untuk potong poin & aktifkan order.</i>"
                    )
                    # Notif ke admin personal
                    _th.Thread(
                        target=send_message_to_telegram,
                        args=(ADMIN_TELEGRAM_ID, _notif_text),
                        daemon=True
                    ).start()
                    # FIX P2-B: Notif ke grup @Paysukses topik 5 dengan tombol ACC/TOLAK
                    _grp_text = (
                        "\U0001F1F5\U0001F1F7 <b>ORDER PAKAI POIN (PENDING)!</b>\n\n"
                        "\U0001F464 User: <code>" + str(chat_id) + "</code>\n"
                        "\U0001F4E6 Paket: <b>" + _esc(nama) + "</b>\n"
                        "\U0001F1F5 Poin Dibutuhkan: <b>" + str(poin_dibutuhkan) + " Poin</b>\n"
                        "\U0001F4B0 Saldo User: " + str(saldo_poin) + " poin\n"
                        "\U0001F511 Resi: <code>" + resi + "</code>\n"
                        "\U0001F4C5 " + hari + ", " + tanggal + " " + jam + "\n\n"
                        "<i>Cek saldo user, lalu ACC atau TOLAK.</i>"
                    )
                    _grp_buttons = {
                        "inline_keyboard": [[
                            {"text": "\u2705 ACC", "callback_data": "apoin|" + resi},
                            {"text": "\u274C TOLAK", "callback_data": "tpoin|" + resi}
                        ]]
                    }
                    _th.Thread(
                        target=send_message_with_buttons_to_telegram,
                        args=(GROUP_PAY_ID, _grp_text, _grp_buttons, GROUP_PAY_TOPIC_ID),
                        daemon=True
                    ).start()
                except Exception as e:
                    print(f"[API] notif admin poin error: {e}")

                return jsonify({
                    "status": "OK",
                    "message": "Order pakai poin dibuat! Menunggu ACC admin.",
                    "resi": resi,
                    "harga_final": poin_dibutuhkan,
                    "harga_final_str": str(poin_dibutuhkan) + " Poin",
                    "paket": nama,
                    "saldo_poin_sisa": saldo_poin,
                    "waktu": hari + ", " + tanggal + " " + jam,
                    "payment_method": "POIN",
                    "pending": True
                })

            harga_final = harga
            diskon_detail = []

            flashsale_diskon, _ = read_flashsale()
            if flashsale_diskon > 0:
                harga_final = int(harga_final * (100 - flashsale_diskon) / 100)
                diskon_detail.append("FlashSale -" + str(flashsale_diskon) + "%")

            tier_label, multiplier, diskon_tier = get_user_tier(chat_id)
            if diskon_tier > 0 and flashsale_diskon <= 0:
                harga_final = int(harga_final * (100 - diskon_tier) / 100)
                diskon_detail.append("Tier -" + str(diskon_tier) + "%")

            if get_coupon_status(chat_id) == "AVAILABLE" and flashsale_diskon <= 0:
                harga_final -= 10000
                diskon_detail.append("KuponNewUser -Rp10.000")

            lucky_persen = get_user_lucky_diskon_persen(chat_id)
            if lucky_persen > 0:
                harga_final = int(harga_final * (100 - lucky_persen) / 100)
                diskon_detail.append("LuckyDraw -" + str(lucky_persen) + "%")

            voucher_rupiah = get_user_voucher_rupiah(chat_id)
            if voucher_rupiah > 0:
                harga_final -= voucher_rupiah
                diskon_detail.append("Voucher -Rp" + _rp(voucher_rupiah))

            harga_final = max(0, harga_final)
            kode_unik = 0
            if harga_final > 0:
                kode_unik = _pick_unique_code()
                harga_final += kode_unik
                diskon_detail.append("KodeUnik +Rp" + str(kode_unik))
            print("[API] Order " + str(chat_id) + " - diskon: " + (", ".join(diskon_detail) if diskon_detail else "NONE"))

            resi = _generate_resi()
            audit('ORDER', chat_id, resi + ' ' + paket_kode + ' ' + payment_method)
            now = datetime.now(WIB)
            tanggal = now.strftime('%d-%m-%Y')
            hari_map = {'Mon':'Senin','Tue':'Selasa','Wed':'Rabu','Thu':'Kamis','Fri':'Jumat','Sat':'Sabtu','Sun':'Minggu'}
            hari = hari_map.get(now.strftime('%a'), now.strftime('%a'))
            jam = now.strftime('%H:%M:%S WIB')
            ts = int(now.timestamp())

            order_line = (str(chat_id) + "|" + tanggal + "|" + hari + "|" + jam + "|" + nama + "|Rp " +
                          _rp(harga_final) + "|" + resi + "|PENDING|" + str(ts) + "|" +
                          payment_method + "|0|0\n")
            with open(F_ORDERS, "a", encoding="utf-8") as f:
                f.write(order_line)

            if get_coupon_status(chat_id) == "AVAILABLE":
                set_coupon_status_api(chat_id, "PENDING")
                print("[API] Kupon new user " + str(chat_id) + " -> PENDING")
            if voucher_rupiah > 0:
                consume_user_voucher_api(chat_id)
                print("[API] Voucher rupiah " + str(chat_id) + " consumed")
            if lucky_persen > 0:
                consume_user_lucky_diskon_api(chat_id)
                print("[API] Lucky draw diskon " + str(chat_id) + " consumed")

            return jsonify({
                "status": "OK", "message": "Order berhasil dibuat",
                "resi": resi, "harga_final": harga_final,
                "harga_final_str": "Rp " + _rp(harga_final), "paket": nama,
                "voucher_diskon": voucher_rupiah,
                "kode_unik": kode_unik,
                "waktu": hari + ", " + tanggal + " " + jam,
                "payment_method": payment_method
            })
    except Exception as e:
        print(f"[API] create_order error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/upload-bukti', methods=['POST'])
@_user_auth
def upload_bukti():
    try:
        chat_id = str(request.form.get('chat_id', '')).strip()
        resi = str(request.form.get('resi', '')).strip().upper()
        nama_user = _clean_field(request.form.get('nama_user', 'Pembeli APK'), 60) or 'Pembeli APK'

        if not chat_id or chat_id.lower() == 'null' or not resi:
            return jsonify({"status": "ERROR", "message": "Chat ID & Resi wajib diisi"}), 400
        if 'foto' not in request.files:
            return jsonify({"status": "ERROR", "message": "File foto tidak ditemukan"}), 400

        foto = request.files['foto']
        if not foto or not foto.filename:
            return jsonify({"status": "ERROR", "message": "File kosong"}), 400

        order = get_order_by_resi(resi)
        if not order:
            return jsonify({"status": "ERROR", "message": "Resi tidak ditemukan"}), 404
        # FIX: dulu siapa pun bisa kirim bukti atas nama resi orang lain
        if order['chat_id'] != chat_id:
            return jsonify({"status": "ERROR", "message": "Resi bukan milik Anda"}), 403
        if order['status'] != 'PENDING':
            return jsonify({"status": "ERROR", "message": f"Order sudah diproses ({order['status']})"}), 400

        # FIX: retry otomatis di HP (timeout/jaringan) bikin bukti ganda + tombol ACC ganda di grup admin.
        now_t = time.time()
        for k in [k for k, v in _recent_uploads.items() if now_t - v > 300]:
            _recent_uploads.pop(k, None)
        if resi in _recent_uploads and now_t - _recent_uploads[resi] < 90:
            return jsonify({"status": "OK", "message": "Bukti sudah terkirim! Menunggu ACC admin.", "resi": resi})

        ensure_proofs_folder()
        ext = os.path.splitext(foto.filename)[1].lower()
        if ext not in ['.jpg', '.jpeg', '.png', '.webp']:
            ext = '.jpg'
        safe_resi = re.sub(r'[^A-Z0-9\-]', '_', resi)
        safe_chat = re.sub(r'[^0-9]', '', chat_id)
        filename = f"{safe_resi}_{safe_chat}_{int(time.time())}{ext}"
        filepath = os.path.join(F_PROOFS, filename)
        foto.save(filepath)
        print(f"[API] 📸 Bukti saved: {filepath}")
        try:
            with open(filepath, 'rb') as _pf:
                _ph = hashlib.sha256(_pf.read()).hexdigest()
            if _proof_dup(_ph, resi, chat_id):
                os.remove(filepath)
                _lvl = strike_user(chat_id, 'bukti transfer duplikat')
                return jsonify({"status": "ERROR", "code": "PROOF_DUP", "message": "Foto bukti ini sudah pernah dipakai pada pesanan lain. Peringatan ke-" + str(_lvl) + "."}), 400
        except OSError as _e:
            print('[API] hash bukti gagal: ' + str(_e))

        caption = (
            f"🚨 <b>BUKTI TRANSFER MASUK (VIA APK)!</b>\n\n"
            f"👤 User: <b>{_esc(nama_user)}</b>\n"
            f"🆔 Chat ID: <code>{_esc(chat_id)}</code>\n"
            f"🔑 Resi: <code>{_esc(resi)}</code>\n"
            f"📦 Paket: <b>{_esc(order['paket'])}</b>\n"
            f"💰 Harga: <b>{_esc(order['harga'])}</b>\n"
            f"⏱️ {datetime.now(WIB).strftime('%d-%m-%Y %H:%M:%S WIB')}\n\n"
            f"👇 Cek mutasi, klik ACC atau TOLAK!"
        )
        reply_markup = {
            "inline_keyboard": [[
                {"text": "✅ ACC", "callback_data": f"acc|{chat_id}|{resi}"},
                {"text": "❌ TOLAK", "callback_data": f"tolak|{chat_id}|{resi}"}
            ]]
        }
        ok, info = send_photo_to_telegram(filepath, caption, reply_markup)
        if not ok:
            print(f"[API] upload_bukti gagal kirim ke admin: {info}")
            return jsonify({"status": "ERROR", "message": "Gagal meneruskan bukti ke admin. Coba lagi sebentar lagi."}), 502

        _recent_uploads[resi] = now_t
        try:
            _chat_order_card(chat_id, resi)
        except Exception as e:
            print('[API] kartu order chat gagal: ' + str(e))
        return jsonify({
            "status": "OK",
            "message": "Bukti berhasil dikirim! Menunggu ACC admin.",
            "resi": resi
        })
    except HTTPException:
        raise   # biar 413 dll tetap berformat JSON lewat error handler (jangan jadi 500)
    except Exception as e:
        print(f"[API] upload_bukti error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"status": "ERROR", "message": "Gagal upload bukti, coba lagi"}), 500

@app.route('/api/cek-resi', methods=['GET'])
@_user_auth
def cek_resi():
    resi = request.args.get('resi', '').strip().upper()
    if not resi:
        return jsonify({"status": "ERROR", "message": "Resi tidak boleh kosong"}), 400
    order = get_order_by_resi(resi)
    if order and order['chat_id'] != g.session['chat']:
        order = None
    if order:
        return jsonify({"status": "OK", "order": order})
    return jsonify({"status": "ERROR", "message": "Resi tidak ditemukan"}), 404

@app.route('/api/cek-pending', methods=['GET'])
@_user_auth
def cek_pending():
    chat_id = request.args.get('chat_id', '').strip()
    if not chat_id:
        return jsonify({"status": "ERROR", "message": "Chat ID wajib diisi"}), 400
    pending = []
    try:
        with open(F_ORDERS, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) >= 8 and parts[0] == str(chat_id) and parts[7].strip() == "PENDING":
                    pending.append({
                        'resi': parts[6], 'paket': parts[4], 'harga': parts[5],
                        'tanggal': parts[1], 'jam': parts[3]
                    })
    except FileNotFoundError:
        pass
    return jsonify({"status": "OK", "pending": pending, "count": len(pending)})

@app.route('/api/cancel-order', methods=['POST'])
@_user_auth
def cancel_order():
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        resi = str(data.get('resi', '')).strip().upper()
        if not chat_id or not resi:
            return jsonify({"status": "ERROR", "message": "Chat ID & Resi wajib diisi"}), 400

        # FIX: baca-ubah-tulis orders.txt dulu TANPA lock -> order baru yang masuk bersamaan bisa HILANG
        with orders_lock:
            rows = []
            found = False
            err = None
            try:
                with open(F_ORDERS, "r", encoding="utf-8") as f:
                    for line in f:
                        raw = line if line.endswith("\n") else line + "\n"
                        parts = line.strip().split('|')
                        if len(parts) >= 8 and parts[6].strip().upper() == resi:
                            found = True
                            if parts[0] != chat_id:
                                err = (jsonify({"status": "ERROR", "message": "Resi bukan milik Anda"}), 403)
                            elif parts[7].strip() != 'PENDING':
                                err = (jsonify({"status": "ERROR", "message": f"Order sudah diproses ({parts[7].strip()})"}), 400)
                            else:
                                parts[7] = "CANCELLED"
                                raw = '|'.join(parts) + "\n"
                        rows.append(raw)
            except FileNotFoundError:
                pass
            if not found:
                return jsonify({"status": "ERROR", "message": "Resi tidak ditemukan"}), 404
            if err:
                return err
            _write_atomic(F_ORDERS, "".join(rows))

        # FIX: kupon member baru dibalikin kalau order dibatalkan (dulu nyangkut di PENDING selamanya)
        try:
            if get_coupon_status(chat_id) == "PENDING":
                set_coupon_status_api(chat_id, "AVAILABLE")
        except Exception as e:
            print(f"[API] cancel restore coupon error: {e}")
        try:
            _api_write_inbox(chat_id, "order_cancel", "Pesanan dibatalkan", "Resi: " + resi)
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        return jsonify({"status": "OK", "message": "Pesanan berhasil dibatalkan"})
    except Exception as e:
        print(f"[API] cancel_order error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal membatalkan pesanan"}), 500

@app.route('/api/cek-poin', methods=['GET'])
@_user_auth
def cek_poin():
    chat_id = request.args.get('chat_id', '').strip()
    if not chat_id:
        return jsonify({"status": "ERROR", "message": "Chat ID tidak boleh kosong"}), 400
    points = read_points(chat_id)
    tier_label, multiplier, diskon = get_user_tier(chat_id)
    total_order = count_user_success_orders(chat_id)
    return jsonify({
        "status": "OK",
        "data": {"chat_id": chat_id, "points": points, "tier": tier_label,
                 "multiplier": multiplier, "diskon": diskon, "total_order": total_order}
    })

@app.route('/api/riwayat', methods=['GET'])
@_user_auth
def api_riwayat():
    chat_id = request.args.get('chat_id', '').strip()
    if not chat_id:
        return jsonify({"status": "ERROR", "message": "Chat ID wajib diisi"}), 400
    orders = get_user_orders_list(chat_id, limit=15)
    return jsonify({"status": "OK", "orders": orders, "total": len(orders)})

@app.route('/api/order/seen', methods=['POST'])
@_user_auth
def api_order_seen():
    """Tandai notifikasi ACC/TOLAK sebuah order sebagai SUDAH DILIHAT (disimpan di server).
    FIX: dulu status 'sudah dilihat' hanya di localStorage HP dan dihapus saat logout, jadi setiap
    login ulang / ganti HP popup 'Pesanan diterima/ditolak' muncul lagi."""
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        resi = str(data.get('resi', '')).strip().upper()
        if not chat_id or not resi:
            return jsonify({"status": "ERROR", "message": "chat_id & resi wajib"}), 400
        order = get_order_by_resi(resi)
        if not order or order['chat_id'] != chat_id:
            return jsonify({"status": "ERROR", "message": "Resi tidak ditemukan"}), 404
        with orders_lock:
            if resi not in _read_seen_resi(chat_id):
                with open(F_ORDER_SEEN, "a", encoding="utf-8") as f:
                    f.write(f"{chat_id}|{resi}|{int(time.time())}\n")
        return jsonify({"status": "OK"})
    except Exception as e:
        print(f"[API] order/seen error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal menyimpan"}), 500


@app.route('/api/leaderboard', methods=['GET'])
def api_leaderboard():
    lb = get_leaderboard(10, request.args.get('chat_id', '').strip())
    return jsonify({"status": "OK", "leaderboard": lb})

@app.route('/api/referral', methods=['GET'])
@_user_auth
def api_referral():
    chat_id = request.args.get('chat_id', '').strip()
    if not chat_id:
        return jsonify({"status": "ERROR", "message": "Chat ID wajib diisi"}), 400
    total, bonus_cair = get_referral_stats(chat_id)
    bot_username = "Pakel_Mlbb_Store_bot"
    link = f"https://t.me/{bot_username}?start=ref_{chat_id}"
    return jsonify({
        "status": "OK",
        "data": {"total_ref": total, "bonus_cair": bonus_cair, "kode": ref_code_of(chat_id), "poin_reff": bonus_cair * 10,
                 "link": link, "bot_username": bot_username}
    })

@app.route('/api/referral/register', methods=['POST'])
@_user_auth
def api_referral_register():
    try:
        data = _get_json()
        referrer_id = str(data.get('referrer_id', '')).strip()
        referred_id = str(data.get('referred_id', '')).strip()
        if not referrer_id or not referred_id:
            return jsonify({"status": "ERROR", "message": "Data tidak lengkap"}), 400
        if referred_id != g.session['chat']:
            return jsonify({"status": "ERROR", "message": "Referral hanya untuk akunmu sendiri"}), 403
        if not _device_claim('referral', g.session['dev'], referred_id, lifetime=True):
            audit('TUYUL?', referred_id, 'referral dari perangkat yang sudah dipakai')
            return jsonify({"status": "ERROR", "message": "Perangkat ini sudah pernah dipakai untuk referral."}), 403
        ok = register_referral(referrer_id, referred_id)
        if ok:
            return jsonify({"status": "OK", "message": "Referral berhasil didaftarkan"})
        else:
            return jsonify({"status": "ERROR", "message": "Referral tidak valid / sudah terdaftar"}), 400
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500

@app.route('/api/lucky-draw', methods=['GET'])
@_user_auth
def api_lucky_draw():
    chat_id = request.args.get('chat_id', '').strip()
    if not chat_id:
        return jsonify({"status": "ERROR", "message": "Chat ID wajib diisi"}), 400
    can = can_spin_now(chat_id)
    last = get_last_spin_time(chat_id)
    sisa_detik = 0
    if last > 0:
        sisa_detik = max(0, (LUCKY_DRAW_COOLDOWN_JAM * 3600) - (time.time() - last))
    return jsonify({
        "status": "OK",
        "data": {"can_spin": can, "last_spin": last, "sisa_detik": int(sisa_detik), "last_spin_wib": (list(wib_long(last)) if last else None)}
    })

@app.route('/api/lucky-draw/spin', methods=['POST'])
@_user_auth
def api_lucky_draw_spin():
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        if not chat_id or not chat_id.isdigit():
            return jsonify({"status": "ERROR", "message": "Chat ID tidak valid"}), 400
        # FIX: cek-cooldown & simpan-spin harus atomik; kalau tidak, request paralel bisa spin berkali-kali
        if not _user_registered(chat_id):
            return jsonify({"status": "ERROR", "message": "Start bot dulu sebelum spin."}), 403
        if not _device_claim('spin', g.session['dev'], chat_id):
            audit('TUYUL?', chat_id, 'spin dari perangkat yang dipakai akun lain')
            return jsonify({"status": "ERROR", "message": "Perangkat ini sudah dipakai akun lain untuk klaim hari ini."}), 403
        with spin_lock:
            if not can_spin_now(chat_id):
                _ok, _txt = draw_status_text(chat_id)
                return jsonify({"status": "ERROR", "code": "SPIN_COOLDOWN", "message": _txt, "sisa_detik": int(max(0, LUCKY_DRAW_COOLDOWN_JAM * 3600 - (time.time() - get_last_spin_time(chat_id))))}), 400
            hadiah = roll_lucky_draw()
            label, tipe, nilai, _ = hadiah
            save_spin(chat_id, g.session['dev'])
        result = {"status": "OK", "hadiah": label, "tipe": tipe, "nilai": nilai}
        if tipe == "poin":
            new_total = add_user_points(chat_id, nilai, "Hadiah Lucky Draw")
            result['total_poin'] = new_total
            result['message'] = f"Selamat! +{nilai} poin masuk ke saldo kamu."
        elif tipe == "diskon":
            try:
                with user_voucher_lock:
                    rows = []
                    if os.path.exists(F_USER_VOUCHER):
                        with open(F_USER_VOUCHER, "r", encoding="utf-8") as f:
                            rows = [ln.strip() for ln in f if ln.strip()]
                    rows.append(f"{chat_id}|DISKON{nilai}|{int(time.time())}")
                    _write_atomic(F_USER_VOUCHER, "\n".join(rows) + "\n")
            except Exception as e:
                print(f"[API] save diskon error: {e}")
            result['message'] = f"Selamat! Diskon {nilai}% aktif otomatis di akunmu."
        else:
            result['message'] = "JACKPOT! Kamu menang Paket Semi-Safe GRATIS. Hubungi admin untuk klaim."
            try:
                send_message_to_telegram(
                    ADMIN_TELEGRAM_ID,
                    f"🎰 <b>LUCKY DRAW JACKPOT!</b>\n\n"
                    f"👤 User ID: <code>{chat_id}</code>\n"
                    f"🎁 Hadiah: {label}\n\n"
                    f"Segera hubungi user untuk klaim!"
                )
            except Exception as _e:
                print("[API] ignored: " + str(_e))
        return jsonify(result)
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500

@app.route('/api/redeem-voucher', methods=['POST'])
@_user_auth
def redeem_voucher():
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        kode = data.get('kode', '').strip().upper()
        if not chat_id or not kode:
            return jsonify({"status": "ERROR", "message": "Data tidak lengkap"}), 400
        if user_has_voucher(chat_id, kode):
            return jsonify({"status": "ERROR", "message": "Kamu sudah redeem voucher ini"}), 400
        with vouchers_lock:
            vouchers = read_vouchers()
            if kode not in vouchers:
                return jsonify({"status": "ERROR", "message": "Kode voucher tidak ditemukan"}), 404
            v = vouchers[kode]
            if v['terpakai'] >= v['max']:
                return jsonify({"status": "ERROR", "message": "Kuota voucher habis"}), 400
            if v['expired'] > 0 and time.time() > v['expired']:
                return jsonify({"status": "ERROR", "message": "Voucher sudah expired"}), 400
            save_user_voucher(chat_id, kode, v['diskon'])
            v['terpakai'] += 1
            tmp = F_VOUCHERS + ".tmp"
            rows = []
            for k, vv in vouchers.items():
                rows.append(f"{k}|{vv['diskon']}|{vv['max']}|{vv['terpakai']}|{vv['expired']}")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write("\n".join(rows) + "\n")
            os.replace(tmp, F_VOUCHERS)
            return jsonify({"status": "OK", "message": "Voucher berhasil di-redeem",
                            "kode": kode, "diskon": v['diskon'],
                            "sisa_kuota": v['max'] - v['terpakai']})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/vouchers', methods=['GET'])
def get_vouchers():
    vouchers = read_vouchers()
    now_ts = time.time()
    aktif = []
    for kode, v in vouchers.items():
        if v['terpakai'] < v['max'] and (v['expired'] == 0 or now_ts < v['expired']):
            aktif.append({"kode": kode, "diskon": v['diskon'],
                          "sisa": v['max'] - v['terpakai'], "expired": v['expired']})
    return jsonify({"status": "OK", "vouchers": aktif})

@app.route('/api/cek-user', methods=['GET'])
def cek_user():
    if not _rate_ok("cekuser", 30, 60):
        return jsonify({"status": "ERROR", "message": "Terlalu banyak request"}), 429
    chat_id = request.args.get('chat_id', '').strip()
    if not chat_id or not chat_id.isdigit():
        return jsonify({"status": "ERROR", "message": "Chat ID tidak valid"}), 400
    if not TELEGRAM_TOKEN:
        return jsonify({"status": "ERROR", "message": "Token bot belum diset"}), 500
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/getChat"
        r = req.get(url, params={"chat_id": chat_id}, timeout=8)
        data = r.json()
        if data.get('ok'):
            chat = data.get('result', {})
            nama = ' '.join(filter(None, [chat.get('first_name'), chat.get('last_name')])) or chat.get('title') or 'User'
            return jsonify({
                "status": "OK",
                "user": {
                    "chat_id": chat_id, "nama": nama.strip(),
                    "username": chat.get('username', ''),
                    "type": chat.get('type', 'private')
                }
            })
        else:
            return jsonify({"status": "NOT_FOUND", "message": data.get('description', 'Tidak ditemukan')}), 200
    except Exception as e:
        print(f"[API] cek_user error: {e}")
        return jsonify({"status": "ERROR", "message": str(e)}), 500

@app.route('/api/user-vouchers', methods=['GET'])
@_user_auth
def api_user_vouchers():
    chat_id = request.args.get('chat_id', '').strip()
    if not chat_id:
        return jsonify({"status": "ERROR", "message": "Chat ID wajib diisi"}), 400
    vouchers = get_user_voucher_list(chat_id)
    total_diskon = sum(v['diskon'] for v in vouchers)
    return jsonify({
        "status": "OK", "vouchers": vouchers,
        "total_diskon": total_diskon, "count": len(vouchers)
    })









@app.route('/api/report-error', methods=['POST'])
def api_report_error():
    """Terima error report dari APK client."""
    if not _rate_ok("reporterr", 10, 60):
        return jsonify({"status": "ERROR", "message": "Terlalu banyak request"}), 429
    try:
        data = _get_json()
        err_type = str(data.get('type', 'unknown'))[:50]
        err_msg = str(data.get('message', ''))[:500]
        err_file = str(data.get('file', ''))[:200]
        err_line = str(data.get('line', ''))[:20]
        chat_id = str(data.get('chat_id', 'anon'))[:20]
        ua = str(request.headers.get('User-Agent', ''))[:200]
        now_str = datetime.now(WIB).strftime('%d-%m-%Y %H:%M:%S')
        try:
            with open(F_ERROR_LOG_API, "a", encoding="utf-8") as f:
                f.write(now_str + " | " + chat_id + " | " + err_type + " | " + err_msg + " | " + err_file + ":" + err_line + " | " + ua + "\n")
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        return jsonify({"status": "OK"})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/recent-errors', methods=['GET'])
def api_recent_errors():
    """Ambil error log terbaru (buat admin)."""
    if not _admin_verify_token(request):
        return jsonify({"status": "UNAUTHORIZED"}), 401
    try:
        limit = int(request.args.get('limit', 20))
        if limit < 1: limit = 1
        if limit > 100: limit = 100
        if not os.path.exists(F_ERROR_LOG_API):
            return jsonify({"status": "OK", "errors": [], "count": 0})
        with open(F_ERROR_LOG_API, "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        recent = lines[-limit:]
        return jsonify({"status": "OK", "errors": recent, "count": len(recent), "total": len(lines)})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500

@app.route('/api/inbox/clear', methods=['POST'])
@_user_auth
def api_inbox_clear():
    # Hapus inbox user tertentu (pakai lock yang sama dengan bot).
    try:
        data = _get_json()
        chat_id = str(data.get('chat_id', '')).strip()
        if not chat_id:
            return jsonify({"status": "ERROR", "message": "chat_id wajib"}), 400
        if not os.path.exists(F_INBOX):
            return jsonify({"status": "OK", "message": "Inbox kosong"})
        with _safe_lock("inbox"):
            with open(F_INBOX, "r", encoding="utf-8") as f:
                lines = [ln for ln in f if ln.strip()]
            kept = [ln for ln in lines if not ln.startswith(chat_id + "|")]
            _write_atomic(F_INBOX, "".join(kept))
        return jsonify({"status": "OK", "removed": len(lines) - len(kept)})
    except Exception as e:
        print("[API] api_inbox_clear error: " + str(e))
        return jsonify({"status": "ERROR", "message": "Gagal hapus inbox"}), 500


@app.route('/api/inbox', methods=['GET'])
@_user_auth
def api_inbox():
    """Ambil inbox user (max 50 terbaru)."""
    try:
        chat_id = request.args.get('chat_id', '').strip()
        if not chat_id:
            return jsonify({"status": "ERROR", "message": "chat_id wajib"}), 400
        limit = int(request.args.get('limit', 50))
        if limit < 1: limit = 1
        if limit > 100: limit = 100
        if not os.path.exists(F_INBOX):
            return jsonify({"status": "OK", "inbox": [], "count": 0})
        with open(F_INBOX, "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        result = []
        for ln in lines:
            parts = ln.split('|')
            if len(parts) < 5:
                continue
            if parts[0] != chat_id:
                continue
            try:
                ts = int(parts[4])
            except ValueError:
                ts = 0
            result.append({
                "type": parts[1],
                "title": parts[2],
                "body": parts[3],
                "timestamp": ts,
            })
        result.sort(key=lambda x: x['timestamp'], reverse=True)
        result = result[:limit]
        return jsonify({"status": "OK", "inbox": result, "count": len(result)})
    except Exception as e:
        print("[API] api_inbox error: " + str(e))
        return jsonify({"status": "ERROR", "message": str(e)}), 500

@app.route('/api/testimoni', methods=['GET'])
def api_testimoni():
    """1 otak dengan grup Telegram: testimoni.txt (transaksi REAL di-ACC) + testimoni_grup.txt (postingan bot
    ke grup, termasuk yang otomatis). Tidak ada data acak buatan API lagi -> APK 100% kembar dengan grup."""
    try:
        try:
            limit = int(request.args.get('limit', 20))
        except ValueError:
            limit = 20
        limit = max(1, min(limit, 300))
        items, seen = [], set()
        for ln in _read_lines_safe(F_TESTIMONI):
            p = ln.split('|')
            if len(p) >= 6 and p[4].isdigit():
                items.append({"chat_id_masked": p[1], "paket": p[2], "harga": p[3], "timestamp": int(p[4]), "metode": p[5], "real": True, "source": "acc"})
        for ln in _read_lines_safe(os.path.join(DATA_DIR, 'testimoni_grup.txt')):
            p = ln.split('|')
            if len(p) >= 4 and p[0].isdigit():
                items.append({"chat_id_masked": p[1], "paket": p[2], "harga": p[3], "timestamp": int(p[0]), "metode": "POIN" if 'Poin' in p[3] else "TRANSFER", "real": True, "source": "grup"})
        items.sort(key=lambda x: -x['timestamp'])
        out = []
        for it in items:
            key = (it['chat_id_masked'], it['paket'], it['timestamp'])
            if key in seen:
                continue
            seen.add(key)
            it['hari_tanggal'], it['jam_wib'] = wib_long(it['timestamp'])
            it['id'] = hashlib.sha1(('%s|%s|%s' % key).encode()).hexdigest()[:10]
            out.append(it)
            if len(out) >= limit:
                break
        return jsonify({"status": "OK", "testimoni": out, "count": len(out), "real_count": sum(1 for x in out if x['source'] == 'acc'),
                        "grup_count": sum(1 for x in out if x['source'] == 'grup'), "fake_count": 0})
    except Exception as e:
        print("[API] api_testimoni error: " + str(e))
        return jsonify({"status": "ERROR", "message": "Gagal memuat testimoni"}), 500


# =====================================================================================
#  ENDPOINT BARU v7 — RESTOCK LOG (buat notif restock di APK)
# =====================================================================================
@app.route('/api/restock-log', methods=['GET'])
def api_restock_log():
    """Baca restock log terbaru buat notif di APK."""
    try:
        limit = int(request.args.get('limit', 5))
        if limit < 1:
            limit = 1
        if limit > 50:
            limit = 50

        if not os.path.exists(F_RESTOCK_LOG):
            return jsonify({"status": "OK", "restock": [], "count": 0})

        with open(F_RESTOCK_LOG, "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]

        recent = lines[-limit:]
        restock = []
        # Ambil nama paket dari MASTER atau custom
        all_paket = get_all_paket_combined_api()

        for ln in reversed(recent):
            parts = ln.split('|')
            if len(parts) >= 5:
                kode = parts[1]
                nama_paket = all_paket.get(kode, {}).get('nama', kode)
                try:
                    stok_lama = int(parts[2])
                    stok_baru = int(parts[3])
                except ValueError:
                    stok_lama = 0
                    stok_baru = 0
                restock.append({
                    "timestamp": parts[0],
                    "kode": kode,
                    "nama": nama_paket,
                    "stok_lama": stok_lama,
                    "stok_baru": stok_baru,
                    "trigger": parts[4],
                })

        return jsonify({
            "status": "OK",
            "restock": restock,
            "count": len(restock),
            "total_log": len(lines)
        })
    except Exception as e:
        print(f"[API] api_restock_log error: {e}")
        return jsonify({"status": "ERROR", "message": str(e)}), 500



# =====================================================================================
#  ADMIN PANEL ENDPOINTS — buat APK Admin Mode
# =====================================================================================
def _admin_load_token():
    """Baca token admin yang aktif."""
    try:
        if not os.path.exists(F_ADMIN_TOKEN):
            return None
        with open(F_ADMIN_TOKEN, "r", encoding="utf-8") as f:
            line = f.read().strip()
        if not line:
            return None
        parts = line.split("|")
        if len(parts) != 2:
            return None
        token = parts[0]
        exp = int(parts[1])
        if time.time() > exp:
            return None
        return token
    except Exception:
        return None


def _admin_save_token(token, exp):
    try:
        _write_atomic(F_ADMIN_TOKEN, token + "|" + str(exp))
    except Exception as e:
        print(f"[API] save token error: {e}")


_admin_fail_map = {}
_admin_fail_lock = threading.Lock()


def _admin_check_block():
    # Lockout per-IP (dulu global -> orang lain bisa mengunci admin).
    ip = _client_ip()
    with _admin_fail_lock:
        rec = _admin_fail_map.get(ip)
        if rec and rec.get('until', 0) > time.time():
            return int(rec['until'] - time.time())
    return 0


def _admin_record_fail():
    ip = _client_ip()
    with _admin_fail_lock:
        if len(_admin_fail_map) > 2000:
            _admin_fail_map.clear()
        rec = _admin_fail_map.setdefault(ip, {'fails': 0, 'until': 0})
        rec['fails'] += 1
        if rec['fails'] >= 3:
            rec['until'] = time.time() + 3600
            rec['fails'] = 0
            return 3
        return rec['fails']


def _admin_reset_fail():
    with _admin_fail_lock:
        _admin_fail_map.pop(_client_ip(), None)


def _admin_verify_token(req):
    """Cek token di header."""
    token = req.headers.get('X-Admin-Token', '').strip()
    if not token:
        return False
    active = _admin_load_token()
    # compare_digest: cegah timing attack pada perbandingan token
    return active is not None and hmac.compare_digest(token.encode(), active.encode())


@app.route('/api/admin/login', methods=['POST'])
def api_admin_login():
    try:
        # Cek block
        block_left = _admin_check_block()
        if block_left > 0:
            return jsonify({"status": "BLOCKED", "message": "Terlalu banyak percobaan. Coba lagi dalam " + str(block_left // 60) + " menit."}), 429

        data = _get_json()
        password = str(data.get('password', ''))
        chat_id = str(data.get('chat_id', '')).strip()

        # Cek chat_id admin
        if chat_id != ADMIN_CHAT_ID:
            return jsonify({"status": "ERROR", "message": "Chat ID bukan admin"}), 403

        # Cek password
        pwd_hash = hashlib.sha256(password.encode()).hexdigest()
        if not hmac.compare_digest(pwd_hash, ADMIN_PWD_HASH):
            fails = _admin_record_fail()
            remaining = 3 - fails
            if remaining <= 0:
                return jsonify({"status": "BLOCKED", "message": "Admin di-lock 1 jam karena 3x salah password"}), 429
            return jsonify({"status": "ERROR", "message": "Password salah. Sisa percobaan: " + str(remaining)}), 401

        # Sukses → generate token
        _admin_reset_fail()
        token = secrets.token_hex(24)
        exp = int(time.time()) + ADMIN_TOKEN_EXPIRE
        _admin_save_token(token, exp)

        return jsonify({
            "status": "OK",
            "token": token,
            "expire": exp,
            "expire_in": ADMIN_TOKEN_EXPIRE
        })
    except Exception as e:
        print(f"[API] admin_login error: {e}")
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/pending-orders', methods=['GET'])
def api_admin_pending_orders():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401

        pending = []
        try:
            with open(F_ORDERS, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split('|')
                    if len(parts) >= 8 and parts[7].strip() == "PENDING":
                        pending.append({
                            "chat_id": parts[0],
                            "tanggal": parts[1],
                            "hari": parts[2],
                            "jam": parts[3],
                            "paket": parts[4],
                            "harga": parts[5],
                            "resi": parts[6],
                            "metode": parts[9] if len(parts) > 9 else "TRANSFER"
                        })
        except FileNotFoundError:
            pass

        return jsonify({"status": "OK", "pending": pending, "count": len(pending)})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/acc-order', methods=['POST'])
def api_admin_acc_order():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401

        data = _get_json()
        resi = str(data.get('resi', '')).strip().upper()
        if not resi:
            return jsonify({"status": "ERROR", "message": "Resi wajib"}), 400

        target_chat_id = None
        target_paket = ""
        target_harga = ""
        target_payment = "TRANSFER"
        target_point_cost = 0

        # Lock yang sama dengan bot (shared_locks.orders_lock)
        with orders_lock:
            rows = []
            try:
                with open(F_ORDERS, "r", encoding="utf-8") as f:
                    for line in f:
                        raw = line if line.endswith("\n") else line + "\n"
                        parts = line.strip().split('|')
                        if (target_chat_id is None and len(parts) >= 8
                                and parts[6].strip().upper() == resi and parts[7].strip() == "PENDING"):
                            target_chat_id = parts[0]
                            target_paket = parts[4]
                            target_harga = parts[5]
                            target_payment = parts[9] if len(parts) > 9 else "TRANSFER"
                            target_point_cost = int(parts[10]) if len(parts) > 10 and parts[10].isdigit() else 0
                            parts[7] = "BERHASIL"
                            raw = '|'.join(parts) + "\n"
                        rows.append(raw)
            except FileNotFoundError:
                pass
            except Exception as e:
                print(f"[API] acc read error: {e}")
                return jsonify({"status": "ERROR", "message": "Gagal membaca data order"}), 500

            if target_chat_id is None:
                return jsonify({"status": "ERROR", "message": "Order tidak ditemukan atau sudah diproses"}), 404

            # ===== FIX: order POIN — cek saldo & potong poin DULU sebelum status/efek lain berubah.
            # Dulu: status jadi BERHASIL + stok berkurang + testimoni + inbox "di-ACC" sudah terjadi,
            # BARU saldo dicek; kalau poin kurang, status dikembalikan ke PENDING tapi efek lain tidak
            # bisa dibatalkan (stok berkurang, testimoni palsu tertulis, user dikabari "di-ACC").
            poin_dipotong = False
            if target_payment == "POIN" and target_point_cost > 0:
                with points_lock:
                    saldo_sekarang = read_points(target_chat_id)
                    if saldo_sekarang < target_point_cost:
                        return jsonify({"status": "ERROR", "message":
                            "Poin user tidak cukup! Saldo: " + str(saldo_sekarang) + " poin, butuh: " +
                            str(target_point_cost) + " poin. Order tetap PENDING (tolak atau minta user menambah poin)."}), 400
                    add_user_points(target_chat_id, -target_point_cost, "Tukar Paket via APK ACC")
                    poin_dipotong = True
                print("[API] POIN " + str(target_point_cost) + " dipotong dari " + str(target_chat_id))

            try:
                _write_atomic(F_ORDERS, "".join(rows))
            except Exception as e:
                print(f"[API] acc write error: {e}")
                if poin_dipotong:
                    add_user_points(target_chat_id, target_point_cost, "Refund: gagal ACC via APK")
                return jsonify({"status": "ERROR", "message": "Gagal menyimpan status order"}), 500

        audit('ACC', target_chat_id, resi + ' ' + target_paket)
        threading.Thread(target=finalize_order_notifications, args=(resi, 'BERHASIL'), daemon=True).start()
        # ---- Efek samping (di luar lock orders)
        try: _api_set_coupon_status(target_chat_id, "USED")
        except Exception: pass
        try: _api_write_testimoni_real(target_chat_id, target_paket, target_harga, target_payment)
        except Exception: pass
        try: _api_write_inbox(target_chat_id, "order_acc", "Pesanan di-ACC!", "Paket "+str(target_paket)+" - "+str(target_harga))
        except Exception: pass
        if target_payment != "POIN":
            try: _api_add_points(target_chat_id, int(10*_api_get_tier_multiplier(target_chat_id)), "Bonus via APK")
            except Exception: pass
        try: _api_reduce_stock_by_name(target_paket, 1)
        except Exception: pass

        # FIX: ACC lewat APK dulu TIDAK memicu bonus referral & notifikasi naik tier (hanya ACC lewat bot).
        try: apply_referral_first_order(target_chat_id)
        except Exception as e: print(f"[API] referral bonus error: {e}")
        bm = _bot_module()
        if bm is not None:
            pass
            try: bm.check_tier_upgrade(target_chat_id)
            except Exception as e: print(f"[API] tier upgrade error: {e}")

        # Kirim notif ke user via Telegram
        try:
            notif_text = (
                "🎉 <b>PESANAN DI-ACC!</b>\n\n"
                "🔑 Resi: <code>" + _esc(resi) + "</code>\n"
                "📦 Paket: <b>" + _esc(target_paket) + "</b>\n"
                "💰 Harga: <b>" + _esc(target_harga) + "</b>\n\n"
                "✅ Status: BERHASIL\n"
                "📩 Cek WA untuk script kamu ya!"
            )
            send_message_to_telegram(target_chat_id, notif_text)
        except Exception as e:
            print(f"[API] notif user error: {e}")

        return jsonify({
            "status": "OK",
            "message": "Order di-ACC",
            "resi": resi,
            "chat_id": target_chat_id,
            "paket": target_paket
        })
    except Exception as e:
        print(f"[API] acc-order error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal ACC order"}), 500


@app.route('/api/admin/reject-order', methods=['POST'])
def api_admin_reject_order():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401

        data = _get_json()
        resi = str(data.get('resi', '')).strip().upper()
        if not resi:
            return jsonify({"status": "ERROR", "message": "Resi wajib"}), 400

        target_chat_id = None
        with orders_lock:
            rows = []
            try:
                with open(F_ORDERS, "r", encoding="utf-8") as f:
                    for line in f:
                        raw = line if line.endswith("\n") else line + "\n"
                        parts = line.strip().split('|')
                        if (target_chat_id is None and len(parts) >= 8
                                and parts[6].strip().upper() == resi and parts[7].strip() == "PENDING"):
                            target_chat_id = parts[0]
                            parts[7] = "DITOLAK"
                            raw = '|'.join(parts) + "\n"
                        rows.append(raw)
            except FileNotFoundError:
                pass
            except Exception as e:
                print(f"[API] reject read error: {e}")
                return jsonify({"status": "ERROR", "message": "Gagal membaca data order"}), 500
            if target_chat_id is None:
                return jsonify({"status": "ERROR", "message": "Order tidak ditemukan"}), 404
            _write_atomic(F_ORDERS, "".join(rows))

        try: _api_set_coupon_status(target_chat_id, "AVAILABLE")
        except Exception: pass
        audit('REJECT', target_chat_id, resi)
        threading.Thread(target=finalize_order_notifications, args=(resi, 'DITOLAK'), daemon=True).start()
        try: _api_write_inbox(target_chat_id, "order_reject", "Pesanan ditolak", "Resi: "+str(resi))
        except Exception: pass

        try:
            notif_text = (
                "❌ <b>PESANAN DITOLAK</b>\n\n"
                "🔑 Resi: <code>" + _esc(resi) + "</code>\n\n"
                "Mohon hubungi admin untuk info lebih lanjut."
            )
            send_message_to_telegram(target_chat_id, notif_text)
        except Exception as _e:
            print("[API] ignored: " + str(_e))

        return jsonify({"status": "OK", "message": "Order ditolak", "resi": resi})
    except Exception as e:
        print(f"[API] reject-order error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal menolak order"}), 500


@app.route('/api/admin/kick-session', methods=['POST'])
def api_admin_kick_session():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        uid = str(_get_json().get('chat_id', '')).strip()
        if not re.fullmatch(r'\d{8,15}', uid):
            return jsonify({"status": "ERROR", "message": "Chat ID tidak valid"}), 400
        removed = _kick_sessions(uid)
        return jsonify({"status": "OK", "chat_id": uid, "removed": removed})
    except Exception as e:
        print("[API] kick-session error: " + str(e))
        return jsonify({"status": "ERROR", "message": "Gagal kick sesi"}), 500


@app.route('/api/admin/stats', methods=['GET'])
def api_admin_stats():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401

        today_str = datetime.now(WIB).strftime('%d-%m-%Y')
        total_hari = 0
        pending = 0
        sukses = 0
        ditolak = 0
        total_pendapatan = 0

        try:
            with open(F_ORDERS, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split('|')
                    if len(parts) >= 8 and parts[1] == today_str:
                        total_hari += 1
                        st = parts[7].strip()
                        if st == "PENDING":
                            pending += 1
                        elif st == "BERHASIL":
                            sukses += 1
                            pay = parts[9] if len(parts) > 9 else "TRANSFER"
                            if pay != "POIN":
                                try:
                                    total_pendapatan += int(''.join(ch for ch in parts[5] if ch.isdigit()) or 0)
                                except Exception as _e:
                                    print("[API] ignored: " + str(_e))
                        elif st == "DITOLAK":
                            ditolak += 1
        except FileNotFoundError:
            pass

        return jsonify({
            "status": "OK",
            "tanggal": today_str,
            "total_order": total_hari,
            "pending": pending,
            "sukses": sukses,
            "ditolak": ditolak,
            "pendapatan": total_pendapatan,
            "pendapatan_str": "Rp " + format(total_pendapatan, ",").replace(",", ".")
        })
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/broadcast', methods=['POST'])
def api_admin_broadcast():
    """FIX: dulu mengirim SINKRON ke semua user di dalam request (0.05s x jumlah user + latensi Telegram).
    Frontend timeout 8 detik -> admin lihat 'Koneksi error' padahal pesan masih terkirim sebagian, dan
    satu thread Waitress terblokir lama. Sekarang diantrikan ke background thread."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401

        data = _get_json()
        pesan = str(data.get('pesan', '')).strip()
        target = str(data.get('target', 'all')).strip()
        if not pesan:
            return jsonify({"status": "ERROR", "message": "Pesan kosong"}), 400
        if len(pesan) > 1000:
            return jsonify({"status": "ERROR", "message": "Pesan max 1000 karakter"}), 400

        user_ids = set()
        if target in ('all', 'buyer'):
            user_ids = _read_user_ids()

        if target == 'buyer':
            buyer_ids = set()
            try:
                with open(F_ORDERS, "r", encoding="utf-8") as f:
                    for line in f:
                        parts = line.strip().split('|')
                        if len(parts) >= 8 and parts[7].strip() == "BERHASIL":
                            buyer_ids.add(parts[0].strip())
            except FileNotFoundError:
                pass
            user_ids = user_ids & buyer_ids

        # Inbox APK (1x open, bukan 1x per user)
        try:
            body = pesan[:250].replace('|', '/').replace('\n', ' ')
            now_ts = str(int(time.time()))
            with open(F_INBOX, "a", encoding="utf-8") as f:
                for uid in user_ids:
                    f.write(uid + "|bc|📢 Pengumuman|" + body + "|" + now_ts + "\n")
        except Exception as e:
            print(f"[API] broadcast inbox error: {e}")

        _spawn_broadcast(user_ids, "📢 <b>PENGUMUMAN</b>\n\n" + pesan)

        return jsonify({
            "status": "OK",
            "sent": len(user_ids),
            "total": len(user_ids),
            "queued": True,
            "target": target
        })
    except Exception as e:
        print(f"[API] broadcast error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal broadcast"}), 500




# =====================================================================================
#  ADMIN PANEL — FLASHSALE, VOUCHER, RESTOCK
# =====================================================================================

@app.route('/api/admin/flashsale', methods=['GET'])
def api_admin_flashsale_get():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        # Baca flashsale
        diskon, sisa = read_flashsale()
        if diskon > 0:
            return jsonify({"status": "OK", "aktif": True, "diskon": diskon, "sisa": sisa})
        return jsonify({"status": "OK", "aktif": False, "diskon": 0, "sisa": 0})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/flashsale', methods=['POST'])
def api_admin_flashsale_post():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        diskon = int(data.get('diskon', 0))
        durasi = int(data.get('durasi', 1))
        if diskon < 1 or diskon > 50:
            return jsonify({"status": "ERROR", "message": "Diskon harus 1-50%"}), 400
        if durasi < 1 or durasi > 24:
            return jsonify({"status": "ERROR", "message": "Durasi 1-24 jam"}), 400
        expired_ts = int(time.time()) + (durasi * 3600)
        _write_atomic(F_FLASHSALE, f"{diskon}|{expired_ts}")
        _flash_announce('start', diskon, durasi)
        _flash_was[0] = True
        return jsonify({"status": "OK", "diskon": diskon, "durasi": durasi, "sisa": durasi * 3600})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/flashsale/stop', methods=['POST'])
def api_admin_flashsale_stop():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        try:
            if os.path.exists(F_FLASHSALE):
                os.remove(F_FLASHSALE)
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        if _flash_was[0]:
            _flash_was[0] = False
            _flash_announce('stop')
        return jsonify({"status": "OK", "message": "Flashsale dihentikan"})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/voucher', methods=['GET'])
def api_admin_voucher_get():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        # Baca voucher + hitung
        vouchers = []
        try:
            with open(F_VOUCHERS, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split('|')
                    if len(parts) >= 5:
                        try:
                            kode = parts[0]
                            diskon = int(parts[1])
                            max_p = int(parts[2])
                            terpakai = int(parts[3])
                            expired = int(parts[4]) if len(parts) > 4 else 0
                            sisa = max_p - terpakai
                            if expired > 0 and time.time() > expired:
                                continue
                            vouchers.append({
                                "kode": kode, "diskon": diskon, "max": max_p,
                                "terpakai": terpakai, "sisa": sisa, "expired": expired
                            })
                        except ValueError:
                            pass
        except FileNotFoundError:
            pass
        return jsonify({"status": "OK", "vouchers": vouchers, "count": len(vouchers)})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/voucher', methods=['POST'])
def api_admin_voucher_post():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        kode = str(data.get('kode', '')).strip().upper()
        try:
            diskon = int(data.get('diskon', 0))
            max_pakai = int(data.get('max_pakai', 1))
            durasi = int(data.get('durasi', 24))
        except (ValueError, TypeError):
            return jsonify({"status": "ERROR", "message": "Diskon / max pakai / durasi harus angka"}), 400
        # FIX: kode berisi '|' atau spasi merusak format vouchers.txt
        if not re.match(r'^[A-Z0-9_\-]{3,30}$', kode):
            return jsonify({"status": "ERROR", "message": "Kode 3-30 karakter: A-Z, 0-9, _ atau -"}), 400
        if diskon < 1000 or diskon > 10000000:
            return jsonify({"status": "ERROR", "message": "Diskon 1rb-10jt"}), 400
        if max_pakai < 1 or max_pakai > 10000:
            return jsonify({"status": "ERROR", "message": "Max pakai 1-10000"}), 400
        if durasi < 1 or durasi > 168:
            return jsonify({"status": "ERROR", "message": "Durasi 1-168 jam"}), 400

        with vouchers_lock:
            if kode in read_vouchers():
                return jsonify({"status": "ERROR", "message": "Kode voucher sudah ada"}), 400
            expired_ts = int(time.time()) + (durasi * 3600)
            with open(F_VOUCHERS, "a", encoding="utf-8") as f:
                f.write(f"{kode}|{diskon}|{max_pakai}|0|{expired_ts}\n")

        users = _read_user_ids()
        bc_text = (
            "🎫 <b>VOUCHER BARU!</b>\n\n"
            "Kode: <code>" + _esc(kode) + "</code>\n"
            "Diskon: <b>Rp " + _rp(diskon) + "</b>\n"
            "Kuota: <b>" + str(max_pakai) + " user</b>\n"
            "Berlaku: <b>" + str(durasi) + " jam</b>\n\n"
            "Cara pakai: ketik <code>Voucher " + _esc(kode) + "</code> di bot / redeem di APK"
        )
        _spawn_broadcast(users, bc_text)   # background (dulu sinkron -> request bisa timeout)
        return jsonify({"status": "OK", "kode": kode, "sent": len(users), "total": len(users), "queued": True})
    except Exception as e:
        print(f"[API] voucher post error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal membuat voucher"}), 500


@app.route('/api/admin/voucher/delete', methods=['POST'])
def api_admin_voucher_delete():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        kode = str(data.get('kode', '')).strip().upper()
        if not kode:
            return jsonify({"status": "ERROR", "message": "Kode kosong"}), 400
        with vouchers_lock:
            rows = []
            found = False
            try:
                with open(F_VOUCHERS, "r", encoding="utf-8") as f:
                    for line in f:
                        parts = line.strip().split('|')
                        if len(parts) >= 1 and parts[0].upper() == kode:
                            found = True
                            continue
                        if line.strip():
                            rows.append(line.strip())
            except FileNotFoundError:
                pass
            if not found:
                return jsonify({"status": "ERROR", "message": "Voucher tidak ditemukan"}), 404
            _write_atomic(F_VOUCHERS, "\n".join(rows) + ("\n" if rows else ""))
        return jsonify({"status": "OK", "message": "Voucher dihapus"})
    except Exception as e:
        print(f"[API] voucher delete error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal menghapus voucher"}), 500


def _write_restock_log_api(kode, stok_lama, stok_baru, trigger="apk_admin"):
    """Format sama dengan bot: dd-mm-YYYY HH:MM:SS|kode|lama|baru|trigger (dibaca /api/restock-log)."""
    try:
        now_str = datetime.now(WIB).strftime('%d-%m-%Y %H:%M:%S')
        with open(F_RESTOCK_LOG, "a", encoding="utf-8") as f:
            f.write(f"{now_str}|{kode}|{stok_lama}|{stok_baru}|{trigger}\n")
    except Exception as e:
        print(f"[API] restock log error: {e}")


@app.route('/api/admin/restock', methods=['POST'])
def api_admin_restock():
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        kode = str(data.get('kode', '')).strip()
        jumlah = data.get('jumlah', None)
        all_paket = get_all_paket_combined_api()

        if kode == 'ALL' or kode == '':
            changed = []
            with stocks_lock:
                stocks = read_stocks()
                for pk, info in all_paket.items():
                    old = stocks.get(pk, 0)
                    harga = info.get('harga', 0)
                    if harga < 100000:
                        new = random.randint(150, 250)
                    elif harga < 180000:
                        new = random.randint(80, 150)
                    else:
                        new = random.randint(30, 80)
                    stocks[pk] = new
                    changed.append((pk, old, new))
                _write_stocks_dict(stocks)
            for pk, old, new in changed:
                if new > old:
                    _write_restock_log_api(pk, old, new)

            # FIX: dulu 1 pesan PER PAKET x SEMUA USER, sinkron di dalam request (8 paket x N user ->
            # timeout + kena rate-limit Telegram). Sekarang 1 pesan gabungan, dikirim di background.
            try:
                baris = []
                for code, old, new in changed:
                    nama = all_paket.get(code, {}).get('nama', code)
                    baris.append("📦 " + _esc(nama) + ": " + str(old) + " → <b>" + str(new) + "</b>")
                bc_text = "🔥 <b>RESTOCK!</b> 🔥\n\n" + "\n".join(baris) + "\n\n⚡ Buruan order!"
                _spawn_broadcast(_read_user_ids(), bc_text)
            except Exception as e:
                print(f"[API] restock bc error: {e}")
            return jsonify({"status": "OK", "count": len(changed)})

        if kode not in all_paket:
            return jsonify({"status": "ERROR", "message": "Kode paket tidak ditemukan"}), 404
        try:
            jumlah = int(jumlah)
        except (ValueError, TypeError):
            return jsonify({"status": "ERROR", "message": "Jumlah harus angka"}), 400
        if jumlah < 0 or jumlah > 100000:
            return jsonify({"status": "ERROR", "message": "Jumlah 0-100000"}), 400
        old = _set_stock(kode, jumlah)
        if jumlah > old:
            _write_restock_log_api(kode, old, jumlah)
        return jsonify({"status": "OK", "kode": kode, "old": old, "new": jumlah})
    except Exception as e:
        print(f"[API] restock error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal restock"}), 500




# =====================================================================================
#  ADMIN PANEL — USER MANAGEMENT
# =====================================================================================

@app.route('/api/admin/users', methods=['GET'])
def api_admin_users():
    """List semua user + poin + total order."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        # Baca users
        users = []
        try:
            with open(F_USERS, "r", encoding="utf-8") as f:
                users = [ln.strip() for ln in f if ln.strip() and not ln.startswith('-')]
        except FileNotFoundError:
            pass
        # Baca points
        points_map = {}
        try:
            with open(F_POINTS, "r", encoding="utf-8") as f:
                for ln in f:
                    p = ln.strip().split('|')
                    if len(p) == 2:
                        try: points_map[p[0]] = int(p[1])
                        except ValueError: points_map[p[0]] = 0
        except FileNotFoundError:
            pass
        # Baca orders count
        order_count = {}
        try:
            with open(F_ORDERS, "r", encoding="utf-8") as f:
                for ln in f:
                    p = ln.strip().split('|')
                    if len(p) >= 8 and p[7].strip() == "BERHASIL":
                        cid = p[0]
                        order_count[cid] = order_count.get(cid, 0) + 1
        except FileNotFoundError:
            pass
        # Baca blocked temp
        blocked = set()
        try:
            if os.path.exists(F_ADMIN_BLOCK):
                pass
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        # Build list (max 200 user terbaru)
        result = []
        for uid in reversed(users[-200:]):
            result.append({
                "chat_id": uid,
                "poin": points_map.get(uid, 0),
                "total_order": order_count.get(uid, 0)
            })
        return jsonify({"status": "OK", "users": result, "count": len(result), "total": len(users)})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/edit-poin', methods=['POST'])
def api_admin_edit_poin():
    """Set poin user ke nilai tertentu."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        uid = str(data.get('chat_id', '')).strip()
        poin = data.get('poin', None)
        if not uid or not uid.isdigit():
            return jsonify({"status": "ERROR", "message": "Chat ID wajib (angka)"}), 400
        try:
            poin_baru = int(poin)
        except (ValueError, TypeError):
            return jsonify({"status": "ERROR", "message": "Poin harus angka"}), 400
        if poin_baru < 0 or poin_baru > 100000000:
            return jsonify({"status": "ERROR", "message": "Poin 0-100jt"}), 400

        # FIX: baca-ubah-tulis poin harus di dalam lock (dulu baca di luar lock -> bisa menimpa poin
        # yang baru saja berubah karena order/lucky draw)
        with points_lock:
            points_map = {}
            try:
                with open(F_POINTS, "r", encoding="utf-8") as f:
                    for ln in f:
                        p = ln.strip().split('|')
                        if len(p) == 2:
                            try: points_map[p[0]] = int(p[1])
                            except ValueError: points_map[p[0]] = 0
            except FileNotFoundError:
                pass
            old_poin = points_map.get(uid, 0)
            points_map[uid] = poin_baru
            _write_atomic(F_POINTS, "".join(f"{k}|{v}\n" for k, v in points_map.items()))
            try:
                now_str = datetime.now(WIB).strftime('%d-%m-%Y %H:%M:%S')
                with open(F_POINTLOG, "a", encoding="utf-8") as f:
                    f.write(f"{uid}|{now_str}|SET={poin_baru}|Admin APK (from {old_poin})\n")
            except Exception as _e:
                print("[API] ignored: " + str(_e))
        try:
            notif = (
                "🪙 <b>POIN KAMU DIUBAH ADMIN!</b>\n\n"
                "Saldo sekarang: <b>" + str(poin_baru) + " Poin</b>\n\n"
                "💡 Cek di APK PakelStore atau bot."
            )
            send_message_to_telegram(uid, notif)
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        return jsonify({"status": "OK", "chat_id": uid, "old": old_poin, "new": poin_baru})
    except Exception as e:
        print(f"[API] edit-poin error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal edit poin"}), 500


_banned_lock = threading.RLock()

@app.route('/api/admin/block-user', methods=['POST'])
def api_admin_block_user():
    """Block / unblock user (via banned.txt). Sekarang juga ditegakkan di /api/order."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        uid = str(data.get('chat_id', '')).strip()
        action = str(data.get('action', 'block')).strip().lower()
        if not uid or not uid.isdigit():
            return jsonify({"status": "ERROR", "message": "Chat ID wajib (angka)"}), 400
        if action not in ('block', 'unblock'):
            return jsonify({"status": "ERROR", "message": "Action harus block/unblock"}), 400
        with _banned_lock:
            banned = set()
            try:
                if os.path.exists(F_BANNED):
                    with open(F_BANNED, "r", encoding="utf-8") as f:
                        banned = {ln.strip() for ln in f if ln.strip()}
            except Exception as _e:
                print("[API] ignored: " + str(_e))
            if action == 'block':
                banned.add(uid)
                msg = "User di-block"
            else:
                banned.discard(uid)
                msg = "User di-unblock"
            _write_atomic(F_BANNED, "\n".join(sorted(banned)) + ("\n" if banned else ""))
        return jsonify({"status": "OK", "action": action, "chat_id": uid, "message": msg})
    except Exception as e:
        print(f"[API] block-user error: {e}")
        return jsonify({"status": "ERROR", "message": "Gagal update block"}), 500


# =====================================================================================
#  ADMIN PANEL — PAKET MANAGEMENT# =====================================================================================
#  ADMIN PANEL — PAKET MANAGEMENT
# =====================================================================================

@app.route('/api/admin/paket', methods=['GET'])
def api_admin_paket():
    """List semua paket (default + custom + override info)."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        allp = get_all_paket_combined_api()
        ov = read_paket_override_api()
        paket_list = []
        for kode, p in allp.items():
            is_custom = p.get('is_custom', False)
            has_override = kode in ov
            paket_list.append({
                "kode": kode,
                "nama": p['nama'],
                "harga": p['harga'],
                "harga_str": p.get('harga_str', 'Rp 0'),
                "poin": p['poin'],
                "kategori": p.get('kategori', 'default'),
                "is_custom": is_custom,
                "has_override": has_override,
                "stok": get_stok(kode)
            })
        return jsonify({"status": "OK", "paket": paket_list, "count": len(paket_list)})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/edit-paket', methods=['POST'])
def api_admin_edit_paket():
    """Edit harga/poin paket (pakai override)."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        kode = str(data.get('kode', '')).strip()
        field = str(data.get('field', '')).strip()
        value = data.get('value', None)
        if not kode:
            return jsonify({"status": "ERROR", "message": "Kode wajib"}), 400
        if field not in ('harga', 'poin'):
            return jsonify({"status": "ERROR", "message": "Field harus harga/poin"}), 400
        try:
            val_int = int(value)
        except (ValueError, TypeError):
            return jsonify({"status": "ERROR", "message": "Value harus angka"}), 400
        if field == 'harga' and (val_int < 0 or val_int > 100000000):
            return jsonify({"status": "ERROR", "message": "Harga 0-100jt"}), 400
        if field == 'poin' and (val_int < 0 or val_int > 100000):
            return jsonify({"status": "ERROR", "message": "Poin 0-100rb"}), 400
        # Cek paket ada
        allp = get_all_paket_combined_api()
        if kode not in allp:
            return jsonify({"status": "ERROR", "message": "Paket tidak ditemukan"}), 404
        # Read-modify-write override di dalam lock (lock yang sama dengan bot)
        with _safe_lock("paket_override"):
            ov = read_paket_override_api()
            if kode not in ov:
                ov[kode] = {'harga': allp[kode]['harga'], 'poin': allp[kode]['poin']}
            old = ov[kode][field]
            ov[kode][field] = val_int
            _write_atomic(F_PAKET_OVERRIDE, "".join(f"{k}|{v['harga']}|{v['poin']}\n" for k, v in ov.items()))
        return jsonify({"status": "OK", "kode": kode, "field": field, "old": old, "new": val_int})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/delete-paket', methods=['POST'])
def api_admin_delete_paket():
    """Hapus paket custom / blacklist paket default."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        kode = str(data.get('kode', '')).strip()
        if not kode:
            return jsonify({"status": "ERROR", "message": "Kode wajib"}), 400
        # Cek custom
        custom_file = os.path.join(DATA_DIR, "custom_paket.txt")
        is_custom = False
        kept = []
        try:
            if os.path.exists(custom_file):
                with open(custom_file, "r", encoding="utf-8") as f:
                    for ln in f:
                        parts = ln.strip().split('|')
                        if len(parts) >= 1 and parts[0] == kode:
                            is_custom = True
                            continue
                        kept.append(ln.strip())
        except Exception as _e:
            print("[API] ignored: " + str(_e))
        if is_custom:
            # Hapus dari custom
            with _safe_lock("custom_paket"):
                _write_atomic(custom_file, "\n".join(kept) + ("\n" if kept else ""))
            return jsonify({"status": "OK", "kode": kode, "tipe": "custom_deleted"})
        else:
            # Blacklist paket default
            bl_file = os.path.join(DATA_DIR, "blacklist_paket.txt")
            bl = set()
            try:
                if os.path.exists(bl_file):
                    with open(bl_file, "r", encoding="utf-8") as f:
                        bl = {ln.strip() for ln in f if ln.strip()}
            except Exception as _e:
                print("[API] ignored: " + str(_e))
            bl.add(kode)
            _write_atomic(bl_file, "\n".join(sorted(bl)) + ("\n" if bl else ""))
            return jsonify({"status": "OK", "kode": kode, "tipe": "default_blacklisted"})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500




# =====================================================================================
#  ADMIN PANEL — LAPORAN + STATS
# =====================================================================================

def _parse_harga_rp(h):
    """Parse harga 'Rp 150.000' → 150000."""
    try:
        return int(''.join(ch for ch in str(h) if ch.isdigit()) or 0)
    except Exception:
        return 0


@app.route('/api/admin/laporan', methods=['GET'])
def api_admin_laporan():
    """Laporan 7 hari + 30 hari + top buyer + breakdown paket & metode."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401

        now = datetime.now(WIB)
        today_date = now.date()

        # Range hari
        days_7 = []
        days_30 = []
        for i in range(7):
            d = today_date - timedelta(days=i)
            days_7.append(d.strftime('%d-%m-%Y'))
        for i in range(30):
            d = today_date - timedelta(days=i)
            days_30.append(d.strftime('%d-%m-%Y'))

        # Init counters
        daily_7 = {d: {"order": 0, "sukses": 0, "revenue": 0} for d in days_7}
        daily_30 = {d: {"order": 0, "sukses": 0, "revenue": 0} for d in days_30}
        paket_counter = {}   # per paket
        metode_counter = {}  # TRANSFER/QRIS/POIN
        top_buyer = {}       # chat_id → {order_count, total_belanja}
        total_7 = {"order": 0, "sukses": 0, "revenue": 0, "pending": 0, "ditolak": 0}
        total_30 = {"order": 0, "sukses": 0, "revenue": 0}

        try:
            with open(F_ORDERS, "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.strip().split('|')
                    if len(parts) < 8:
                        continue
                    tgl = parts[1]
                    paket = parts[4]
                    harga_raw = parts[5]
                    status = parts[7].strip()
                    pay = parts[9] if len(parts) > 9 else "TRANSFER"
                    cid = parts[0]
                    nilai = _parse_harga_rp(harga_raw) if pay != "POIN" else 0

                    # Hari ini-7
                    if tgl in daily_7:
                        daily_7[tgl]["order"] += 1
                        total_7["order"] += 1
                        if status == "BERHASIL":
                            daily_7[tgl]["sukses"] += 1
                            daily_7[tgl]["revenue"] += nilai
                            total_7["sukses"] += 1
                            total_7["revenue"] += nilai
                        elif status == "PENDING":
                            total_7["pending"] += 1
                        elif status == "DITOLAK":
                            total_7["ditolak"] += 1

                    # Hari ini-30
                    if tgl in daily_30:
                        daily_30[tgl]["order"] += 1
                        total_30["order"] += 1
                        if status == "BERHASIL":
                            daily_30[tgl]["sukses"] += 1
                            daily_30[tgl]["revenue"] += nilai
                            total_30["sukses"] += 1
                            total_30["revenue"] += nilai

                    # Breakdown paket & metode (semua waktu, cuma sukses)
                    if status == "BERHASIL":
                        paket_counter[paket] = paket_counter.get(paket, 0) + 1
                        metode_counter[pay] = metode_counter.get(pay, 0) + 1
                        if cid not in top_buyer:
                            top_buyer[cid] = {"order": 0, "belanja": 0}
                        top_buyer[cid]["order"] += 1
                        top_buyer[cid]["belanja"] += nilai
        except FileNotFoundError:
            pass

        # Top 10 buyer
        top_list = sorted(top_buyer.items(), key=lambda x: x[1]["order"], reverse=True)[:10]
        top_result = []
        for cid, st in top_list:
            masked = ("User***" + cid[-4:]) if len(cid) > 4 else "User***"
            top_result.append({
                "chat_id": cid, "masked": masked,
                "order": st["order"], "belanja": st["belanja"]
            })

        # Paket terlaris
        paket_sorted = sorted(paket_counter.items(), key=lambda x: x[1], reverse=True)[:10]
        paket_result = [{"nama": k, "count": v} for k, v in paket_sorted]

        # Metode
        metode_result = [{"metode": k, "count": v} for k, v in sorted(metode_counter.items(), key=lambda x: x[1], reverse=True)]

        # Daily 7 untuk grafik (urut dari 7 hari lalu → hari ini)
        graph_7 = []
        for d in reversed(days_7):
            graph_7.append({
                "tanggal": d,
                "order": daily_7[d]["order"],
                "sukses": daily_7[d]["sukses"],
                "revenue": daily_7[d]["revenue"]
            })

        return jsonify({
            "status": "OK",
            "hari_ini_7": total_7,
            "hari_ini_7_str": "Rp " + format(total_7["revenue"], ",").replace(",", "."),
            "hari_ini_30": total_30,
            "hari_ini_30_str": "Rp " + format(total_30["revenue"], ",").replace(",", "."),
            "graph_7": graph_7,
            "top_buyer": top_result,
            "paket_terlaris": paket_result,
            "metode": metode_result
        })
    except Exception as e:
        print(f"[API] api_admin_laporan error: {e}")
        return jsonify({"status": "ERROR", "message": str(e)}), 500


# =====================================================================================
#  RUN — STANDALONE MODE
# =====================================================================================


# ============================================================
# BACKEND v8.0 — FITUR BARU: CREATE PAKET + UNBLACKLIST + BLOCKED
# ============================================================

@app.route('/api/admin/create-paket', methods=['POST'])
def api_admin_create_paket():
    """Bikin paket custom baru + broadcast ke semua user."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        kode = str(data.get('kode', '')).strip().lower()
        nama = str(data.get('nama', '')).strip()
        try:
            harga = int(data.get('harga', 0))
            poin = int(data.get('poin', 0))
            stok = int(data.get('stok', 50))
        except (ValueError, TypeError):
            return jsonify({"status": "ERROR", "message": "Harga/poin/stok harus angka"}), 400
        deskripsi = str(data.get('deskripsi', '')).strip() or 'Paket custom'
        kategori = str(data.get('kategori', 'auto')).strip().lower()
        if kategori in ('', 'auto'):
            kategori = detect_kategori(str(data.get('nama', '')), harga)
        if data.get('auto_poin') or poin <= 0:
            poin = suggest_poin(harga)
        if data.get('auto_stok'):
            stok = suggest_stok(harga)

        import re as _re
        if not _re.match(r'^[a-z0-9_]+$', kode) or len(kode) < 3 or len(kode) > 30:
            return jsonify({"status": "ERROR", "message": "Kode: a-z, 0-9, _, 3-30 char"}), 400
        if len(nama) < 3 or len(nama) > 80:
            return jsonify({"status": "ERROR", "message": "Nama 3-80 karakter"}), 400
        if harga <= 0 or harga > 100000000:
            return jsonify({"status": "ERROR", "message": "Harga 1-100jt"}), 400
        if poin < 0 or poin > 100000:
            return jsonify({"status": "ERROR", "message": "Poin 0-100rb"}), 400
        if stok < 0 or stok > 100000:
            return jsonify({"status": "ERROR", "message": "Stok 0-100000"}), 400
        if kategori not in ['sultan', 'pro', 'safe', 'murah']:
            return jsonify({"status": "ERROR", "message": "Kategori: sultan/pro/safe/murah"}), 400

        if kode in MASTER_PAKET:
            return jsonify({"status": "ERROR", "message": "Kode bentrok paket default"}), 400
        existing = read_custom_paket_api()
        if kode in existing:
            return jsonify({"status": "ERROR", "message": "Kode paket udah ada"}), 400

        # Clean pipe/newline
        nama = nama.replace('|', '/').replace(chr(10), ' ').replace(chr(13), ' ')
        deskripsi = deskripsi.replace('|', '/').replace(chr(10), ' ').replace(chr(13), ' ')[:500]

        # Tulis custom_paket.txt
        with _safe_lock("custom_paket"):
            with open(F_CUSTOM_PAKET, 'a', encoding='utf-8') as f:
                f.write(kode + "|" + nama + "|" + str(harga) + "|" + str(poin) + "|" + deskripsi + "|" + kategori + "|" + str(stok) + chr(10))

        # Set stok awal
        try:
            _set_stock(kode, stok)
        except Exception as e:
            print("[API] create-paket stok error: " + str(e))

        announce_new_paket(kode, nama, kategori, harga, poin, stok)
        if str(data.get('panduan', '')).strip():
            panduan_set(kode, str(data.get('panduan')))

        print("[API] Custom paket dibuat: " + kode + " (" + nama + ")")
        return jsonify({"status": "OK", "kode": kode, "nama": nama, "harga": harga, "poin": poin, "stok": stok, "kategori": kategori})
    except Exception as e:
        print("[API] create-paket error: " + str(e))
        import traceback
        traceback.print_exc()
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/unblacklist-paket', methods=['POST'])
def api_admin_unblacklist_paket():
    """Balikin paket default yang udah di-blacklist."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401
        data = _get_json()
        kode = str(data.get('kode', '')).strip()
        if not kode:
            return jsonify({"status": "ERROR", "message": "Kode wajib"}), 400

        bl = read_blacklist_api()
        if kode not in bl:
            return jsonify({"status": "ERROR", "message": "Paket tidak di-blacklist"}), 404
        bl.discard(kode)

        _write_atomic(F_BLACKLIST, chr(10).join(sorted(bl)) + (chr(10) if bl else ""))

        return jsonify({"status": "OK", "kode": kode})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


@app.route('/api/admin/blocked-users', methods=['GET'])
def api_admin_blocked_users():
    """List semua user yang di-block (dari banned.txt)."""
    try:
        if not _admin_verify_token(request):
            return jsonify({"status": "UNAUTHORIZED"}), 401

        users = []
        try:
            if os.path.exists(F_BANNED):
                with open(F_BANNED, "r", encoding="utf-8") as f:
                    users = [ln.strip() for ln in f if ln.strip()]
        except Exception as _e:
            print("[API] ignored: " + str(_e))

        return jsonify({"status": "OK", "users": users, "count": len(users)})
    except Exception as e:
        return jsonify({"status": "ERROR", "message": str(e)}), 500


# ============================================================
# END BACKEND v8.0
# ============================================================


# =====================================================================================
#  BLOK A — FIREWALL, CONFIG DINAMIS, USER_MAP, MAINTENANCE, GC & CLEANER, NOTIFIER ERROR
# =====================================================================================
import gc
import hmac as _hmac_mod
import json as _json_mod
from shared_locks import (config_lock, usermap_lock, accounts_lock, chat_lock, social_lock,
                          build_backup_zips, self_heal)

_BOOT_TS = time.time()

# ---------- notifier error ke admin (cooldown 3 menit per jenis) ----------
_err_notify = {}


def _notify_admin_error(kind, detail):
    try:
        now = time.time()
        if now - _err_notify.get(kind, 0) < 180:
            return
        _err_notify[kind] = now
        if len(_err_notify) > 500:
            _err_notify.clear()
        txt = "🚨 <b>ERROR " + _esc(kind) + "</b>\n" + _esc(str(detail)[:600]) + "\n🕐 " + _esc(_wib_now())
        threading.Thread(target=send_message_to_telegram, args=(ADMIN_TELEGRAM_ID, txt), daemon=True).start()
    except Exception as e:
        print('[API] notifier error gagal: ' + str(e))


# ---------- konfigurasi dinamis (app_config.json) ----------
F_CONFIG = os.path.join(DATA_DIR, "app_config.json")
_CFG_DEFAULT = {
    'dana': '085188371150', 'gopay': '085188371150', 'atas_nama': 'PakelMlbb',
    'qris_url': 'https://pakelstore.github.io/PakelStore/qris.jpg',
    'admin_wa': '6285188371150', 'admin_tg': 'PakelMlbbOfficial',
    'announcement': '', 'announcement_id': 0,
    'dana_down': False, 'gopay_down': False, 'qris_down': False, 'autopilot_restock': True,
    'maintenance': False, 'maintenance_msg': 'Toko sedang maintenance. Coba lagi sebentar lagi ya 🙏',
}
_cfg_cache = {'sig': None, 'data': dict(_CFG_DEFAULT)}


def cfg_get():
    with config_lock:
        try:
            st = os.stat(F_CONFIG)
            sig = (st.st_mtime_ns, st.st_size)
        except FileNotFoundError:
            sig = None
        if sig != _cfg_cache['sig']:
            data = dict(_CFG_DEFAULT)
            if sig is not None:
                try:
                    with open(F_CONFIG, 'r', encoding='utf-8') as f:
                        loaded = _json_mod.load(f)
                    if isinstance(loaded, dict):
                        for k in _CFG_DEFAULT:
                            if k in loaded:
                                data[k] = loaded[k]
                except Exception as e:
                    print('[API] app_config.json rusak, pakai default: ' + str(e))
            _cfg_cache['sig'] = sig
            _cfg_cache['data'] = data
        return dict(_cfg_cache['data'])


def cfg_validate(key, value):
    """Return (ok, nilai_bersih_atau_pesan_error)."""
    v = str(value).strip()
    if key in ('dana', 'gopay', 'admin_wa'):
        if not re.fullmatch(r'\d{8,15}', v):
            return False, key + ' harus angka 8-15 digit'
        return True, v
    if key == 'atas_nama':
        if not re.fullmatch(r'[A-Za-z0-9 ._\-]{2,40}', v):
            return False, 'atas_nama 2-40 karakter huruf/angka'
        return True, v
    if key == 'qris_url':
        if not re.fullmatch(r'https://[A-Za-z0-9._\-/%?=&]{6,300}', v):
            return False, 'qris_url harus link https yang valid'
        return True, v
    if key == 'admin_tg':
        v = v.lstrip('@')
        if not re.fullmatch(r'[A-Za-z0-9_]{5,32}', v):
            return False, 'admin_tg tidak valid'
        return True, v
    if key in ('announcement', 'maintenance_msg'):
        v = _clean_field(v, 300)
        return True, v
    if key in ('maintenance', 'dana_down', 'gopay_down', 'qris_down', 'autopilot_restock'):
        if v.lower() in ('1', 'true', 'on', 'ya'):
            return True, True
        if v.lower() in ('0', 'false', 'off', 'tidak'):
            return True, False
        return False, key + ' harus on/off'
    return False, 'key tidak dikenal. Pilihan: ' + ', '.join(sorted(_CFG_DEFAULT.keys()))


def cfg_set(key, value):
    ok, val = cfg_validate(key, value)
    if not ok:
        return False, val
    with config_lock:
        data = cfg_get()
        data[key] = val
        if key == 'announcement':
            data['announcement_id'] = int(time.time())
        _write_atomic(F_CONFIG, _json_mod.dumps(data, ensure_ascii=False, indent=1))
        audit_log('CONFIG', '', key + '=' + str(val)[:60])
        _cfg_cache['sig'] = None
    return True, val


def cfg_public():
    c = cfg_get()
    return {k: c[k] for k in ('dana', 'gopay', 'atas_nama', 'qris_url', 'admin_wa', 'admin_tg', 'announcement',
                              'announcement_id', 'maintenance', 'maintenance_msg', 'dana_down', 'gopay_down', 'qris_down')}


@app.route('/api/config', methods=['GET'])
def api_config():
    return jsonify({"status": "OK", "config": cfg_public()})


# ---------- user_map (pencarian akun instan) ----------
F_USERMAP = os.path.join(DATA_DIR, "user_map.txt")
_um_cache = {'sig': None, 'rows': {}}


def _um_load():
    with usermap_lock:
        try:
            st = os.stat(F_USERMAP)
            sig = (st.st_mtime_ns, st.st_size)
        except FileNotFoundError:
            sig = None
        if sig != _um_cache['sig']:
            rows = {}
            if sig is not None:
                with open(F_USERMAP, 'r', encoding='utf-8') as f:
                    for ln in f:
                        p = ln.rstrip('\n').split('|')
                        if len(p) >= 4 and p[0].isdigit():
                            try:
                                rows[p[0]] = {'username': p[1], 'nama': p[2], 'last': int(p[3])}
                            except ValueError:
                                print('[API] baris user_map rusak dilewati')
            _um_cache['sig'] = sig
            _um_cache['rows'] = rows
        return _um_cache['rows']


def user_map_get(chat_id):
    return _um_load().get(str(chat_id))


def user_map_find_username(name):
    name = str(name).lstrip('@').lower()
    for cid, r in _um_load().items():
        if r['username'].lower() == name and name:
            return cid, r
    return None, None


def user_map_update(chat_id, username=None, nama=None, force=False):
    try:
        chat_id = str(chat_id)
        if not chat_id.isdigit():
            return
        now = int(time.time())
        username = _clean_field(username or '', 40).lstrip('@')
        nama = _clean_field(nama or '', 60)
        with usermap_lock:
            rows = dict(_um_load())
            cur = rows.get(chat_id)
            if cur and not force and now - cur['last'] < 600 and (not username or cur['username'] == username) \
                    and (not nama or cur['nama'] == nama):
                return
            rows[chat_id] = {'username': username or (cur['username'] if cur else ''),
                             'nama': nama or (cur['nama'] if cur else ''), 'last': now}
            text = ''.join(k + '|' + v['username'] + '|' + v['nama'] + '|' + str(v['last']) + '\n' for k, v in rows.items())
            _write_atomic(F_USERMAP, text)
            _um_cache['sig'] = None
    except Exception as e:
        print('[API] user_map_update gagal: ' + str(e))


# ---------- firewall ----------
FW_LIMIT = 600           # request / menit / IP
FW_BLOCK_SECS = 300
_fw_hits = {}
_fw_block = {}
_fw_lock = threading.Lock()
_MAINT_BLOCK = ('/api/order', '/api/upload-bukti', '/api/cart', '/api/lucky-draw/spin', '/api/redeem-voucher',
                '/api/checkin', '/api/like', '/api/favorit')


@app.before_request
def _firewall():
    p = request.path
    if p == '/':
        return None
    ip = _client_ip()
    now = time.time()
    if request.method not in ('GET', 'POST', 'OPTIONS', 'HEAD'):
        return jsonify({"status": "ERROR", "message": "Metode tidak diizinkan"}), 405
    if len(p) > 200 or len(request.query_string) > 2000 or len(request.headers.get('User-Agent', '')) > 400:
        return jsonify({"status": "ERROR", "message": "Permintaan tidak valid"}), 400
    if request.method == 'POST' and p.startswith('/api/') and not request.headers.get('User-Agent'):
        return jsonify({"status": "ERROR", "message": "Header tidak valid"}), 400
    with _fw_lock:
        until = _fw_block.get(ip, 0)
        if until > now:
            return jsonify({"status": "ERROR", "code": "FW_BLOCKED", "message": "Terlalu banyak permintaan. Coba lagi beberapa menit lagi.",
                            "retry_after": int(until - now)}), 429
        arr = _fw_hits.get(ip)
        if arr is None:
            arr = _fw_hits[ip] = []
        arr.append(now)
        if len(arr) > FW_LIMIT:
            cut = now - 60
            arr[:] = [t for t in arr if t > cut]
            if len(arr) > FW_LIMIT:
                _fw_block[ip] = now + FW_BLOCK_SECS
                _fw_hits.pop(ip, None)
                print('[FW] IP diblokir sementara: ' + ip)
                threading.Thread(target=_notify_admin_error, args=('firewall', 'IP ' + ip + ' diblokir 5 menit (spam request)'), daemon=True).start()
                return jsonify({"status": "ERROR", "code": "FW_BLOCKED", "message": "Terlalu banyak permintaan.",
                                "retry_after": FW_BLOCK_SECS}), 429
    if p.startswith(_MAINT_BLOCK) and request.method == 'POST':
        c = cfg_get()
        if c.get('maintenance'):
            sess = _auth_session()
            if not sess or sess['chat'] != ADMIN_CHAT_ID:
                return jsonify({"status": "ERROR", "code": "MAINTENANCE", "message": c.get('maintenance_msg')}), 503
    return None


@app.after_request
def _security_headers(resp):
    resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
    resp.headers.setdefault('Referrer-Policy', 'no-referrer')
    resp.headers.setdefault('Cache-Control', 'no-store')
    return resp


# ---------- GC + pembersih ----------
def _prune_dict_by_time(d, max_age, lock=None):
    now = time.time()
    try:
        for k in list(d.keys()):
            v = d[k]
            ts = v[-1] if isinstance(v, list) and v else (v if isinstance(v, (int, float)) else None)
            if ts is not None and now - ts > max_age:
                d.pop(k, None)
    except Exception as e:
        print('[API] prune gagal: ' + str(e))


def run_gc_cycle():
    now = time.time()
    with _fw_lock:
        for ip in list(_fw_hits.keys()):
            _fw_hits[ip] = [t for t in _fw_hits[ip] if now - t < 60]
            if not _fw_hits[ip]:
                _fw_hits.pop(ip, None)
        for ip in list(_fw_block.keys()):
            if _fw_block[ip] < now:
                _fw_block.pop(ip, None)
    with _rate_lock:
        for k in list(_rate_buckets.keys()):
            _rate_buckets[k] = [t for t in _rate_buckets[k] if now - t < 3600]
            if not _rate_buckets[k]:
                _rate_buckets.pop(k, None)
    with _otp_lock:
        for k in list(_otp.keys()):
            if _otp[k]['exp'] < now:
                _otp.pop(k, None)
        for dct in (_otp_sends, _otp_verify):
            for k in list(dct.keys()):
                dct[k] = [t for t in dct[k] if now - t < 3600]
                if not dct[k]:
                    dct.pop(k, None)
    for k in list(_notify_cool.keys()):
        if now - _notify_cool[k] > 3600:
            _notify_cool.pop(k, None)
    for k in list(_geo_cache.keys()):
        if now - _geo_cache[k][0] > 3600:
            _geo_cache.pop(k, None)
    for k in list(_err_notify.keys()):
        if now - _err_notify[k] > 3600:
            _err_notify.pop(k, None)
    for k in list(_recent_uploads.keys()):
        if now - _recent_uploads[k] > 300:
            _recent_uploads.pop(k, None)
    try:
        _extra_gc(now)
    except NameError:
        pass
    # buang sesi kedaluwarsa dari file
    try:
        with sessions_lock:
            rows = _sess_load()
            keep = [r for r in rows if int(now) - r['last'] < SESSION_TTL]
            if len(keep) != len(rows):
                _sess_save(keep)
    except Exception as e:
        print('[API] purge sesi gagal: ' + str(e))
    return gc.collect()


def clean_storage():
    """Hapus foto bukti > 30 hari, cache avatar > 7 hari, file sementara basi."""
    now = time.time()
    removed = 0
    for folder, max_age in ((F_PROOFS, 30 * 86400), (os.path.join(DATA_DIR, 'avatars'), 7 * 86400)):
        try:
            for name in os.listdir(folder):
                fp = os.path.join(folder, name)
                if os.path.isfile(fp) and now - os.path.getmtime(fp) > max_age:
                    os.remove(fp)
                    removed += 1
        except FileNotFoundError:
            pass
        except Exception as e:
            print('[API] clean_storage ' + folder + ': ' + str(e))
    try:
        keep_m = []
        for ln in _read_lines_safe(F_RCPT_MEDIA):
            p = ln.split('|')
            if len(p) >= 2 and p[1].isdigit() and now - int(p[1]) > 14 * 86400:
                try:
                    os.remove(os.path.join(CHAT_DIR, p[0]))
                    removed += 1
                except FileNotFoundError:
                    pass
            else:
                keep_m.append(ln)
        if os.path.exists(F_RCPT_MEDIA):
            _write_atomic(F_RCPT_MEDIA, ''.join(k + '\n' for k in keep_m))
    except Exception as e:
        print('[API] clean struk lama: ' + str(e))
    try:
        for name in os.listdir(DATA_DIR):
            fp = os.path.join(DATA_DIR, name)
            if os.path.isfile(fp) and ('.tmp.' in name) and now - os.path.getmtime(fp) > 3600:
                os.remove(fp)
                removed += 1
    except Exception as e:
        print('[API] clean tmp: ' + str(e))
    return removed


_maint_started = False


def start_maintenance_threads():
    global _maint_started
    if _maint_started:
        return
    _maint_started = True

    def loop():
        last_clean = 0
        while True:
            time.sleep(300)
            try:
                n = run_gc_cycle()
                if time.time() - last_clean > 86400:
                    last_clean = time.time()
                    print('[API] cleaner: ' + str(clean_storage()) + ' file dihapus')
                print('[API] gc: ' + str(n) + ' objek dibersihkan')
            except Exception as e:
                print('[API] maintenance loop error: ' + str(e))
                _notify_admin_error('maintenance', e)

    def flusher():
        while True:
            time.sleep(60)
            try:
                _chat_flush_state()
            except NameError:
                pass
            except Exception as e:
                print('[API] flush chat state gagal: ' + str(e))

    threading.Thread(target=loop, name='api-gc', daemon=True).start()
    threading.Thread(target=flusher, name='api-flush', daemon=True).start()
    threading.Thread(target=_watchers_loop, name='api-watch', daemon=True).start()
    print('[API] maintenance threads aktif')






# =====================================================================================
#  BLOK C — LIKE, FAVORIT, KERANJANG, CHECK-IN, TERLARIS, RATING, KODE UNIK, STRUK HMAC, SYNC
# =====================================================================================
from shared_locks import receipt_sig

F_LIKES = os.path.join(DATA_DIR, "likes.txt")
F_FAVS = os.path.join(DATA_DIR, "favorites.txt")
F_CART = os.path.join(DATA_DIR, "cart.txt")
F_CHECKIN = os.path.join(DATA_DIR, "checkin.txt")
F_REVIEWS = os.path.join(DATA_DIR, "reviews.txt")
CART_MAX = 20
_soc_cache = {}
_stat_cache = {}


def _soc_rows(path):
    try:
        st = os.stat(path)
        sig = (st.st_mtime_ns, st.st_size)
    except FileNotFoundError:
        return []
    c = _soc_cache.get(path)
    if c and c[0] == sig:
        return c[1]
    rows = []
    with open(path, 'r', encoding='utf-8') as f:
        for ln in f:
            p = ln.rstrip('\n').split('|')
            if len(p) >= 3 and p[0].isdigit():
                rows.append((p[0], p[1], p[2]))
    _soc_cache[path] = (sig, rows)
    return rows


def _soc_write(path, rows):
    _write_atomic(path, ''.join(a + '|' + b + '|' + c + '\n' for a, b, c in rows))
    _soc_cache.pop(path, None)


def _soc_counts(path):
    cnt = {}
    for _, kode, _ in _soc_rows(path):
        cnt[kode] = cnt.get(kode, 0) + 1
    return cnt


def _valid_kode(kode):
    return isinstance(kode, str) and kode in get_all_paket_combined_api()


def _soc_toggle(path, chat, kode):
    with social_lock:
        rows = list(_soc_rows(path))
        if any(r[0] == chat and r[1] == kode for r in rows):
            rows = [r for r in rows if not (r[0] == chat and r[1] == kode)]
            state = False
        else:
            rows.append((chat, kode, str(int(time.time()))))
            state = True
        _soc_write(path, rows)
        return state, sum(1 for r in rows if r[1] == kode)


@app.route('/api/like', methods=['POST'])
@_user_auth
def api_like():
    if not _rate_ok('like', 60, 60):
        return _auth_fail('RATE_LIMIT', 'Terlalu cepat. Pelan-pelan ya.', 429)
    kode = str(_get_json().get('kode', '')).strip()
    if not _valid_kode(kode):
        return jsonify({"status": "ERROR", "message": "Paket tidak ditemukan"}), 404
    liked, count = _soc_toggle(F_LIKES, g.session['chat'], kode)
    return jsonify({"status": "OK", "kode": kode, "liked": liked, "count": count})


@app.route('/api/favorit', methods=['POST'])
@_user_auth
def api_favorit():
    if not _rate_ok('fav', 60, 60):
        return _auth_fail('RATE_LIMIT', 'Terlalu cepat. Pelan-pelan ya.', 429)
    kode = str(_get_json().get('kode', '')).strip()
    if not _valid_kode(kode):
        return jsonify({"status": "ERROR", "message": "Paket tidak ditemukan"}), 404
    fav, count = _soc_toggle(F_FAVS, g.session['chat'], kode)
    return jsonify({"status": "OK", "kode": kode, "fav": fav, "count": count})


@app.route('/api/cart', methods=['POST'])
@_user_auth
def api_cart():
    if not _rate_ok('cart', 60, 60):
        return _auth_fail('RATE_LIMIT', 'Terlalu cepat. Pelan-pelan ya.', 429)
    data = _get_json()
    kode = str(data.get('kode', '')).strip()
    action = str(data.get('action', 'add')).strip().lower()
    chat = g.session['chat']
    if action not in ('add', 'remove'):
        return jsonify({"status": "ERROR", "message": "Aksi tidak valid"}), 400
    if action == 'add' and not _valid_kode(kode):
        return jsonify({"status": "ERROR", "message": "Paket tidak ditemukan"}), 404
    with social_lock:
        rows = list(_soc_rows(F_CART))
        mine = [r for r in rows if r[0] == chat]
        if action == 'add':
            if any(r[1] == kode for r in mine):
                return jsonify({"status": "OK", "in_cart": True, "count": len(mine), "message": "Sudah ada di keranjang"})
            if len(mine) >= CART_MAX:
                return jsonify({"status": "ERROR", "message": "Keranjang penuh (maks " + str(CART_MAX) + " paket)"}), 400
            rows.append((chat, kode, str(int(time.time()))))
            _soc_write(F_CART, rows)
            return jsonify({"status": "OK", "in_cart": True, "count": len(mine) + 1})
        rows = [r for r in rows if not (r[0] == chat and r[1] == kode)]
        _soc_write(F_CART, rows)
        return jsonify({"status": "OK", "in_cart": False, "count": len([r for r in rows if r[0] == chat])})


@app.route('/api/cart/hapus', methods=['POST'])
@_user_auth
def api_cart_hapus():
    kodes = _get_json().get('kodes', [])
    if not isinstance(kodes, list) or len(kodes) > CART_MAX:
        return jsonify({"status": "ERROR", "message": "Daftar paket tidak valid"}), 400
    kodes = {str(k) for k in kodes}
    chat = g.session['chat']
    with social_lock:
        rows = list(_soc_rows(F_CART))
        keep = [r for r in rows if not (r[0] == chat and r[1] in kodes)]
        removed = len(rows) - len(keep)
        if removed:
            _soc_write(F_CART, keep)
    return jsonify({"status": "OK", "removed": removed, "count": len([r for r in keep if r[0] == chat])})


def _social_for(chat):
    likes = _soc_counts(F_LIKES)
    favs = _soc_counts(F_FAVS)
    mine_l = {r[1] for r in _soc_rows(F_LIKES) if r[0] == chat}
    mine_f = [r[1] for r in _soc_rows(F_FAVS) if r[0] == chat]
    cart = [r[1] for r in _soc_rows(F_CART) if r[0] == chat]
    return {"likes": {k: [v, k in mine_l] for k, v in likes.items()}, "fav_counts": favs, "favs": mine_f, "cart": cart}


@app.route('/api/social', methods=['GET'])
@_user_auth
def api_social():
    d = _social_for(g.session['chat'])
    d['status'] = 'OK'
    return jsonify(d)


# ---------- check-in harian ----------
_CHECKIN_BONUS = [1, 1, 2, 2, 3, 3, 5]


def _checkin_row(chat):
    for ln in _read_lines_safe(F_CHECKIN):
        p = ln.split('|')
        if len(p) >= 4 and p[0] == chat:
            try:
                return {'last': p[1], 'streak': int(p[2]), 'total': int(p[3])}
            except ValueError:
                return None
    return None


def _read_lines_safe(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return [ln.strip() for ln in f if ln.strip()]
    except FileNotFoundError:
        return []


def _checkin_status(chat):
    today = datetime.now(WIB).strftime('%Y-%m-%d')
    row = _checkin_row(chat)
    if not row:
        return {"done_today": False, "streak": 0, "next_bonus": _CHECKIN_BONUS[0]}
    yest = (datetime.now(WIB) - timedelta(days=1)).strftime('%Y-%m-%d')
    streak = row['streak'] if row['last'] in (today, yest) else 0
    nxt = _CHECKIN_BONUS[streak % 7] if row['last'] != today else _CHECKIN_BONUS[row['streak'] % 7]
    return {"done_today": row['last'] == today, "streak": streak, "next_bonus": nxt}


@app.route('/api/checkin', methods=['POST'])
@_user_auth
def api_checkin():
    chat = g.session['chat']
    if not _device_claim('checkin', g.session['dev'], chat):
        audit('TUYUL?', chat, 'check-in dari perangkat yang dipakai akun lain')
        return jsonify({"status": "ERROR", "message": "Perangkat ini sudah dipakai akun lain untuk check-in hari ini."}), 403
    with social_lock:
        today = datetime.now(WIB).strftime('%Y-%m-%d')
        yest = (datetime.now(WIB) - timedelta(days=1)).strftime('%Y-%m-%d')
        row = _checkin_row(chat)
        if row and row['last'] == today:
            return jsonify({"status": "ERROR", "code": "ALREADY", "message": "Kamu sudah check-in hari ini. Balik lagi besok!",
                            "streak": row['streak']}), 400
        streak = (row['streak'] + 1) if (row and row['last'] == yest) else 1
        bonus = _CHECKIN_BONUS[(streak - 1) % 7]
        total = (row['total'] if row else 0) + 1
        lines = [ln for ln in _read_lines_safe(F_CHECKIN) if not ln.startswith(chat + '|')]
        lines.append(chat + '|' + today + '|' + str(streak) + '|' + str(total))
        _write_atomic(F_CHECKIN, '\n'.join(lines) + '\n')
    new_total = add_user_points(chat, bonus, "Check-in harian (streak " + str(streak) + ")")
    return jsonify({"status": "OK", "streak": streak, "bonus": bonus, "poin": new_total,
                    "message": "Check-in berhasil! +" + str(bonus) + " poin (streak " + str(streak) + " hari)"})


# ---------- terlaris & rating ----------
def _cached(name, ttl, fn):
    now = time.time()
    c = _stat_cache.get(name)
    if c and now - c[0] < ttl:
        return c[1]
    val = fn()
    _stat_cache[name] = (now, val)
    return val


def _name_to_kode():
    return {v['nama']: k for k, v in get_all_paket_combined_api().items()}


def _calc_terlaris():
    allp = get_all_paket_combined_api()
    n2k = _name_to_kode()
    score = {k: (5 if v.get('is_custom') else 0) for k, v in allp.items()}
    cutoff = time.time() - 30 * 86400
    try:
        with open(F_ORDERS, 'r', encoding='utf-8') as f:
            for ln in f:
                p = ln.split('|')
                if len(p) >= 9 and p[7].strip() == 'BERHASIL' and p[8].strip().isdigit() and int(p[8]) >= cutoff:
                    k = n2k.get(p[4])
                    if k in score:
                        score[k] += 10
    except FileNotFoundError:
        pass
    for ln in _read_lines_safe(os.path.join(DATA_DIR, 'testimoni_grup.txt')):
        p = ln.split('|')
        if len(p) >= 4 and p[0].isdigit() and int(p[0]) >= cutoff:
            k = n2k.get(p[2])
            if k in score:
                score[k] += 3
    for k, v in _soc_counts(F_LIKES).items():
        if k in score:
            score[k] += 2 * v
    for k, v in _soc_counts(F_FAVS).items():
        if k in score:
            score[k] += 3 * v
    ranked = sorted(score.items(), key=lambda x: (-x[1], x[0]))
    return {k: i + 1 for i, (k, sc) in enumerate(ranked[:4])}


def _calc_ratings():
    n2k = _name_to_kode()
    resi_k = {}
    try:
        with open(F_ORDERS, 'r', encoding='utf-8') as f:
            for ln in f:
                p = ln.split('|')
                if len(p) >= 8:
                    resi_k[p[6].strip().upper()] = n2k.get(p[4])
    except FileNotFoundError:
        pass
    agg = {}
    for ln in _read_lines_safe(F_REVIEWS):
        p = ln.split('|')
        if len(p) >= 5 and p[2].isdigit() and 1 <= int(p[2]) <= 5:
            k = resi_k.get(p[4].strip().upper())
            if k:
                a = agg.setdefault(k, [0, 0])
                a[0] += int(p[2])
                a[1] += 1
    return {k: (round(v[0] / v[1], 1), v[1]) for k, v in agg.items()}


def _enrich_paket_list(paket_list):
    likes, favs = _soc_counts(F_LIKES), _soc_counts(F_FAVS)
    ranks = _cached('terlaris', 45, _calc_terlaris)
    rat = _cached('ratings', 60, _calc_ratings)
    newmap = _paket_new_map()
    for p in paket_list:
        k = p['kode']
        p['likes'] = likes.get(k, 0)
        p['favs'] = favs.get(k, 0)
        p['terlaris'] = ranks.get(k, 0)
        r = rat.get(k)
        p['rating'] = r[0] if r else 0
        p['rating_n'] = r[1] if r else 0
        p['is_new'] = k in newmap
    return paket_list


# ---------- kode unik 3 digit ----------
def _pick_unique_code():
    used = set()
    try:
        with open(F_ORDERS, 'r', encoding='utf-8') as f:
            for ln in f:
                p = ln.split('|')
                if len(p) >= 8 and p[7].strip() == 'PENDING':
                    d = ''.join(ch for ch in p[5] if ch.isdigit())
                    if d and '|POIN' not in ln:
                        used.add(int(d) % 1000)
    except FileNotFoundError:
        pass
    free = [c for c in range(101, 500) if c not in used]
    return secrets.choice(free or list(range(101, 500)))


# ---------- struk anti-palsu (HMAC) ----------
_orig_get_order_by_resi = get_order_by_resi
_orig_get_user_orders_list = get_user_orders_list


def get_order_by_resi(resi):
    o = _orig_get_order_by_resi(resi)
    if o and o.get('status') == 'BERHASIL':
        o['receipt'] = receipt_sig(o['resi'], o['chat_id'], o['paket'], o['harga'])
    return o


def get_user_orders_list(chat_id, limit=15):
    lst = _orig_get_user_orders_list(chat_id, limit)
    for o in lst:
        if o.get('status') == 'BERHASIL':
            o['receipt'] = receipt_sig(o['resi'], str(chat_id), o['paket'], o['harga'])
    return lst


@app.route('/api/receipt/verify', methods=['GET'])
def api_receipt_verify():
    if not _rate_ok('receipt', 20, 60):
        return _auth_fail('RATE_LIMIT', 'Terlalu banyak permintaan.', 429)
    resi = request.args.get('resi', '').strip().upper()
    sig = request.args.get('sig', '').strip().upper()
    o = _orig_get_order_by_resi(resi) if resi else None
    if not o or o['status'] != 'BERHASIL':
        return jsonify({"status": "OK", "valid": False, "message": "Struk tidak ditemukan atau belum berhasil."})
    exp = receipt_sig(o['resi'], o['chat_id'], o['paket'], o['harga'])
    ok = bool(sig) and hmac.compare_digest(exp, sig)
    cid = o['chat_id']
    return jsonify({"status": "OK", "valid": ok, "paket": o['paket'] if ok else None, "harga": o['harga'] if ok else None,
                    "tanggal": o['tanggal'] if ok else None, "pembeli": ("User***" + cid[-4:]) if ok else None,
                    "message": "Struk ASLI dan terverifikasi." if ok else "Kode struk TIDAK COCOK. Kemungkinan palsu."})


# ---------- sync real-time ----------
def _sync_version():
    allp = get_all_paket_combined_api()
    stocks = read_stocks()
    fd, _ = read_flashsale()
    c = cfg_get()
    blob = _json_mod.dumps([[(k, v['nama'], v['harga'], v['poin'], stocks.get(k)) for k, v in sorted(allp.items())],
                            fd, c.get('announcement_id'), c.get('maintenance'), c.get('dana'), c.get('qris_url')], default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:12]


@app.route('/api/sync', methods=['GET'])
def api_sync():
    c = cfg_public()
    fd, fsisa = read_flashsale()
    out = {"status": "OK", "ver": _sync_version(), "maintenance": bool(c['maintenance']), "maintenance_msg": c['maintenance_msg'],
           "announcement": c['announcement'], "announcement_id": c['announcement_id'], "flash": [fd, fsisa],
           "server_time": int(time.time()), "build": _build_version(),
           "pay_down": {"dana": bool(c["dana_down"]), "gopay": bool(c["gopay_down"]), "qris": bool(c["qris_down"])},
           "config": {k: c[k] for k in ('dana', 'gopay', 'atas_nama', 'qris_url', 'admin_wa', 'admin_tg')}}
    sess = _auth_session()
    if sess:
        chat = sess['chat']
        out['me'] = {"chat_id": chat, "poin": read_points(chat), "checkin": _checkin_status(chat), "is_admin": chat == ADMIN_CHAT_ID}
        try:
            out['me']['chat_unread'] = chat_presence_touch_user(chat)
            if chat == ADMIN_CHAT_ID:
                out['me']['admin_unread'] = chat_admin_unread_total()
                chat_presence_touch_admin()
        except NameError:
            pass
    return jsonify(out)




# =====================================================================================
#  BLOK D — CHAT USER <-> ADMIN (ceklis ala WhatsApp, lampiran, avatar, jembatan Telegram)
#  chat_messages.txt : id|ts|thread|sender|kind|text|media|fname|size
#      sender: u (user) / a (admin) / s (sistem)   kind: text / image / file / order
#  chat_state.txt    : thread|role|delivered_upto|read_upto|last_seen
# =====================================================================================
F_CHAT = os.path.join(DATA_DIR, "chat_messages.txt")
F_CHAT_STATE = os.path.join(DATA_DIR, "chat_state.txt")
CHAT_DIR = os.path.join(DATA_DIR, "chat_media")
ONLINE_WINDOW = 30
CHAT_MAX_TEXT = 2000
CHAT_MAX_FILE = 20 * 1024 * 1024
_IMG_EXT = {'jpg', 'jpeg', 'png', 'webp', 'gif'}
_EXT_USER = _IMG_EXT | {'pdf', 'txt', 'zip', 'docx', 'xlsx', 'mp4', 'csv'}
_EXT_ADMIN = _EXT_USER | {'rar', '7z', 'apk', 'lua', 'json', 'js', 'py', 'mp3', 'm4a', 'ogg', 'doc', 'xls', 'ppt', 'pptx', 'zip'}
_EXT_BLOCK = {'html', 'htm', 'svg', 'exe', 'bat', 'cmd', 'sh', 'php', 'jsp', 'scr', 'com', 'dll', 'msi'}
_MAGIC = {'jpg': (b'\xff\xd8\xff',), 'jpeg': (b'\xff\xd8\xff',), 'png': (b'\x89PNG\r\n\x1a\n',),
          'gif': (b'GIF87a', b'GIF89a'), 'webp': (b'RIFF',)}
_chat = {'sig': None, 'msgs': [], 'by': {}, 'next': 1}
_cst = {'sig': None, 'rows': {}, 'dirty': False}
_adm_seen = [0.0]


def _enc(s):
    return str(s).replace('\\', '\\\\').replace('\n', '\\n').replace('\r', '').replace('|', '\\p')


def _dec(s):
    return re.sub(r'\\(.)', lambda m: {'n': '\n', 'p': '|', '\\': '\\'}.get(m.group(1), m.group(1)), s)


def _file_sig(path):
    try:
        st = os.stat(path)
        return (st.st_mtime_ns, st.st_size)
    except FileNotFoundError:
        return None


def _chat_load():
    with chat_lock:
        sig = _file_sig(F_CHAT)
        if sig != _chat['sig']:
            msgs, by, nxt = [], {}, 1
            if sig is not None:
                with open(F_CHAT, 'r', encoding='utf-8') as f:
                    for ln in f:
                        p = ln.rstrip('\n').split('|')
                        if len(p) < 9 or not p[0].isdigit():
                            continue
                        try:
                            m = {'id': int(p[0]), 'ts': int(p[1]), 'thread': p[2], 'sender': p[3], 'kind': p[4],
                                 'text': _dec(p[5]), 'media': p[6], 'fname': _dec(p[7]), 'size': int(p[8] or 0)}
                        except ValueError:
                            continue
                        msgs.append(m)
                        by.setdefault(m['thread'], []).append(m)
                        nxt = max(nxt, m['id'] + 1)
            _chat.update(sig=sig, msgs=msgs, by=by, next=nxt)
        return _chat


def _chat_append(thread, sender, kind, text='', media='', fname='', size=0):
    with chat_lock:
        c = _chat_load()
        m = {'id': c['next'], 'ts': int(time.time()), 'thread': str(thread), 'sender': sender, 'kind': kind,
             'text': str(text)[:CHAT_MAX_TEXT], 'media': media, 'fname': fname, 'size': int(size)}
        line = '|'.join([str(m['id']), str(m['ts']), m['thread'], sender, kind, _enc(m['text']), media, _enc(fname), str(m['size'])]) + '\n'
        with _safe_lock('chat'):
            with open(F_CHAT, 'a', encoding='utf-8') as f:
                f.write(line)
        c['msgs'].append(m)
        c['by'].setdefault(m['thread'], []).append(m)
        c['next'] = m['id'] + 1
        c['sig'] = _file_sig(F_CHAT)
        return m


def _cs_load():
    with chat_lock:
        sig = _file_sig(F_CHAT_STATE)
        if sig != _cst['sig'] and not _cst['dirty']:
            rows = {}
            if sig is not None:
                with open(F_CHAT_STATE, 'r', encoding='utf-8') as f:
                    for ln in f:
                        p = ln.rstrip('\n').split('|')
                        if len(p) >= 5 and p[1] in ('u', 'a'):
                            try:
                                rows[(p[0], p[1])] = {'deliv': int(p[2]), 'read': int(p[3]), 'seen': float(p[4])}
                            except ValueError:
                                continue
            _cst['rows'] = rows
            _cst['sig'] = sig
        return _cst['rows']


def _cs(thread, role):
    rows = _cs_load()
    return rows.setdefault((str(thread), role), {'deliv': 0, 'read': 0, 'seen': 0.0})


def _cs_save():
    with chat_lock:
        rows = _cst['rows']
        text = ''.join(t + '|' + r + '|' + str(v['deliv']) + '|' + str(v['read']) + '|' + str(int(v['seen'])) + '\n' for (t, r), v in rows.items())
        with _safe_lock('chat_state'):
            _write_atomic(F_CHAT_STATE, text)
        _cst['dirty'] = False
        _cst['sig'] = _file_sig(F_CHAT_STATE)


def _calc_acc_ts():
    d = {}
    for ln in _read_lines_safe(F_ORDERS):
        p = ln.split('|')
        if len(p) >= 9 and p[7].strip() == 'BERHASIL' and p[8].strip().isdigit():
            d[p[0]] = max(d.get(p[0], 0), int(p[8]))
    return d


def _chat_flush_state():
    if _cst['dirty']:
        _cs_save()


def _thread_max(thread, sender):
    ids = [m['id'] for m in _chat_load()['by'].get(str(thread), []) if m['sender'] in sender]
    return max(ids) if ids else 0


def _online(role, thread=None):
    now = time.time()
    if role == 'a':
        return now - _adm_seen[0] < ONLINE_WINDOW
    return now - _cs(thread, 'u')['seen'] < ONLINE_WINDOW


def chat_presence_touch_user(thread):
    """User terlihat online -> semua pesan admin/sistem 'sampai' di perangkatnya. Return jumlah belum dibaca."""
    with chat_lock:
        st = _cs(thread, 'u')
        st['seen'] = time.time()
        mx = _thread_max(thread, ('a', 's'))
        if mx > st['deliv']:
            st['deliv'] = mx
            _cst['dirty'] = True
        return sum(1 for m in _chat_load()['by'].get(str(thread), []) if m['sender'] in ('a', 's') and m['id'] > st['read'])


def chat_presence_touch_admin():
    with chat_lock:
        _adm_seen[0] = time.time()
        for thread in list(_chat_load()['by'].keys()):
            st = _cs(thread, 'a')
            mx = _thread_max(thread, ('u', 's'))
            if mx > st['deliv']:
                st['deliv'] = mx
                _cst['dirty'] = True


def chat_admin_unread_total():
    tot = 0
    for thread, lst in _chat_load()['by'].items():
        rd = _cs(thread, 'a')['read']
        tot += sum(1 for m in lst if m['sender'] in ('u', 's') and m['id'] > rd)
    return tot


def _order_info(resi):
    o = get_order_by_resi(resi)
    if not o:
        return None
    return {'resi': o['resi'], 'paket': o['paket'], 'harga': o['harga'], 'status': o['status'], 'metode': o.get('metode', ''),
            'receipt': o.get('receipt', '')}


def _msg_out(m, viewer):
    d = {'id': m['id'], 'ts': m['ts'], 'sender': m['sender'], 'kind': m['kind'], 'text': m['text'],
         'media': m['media'], 'fname': m['fname'], 'size': m['size']}
    if m['kind'] == 'order':
        d['order'] = _order_info(m['text'])
    if m['sender'] == viewer:
        peer = 'a' if viewer == 'u' else 'u'
        ps = _cs(m['thread'], peer)
        d['st'] = 'read' if m['id'] <= ps['read'] else ('delivered' if m['id'] <= ps['deliv'] else 'sent')
    return d


def _my_msgs(thread, viewer, after, limit=100):
    lst = _chat_load()['by'].get(str(thread), [])
    new = [m for m in lst if m['id'] > after]
    if after == 0:
        new = new[-limit:]
    st_map, omap = {}, {}
    for m in lst[-60:]:
        if m['sender'] == viewer:
            st_map[m['id']] = _msg_out(m, viewer)['st']
        if m['kind'] == 'order' and m['text'] not in omap:
            omap[m['text']] = _order_info(m['text'])
    return [_msg_out(m, viewer) for m in new], st_map, omap


def _tg_name_of(thread):
    r = user_map_get(thread) or {}
    nm = r.get('nama') or 'User'
    return nm, r.get('username', '')


_tg_notify_cool = {}


def _tg_api(method, data=None, files=None, timeout=20):
    try:
        if not TELEGRAM_TOKEN:
            return False
        r = req.post('https://api.telegram.org/bot' + TELEGRAM_TOKEN + '/' + method, data=data, files=files, timeout=timeout)
        return r.status_code == 200
    except Exception as e:
        print('[API] telegram ' + method + ' gagal: ' + str(e))
        return False


def _chat_notify_admin(thread, m):
    try:
        if _online('a'):
            return
        nm, un = _tg_name_of(thread)
        body = m['text'] if m['kind'] in ('text',) else ('📎 ' + (m['fname'] or 'file') if m['kind'] in ('image', 'file') else '🧾 Bukti pembayaran masuk: ' + m['text'])
        if m['kind'] in ('image', 'file') and m['text']:
            body += '\n' + m['text']
        txt = ("💬 <b>Chat APK</b> — " + _esc(nm) + (" (@" + _esc(un) + ")" if un else "") + "\n"
               "🆔 <code>" + thread + "</code>\n\n" + _esc(body) + "\n\n↩️ <i>Balas (reply) pesan ini untuk membalas user.</i>\n🧵 TID:" + thread)
        send_message_to_telegram(ADMIN_TELEGRAM_ID, txt)
        if m['kind'] in ('image', 'file') and m['media']:
            fp = os.path.join(CHAT_DIR, m['media'])
            if os.path.isfile(fp):
                with open(fp, 'rb') as f:
                    _tg_api('sendDocument', {'chat_id': ADMIN_TELEGRAM_ID, 'caption': '🧵 TID:' + thread + '\n' + (m['fname'] or '')},
                            {'document': (m['fname'] or m['media'], f)}, timeout=40)
    except Exception as e:
        print('[API] notif chat ke admin gagal: ' + str(e))


def _chat_notify_user(thread, m):
    try:
        now = time.time()
        if _online('u', thread) or now - _tg_notify_cool.get(thread, 0) < 300:
            return
        _tg_notify_cool[thread] = now
        body = m['text'] if m['kind'] == 'text' else '📎 Admin mengirim file: ' + (m['fname'] or 'lampiran')
        send_message_to_telegram(thread, "💬 <b>Pesan baru dari Admin Pakel Store</b>\n\n" + _esc(body[:300]) + "\n\nBuka APK → menu <b>Chat</b> untuk membalas.")
    except Exception as e:
        print('[API] notif chat ke user gagal: ' + str(e))


def chat_user_post(thread, text='', media='', fname='', size=0, kind='text'):
    m = _chat_append(thread, 'u', kind, text, media, fname, size)
    if _online('a'):
        with chat_lock:
            st = _cs(thread, 'a')
            st['deliv'] = max(st['deliv'], m['id'])
            _cst['dirty'] = True
    threading.Thread(target=_chat_notify_admin, args=(thread, m), daemon=True).start()
    return m


def chat_admin_post(thread, text='', media='', fname='', size=0, kind='text', notify_user=True):
    m = _chat_append(thread, 'a', kind, text, media, fname, size)
    if _online('u', thread):
        with chat_lock:
            st = _cs(thread, 'u')
            st['deliv'] = max(st['deliv'], m['id'])
            _cst['dirty'] = True
    if notify_user:
        threading.Thread(target=_chat_notify_user, args=(thread, m), daemon=True).start()
    return m


def _chat_order_card(thread, resi):
    thread = str(thread)
    for m in _chat_load()['by'].get(thread, []):
        if m['kind'] == 'order' and m['text'] == resi:
            return m
    m = _chat_append(thread, 's', 'order', resi)
    threading.Thread(target=_chat_notify_admin, args=(thread, m), daemon=True).start()
    return m


def _clean_fname(n):
    n = os.path.basename(str(n or 'file')).replace('\x00', '')
    n = re.sub(r'[^A-Za-z0-9._\- ()]', '_', n).strip(' .')
    return (n or 'file')[:80]


def _chat_save_upload(sender):
    """Validasi + simpan lampiran. Return (media, fname, size, kind) atau (None, pesan_error, status, None)."""
    f = request.files.get('file')
    if not f or not f.filename:
        return None, 'File tidak ditemukan', 400, None
    fname = _clean_fname(f.filename)
    ext = fname.rsplit('.', 1)[-1].lower() if '.' in fname else ''
    allowed = _EXT_ADMIN if sender == 'a' else _EXT_USER
    if ext in _EXT_BLOCK or ext not in allowed:
        return None, 'Tipe file .' + (ext or '?') + ' tidak diizinkan', 400, None
    data = f.read(CHAT_MAX_FILE + 1)
    if len(data) > CHAT_MAX_FILE:
        return None, 'Ukuran file maksimal 20 MB', 413, None
    if not data:
        return None, 'File kosong', 400, None
    if ext in _MAGIC and not any(data.startswith(s) for s in _MAGIC[ext]):
        return None, 'Isi file tidak cocok dengan tipenya', 400, None
    os.makedirs(CHAT_DIR, exist_ok=True)
    media = secrets.token_hex(8) + '.' + ext
    _atomic = os.path.join(CHAT_DIR, media)
    with open(_atomic + '.part', 'wb') as out:
        out.write(data)
    os.replace(_atomic + '.part', _atomic)
    return media, fname, len(data), ('image' if ext in _IMG_EXT else 'file')


def _int_arg(name, default=0):
    try:
        return max(0, int(request.args.get(name, default)))
    except (TypeError, ValueError):
        return default


# ---------- endpoint USER ----------
@app.route('/api/chat/sync', methods=['GET'])
@_user_auth
def api_chat_sync():
    thread = g.session['chat']
    chat_presence_touch_user(thread)
    msgs, st_map, omap = _my_msgs(thread, 'u', _int_arg('after'))
    return jsonify({"status": "OK", "msgs": msgs, "st_map": st_map, "orders": omap,
                    "peer": {"online": _online('a'), "last_seen": int(_adm_seen[0])}})


@app.route('/api/chat/send', methods=['POST'])
@_user_auth
def api_chat_send():
    if not _rate_ok('chat_send', 40, 60):
        return _auth_fail('RATE_LIMIT', 'Terlalu cepat mengirim pesan. Tunggu sebentar.', 429)
    text = str(_get_json().get('text', '')).strip()
    if not text or len(text) > CHAT_MAX_TEXT:
        return jsonify({"status": "ERROR", "message": "Pesan kosong atau lebih dari " + str(CHAT_MAX_TEXT) + " karakter"}), 400
    m = chat_user_post(g.session['chat'], text)
    return jsonify({"status": "OK", "msg": _msg_out(m, 'u')})


@app.route('/api/chat/upload', methods=['POST'])
@_user_auth
def api_chat_upload():
    if not _rate_ok('chat_upload', 10, 60):
        return _auth_fail('RATE_LIMIT', 'Terlalu banyak unggahan. Tunggu sebentar.', 429)
    media, fname, size, kind = _chat_save_upload('u')
    if media is None:
        return jsonify({"status": "ERROR", "message": fname}), size
    cap = _clean_field(request.form.get('text', ''), 300)
    m = chat_user_post(g.session['chat'], cap, media, fname, size, kind)
    return jsonify({"status": "OK", "msg": _msg_out(m, 'u')})


@app.route('/api/chat/mark-read', methods=['POST'])
@_user_auth
def api_chat_mark_read():
    thread = g.session['chat']
    try:
        upto = int(_get_json().get('upto', 0))
    except (TypeError, ValueError):
        upto = 0
    with chat_lock:
        st = _cs(thread, 'u')
        st['seen'] = time.time()
        upto = min(upto, _thread_max(thread, ('a', 's')))
        if upto > st['read']:
            st['read'] = upto
            st['deliv'] = max(st['deliv'], upto)
            _cs_save()
    return jsonify({"status": "OK", "read": st['read']})


def _send_media(name, thread, admin):
    if not re.fullmatch(r'[0-9a-f]{16}\.[a-z0-9]{2,5}', name):
        return jsonify({"status": "ERROR", "message": "Berkas tidak valid"}), 400
    m = next((x for x in reversed(_chat_load()['msgs']) if x['media'] == name), None)
    if not m or (not admin and m['thread'] != thread):
        return jsonify({"status": "ERROR", "message": "Berkas tidak ditemukan"}), 404
    ext = name.rsplit('.', 1)[-1]
    from flask import send_from_directory
    return send_from_directory(CHAT_DIR, name, as_attachment=(ext not in _IMG_EXT), download_name=m['fname'] or name)


@app.route('/api/chat/media/<name>', methods=['GET'])
@_user_auth
def api_chat_media(name):
    return _send_media(name, g.session['chat'], False)


# ---------- endpoint ADMIN (token admin) ----------
def _admin_guard():
    if not _admin_verify_token(request):
        return jsonify({"status": "UNAUTHORIZED"}), 401
    chat_presence_touch_admin()
    return None


@app.route('/api/admin/chat/threads', methods=['GET'])
def api_admin_chat_threads():
    bad = _admin_guard()
    if bad:
        return bad
    out = []
    accmap = _cached('acc_ts', 20, _calc_acc_ts)
    for thread, lst in _chat_load()['by'].items():
        last = lst[-1]
        rd = _cs(thread, 'a')['read']
        nm, un = _tg_name_of(thread)
        prev = last['text'] if last['kind'] == 'text' else ('📎 ' + (last['fname'] or 'file') if last['kind'] in ('image', 'file') else '🧾 Order ' + last['text'])
        acc_ts = accmap.get(thread, 0)
        out.append({'thread': thread, 'nama': nm, 'username': un, 'last_text': prev[:80], 'last_ts': last['ts'],
                    'last_acc_ts': acc_ts, 'acc_new': bool(acc_ts and time.time() - acc_ts < 86400),
                    'unread': sum(1 for m in lst if m['sender'] in ('u', 's') and m['id'] > rd),
                    'online': _online('u', thread), 'last_seen': int(_cs(thread, 'u')['seen'])})
    out.sort(key=lambda x: -x['last_ts'])
    return jsonify({"status": "OK", "threads": out[:200], "admin_unread": chat_admin_unread_total()})


@app.route('/api/admin/chat/messages', methods=['GET'])
def api_admin_chat_messages():
    bad = _admin_guard()
    if bad:
        return bad
    thread = request.args.get('thread', '').strip()
    if not re.fullmatch(r'\d{8,15}', thread):
        return jsonify({"status": "ERROR", "message": "thread tidak valid"}), 400
    msgs, st_map, omap = _my_msgs(thread, 'a', _int_arg('after'))
    nm, un = _tg_name_of(thread)
    acc = None
    try:
        for ln in reversed(_read_lines_safe(F_ORDERS)):
            p = ln.split('|')
            if len(p) >= 8 and p[0] == thread and p[7].strip() == 'BERHASIL':
                acc = {'resi': p[6], 'paket': p[4], 'harga': p[5], 'tanggal': p[1]}
                break
    except Exception as e:
        print('[API] banner acc gagal: ' + str(e))
    return jsonify({"status": "OK", "msgs": msgs, "st_map": st_map, "orders": omap, "nama": nm, "username": un, "last_acc_order": acc,
                    "peer": {"online": _online('u', thread), "last_seen": int(_cs(thread, 'u')['seen'])}})


@app.route('/api/admin/chat/send', methods=['POST'])
def api_admin_chat_send():
    bad = _admin_guard()
    if bad:
        return bad
    d = _get_json()
    thread = str(d.get('thread', '')).strip()
    text = str(d.get('text', '')).strip()
    if not re.fullmatch(r'\d{8,15}', thread) or not text or len(text) > CHAT_MAX_TEXT:
        return jsonify({"status": "ERROR", "message": "thread/pesan tidak valid"}), 400
    m = chat_admin_post(thread, text)
    return jsonify({"status": "OK", "msg": _msg_out(m, 'a')})


@app.route('/api/admin/chat/upload', methods=['POST'])
def api_admin_chat_upload():
    bad = _admin_guard()
    if bad:
        return bad
    thread = request.form.get('thread', '').strip()
    if not re.fullmatch(r'\d{8,15}', thread):
        return jsonify({"status": "ERROR", "message": "thread tidak valid"}), 400
    media, fname, size, kind = _chat_save_upload('a')
    if media is None:
        return jsonify({"status": "ERROR", "message": fname}), size
    m = chat_admin_post(thread, _clean_field(request.form.get('text', ''), 300), media, fname, size, kind)
    return jsonify({"status": "OK", "msg": _msg_out(m, 'a')})


@app.route('/api/admin/chat/mark-read', methods=['POST'])
def api_admin_chat_mark_read():
    bad = _admin_guard()
    if bad:
        return bad
    d = _get_json()
    thread = str(d.get('thread', '')).strip()
    if not re.fullmatch(r'\d{8,15}', thread):
        return jsonify({"status": "ERROR", "message": "thread tidak valid"}), 400
    try:
        upto = int(d.get('upto', 0))
    except (TypeError, ValueError):
        upto = 0
    with chat_lock:
        st = _cs(thread, 'a')
        upto = min(upto, _thread_max(thread, ('u', 's')))
        if upto > st['read']:
            st['read'] = upto
            st['deliv'] = max(st['deliv'], upto)
            _cs_save()
    return jsonify({"status": "OK", "read": st['read']})


@app.route('/api/admin/chat/media/<name>', methods=['GET'])
def api_admin_chat_media(name):
    bad = _admin_guard()
    if bad:
        return bad
    return _send_media(name, '', True)


def chat_admin_post_file(thread, fname, data, caption=''):
    """Dipakai bot: admin membalas lewat Telegram dengan file -> masuk chat APK. Return (ok, pesan)."""
    fname = _clean_fname(fname)
    ext = fname.rsplit('.', 1)[-1].lower() if '.' in fname else ''
    if ext in _EXT_BLOCK or ext not in _EXT_ADMIN:
        return False, 'Tipe file .' + (ext or '?') + ' tidak diizinkan'
    if not data or len(data) > CHAT_MAX_FILE:
        return False, 'File kosong atau lebih dari 20 MB'
    if ext in _MAGIC and not any(data.startswith(m) for m in _MAGIC[ext]):
        return False, 'Isi file tidak cocok dengan tipenya'
    os.makedirs(CHAT_DIR, exist_ok=True)
    media = secrets.token_hex(8) + '.' + ext
    path = os.path.join(CHAT_DIR, media)
    with open(path + '.part', 'wb') as f:
        f.write(data)
    os.replace(path + '.part', path)
    chat_admin_post(str(thread), _clean_field(caption, 300), media, fname, len(data), 'image' if ext in _IMG_EXT else 'file')
    return True, 'ok'


# ---------- FOTO PROFIL KUSTOM (ala Gmail): user_avatars/<chat_id>.jpg ----------
USER_AV_DIR = os.path.join(DATA_DIR, 'user_avatars')


def _custom_avatar_path(cid):
    return os.path.join(USER_AV_DIR, str(cid) + '.jpg')


@app.route('/api/user/upload-avatar', methods=['POST'])
@_user_auth
def api_user_upload_avatar():
    if not _rate_ok('upl_avatar', 6, 600):
        return _auth_fail('RATE_LIMIT', 'Terlalu sering ganti foto. Coba lagi beberapa menit lagi.', 429)
    f = request.files.get('file')
    if not f or not f.filename:
        return jsonify({"status": "ERROR", "message": "Pilih foto dulu"}), 400
    data = f.read(3 * 1024 * 1024 + 1)
    if len(data) > 3 * 1024 * 1024:
        return jsonify({"status": "ERROR", "message": "Foto maksimal 3 MB"}), 413
    if not (data[:3] == b'\xff\xd8\xff' or data[:8] == b'\x89PNG\r\n\x1a\n' or (data[:4] == b'RIFF' and data[8:12] == b'WEBP')):
        return jsonify({"status": "ERROR", "message": "Format harus JPG / PNG / WEBP"}), 400
    chat = g.session['chat']
    try:
        from PIL import Image
        import io as _io
        im = Image.open(_io.BytesIO(data))
        im.load()
        im = im.convert('RGB')
        w, h = im.size
        side = min(w, h)
        im = im.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side)).resize((320, 320))
        buf = _io.BytesIO()
        im.save(buf, format='JPEG', quality=86, optimize=True)
        out = buf.getvalue()
    except Exception as e:
        print('[API] upload-avatar gagal diproses: ' + str(e))
        return jsonify({"status": "ERROR", "message": "Foto tidak bisa diproses, coba foto lain"}), 400
    os.makedirs(USER_AV_DIR, exist_ok=True)
    path = _custom_avatar_path(chat)
    with _safe_lock('user_avatar_' + chat):
        for old in os.listdir(USER_AV_DIR):            # bersihkan file lama milik user ini
            if old.startswith(chat + '.') and old != chat + '.jpg':
                try:
                    os.remove(os.path.join(USER_AV_DIR, old))
                except OSError as e:
                    print('[API] hapus avatar lama gagal: ' + str(e))
        _write_atomic_bytes(path, out)
    audit('AVATAR', chat, 'upload ' + str(len(out)) + ' B')
    return jsonify({"status": "OK", "v": int(os.path.getmtime(path)), "size": len(out)})


@app.route('/api/user/remove-avatar', methods=['POST'])
@_user_auth
def api_user_remove_avatar():
    p = _custom_avatar_path(g.session['chat'])
    try:
        if os.path.isfile(p):
            os.remove(p)
    except OSError as e:
        print('[API] remove-avatar gagal: ' + str(e))
        return jsonify({"status": "ERROR", "message": "Gagal menghapus foto"}), 500
    return jsonify({"status": "OK"})


# ---------- avatar (foto profil Telegram, di-cache) ----------
@app.route('/api/user/avatar/<cid>', methods=['GET'], endpoint='api_user_avatar')
@app.route('/api/avatar/<cid>', methods=['GET'])
def api_avatar(cid):
    if not re.fullmatch(r'\d{8,15}', cid):
        return jsonify({"status": "ERROR"}), 400
    sess = _auth_session()
    is_admin_tok = _admin_verify_token(request)
    if not is_admin_tok and not (sess and (sess['chat'] == cid or cid == ADMIN_CHAT_ID)):
        return jsonify({"status": "UNAUTHORIZED"}), 401
    if not _rate_ok('avatar', 60, 60):
        return jsonify({"status": "ERROR"}), 429
    cust = _custom_avatar_path(cid)
    if os.path.isfile(cust):                                  # foto kustom user menang atas foto Telegram
        from flask import send_file as _sf
        resp = _sf(cust, mimetype='image/jpeg')
        resp.headers['Cache-Control'] = 'private, max-age=60'
        return resp
    os.makedirs(os.path.join(DATA_DIR, 'avatars'), exist_ok=True)
    fp = os.path.join(DATA_DIR, 'avatars', cid + '.jpg')
    none = os.path.join(DATA_DIR, 'avatars', cid + '.none')
    now = time.time()
    fresh = os.path.isfile(fp) and now - os.path.getmtime(fp) < 86400
    if not fresh and not (os.path.isfile(none) and now - os.path.getmtime(none) < 21600) and TELEGRAM_TOKEN:
        try:
            r = req.get('https://api.telegram.org/bot' + TELEGRAM_TOKEN + '/getUserProfilePhotos', params={'user_id': cid, 'limit': 1}, timeout=6).json()
            photos = (r.get('result') or {}).get('photos') or []
            if photos:
                sizes = photos[0]
                fid = sizes[min(1, len(sizes) - 1)]['file_id']
                gf = req.get('https://api.telegram.org/bot' + TELEGRAM_TOKEN + '/getFile', params={'file_id': fid}, timeout=6).json()
                path = gf['result']['file_path']
                img = req.get('https://api.telegram.org/file/bot' + TELEGRAM_TOKEN + '/' + path, timeout=10).content
                if img[:3] == b'\xff\xd8\xff':
                    _write_atomic_bytes(fp, img)
                    fresh = True
            if not fresh:
                open(none, 'w').close()
        except Exception as e:
            print('[API] avatar gagal: ' + str(e))
            try:
                open(none, 'w').close()
            except OSError:
                pass
    if os.path.isfile(fp):
        from flask import send_file
        resp = send_file(fp, mimetype='image/jpeg')
        resp.headers['Cache-Control'] = 'private, max-age=3600'
        return resp
    return jsonify({"status": "ERROR", "message": "Tidak ada foto"}), 404


def _write_atomic_bytes(path, data):
    tmp = path + '.tmp.' + str(threading.get_ident())
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)




# =====================================================================================
#  BLOK E — ADMIN EXTRAS: CONFIG, MAINTENANCE, BACKUP, CEK SEHAT, EXEC-CMD, WISHLIST RESTOCK
# =====================================================================================
F_CMD_AUDIT = os.path.join(DATA_DIR, "cmd_audit.txt")
F_LAST_BACKUP = os.path.join(DATA_DIR, "last_backup.txt")


def send_backup_to_admin(reason='manual', daily=False):
    """Kirim SEMUA file data (ZIP, dipecah <45MB) ke Telegram admin. Return jumlah ZIP terkirim."""
    parts = build_backup_zips(label='' if daily else time.strftime('%H%M%S', time.gmtime(time.time() + 7 * 3600)))
    sent = 0
    for name, data in parts:
        ok = _tg_api('sendDocument', {'chat_id': ADMIN_TELEGRAM_ID, 'caption': '🗄️ Backup data (' + reason + ') — ' + _wib_now()},
                     {'document': (name, data)}, timeout=60)
        sent += 1 if ok else 0
    if sent:
        try:
            _write_atomic(F_LAST_BACKUP, str(int(time.time())))
        except Exception as e:
            print('[API] tulis last_backup gagal: ' + str(e))
    return sent, len(parts)


def _wishlist_alert(old, new):
    from shared_locks import favorite_users_of, stocks_restocked_from_zero
    kodes = stocks_restocked_from_zero(old, new)
    if not kodes:
        return
    allp = get_all_paket_combined_api()

    def run():
        for k in kodes:
            nama = allp.get(k, {}).get('nama', k)
            for uid in favorite_users_of(k)[:300]:
                try:
                    _api_write_inbox(uid, 'restock', '🔥 Favoritmu restock!', nama + ' tersedia lagi. Buruan order!')
                    send_message_to_telegram(uid, "🔥 <b>FAVORITMU RESTOCK!</b>\n\n📦 " + _esc(nama) + " tersedia lagi.\nBuruan order sebelum habis lagi!")
                    time.sleep(0.05)
                except Exception as e:
                    print('[API] wishlist alert gagal: ' + str(e))

    threading.Thread(target=run, daemon=True).start()


_write_stocks_dict_raw = _write_stocks_dict


def _write_stocks_dict(stocks):
    old = read_stocks()
    _write_stocks_dict_raw(stocks)
    try:
        _wishlist_alert(old, stocks)
    except Exception as e:
        print('[API] wishlist hook gagal: ' + str(e))


def _extra_gc(now):
    for k in list(_pw_ok.keys()):
        if _pw_ok[k] < now:
            _pw_ok.pop(k, None)
    for k in list(_reset_tok.keys()):
        if _reset_tok[k]['exp'] < now:
            _reset_tok.pop(k, None)
    for k in list(_lock_until.keys()):
        if _lock_until[k] < now:
            _lock_until.pop(k, None)
    for dct in (_pw_fail, _pw_fail_chat):
        for k in list(dct.keys()):
            dct[k] = [t for t in dct[k] if now - t < 3600]
            if not dct[k]:
                dct.pop(k, None)
    for k in list(_pw_alert_cool.keys()):
        if now - _pw_alert_cool[k] > 3600:
            _pw_alert_cool.pop(k, None)
    for k in list(_tg_notify_cool.keys()):
        if now - _tg_notify_cool[k] > 3600:
            _tg_notify_cool.pop(k, None)
    _stat_cache.clear()


def health_report():
    L = []
    up = int(time.time() - _BOOT_TS)
    L.append('⏱ Uptime        : ' + str(up // 3600) + 'j ' + str(up % 3600 // 60) + 'm')
    rss = '?'
    try:
        with open('/proc/self/status', 'r') as f:
            for ln in f:
                if ln.startswith('VmRSS'):
                    rss = str(int(ln.split()[1]) // 1024) + ' MB'
    except Exception:
        try:
            import resource
            rss = str(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024) + ' MB (maks)'
        except Exception as e:
            rss = 'tidak tersedia (' + str(e) + ')'
    L.append('🧠 RAM proses    : ' + rss)
    try:
        du = shutil.disk_usage(DATA_DIR)
        L.append('💾 Disk          : ' + str(du.used // 1048576) + ' / ' + str(du.total // 1048576) + ' MB terpakai')
    except Exception as e:
        L.append('💾 Disk          : gagal (' + str(e) + ')')
    L.append('🧵 Thread aktif  : ' + str(threading.active_count()))
    pend = sum(1 for ln in _read_lines_safe(F_ORDERS) if ln.split('|')[7:8] == ['PENDING'])
    L.append('📦 Order pending : ' + str(pend))
    L.append('👥 User terdaftar: ' + str(len(_read_user_ids())) + ' | akun: ' + str(len(_acc_load())))
    now = int(time.time())
    L.append('🔐 Sesi aktif    : ' + str(sum(1 for r in _sess_load() if now - r['last'] < SESSION_TTL)) + ' | OTP aktif: ' + str(len(_otp)))
    try:
        L.append('💬 Chat belum dibaca admin: ' + str(chat_admin_unread_total()))
    except Exception as e:
        L.append('💬 Chat: gagal (' + str(e) + ')')
    L.append('🚧 Maintenance   : ' + ('AKTIF' if cfg_get().get('maintenance') else 'mati'))
    L.append('🧱 Firewall      : ' + str(len(_fw_block)) + ' IP diblokir')
    lb = _read_lines_safe(F_LAST_BACKUP)
    L.append('🗄 Backup terakhir: ' + (datetime.fromtimestamp(int(lb[0]), WIB).strftime('%d-%m %H:%M WIB') if lb and lb[0].isdigit() else 'belum ada'))
    L.append('🤖 Modul bot     : ' + ('termuat' if sys.modules.get('pakeltest') else 'TIDAK termuat'))
    try:
        rc = app.test_client().get('/')
        L.append('🌐 Self-test API : HTTP ' + str(rc.status_code))
    except Exception as e:
        L.append('🌐 Self-test API : GAGAL ' + str(e))
    errs = len(_read_lines_safe(F_ERROR_LOG_API))
    L.append('⚠️ Log error klien: ' + str(errs) + ' baris')
    for name in ('orders.txt', 'users.txt', 'points.txt', 'stocks.txt', 'sessions.txt', 'chat_messages.txt'):
        try:
            L.append('   • ' + name + ' : ' + str(os.path.getsize(os.path.join(DATA_DIR, name))) + ' B')
        except OSError:
            L.append('   • ' + name + ' : (belum ada)')
    return L


@app.route('/api/admin/config', methods=['GET', 'POST'])
def api_admin_config():
    if not _admin_verify_token(request):
        return jsonify({"status": "UNAUTHORIZED"}), 401
    if request.method == 'GET':
        return jsonify({"status": "OK", "config": cfg_get()})
    d = _get_json()
    ok, val = cfg_set(str(d.get('key', '')).strip(), d.get('value', ''))
    if not ok:
        return jsonify({"status": "ERROR", "message": val}), 400
    return jsonify({"status": "OK", "key": d.get('key'), "value": val})


@app.route('/api/admin/backup-now', methods=['POST'])
def api_admin_backup_now():
    if not _admin_verify_token(request):
        return jsonify({"status": "UNAUTHORIZED"}), 401
    threading.Thread(target=send_backup_to_admin, args=('panel admin',), daemon=True).start()
    return jsonify({"status": "OK", "message": "Backup sedang dikirim ke Telegram admin."})


def _cmd_audit(ip, cmd, ok):
    try:
        with _safe_lock('cmd_audit'):
            with open(F_CMD_AUDIT, 'a', encoding='utf-8') as f:
                f.write(str(int(time.time())) + '|' + ip + '|' + _clean_field(cmd, 200) + '|' + ('ok' if ok else 'err') + '\n')
    except Exception as e:
        print('[API] audit cmd gagal: ' + str(e))


_CMD_HELP = [
    ('/help', 'daftar command server'),
    ('/ceksehat', 'diagnosa RAM, disk, thread, sesi, order, self-test'),
    ('/backupnow', 'kirim backup ZIP semua data ke Telegram admin'),
    ('/config', 'lihat konfigurasi (DANA, GoPay, QRIS, admin...)'),
    ('/setconfig KEY NILAI', 'ubah konfigurasi tanpa edit APK'),
    ('/maintenance on|off [pesan]', 'saklar mode maintenance'),
    ('/announce TEKS', 'pengumuman banner di APK (kosongkan: /announce -)'),
    ('/threads', 'daftar chat user yang masuk'),
    ('/chat ID PESAN', 'kirim pesan pribadi ke 1 user (muncul di chat APK)'),
    ('/sessions [ID]', 'jumlah / detail sesi login'),
    ('/kick ID', 'keluarkan semua perangkat user'),
    ('/pending', 'order pending'),
    ('/audit', '15 command terakhir yang dijalankan'),
    ('/gc', 'bersihkan memori sekarang'),
    ('/clean', 'hapus bukti >30 hari & cache lama'),
    ('/receipt RESI KODE', 'cek keaslian struk'),
]


def _run_cmd(cmd):
    parts = cmd.strip().split(None, 2)
    head = parts[0].lower().lstrip('/') if parts else ''
    a1 = parts[1] if len(parts) > 1 else ''
    rest = parts[2] if len(parts) > 2 else ''
    O = []
    if head in ('help', 'cmds', 'menu'):
        O.append(('info', 'COMMAND SERVER (selain command panel biasa seperti /stats /acc /bc /flash /voucher /setstok ...)'))
        for c, d in _CMD_HELP:
            O.append(('out', '  ' + c.ljust(30) + d))
    elif head == 'ceksehat':
        O += [('out', x) for x in health_report()]
    elif head == 'backupnow':
        sent, total = send_backup_to_admin('exec-cmd')
        O.append(('ok' if sent == total and total else 'err', 'Backup terkirim: ' + str(sent) + '/' + str(total) + ' ZIP ke Telegram admin'))
    elif head == 'config':
        for k, v in cfg_get().items():
            O.append(('out', '  ' + k.ljust(16) + str(v)))
    elif head == 'setconfig':
        if not a1 or (not rest and a1 not in ('announcement', 'maintenance_msg')):
            O.append(('err', 'Format: /setconfig KEY NILAI  (KEY: ' + ', '.join(sorted(_CFG_DEFAULT)) + ')'))
        else:
            ok, val = cfg_set(a1, rest)
            O.append(('ok' if ok else 'err', (a1 + ' = ' + str(val)) if ok else val))
    elif head == 'maintenance':
        if a1.lower() not in ('on', 'off'):
            O.append(('err', 'Format: /maintenance on|off [pesan]'))
        else:
            if rest:
                cfg_set('maintenance_msg', rest)
            cfg_set('maintenance', a1)
            O.append(('ok', 'Maintenance ' + a1.upper() + ' (APK akan otomatis menyesuaikan dalam ±15 detik)'))
    elif head == 'announce':
        txt = ' '.join(parts[1:]) if len(parts) > 1 else ''
        ok, val = cfg_set('announcement', '' if txt.strip() in ('-', '') else txt)
        O.append(('ok' if ok else 'err', 'Pengumuman: ' + (str(val) or '(dikosongkan)')))
    elif head == 'threads':
        th = _chat_load()['by']
        if not th:
            O.append(('out', 'Belum ada chat masuk.'))
        for t, lst in sorted(th.items(), key=lambda x: -x[1][-1]['ts'])[:20]:
            nm, un = _tg_name_of(t)
            unread = sum(1 for m in lst if m['sender'] in ('u', 's') and m['id'] > _cs(t, 'a')['read'])
            O.append(('out', '  ' + t + '  ' + nm + (' @' + un if un else '') + '  belum dibaca: ' + str(unread)))
    elif head == 'chat':
        if not re.fullmatch(r'\d{8,15}', a1) or not rest:
            O.append(('err', 'Format: /chat USERID PESAN'))
        else:
            chat_admin_post(a1, rest)
            O.append(('ok', 'Pesan terkirim ke ' + a1 + ' (muncul di chat APK + notif Telegram bila offline)'))
    elif head == 'sessions':
        now = int(time.time())
        rows = [r for r in _sess_load() if now - r['last'] < SESSION_TTL and (not a1 or r['chat'] == a1)]
        O.append(('out', 'Sesi aktif: ' + str(len(rows))))
        for r in rows[:15]:
            O.append(('out', '  ' + r['chat'] + '  ' + r['ua'] + '  ' + r['ip'] + '  login ' + datetime.fromtimestamp(r['created'], WIB).strftime('%d-%m %H:%M')))
    elif head == 'kick':
        if not re.fullmatch(r'\d{8,15}', a1):
            O.append(('err', 'Format: /kick USERID'))
        else:
            O.append(('ok', str(_kick_sessions(a1)) + ' sesi dihapus'))
    elif head == 'pending':
        n = 0
        for ln in _read_lines_safe(F_ORDERS):
            p = ln.split('|')
            if len(p) >= 8 and p[7].strip() == 'PENDING':
                n += 1
                if n <= 10:
                    O.append(('out', '  ' + p[6] + '  ' + p[4] + '  ' + p[5] + '  ' + p[0]))
        O.insert(0, ('info', 'ORDER PENDING: ' + str(n)))
    elif head == 'audit':
        for ln in _read_lines_safe(F_CMD_AUDIT)[-15:]:
            p = ln.split('|')
            if len(p) >= 4:
                O.append(('out', datetime.fromtimestamp(int(p[0]), WIB).strftime('%d-%m %H:%M') + '  ' + p[3].ljust(3) + '  ' + p[2]))
        if not O:
            O.append(('out', 'Belum ada riwayat.'))
    elif head == 'gc':
        O.append(('ok', 'GC selesai, objek dibersihkan: ' + str(run_gc_cycle())))
    elif head == 'clean':
        O.append(('ok', 'File dihapus: ' + str(clean_storage())))
    elif head == 'receipt':
        o = _orig_get_order_by_resi(a1.upper()) if a1 else None
        if not o or o['status'] != 'BERHASIL':
            O.append(('err', 'Resi tidak ditemukan / belum berhasil'))
        else:
            ok = bool(rest) and hmac.compare_digest(receipt_sig(o['resi'], o['chat_id'], o['paket'], o['harga']), rest.strip().upper())
            O.append(('ok' if ok else 'err', 'STRUK ASLI: ' + o['paket'] + ' ' + o['harga'] if ok else 'Kode struk TIDAK cocok (kemungkinan palsu)'))
    else:
        return None
    return O


@app.route('/api/admin/exec-cmd', methods=['POST'])
def api_admin_exec_cmd():
    if not _admin_verify_token(request):
        return jsonify({"status": "UNAUTHORIZED"}), 401
    if not _rate_ok('execcmd', 60, 60):
        return _auth_fail('RATE_LIMIT', 'Terlalu banyak command. Pelan-pelan.', 429)
    cmd = str(_get_json().get('cmd', '')).strip()[:500]
    if not cmd:
        return jsonify({"status": "ERROR", "message": "Command kosong"}), 400
    try:
        out = _run_cmd_x(cmd)
    except Exception as e:
        print('[API] exec-cmd error: ' + str(e))
        _cmd_audit(_client_ip(), cmd, False)
        return jsonify({"status": "OK", "known": True, "output": [{"t": "err", "text": "Error: " + str(e)}]})
    if out is None:
        return jsonify({"status": "OK", "known": False, "output": []})
    _cmd_audit(_client_ip(), cmd, not any(t == 'err' for t, _ in out))
    return jsonify({"status": "OK", "known": True, "output": [{"t": t, "text": x} for t, x in out]})




# =====================================================================================
#  BLOK F — ANTI-CURANG, TOGGLE PEMBAYARAN, GARANSI, POIN, PAKET BARU, FLASH, AUTOPILOT, BUILD
# =====================================================================================
from shared_locks import audit_log, detect_kategori, suggest_poin, suggest_stok, draw_status_text, wib_long, migrate_draw_file
migrate_draw_file()

F_STRIKES = os.path.join(DATA_DIR, "strikes.txt")
F_PROOFHASH = os.path.join(DATA_DIR, "proof_hashes.txt")
F_DEVCLAIM = os.path.join(DATA_DIR, "device_claims.txt")
F_PAKETMETA = os.path.join(DATA_DIR, "paket_meta.txt")
F_GARANSI = os.path.join(DATA_DIR, "garansi.txt")
F_INBOX_READ = os.path.join(DATA_DIR, "inbox_read.txt")
F_POINTTX = os.path.join(DATA_DIR, "poin_transfer.txt")
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def audit(event, chat='', detail=''):
    audit_log(event, chat, detail)


# ---------- strike & suspend ----------
def _strike_rows():
    rows = {}
    for ln in _read_lines_safe(F_STRIKES):
        p = ln.split('|')
        if len(p) >= 5 and p[0].isdigit():
            try:
                rows[p[0]] = {'count': int(p[1]), 'last': int(p[2]), 'until': int(p[3]), 'reason': p[4]}
            except ValueError:
                continue
    return rows


def _strike_save(rows):
    _write_atomic(F_STRIKES, ''.join(k + '|' + str(v['count']) + '|' + str(v['last']) + '|' + str(v['until']) + '|' + _clean_field(v['reason'], 120) + '\n' for k, v in rows.items()))


def suspended_until(chat):
    r = _strike_rows().get(str(chat))
    return r['until'] if r and r['until'] > time.time() else 0


def strike_user(chat, reason, by='auto'):
    """Strike 1 = peringatan, 2 = suspend 24 jam, 3 = BAN permanen. Return (level, pesan_admin)."""
    chat = str(chat)
    with social_lock:
        rows = _strike_rows()
        r = rows.get(chat, {'count': 0, 'last': 0, 'until': 0, 'reason': ''})
        r['count'] += 1
        r['last'] = int(time.time())
        r['reason'] = reason
        if r['count'] == 2:
            r['until'] = int(time.time()) + 86400
        rows[chat] = r
        _strike_save(rows)
    lvl = r['count']
    if lvl >= 3:
        with _banned_lock:
            banned = set()
            try:
                banned = {ln.strip() for ln in open(F_BANNED, encoding='utf-8') if ln.strip()}
            except FileNotFoundError:
                pass
            banned.add(chat)
            _write_atomic(F_BANNED, "\n".join(sorted(banned)) + "\n")
        _kick_sessions(chat)
        txt = "⛔ <b>AKUN DIBLOKIR PERMANEN</b>\n\nAkunmu diblokir karena pelanggaran berulang (" + _esc(reason) + "). Hubungi admin bila ada kesalahan."
    elif lvl == 2:
        txt = "🚫 <b>AKUN DISUSPEND 24 JAM</b>\n\nPelanggaran ke-2 (" + _esc(reason) + "). Kamu tidak bisa order selama 24 jam. Pelanggaran ke-3 = blokir permanen."
    else:
        txt = "⚠️ <b>PERINGATAN</b>\n\nTerdeteksi pelanggaran (" + _esc(reason) + "). Pelanggaran ke-3 akan membuat akunmu diblokir permanen."
    threading.Thread(target=send_message_to_telegram, args=(chat, txt), daemon=True).start()
    audit('STRIKE', chat, 'level=' + str(lvl) + ' ' + reason + ' by=' + by)
    return lvl


def clear_strikes(chat):
    chat = str(chat)
    with social_lock:
        rows = _strike_rows()
        had = rows.pop(chat, None)
        _strike_save(rows)
    with _banned_lock:
        try:
            banned = {ln.strip() for ln in open(F_BANNED, encoding='utf-8') if ln.strip()}
        except FileNotFoundError:
            banned = set()
        was = chat in banned
        banned.discard(chat)
        _write_atomic(F_BANNED, "\n".join(sorted(banned)) + ("\n" if banned else ""))
    audit('UNBAN', chat, 'strike dihapus')
    return bool(had) or was


# ---------- hash bukti transfer & klaim perangkat ----------
def _proof_dup(h, resi, chat):
    with social_lock:
        for ln in _read_lines_safe(F_PROOFHASH):
            p = ln.split('|')
            if len(p) >= 2 and p[0] == h and p[1] != resi:
                return True
        with open(F_PROOFHASH, 'a', encoding='utf-8') as f:
            f.write(h + '|' + resi + '|' + chat + '|' + str(int(time.time())) + '\n')
    return False


def _device_claim(kind, dev, chat, lifetime=False):
    """True = boleh. Satu perangkat hanya boleh dipakai satu akun untuk klaim (per hari, atau seumur hidup)."""
    day = '*' if lifetime else datetime.now(WIB).strftime('%Y-%m-%d')
    with social_lock:
        for ln in _read_lines_safe(F_DEVCLAIM):
            p = ln.split('|')
            if len(p) >= 4 and p[0] == day and p[1] == kind and p[2] == dev:
                return p[3] == chat
        with open(F_DEVCLAIM, 'a', encoding='utf-8') as f:
            f.write(day + '|' + kind + '|' + dev + '|' + chat + '\n')
    return True


# ---------- toggle pembayaran ----------
def _pay_blocked(method):
    c = cfg_get()
    if method == 'QRIS' and c.get('qris_down'):
        return 'QRIS'
    if method == 'TRANSFER' and c.get('dana_down') and c.get('gopay_down'):
        return 'DANA/GoPay'
    return ''


def pay_down_msg(nama):
    return "⚠️ Mohon maaf, metode pembayaran " + nama + " sedang mengalami error / kendala teknis sementara. Silakan pilih metode pembayaran lain."


# ---------- garansi ----------
def _garansi_rows():
    out = []
    for ln in _read_lines_safe(F_GARANSI):
        p = ln.split('|')
        if len(p) >= 6 and p[0].isdigit():
            out.append({'id': int(p[0]), 'resi': p[1], 'chat': p[2], 'ts': int(p[3]), 'status': p[4], 'alasan': _dec(p[5])})
    return out


@app.route('/api/garansi', methods=['GET', 'POST'])
@_user_auth
def api_garansi():
    chat = g.session['chat']
    if request.method == 'GET':
        return jsonify({"status": "OK", "klaim": [r for r in _garansi_rows() if r['chat'] == chat][-20:]})
    d = _get_json()
    resi = str(d.get('resi', '')).strip().upper()
    alasan = _clean_field(d.get('alasan', ''), 300)
    if len(alasan) < 10:
        return jsonify({"status": "ERROR", "message": "Jelaskan masalahnya minimal 10 karakter"}), 400
    o = get_order_by_resi(resi)
    if not o or o['chat_id'] != chat or o['status'] != 'BERHASIL':
        return jsonify({"status": "ERROR", "message": "Pesanan tidak ditemukan / belum berhasil"}), 404
    if time.time() - o.get('ts', 0) > 7 * 86400:
        return jsonify({"status": "ERROR", "message": "Masa garansi 7 hari sudah lewat"}), 400
    with social_lock:
        rows = _garansi_rows()
        if any(r['resi'] == resi for r in rows):
            return jsonify({"status": "ERROR", "message": "Klaim untuk pesanan ini sudah diajukan"}), 400
        gid = (max([r['id'] for r in rows]) + 1) if rows else 1
        with open(F_GARANSI, 'a', encoding='utf-8') as f:
            f.write(str(gid) + '|' + resi + '|' + chat + '|' + str(int(time.time())) + '|OPEN|' + _enc(alasan) + '\n')
    chat_user_post(chat, "🛡️ KLAIM GARANSI #" + str(gid) + "\nResi: " + resi + "\nPaket: " + o['paket'] + "\nMasalah: " + alasan)
    audit('GARANSI', chat, 'id=' + str(gid) + ' resi=' + resi)
    return jsonify({"status": "OK", "id": gid, "message": "Klaim garansi #" + str(gid) + " diterima. Admin akan membalas lewat Chat."})


# ---------- poin: transfer & konversi ----------
@app.route('/api/poin/transfer', methods=['POST'])
@_user_auth
def api_poin_transfer():
    if not _rate_ok('poin_tx', 10, 600):
        return _auth_fail('RATE_LIMIT', 'Terlalu sering transfer. Coba lagi nanti.', 429)
    d = _get_json()
    me = g.session['chat']
    to = str(d.get('to', '')).strip()
    try:
        amount = int(d.get('amount', 0))
    except (TypeError, ValueError):
        amount = 0
    if not re.fullmatch(r'\d{8,15}', to) or to == me:
        return jsonify({"status": "ERROR", "message": "ID tujuan tidak valid"}), 400
    if amount < 5 or amount > 200:
        return jsonify({"status": "ERROR", "message": "Transfer 5-200 poin"}), 400
    if to not in _acc_load() or is_user_banned(to):
        return jsonify({"status": "ERROR", "message": "Akun tujuan belum terdaftar di APK"}), 404
    tact = _active_session(to)
    if tact and hmac.compare_digest(tact['dev'], g.session['dev']):
        audit('TUYUL?', me, 'transfer ke akun di perangkat sama -> ' + to)
        return jsonify({"status": "ERROR", "message": "Transfer ke akun di perangkat yang sama tidak diizinkan"}), 403
    today = datetime.now(WIB).strftime('%Y-%m-%d')
    fee = max(1, amount // 10)
    with points_lock:
        used = sum(int(p[3]) for p in (ln.split('|') for ln in _read_lines_safe(F_POINTTX)) if len(p) >= 4 and p[0] == today and p[1] == me and p[3].isdigit())
        if used + amount > 300:
            return jsonify({"status": "ERROR", "message": "Batas transfer 300 poin per hari"}), 400
        if read_points(me) < amount:
            return jsonify({"status": "ERROR", "message": "Poin tidak cukup"}), 400
        add_user_points(me, -amount, "Transfer ke " + to)
        add_user_points(to, amount - fee, "Transfer dari " + me)
        with open(F_POINTTX, 'a', encoding='utf-8') as f:
            f.write(today + '|' + me + '|' + to + '|' + str(amount) + '\n')
    audit('POIN_TRANSFER', me, to + ' ' + str(amount) + ' fee=' + str(fee))
    threading.Thread(target=send_message_to_telegram, args=(to, "🪙 <b>KAMU MENERIMA POIN</b>\n\n+" + str(amount - fee) + " poin dari akun <code>***" + me[-4:] + "</code>."), daemon=True).start()
    return jsonify({"status": "OK", "sent": amount, "received": amount - fee, "fee": fee, "poin": read_points(me)})


@app.route('/api/poin/convert', methods=['POST'])
@_user_auth
def api_poin_convert():
    me = g.session['chat']
    try:
        poin = int(_get_json().get('poin', 0))
    except (TypeError, ValueError):
        poin = 0
    if poin < 5 or poin > 50:
        return jsonify({"status": "ERROR", "message": "Konversi 5-50 poin"}), 400
    with points_lock:
        if read_points(me) < poin:
            return jsonify({"status": "ERROR", "message": "Poin tidak cukup"}), 400
        add_user_points(me, -poin, "Konversi poin ke voucher")
    kode = 'KONV' + secrets.token_hex(3).upper()
    save_user_voucher(me, kode, poin * 1000)
    audit('POIN_CONVERT', me, str(poin) + ' -> ' + kode)
    return jsonify({"status": "OK", "kode": kode, "nilai": poin * 1000, "poin": read_points(me),
                    "message": "Voucher " + kode + " senilai Rp " + _rp(poin * 1000) + " aktif otomatis di akunmu."})


# ---------- status notifikasi (dibaca/belum) ----------
def _inbox_read_ts(chat):
    for ln in _read_lines_safe(F_INBOX_READ):
        p = ln.split('|')
        if len(p) >= 2 and p[0] == chat and p[1].isdigit():
            return int(p[1])
    return 0


@app.route('/api/notif/mark-read', methods=['POST'])
@_user_auth
def api_notif_mark_read():
    d = _get_json()
    chat = g.session['chat']
    typ = str(d.get('type', '')).strip()
    if typ == 'order':
        resi = str(d.get('resi', '')).strip().upper()
        order = get_order_by_resi(resi)
        if not order or order['chat_id'] != chat:
            return jsonify({"status": "ERROR", "message": "Resi tidak ditemukan"}), 404
        with orders_lock:
            if resi not in _read_seen_resi(chat):
                with open(F_ORDER_SEEN, 'a', encoding='utf-8') as f:
                    f.write(chat + '|' + resi + '|' + str(int(time.time())) + '\n')
        return jsonify({"status": "OK"})
    if typ == 'inbox':
        try:
            upto = int(d.get('upto', 0))
        except (TypeError, ValueError):
            upto = 0
        with social_lock:
            lines = [ln for ln in _read_lines_safe(F_INBOX_READ) if not ln.startswith(chat + '|')]
            lines.append(chat + '|' + str(max(upto, _inbox_read_ts(chat))))
            _write_atomic(F_INBOX_READ, '\n'.join(lines) + '\n')
        return jsonify({"status": "OK"})
    return jsonify({"status": "ERROR", "message": "type harus order/inbox"}), 400


@app.route('/api/notif/state', methods=['GET'])
@_user_auth
def api_notif_state():
    chat = g.session['chat']
    return jsonify({"status": "OK", "inbox_read_ts": _inbox_read_ts(chat), "seen_resi": sorted(_read_seen_resi(chat))})


# ---------- versi build (paksa refresh setelah deploy) ----------
_build_cache = {'sig': None, 'v': ''}


def _build_version():
    fp = os.path.join(_BASE_DIR, 'apkstore.html')
    try:
        st = os.stat(fp)
        sig = (st.st_mtime_ns, st.st_size)
        if sig != _build_cache['sig']:
            with open(fp, 'rb') as f:
                _build_cache['v'] = hashlib.sha1(f.read()).hexdigest()[:10]
            _build_cache['sig'] = sig
        return _build_cache['v']
    except FileNotFoundError:
        return ''


# ---------- paket baru ----------
def _paket_new_map():
    now = time.time()
    out = {}
    for ln in _read_lines_safe(F_PAKETMETA):
        p = ln.split('|')
        if len(p) >= 2 and p[1].isdigit() and now - int(p[1]) < 48 * 3600:
            out[p[0]] = int(p[1])
    return out


def _bc_all_inbox(title, body, tele_text=None):
    def run():
        for uid in list(_read_user_ids()):
            try:
                _api_write_inbox(uid, 'bc', title, body)
                if tele_text:
                    send_message_to_telegram(uid, tele_text)
                    time.sleep(0.05)
            except Exception as e:
                print('[API] broadcast inbox gagal: ' + str(e))
    threading.Thread(target=run, daemon=True).start()


def announce_new_paket(kode, nama, kategori, harga, poin, stok):
    try:
        with social_lock:
            with open(F_PAKETMETA, 'a', encoding='utf-8') as f:
                f.write(kode + '|' + str(int(time.time())) + '\n')
        cfg_set('announcement', '🆕 PAKET BARU: ' + nama + ' - Rp ' + _rp(harga))
        tele = ("🆕 <b>PAKET BARU!</b> 🆕\n\n📦 " + _esc(nama) + "\n📁 Kategori: " + _esc(kategori) + "\n💰 Rp " + _rp(harga) +
                "\n🪙 " + str(poin) + " Poin\n📊 Stok: " + str(stok) + "\n\n⚡ Buruan checkout sebelum kehabisan!\n🛒 @Pakel_Mlbb_Store_bot")
        _bc_all_inbox('🆕 PAKET BARU', nama + ' • Rp ' + _rp(harga) + ' • ' + str(poin) + ' Poin • stok ' + str(stok), tele)
        audit('PAKET_BARU', '', kode + ' ' + nama)
    except Exception as e:
        print('[API] announce_new_paket gagal: ' + str(e))


def _flash_announce(kind, diskon=0, jam=0):
    if kind == 'start':
        cfg_set('announcement', '⚡ FLASH SALE ' + str(diskon) + '% selama ' + str(jam) + ' jam! Buruan checkout!')
        _bc_all_inbox('⚡ FLASH SALE ' + str(diskon) + '%', 'Diskon ' + str(diskon) + '% semua paket selama ' + str(jam) + ' jam!',
                      "⚡ <b>FLASH SALE " + str(diskon) + "%!</b>\n\nDiskon " + str(diskon) + "% semua paket selama " + str(jam) + " jam. Buruan!")
    else:
        cfg_set('announcement', '')
        _bc_all_inbox('⏰ Flash Sale berakhir', 'Harga kembali normal. Tunggu promo berikutnya!',
                      "⏰ <b>FLASH SALE BERAKHIR</b>\n\nHarga kembali normal. Tunggu promo berikutnya ya!")
    audit('FLASH_' + kind.upper(), '', str(diskon) + '% ' + str(jam) + 'j')


_zero_since = {}
_flash_was = [False]


def _watchers_loop():
    time.sleep(20)
    while True:
        try:
            fd, sisa = read_flashsale()
            if fd > 0:
                _flash_was[0] = True
            elif _flash_was[0]:
                _flash_was[0] = False
                try:
                    os.remove(F_FLASHSALE)
                except FileNotFoundError:
                    pass
                _flash_announce('stop')
            if cfg_get().get('autopilot_restock'):
                stocks = read_stocks()
                allp = get_all_paket_combined_api()
                now = time.time()
                for k, v in stocks.items():
                    if k not in allp:
                        continue
                    if v <= 0:
                        t0 = _zero_since.setdefault(k, now)
                        if now - t0 >= 1800:
                            new = suggest_stok(allp[k]['harga'])
                            old = _set_stock(k, new)
                            _write_restock_log_api(k, old, new, 'autopilot')
                            _zero_since.pop(k, None)
                            _bc_all_inbox('🔥 RESTOCK', allp[k]['nama'] + ' tersedia lagi (stok ' + str(new) + ')')
                            audit('AUTOPILOT_RESTOCK', '', k + ' -> ' + str(new))
                    else:
                        _zero_since.pop(k, None)
        except Exception as e:
            print('[API] watcher error: ' + str(e))
        time.sleep(30)


def _run_cmd_x(cmd):
    out = _run_cmd(cmd)
    if out is not None:
        return out
    parts = cmd.strip().split(None, 2)
    head = parts[0].lower().lstrip('/') if parts else ''
    a1 = parts[1] if len(parts) > 1 else ''
    rest = parts[2] if len(parts) > 2 else ''
    O = []
    if head == 'strike':
        if not re.fullmatch(r'\d{8,15}', a1) or not rest:
            O.append(('err', 'Format: /strike USERID ALASAN'))
        else:
            O.append(('ok', 'Strike ke-' + str(strike_user(a1, rest, 'admin')) + ' untuk ' + a1 + ' (1=peringatan, 2=suspend 24j, 3=ban)'))
    elif head == 'unban':
        O.append(('ok' if re.fullmatch(r'\d{8,15}', a1) and clear_strikes(a1) else 'err', 'Strike/ban ' + a1 + ' dihapus' if a1 else 'Format: /unban USERID'))
    elif head == 'strikes':
        for k, v in list(_strike_rows().items())[-15:]:
            O.append(('out', '  ' + k + '  strike=' + str(v['count']) + '  ' + v['reason']))
        if not O:
            O.append(('out', 'Belum ada strike.'))
    elif head == 'garansi':
        if a1 == 'selesai' and rest.isdigit():
            lines = _read_lines_safe(F_GARANSI)
            new, hit = [], False
            for ln in lines:
                p = ln.split('|')
                if len(p) >= 6 and p[0] == rest:
                    p[4] = 'DONE'
                    hit = True
                new.append('|'.join(p))
            if hit:
                _write_atomic(F_GARANSI, '\n'.join(new) + '\n')
            O.append(('ok' if hit else 'err', 'Klaim #' + rest + (' selesai' if hit else ' tidak ditemukan')))
        else:
            op = [r for r in _garansi_rows() if r['status'] == 'OPEN']
            O.append(('info', 'KLAIM GARANSI TERBUKA: ' + str(len(op))))
            for r in op[:15]:
                O.append(('out', '  #' + str(r['id']) + ' ' + r['resi'] + ' ' + r['chat'] + '  ' + r['alasan'][:60]))
    elif head == 'omzet':
        now = datetime.now(WIB)
        tot = {'hari': 0, 'minggu': 0, 'bulan': 0}
        for ln in _read_lines_safe(F_ORDERS):
            p = ln.split('|')
            if len(p) >= 10 and p[7].strip() == 'BERHASIL' and p[9] != 'POIN':
                try:
                    d = datetime.strptime(p[1], '%d-%m-%Y').replace(tzinfo=WIB)
                    nilai = int(''.join(ch for ch in p[5] if ch.isdigit()) or 0)
                except ValueError:
                    continue
                age = (now - d).days
                if p[1] == now.strftime('%d-%m-%Y'):
                    tot['hari'] += nilai
                if age < 7:
                    tot['minggu'] += nilai
                if age < 30:
                    tot['bulan'] += nilai
        O += [('out', 'Hari ini    : Rp ' + _rp(tot['hari'])), ('out', '7 hari      : Rp ' + _rp(tot['minggu'])), ('out', '30 hari     : Rp ' + _rp(tot['bulan']))]
    elif head in ('setdana', 'setgopay', 'setwa', 'setqris'):
        key = {'setdana': 'dana', 'setgopay': 'gopay', 'setwa': 'admin_wa', 'setqris': 'qris_url'}[head]
        ok, val = cfg_set(key, ' '.join(parts[1:]))
        O.append(('ok' if ok else 'err', (key + ' = ' + str(val)) if ok else val))
    elif head == 'pay':
        if a1.lower() not in ('dana', 'gopay', 'qris') or rest.lower() not in ('on', 'off'):
            O.append(('err', 'Format: /pay dana|gopay|qris on|off   (on = gangguan/terkunci)'))
        else:
            ok, val = cfg_set(a1.lower() + '_down', rest)
            O.append(('ok', a1.upper() + (' DIKUNCI (user melihat pesan error)' if val else ' normal kembali')))
    elif head == 'setpanduan':
        if a1 not in get_all_paket_combined_api() or not rest:
            O.append(('err', 'Format: /setpanduan KODE_PAKET link-atau-panduan   (lihat kode: /listpaket)'))
        else:
            panduan_set(a1, rest)
            O.append(('ok', 'Panduan ' + a1 + ' disimpan. Otomatis dikirim ke pembeli saat ACC.'))
    elif head == 'panduan':
        O.append(('out', panduan_get(a1)))
    elif head == 'autopilot':
        ok, val = cfg_set('autopilot_restock', a1 or 'on')
        O.append(('ok', 'Autopilot restock: ' + ('ON' if val else 'OFF')))
    else:
        return None
    return O




# =====================================================================================
#  BLOK G — STRUK GAMBAR HD, DISPATCHER TERPUSAT, GRUP TESTIMONI BERGAMBAR, PANDUAN, REFERRAL KODE
# =====================================================================================
from shared_locks import make_receipt_png, ascii_clean, censor_name, censor_id, panduan_get, panduan_set, DEFAULT_PANDUAN, referrals_lock

GROUP_TESTI_ID = os.environ.get('GROUP_TESTI_ID', '@PakelMlbb')
GROUP_TESTI_TOPIC = int(os.environ.get('GROUP_TESTI_TOPIC', '368'))
F_RCPT_SENT = os.path.join(DATA_DIR, "receipt_sent.txt")
F_RCPT_MEDIA = os.path.join(DATA_DIR, "receipt_media.txt")
F_TESTI_POSTED = os.path.join(DATA_DIR, "testi_posted.txt")
F_PENDING_TESTI = os.path.join(DATA_DIR, "pending_testi.txt")
F_TESTI_GRUP = os.path.join(DATA_DIR, "testimoni_grup.txt")
_METODE_LBL = {'TRANSFER': 'TRANSFER DANA/GOPAY', 'QRIS': 'QRIS', 'POIN': 'POIN LOYALITAS'}


def _once(path, key):
    """True = key baru (dicatat). False = sudah pernah (anti-dobel kirim)."""
    with social_lock:
        for ln in _read_lines_safe(path):
            if ln == key:
                return False
        with open(path, 'a', encoding='utf-8') as f:
            f.write(key + '\n')
    return True


def _seen(path, key):
    return key in _read_lines_safe(path)


def _order_dict(resi):
    for ln in _read_lines_safe(F_ORDERS):
        p = ln.split('|')
        if len(p) >= 8 and p[6].strip().upper() == resi:
            metode = p[9] if len(p) > 9 else 'TRANSFER'
            cost = ''.join(ch for ch in (p[10] if len(p) > 10 else '') if ch.isdigit())
            digits = ''.join(ch for ch in p[5] if ch.isdigit())
            total = (str(cost or digits) + ' POIN') if metode == 'POIN' else ('Rp ' + _rp(digits or 0))
            return {'chat_id': p[0], 'paket': p[4], 'harga': p[5], 'resi': p[6].strip(), 'status': p[7].strip(),
                    'ts': int(p[8]) if len(p) > 8 and p[8].isdigit() else int(time.time()), 'metode': metode, 'total_text': total}
    return None


def _save_receipt_media(png):
    os.makedirs(CHAT_DIR, exist_ok=True)
    name = secrets.token_hex(8) + '.png'
    path = os.path.join(CHAT_DIR, name)
    with open(path + '.part', 'wb') as f:
        f.write(png)
    os.replace(path + '.part', path)
    with social_lock:
        with open(F_RCPT_MEDIA, 'a', encoding='utf-8') as f:
            f.write(name + '|' + str(int(time.time())) + '\n')
    return name, len(png)


def _tg_send_photo_or_text(chat, png, fname, caption, thread=None, parse_html=False):
    """sendPhoto; kalau gagal otomatis fallback sendMessage teks. Return True kalau salah satunya berhasil."""
    data = {'chat_id': chat, 'caption': caption[:1000]}
    if parse_html:
        data['parse_mode'] = 'HTML'
    if thread:
        data['message_thread_id'] = thread
    if _tg_api('sendPhoto', data, {'photo': (fname, png)}, timeout=40):
        return True
    print('[API] sendPhoto gagal -> fallback sendMessage ke ' + str(chat))
    d2 = {'chat_id': chat, 'text': caption[:3500]}
    if parse_html:
        d2['parse_mode'] = 'HTML'
    if thread:
        d2['message_thread_id'] = thread
    return _tg_api('sendMessage', d2)


def _bonus_for(chat, metode):
    if metode == 'POIN':
        return 0
    try:
        return int(10 * _api_get_tier_multiplier(chat))
    except Exception as e:
        print('[API] bonus poin gagal: ' + str(e))
        return 10


def finalize_order_notifications(resi, status):
    """SATU pintu untuk ACC/TOLAK (bot & APK): struk HD ke DM + Chat APK, panduan, dan testimoni grup. Anti-dobel."""
    resi = str(resi).strip().upper()
    if status not in ('BERHASIL', 'DITOLAK'):
        return 'skip'
    if not _once(F_RCPT_SENT, resi + '|' + status):
        return 'dup'
    o = _order_dict(resi)
    if not o:
        return 'noorder'
    chat = o['chat_id']
    um = user_map_get(chat) or {}
    sig = receipt_sig(o['resi'], chat, o['paket'], o['harga'])
    data = {'resi': o['resi'], 'status': status, 'ts': int(time.time()), 'nama': um.get('nama') or 'User', 'username': um.get('username', ''),
            'chat_id': chat, 'paket': o['paket'], 'poin_bonus': _bonus_for(chat, o['metode']), 'metode': o['metode'],
            'total_text': o['total_text'], 'sig': sig}
    try:
        png = make_receipt_png(data, censor=False)
    except Exception as e:
        print('[API] gagal membuat struk: ' + str(e))
        _notify_admin_error('struk', e)
        png = None
    hari, jam = wib_long(data['ts'])
    ok = status == 'BERHASIL'
    cap = (("✅ <b>TRANSAKSI BERHASIL (DI-ACC)</b>" if ok else "❌ <b>TRANSAKSI DITOLAK</b>") + "\n\n🔑 Resi: <code>" + _esc(o['resi']) + "</code>\n📦 " + _esc(o['paket']) +
           "\n💳 " + _METODE_LBL.get(o['metode'], o['metode']) + " • <b>" + _esc(o['total_text']) + "</b>\n🕐 " + _esc(hari + ' • ' + jam) +
           ("\n🔏 Kode Struk: <code>" + sig + "</code>" if ok else "\n\n📝 Catatan: Bukti transfer tidak valid / mutasi belum masuk. Hubungi admin lewat menu Chat di APK."))
    try:
        if png:
            name, size = _save_receipt_media(png)
            chat_admin_post(chat, _clean_field(('✅ Pesanan di-ACC. ' if ok else '❌ Pesanan ditolak. ') + 'Struk ' + o['resi'], 200), name, 'Struk-' + o['resi'] + '.png', size, 'image', notify_user=False)
            _tg_send_photo_or_text(chat, png, 'struk-' + o['resi'] + '.png', cap, parse_html=True)
        else:
            send_message_to_telegram(chat, cap)
    except Exception as e:
        print('[API] kirim struk gagal: ' + str(e))
        try:
            send_message_to_telegram(chat, cap)
        except Exception as e2:
            print('[API] fallback teks gagal: ' + str(e2))
    if ok:
        try:
            kode = _name_to_kode().get(o['paket'])
            teks = panduan_get(kode) if kode else DEFAULT_PANDUAN
            chat_admin_post(chat, teks, notify_user=False)
            send_message_to_telegram(chat, "📥 <b>PANDUAN PEMASANGAN</b>\n\n" + _esc(teks))
        except Exception as e:
            print('[API] kirim panduan gagal: ' + str(e))
        try:
            post_group_testimoni({'id': 'real-' + o['resi'], 'real': True, 'resi': o['resi'], 'nama': data['nama'], 'chat_id': chat,
                                  'paket': o['paket'], 'harga_text': o['total_text'], 'metode': o['metode'], 'ts': data['ts'],
                                  'poin_bonus': data['poin_bonus'], 'sig': sig})
        except Exception as e:
            print('[API] testimoni grup gagal: ' + str(e))
    audit('STRUK_' + status, chat, o['resi'])
    return 'sent'


# ---------- grup testimoni (1 fungsi terpusat: REAL & AUTO) ----------
def _testi_grup_append(ts, nama, paket, harga):
    with _safe_lock("testimoni_grup"):
        key = str(int(ts)) + "|" + str(nama) + "|"
        lines = _read_lines_safe(F_TESTI_GRUP)
        if any(ln.startswith(key) for ln in lines):
            return
        lines.append(key + str(paket).replace("|", "/") + "|" + str(harga).replace("|", "/"))
        _write_atomic(F_TESTI_GRUP, "\n".join(lines[-300:]) + "\n")


def _testi_caption(e):
    hari, jam = wib_long(e['ts'])
    return ("🚨 REAL-TIME TRANSACTION REPORT 🚨\n\n"
            "✅ Buyer: " + censor_name(e['nama']) + "\n🆔 ID: " + censor_id(e['chat_id']) + "\n"
            "📦 Item: " + ascii_clean(e['paket'], '-') + "\n"
            "💵 Total: " + e['harga_text'] + " (" + _METODE_LBL.get(e['metode'], e['metode']) + ")\n"
            "🔑 Resi: " + str(e['resi']).upper() + "\n⏱️ Waktu: " + hari + " • " + jam + "\n"
            "🔒 Status: SUCCESS & SCRIPT DELIVERED\n\n"
            "🔥 Terima kasih telah berbelanja di Official Pakel MlbbStore! Aman, lancar, & anti-detect. 🤖 @Pakel_Mlbb_Store_bot")


def _queue_testi(e):
    try:
        import json as _j
        with social_lock:
            with open(F_PENDING_TESTI, 'a', encoding='utf-8') as f:
                f.write('|'.join([str(e['id']), str(e['ts']), str(e['nama']), str(e['paket']).replace('|', '/'), str(e['harga_text']).replace('|', '/'),
                                  _enc(_testi_caption(e)), _enc(_j.dumps(e, ensure_ascii=True))]) + '\n')
    except Exception as ex:
        print('[API] antre testimoni gagal: ' + str(ex))


def post_group_testimoni(e, queue=True):
    """Kirim testimoni ke grup sebagai FOTO STRUK (nama & ID disensor) + caption yang 100% cocok. Anti-dobel (id unik)."""
    if _seen(F_TESTI_POSTED, e['id']):
        return True
    cap = _testi_caption(e)
    try:
        png = make_receipt_png({'resi': e['resi'], 'status': 'BERHASIL', 'ts': e['ts'], 'nama': e['nama'], 'username': '', 'chat_id': e['chat_id'],
                                'paket': e['paket'], 'poin_bonus': e.get('poin_bonus', 0), 'metode': e['metode'], 'total_text': e['harga_text'],
                                'sig': e.get('sig') or receipt_sig(e['resi'], e['chat_id'], e['paket'], e['harga_text'])}, censor=True)
    except Exception as ex:
        print('[API] struk grup gagal dibuat: ' + str(ex))
        png = None
    ok = _tg_send_photo_or_text(GROUP_TESTI_ID, png, 'testimoni-' + str(e['resi']).lower() + '.png', cap, GROUP_TESTI_TOPIC) if png else \
        _tg_api('sendMessage', {'chat_id': GROUP_TESTI_ID, 'text': cap, 'message_thread_id': GROUP_TESTI_TOPIC})
    if ok:
        with social_lock:
            with open(F_TESTI_POSTED, 'a', encoding='utf-8') as f:
                f.write(e['id'] + '\n')
        if not e.get('real'):
            _testi_grup_append(e['ts'], e['nama'], e['paket'], e['harga_text'])
        return True
    if queue:
        _queue_testi(e)
    return False


def flush_group_testi_queue():
    """Kirim ulang antrean offline (foto struk; fallback teks). Tanpa duplikat."""
    import json as _j
    try:
        with social_lock:
            lines = _read_lines_safe(F_PENDING_TESTI)
        if not lines:
            return 0
        keep, sent = [], 0
        for ln in lines[-300:]:
            p = ln.split('|')
            if len(p) < 6:
                continue
            e = None
            if len(p) >= 7:
                try:
                    e = _j.loads(_dec(p[6]))
                except Exception as ex:
                    print('[API] json antrean rusak: ' + str(ex))
            if e:
                if post_group_testimoni(e, queue=False):
                    sent += 1
                else:
                    keep.append(ln)
            else:
                if _tg_api('sendMessage', {'chat_id': GROUP_TESTI_ID, 'text': _dec(p[5]), 'message_thread_id': GROUP_TESTI_TOPIC}):
                    _testi_grup_append(int(p[1]) if p[1].isdigit() else int(time.time()), p[2], p[3], p[4])
                    sent += 1
                else:
                    keep.append(ln)
        if len(keep) != len(lines):
            with social_lock:
                _write_atomic(F_PENDING_TESTI, ''.join(k + '\n' for k in keep))
        return sent
    except Exception as ex:
        print('[API] flush antrean gagal: ' + str(ex))
        return 0


# ---------- referral berkode PKL-<chat_id> ----------
def ref_code_of(chat):
    return 'PKL-' + str(chat)


def _device_claimed_by_other(kind, dev, chat, lifetime=False):
    day = '*' if lifetime else datetime.now(WIB).strftime('%Y-%m-%d')
    for ln in _read_lines_safe(F_DEVCLAIM):
        p = ln.split('|')
        if len(p) >= 4 and p[0] == day and p[1] == kind and p[2] == dev:
            return p[3] != chat
    return False


def ref_validate(code, new_chat, dev):
    """(ok, pesan, referrer). Kosong = OK tanpa referrer (opsional)."""
    code = str(code or '').strip().upper()
    if not code:
        return True, '', None
    m = re.fullmatch(r'PKL-(\d{8,15})', code)
    if not m:
        return False, 'Format kode referral salah. Contoh: PKL-8772023108', None
    ref = m.group(1)
    if ref == new_chat:
        return False, 'Tidak bisa memakai kode referral milik sendiri.', None
    if ref not in _acc_load():
        return False, 'Kode referral tidak terdaftar.', None
    if any(r['chat'] == ref and hmac.compare_digest(r['dev'], dev) for r in _sess_load()):
        return False, 'Kode referral tidak valid untuk perangkat ini.', None
    if _device_claimed_by_other('referral', dev, new_chat, lifetime=True):
        return False, 'Perangkat ini sudah pernah dipakai untuk referral akun lain.', None
    return True, '', ref


def ref_on_register(referrer, new_chat, dev, nama):
    if not referrer:
        return
    try:
        _device_claim('referral', dev, new_chat, lifetime=True)
        if register_referral(referrer, new_chat):
            title = '🎉 Undangan Berhasil!'
            body = 'Pengguna ' + nama + ' telah mendaftar memakai kode referral kamu. Bonus +10 Poin otomatis cair saat transaksi pertamanya DI-ACC!'
            _api_write_inbox(referrer, 'referral', title, body)
            send_message_to_telegram(referrer, "🎉 <b>Undangan Berhasil!</b>\n\nPengguna <b>" + _esc(nama) + "</b> telah mendaftar memakai kode referral kamu. Bonus <b>+10 Poin</b> otomatis cair saat transaksi pertamanya DI-ACC!")
            audit('REFERRAL_DAFTAR', new_chat, 'oleh ' + referrer)
    except Exception as e:
        print('[API] ref_on_register gagal: ' + str(e))


def apply_referral_first_order(buyer):
    """Dipanggil saat order DI-ACC (bot & APK). +10 poin untuk pemilik kode DAN pembeli baru, 1x seumur hidup."""
    buyer = str(buyer)
    referrer = None
    with referrals_lock:
        rows, changed = [], False
        for ln in _read_lines_safe(F_REFERRALS):
            p = ln.split('|')
            if len(p) == 4:
                if p[1] == buyer and p[3] == 'BELUM_BONUS' and not referrer:
                    p[3] = 'SUDAH_BONUS'
                    referrer = p[0]
                    changed = True
                rows.append('|'.join(p))
        if changed:
            _write_atomic(F_REFERRALS, '\n'.join(rows) + '\n')
    if not referrer:
        return False
    nama = (user_map_get(buyer) or {}).get('nama') or 'teman kamu'
    add_user_points(referrer, 10, 'Bonus referral (transaksi pertama ' + buyer + ')')
    add_user_points(buyer, 10, 'Bonus referral (transaksi pertama pakai kode ' + ref_code_of(referrer) + ')')
    _api_write_inbox(referrer, 'referral', '💰 Bonus Referral +10 Poin', 'Kamu dapat +10 Poin karena pengguna ' + nama + ' telah menyelesaikan transaksi pertamanya memakai kode referral kamu!')
    _api_write_inbox(buyer, 'referral', '🎁 Bonus +10 Poin', 'Transaksi pertamamu di-ACC pakai kode referral ' + ref_code_of(referrer) + '. +10 Poin masuk ke saldo!')
    threading.Thread(target=send_message_to_telegram, args=(referrer, "💰 <b>Selamat!</b> Kamu dapat <b>+10 Poin</b> karena pengguna <b>" + _esc(nama) + "</b> telah menyelesaikan transaksi pertamanya memakai kode referral kamu!"), daemon=True).start()
    threading.Thread(target=send_message_to_telegram, args=(buyer, "🎁 <b>Bonus +10 Poin!</b> Transaksi pertamamu di-ACC memakai kode referral <code>" + ref_code_of(referrer) + "</code>. Poin sudah masuk ke saldo."), daemon=True).start()
    audit('REFERRAL_BONUS', buyer, 'referrer=' + referrer)
    return True


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    print(f"[INFO] Pakel MlbbStore APK API v7 running on port {port}")
    ensure_stocks_file()
    ensure_proofs_folder()
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)