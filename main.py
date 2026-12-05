# =====================================================================================
#  PAKEL MLBBSTORE — MAIN RUNNER v5 (WAITRESS + WATCHDOG + SELF-HEALING)
#  Jalanin Bot Telegram + API Flask dalam 1 service Railway.
#
#  v5:
#  - DATA_DIR dicek writable SEBELUM modul lain di-import (fallback ./data_store), semua file & folder
#    database dibuat otomatis dan baris korup diperbaiki -> tidak crash saat startup.
#  - SIGTERM / SIGINT (redeploy Railway): backup darurat semua data dikirim ke Telegram admin.
#    TIPS: set variable Railway  RAILWAY_DEPLOYMENT_DRAINING_SECONDS=20  supaya proses diberi waktu.
#  - Anti error 409 (dua bot polling): remove_webhook + jeda saat start + backoff khusus 409.
#  - Watchdog: bot thread mati -> dihidupkan lagi; API tidak merespons 3x -> alert + restart container.
#  - Alert ke Telegram admin (cooldown 3 menit per jenis supaya tidak spam).
# =====================================================================================
import os
import sys
import time
import signal
import threading
import traceback

try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass

os.environ.setdefault('PORT', '8080')

from shared_locks import resolve_data_dir, self_heal, build_backup_zips  # noqa: E402  (tanpa dependensi berat)

DATA_DIR = resolve_data_dir()
_HEAL = self_heal(DATA_DIR)

print("=" * 60)
print("[MAIN] Pakel MlbbStore — Starting...")
print(f"[MAIN] DATA_DIR = {DATA_DIR}")
print(f"[MAIN] PORT = {os.environ.get('PORT')}")
print(f"[MAIN] self-heal: dibuat={len(_HEAL['created'])} diperbaiki={_HEAL['repaired']} error={_HEAL['errors']}")
print("=" * 60)

import requests  # noqa: E402

TOKEN = os.environ.get('TELEGRAM_TOKEN', '')
ADMIN_ID = os.environ.get('ADMIN_CHAT_ID', '8772023108')
PORT = int(os.environ.get('PORT', 8080))

_alert_last = {}
_alert_lock = threading.Lock()


def tg_alert(key, text, cooldown=180):
    """Kirim pesan singkat ke admin. Satu jenis (key) maksimal sekali per `cooldown` detik."""
    if not TOKEN:
        return False
    now = time.time()
    with _alert_lock:
        if now - _alert_last.get(key, 0) < cooldown:
            return False
        _alert_last[key] = now
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                          data={'chat_id': ADMIN_ID, 'text': text[:3500]}, timeout=8)
        return r.status_code == 200
    except Exception as e:
        print(f"[MAIN] alert gagal: {e}")
        return False


_backup_lock = threading.Lock()
_backup_sent = False


def emergency_backup(reason):
    """Kirim semua data ke admin (ZIP). Hanya sekali per proses."""
    global _backup_sent
    with _backup_lock:
        if _backup_sent or not TOKEN:
            return
        _backup_sent = True
    try:
        parts = build_backup_zips(label='darurat')
        print(f"[MAIN] backup darurat ({reason}): {len(parts)} file ZIP")
        for name, data in parts:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument",
                              data={'chat_id': ADMIN_ID, 'caption': f'🚨 Backup darurat ({reason})'},
                              files={'document': (name, data)}, timeout=40)
            print(f"[MAIN] kirim {name}: HTTP {r.status_code}")
    except Exception as e:
        print(f"[MAIN] backup darurat gagal: {e}")
        traceback.print_exc()


def _on_signal(signum, frame):
    name = 'SIGTERM' if signum == signal.SIGTERM else 'SIGINT'
    print(f"[MAIN] {name} diterima -> backup darurat lalu berhenti")
    try:
        emergency_backup(name)
    finally:
        os._exit(0)


# Import API (sekaligus memuat shared_locks & membaca DATA_DIR yang sudah valid)
from apk_api import app, ensure_stocks_file, ensure_proofs_folder  # noqa: E402
import apk_api  # noqa: E402

_bot_state = {'restarts': 0}


def run_bot():
    backoff = 5
    first = True
    while True:
        try:
            print("[MAIN] 🤖 Import pakeltest & starting Telegram bot...")
            import pakeltest
            try:
                pakeltest.bot.remove_webhook()
            except Exception as e:
                print(f"[MAIN] remove_webhook: {e}")
            if first:
                time.sleep(4)   # beri waktu container lama berhenti (cegah error 409)
                first = False
            print("[MAIN] ✅ Bot polling aktif.")
            backoff = 5
            pakeltest.bot.infinity_polling(timeout=60, long_polling_timeout=30)
            print("[MAIN] ⚠️ infinity_polling berhenti, restart...")
        except SystemExit as e:
            print(f"[MAIN] ❌ Bot berhenti (SystemExit: {e.code}). Cek env TELEGRAM_TOKEN. API tetap jalan.")
            return
        except Exception as e:
            msg = str(e)
            print(f"[MAIN] ❌ Bot error: {msg}")
            traceback.print_exc()
            if '409' in msg or 'Conflict' in msg:
                tg_alert('bot409', '⚠️ Bot: error 409 (ada instance lain yang polling). Menunggu lalu mencoba lagi.')
                backoff = max(backoff, 15)
            else:
                tg_alert('boterr', f'⚠️ Bot error: {msg[:200]}')
        print(f"[MAIN] 🔁 Restart bot dalam {backoff} detik...")
        time.sleep(backoff)
        backoff = min(backoff * 2, 60)


def run_api():
    while True:
        try:
            from waitress import serve
            print(f"[MAIN] 🌐 API (WAITRESS) port {PORT}")
            serve(app, host='0.0.0.0', port=PORT, threads=16, connection_limit=200, channel_timeout=120,
                  max_request_body_size=23 * 1024 * 1024)
            print("[MAIN] ⚠️ waitress berhenti, start ulang...")
        except ImportError:
            print("[MAIN] ⚠️ waitress tidak terpasang, fallback Flask server")
            app.run(host='0.0.0.0', port=PORT, debug=False, use_reloader=False, threaded=True)
        except Exception as e:
            print(f"[MAIN] ❌ API error: {e}")
            traceback.print_exc()
            tg_alert('apierr', f'⚠️ API error: {str(e)[:200]}')
        time.sleep(3)


def _startup_report():
    """Self-test saat boot lalu kirim laporan status deploy ke Telegram admin."""
    time.sleep(25)
    L, warn = [], []
    try:
        for ln in apk_api.health_report():
            L.append(ln)
        n_routes = len([r for r in app.url_map.iter_rules() if r.rule.startswith('/api/')])
        L.append(f'🔌 Endpoint API   : {n_routes}')
        L.append(f'🏗 Build APK      : {apk_api._build_version() or "(apkstore.html tidak ada di server)"}')
        sha = os.environ.get('RAILWAY_GIT_COMMIT_SHA', '')[:7]
        if sha:
            L.append(f'🧾 Commit         : {sha}')
        if not os.environ.get('ADMIN_PWD_HASH'):
            warn.append('ADMIN_PWD_HASH belum diset di Railway Variables')
        if not os.environ.get('RAILWAY_DEPLOYMENT_DRAINING_SECONDS'):
            warn.append('Set RAILWAY_DEPLOYMENT_DRAINING_SECONDS=20 supaya backup SIGTERM sempat terkirim')
        if _HEAL['errors']:
            warn.append('self-heal: ' + '; '.join(_HEAL['errors'])[:200])
        if 'pakeltest' not in sys.modules:
            warn.append('Modul bot belum termuat (cek TELEGRAM_TOKEN)')
        head = '✅ DEPLOY SUKSES' if not warn else '⚠️ DEPLOY JALAN, ADA CATATAN'
        txt = head + '\n\n' + '\n'.join(L) + (('\n\n⚠️ ' + '\n⚠️ '.join(warn)) if warn else '')
    except Exception as e:
        traceback.print_exc()
        txt = '🚨 SELF-TEST GAGAL: ' + str(e)[:300]
    tg_alert('boot', txt, cooldown=0)


def _health_ok():
    try:
        r = requests.get(f"http://127.0.0.1:{PORT}/", timeout=6)
        return r.status_code == 200
    except Exception:
        return False


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)

    try:
        ensure_stocks_file()
        ensure_proofs_folder()
        print("[MAIN] ✅ stok & folder siap")
    except Exception as e:
        print(f"[MAIN] ⚠️ ensure_stocks_file error: {e}")
        traceback.print_exc()

    try:
        apk_api.start_maintenance_threads()
    except Exception as e:
        print(f"[MAIN] ⚠️ maintenance threads gagal: {e}")
        traceback.print_exc()

    bot_thread = threading.Thread(target=run_bot, name="telegram-bot", daemon=True)
    bot_thread.start()
    api_thread = threading.Thread(target=run_api, name="api", daemon=True)
    api_thread.start()

    threading.Thread(target=_startup_report, name="startup-report", daemon=True).start()
    time.sleep(8)
    fails = 0
    ticks = 0
    bot_dead_alerted = False
    while True:
        time.sleep(20)
        ticks += 1
        try:
            if not bot_thread.is_alive():
                if not os.environ.get('TELEGRAM_TOKEN'):
                    pass
                elif not bot_dead_alerted:
                    # run_bot return hanya kalau SystemExit (token salah) -> jangan loop restart
                    bot_dead_alerted = True
                    tg_alert('botdead', '🚨 Thread bot mati. Menghidupkan ulang...')
                    bot_thread = threading.Thread(target=run_bot, name="telegram-bot", daemon=True)
                    bot_thread.start()
                    _bot_state['restarts'] += 1
            else:
                bot_dead_alerted = False
            if ticks % 2 == 0:   # tiap 40 detik
                if _health_ok():
                    fails = 0
                else:
                    fails += 1
                    print(f"[MAIN] ⚠️ health check gagal ({fails}/3)")
                    if fails >= 3:
                        tg_alert('apidown', '🚨 API tidak merespons 3x berturut-turut. Restart container...', cooldown=60)
                        print("[MAIN] 🚨 API hang -> exit(1) supaya Railway restart")
                        os._exit(1)
            if ticks % 30 == 0:
                print(f"[MAIN] ♥ alive bot={bot_thread.is_alive()} api={api_thread.is_alive()} restarts={_bot_state['restarts']}")
        except Exception as e:
            print(f"[MAIN] watchdog error: {e}")
            traceback.print_exc()
