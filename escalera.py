#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ESCALERA — Live Baccarat Table Hunter
======================================
Standalone script that uses pt_accounts.json from ptgaming.py
Connects to Pragmatic Play Live via WebSocket, hunts highest-streak
table, and bets on the dominant side using Martingale strategy.
"""

import hashlib, time, json, random, string, os, sys, threading, re, uuid, atexit
from urllib.parse import urlparse, parse_qs, urlencode, quote
import requests

try:
    import websocket
except ImportError:
    print("[!] websocket-client not installed. Run: pip install websocket-client")
    sys.exit(1)

try:
    requests.packages.urllib3.disable_warnings(
        requests.packages.urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass

# ============================================================
#  DISPLAY
# ============================================================
_ANSI_GREEN  = "\033[38;2;86;200;120m"
_ANSI_RED    = "\033[38;2;255;80;80m"
_ANSI_YELLOW = "\033[38;2;255;200;60m"
_ANSI_CYAN   = "\033[38;2;80;200;255m"
_ANSI_BLUE   = "\033[38;2;100;149;237m"
_ANSI_WHITE  = "\033[97m"
_ANSI_DIM    = "\033[90m"
_ANSI_RESET  = "\033[0m"
_ANSI_BOLD   = "\033[1m"

_ANSI_SAVE    = "\033[s"
_ANSI_RESTORE = "\033[u"
_ANSI_CLRLINE = "\033[2K"
_ANSI_UP      = "\033[1A"

def _p(msg=""): print(f"{_ANSI_GREEN}{msg}{_ANSI_RESET}", flush=True)
def _pe(msg=""): print(f"{_ANSI_RED}{msg}{_ANSI_RESET}", flush=True)
def _pw(msg=""): print(f"{_ANSI_YELLOW}{msg}{_ANSI_RESET}")
def _pc(msg=""): print(f"{_ANSI_CYAN}{msg}{_ANSI_RESET}")
def _clear(): os.system("cls" if os.name == "nt" else "clear")

BAR = "━" * 50

def _get_terminal_width():
    try:
        return os.get_terminal_size().columns
    except Exception:
        return 100

# ============================================================
#  PT GAMING API (reused from ptgaming.py)
# ============================================================
BASE_URL       = "https://io.playgame.zone"
SIGN_SECRET    = "p&YCK^Ko0$!!1ha6N?4he5HaZb"
_APP_TERMINAL  = "2"
_APP_CV        = "2.10.7.2"
_APP_UA        = "okhttp/4.12.0"

# For Nuitka onefile: sys.executable points to the temp extraction folder,
# but sys.argv[0] always points to the actual .exe location.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))

# Look for pt_accounts.json and .pt_proxy in PTGAMING folder (sibling folder)
# Folder structure:
#   📁 Escalera PTGAMING/  ← this script
#   📁 PTGAMING/           ← ptgaming.py, pt_accounts.json, .pt_proxy
_PTGAMING_DIR = os.path.join(os.path.dirname(_SCRIPT_DIR), "PTGAMING")
if not os.path.isdir(_PTGAMING_DIR):
    # Fallback: same folder as this script
    _PTGAMING_DIR = _SCRIPT_DIR

ACCOUNTS_FILE = os.path.join(_PTGAMING_DIR, "pt_accounts.json")
_PROXY_FILE   = os.path.join(_PTGAMING_DIR, ".pt_proxy")
_PROXY_FILE_ESC = os.path.join(_SCRIPT_DIR, ".esc_proxy")

PROXY = None
_session = requests.Session()
_sticky_sessions = {}
_sticky_lock = threading.Lock()


def _make_sticky_proxy(phone):
    """Build sticky proxy URL — adds __session-{phone} to Data Impulse username."""
    if not PROXY:
        return None
    try:
        raw = PROXY if "://" in PROXY else f"http://{PROXY}"
        p = urlparse(raw)
        if not p.username or not p.hostname:
            return PROXY
        new_user = f"{p.username}__session-{phone}"
        from urllib.parse import urlunparse
        netloc = f"{new_user}:{p.password}@{p.hostname}:{p.port}"
        return urlunparse((p.scheme, netloc, p.path, p.params, p.query, p.fragment))
    except Exception:
        return PROXY


def _get_session(phone=None):
    """Return sticky session per account (same IP), or rotating session."""
    if phone:
        with _sticky_lock:
            if phone in _sticky_sessions:
                return _sticky_sessions[phone]
            s = requests.Session()
            sticky = _make_sticky_proxy(phone)
            if sticky:
                s.proxies = {"http": sticky, "https": sticky}
            _sticky_sessions[phone] = s
            return s
    return _session


def _load_proxy():
    global PROXY
    if os.path.exists(_PROXY_FILE):
        try:
            with open(_PROXY_FILE) as f:
                saved = f.read().strip()
            if saved:
                PROXY = saved
                _session.proxies = {"http": PROXY, "https": PROXY}
                _p(f"   Proxy: ON")
                return
        except Exception:
            pass
    _p("   Proxy: direct (no proxy)")


def load_accounts():
    if os.path.exists(ACCOUNTS_FILE):
        try:
            with open(ACCOUNTS_FILE) as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


# --- Signing (same as ptgaming.py) ---
def _jsval(v):
    if isinstance(v, list):
        parts = []
        for x in v:
            if isinstance(x, bool): continue
            if isinstance(x, (int, float)): parts.append(str(x))
            elif isinstance(x, str) and x.strip() != "": parts.append(x)
        return ",".join(parts)
    return str(v)

def _clean(obj):
    out = {}
    for k, v in obj.items():
        if v is None or isinstance(v, bool): continue
        if isinstance(v, list):
            if len(v) > 0: out[k] = v
        elif isinstance(v, (int, float)): out[k] = v
        elif isinstance(v, str):
            if v.strip() != "" and v not in ("null", "{}", "[]"): out[k] = v
    return out

def make_sign(data, ts, terminal=int(_APP_TERMINAL)):
    signed = {"terminal": terminal, "ts": ts}
    signed.update(data)
    signed = _clean(signed)
    joined = "||".join(_jsval(signed[k]) for k in sorted(signed.keys()))
    return hashlib.md5(f"{joined}||{SIGN_SECRET}".encode()).hexdigest()

def _calc_s(sign):
    return hashlib.md5(sign.encode()).hexdigest()


# --- HTTP helpers ---
def _app_post_form(path, data, device_id, token=None, suid=None, phone=None):
    ts = str(int(time.time()))
    sign = make_sign(data, int(ts))
    h = {
        "ts": ts, "sign": sign, "s": _calc_s(sign),
        "terminal": _APP_TERMINAL, "dudd": device_id,
        "client-version": _APP_CV,
        "User-Agent": _APP_UA, "Accept": "*/*",
    }
    if token:
        h["token"] = token
    if suid:
        h["suid"] = suid
    try:
        r = _get_session(phone).post(BASE_URL + path, data=data, headers=h, timeout=15)
        return r.json()
    except Exception as e:
        return {"_error": str(e)}

def _api_post(path, data, device_id, token=None):
    """Site-mode POST (terminal=128) for jili/login."""
    ts = int(time.time())
    terminal = 128
    signed = {"terminal": terminal, "ts": ts}
    signed.update(data)
    signed = _clean(signed)
    joined = "||".join(_jsval(signed[k]) for k in sorted(signed.keys()))
    sign = hashlib.md5(f"{joined}||{SIGN_SECRET}".encode()).hexdigest()
    s = _calc_s(sign)
    h = {
        "terminal": str(terminal), "client-version": "2.10.7.2",
        "Content-Type": "application/x-www-form-urlencoded",
        "dudd": device_id, "Accept": "*/*",
        "User-Agent": "Mozilla/5.0 (Linux; Android 9; SM-N976N) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/128.0.0.0 Mobile Safari/537.36",
        "Origin": "https://www.ptgaming.ph",
        "Referer": "https://www.ptgaming.ph/",
        "ts": str(ts), "sign": sign, "s": s,
    }
    if token:
        h["token"] = token
    try:
        r = _session.post(BASE_URL + path, data=data, headers=h, timeout=15)
        return r.json()
    except Exception as e:
        return {"_error": str(e)}


# --- Site mode constants (terminal=128, for login & balance) ---
TERMINAL       = 128
CLIENT_VERSION = "2.10.7.2"
APP_PACKAGE    = "com.playmate.playzone"
PAGE_URL       = "https://www.ptgaming.ph/"
TELEPHONE_CODE = "+63"
CAPSOLVER_KEY  = "CAP-DDE94675F770EACF4015C47A9781424AE4AF3CF9AEEF80EBED98B3D6750EAC7F"
_UA = ("Mozilla/5.0 (Linux; Android 9; SM-N976N) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/128.0.0.0 Mobile Safari/537.36")

_accounts_lock = threading.Lock()

def _headers(device_id, extra=None):
    h = {
        "terminal": str(TERMINAL), "client-version": CLIENT_VERSION,
        "Content-Type": "application/x-www-form-urlencoded",
        "dudd": device_id, "Accept": "*/*", "User-Agent": _UA,
        "Origin": "https://www.ptgaming.ph", "Referer": "https://www.ptgaming.ph/",
    }
    if extra: h.update(extra)
    return h

def api_post(path, data, device_id, cf_token=None, cf_scene=None, suid=None, phone=None, token=None, ca_type=None):
    ts = int(time.time())
    sign = make_sign(data, ts, terminal=TERMINAL)
    extra = {"ts": str(ts), "sign": sign, "s": _calc_s(sign)}
    if cf_token: extra["cf-token"] = cf_token
    if cf_scene: extra["cf-scene"] = cf_scene
    if suid: extra["suid"] = suid
    if token: extra["token"] = token
    if ca_type: extra["CaType"] = ca_type
    try:
        sess = _get_session(phone)
        r = sess.post(BASE_URL + path, data=data,
                      headers=_headers(device_id, extra), timeout=15)
        return r.json()
    except Exception as e:
        return {"_error": str(e)}


def save_account(phone, token, suid, device_id, password=""):
    with _accounts_lock:
        accts = load_accounts()
        accts[phone] = {
            "phone": phone, "token": token, "suid": suid,
            "device_id": device_id, "password": password,
            "updated": int(time.time()),
        }
        with open(ACCOUNTS_FILE, "w") as f:
            json.dump(accts, f, indent=2)


def solve_turnstile(sitekey, action="", cdata=""):
    task = {"type": "AntiTurnstileTaskProxyLess", "websiteURL": PAGE_URL, "websiteKey": sitekey}
    meta = {}
    if action: meta["action"] = action
    if cdata: meta["cdata"] = cdata
    if meta: task["metadata"] = meta
    r = requests.post("https://api.capsolver.com/createTask",
                      json={"clientKey": CAPSOLVER_KEY, "task": task}, timeout=30).json()
    if r.get("errorId", 0) != 0:
        raise RuntimeError(f"capsolver: {r.get('errorCode')} {r.get('errorDescription')}")
    task_id = r["taskId"]
    for _ in range(120):
        time.sleep(1)
        res = requests.post("https://api.capsolver.com/getTaskResult",
                            json={"clientKey": CAPSOLVER_KEY, "taskId": task_id}, timeout=30).json()
        if res.get("status") == "ready":
            return res["solution"]["token"]
        if res.get("status") == "failed":
            raise RuntimeError("capsolver task failed")
    raise RuntimeError("capsolver timed out")


def get_turnstile_keys(device_id, retries=3):
    for attempt in range(retries):
        try:
            res = api_post("/cloudflare/v1/turnstile/keys", {}, device_id)
            keys = {i["scene"]: i["sitekey"] for i in res.get("data", [])}
            if keys: return keys
            if attempt < retries - 1:
                time.sleep(2)
        except Exception:
            if attempt < retries - 1:
                time.sleep(2)
    return {}


def _login_body(cf, idfa, device_id, phone):
    return {
        "appChannel": "h5", "appPackageName": APP_PACKAGE,
        "deviceId": device_id, "deviceModel": "WEB", "deviceVersion": "WEB",
        "appVersion": CLIENT_VERSION, "sysTimezone": "null", "sysLanguage": "null",
        "source": 0, "isNative": 0, "telephoneCode": TELEPHONE_CODE,
        "registration_channel": "H5", "phone": phone,
        "cf-token": cf, "cf-scene": "COMMON_INVISABLE", "idfa": idfa,
        "gclid": "", "gbraid": "", "wbraid": "", "version": "", "twclid": "",
    }


def login_password(phone, password, device_id, keys):
    cf = solve_turnstile(keys["COMMON_INVISABLE"])
    body = _login_body(cf, str(uuid.uuid4()), device_id, phone)
    body["password"] = hashlib.md5(password.encode()).hexdigest()
    res = api_post("/api/v2/player/sign-in", body, device_id,
                   cf_token=cf, cf_scene="COMMON_INVISABLE", phone=phone)
    if res.get("code") != 200:
        return {"_error": f"[{res.get('code')}] {res.get('msg', 'login failed')}"}
    d = res["data"]
    token = d.get("token")
    suid = d.get("user_info", {}).get("suid")
    save_account(phone, token, suid, device_id, password)
    return {"token": token, "suid": suid}


def get_balance(acct):
    """Get balance in pesos (centavos / 100)."""
    res = api_post("/api/v2/jili/backhall", {"token": acct["token"]},
                   acct["device_id"], suid=acct.get("suid"), phone=acct.get("phone"))
    if res.get("code") == 200:
        bal = res.get("balance", res.get("data", {}).get("balance"))
        try:
            return bal / 100.0
        except Exception:
            return None
    return None


# ============================================================
#  PRAGMATIC PLAY LIVE — GAME LAUNCH
# ============================================================
DEPOSIT_CHANNELS = {
    "gcash": ("gcashwebpay", "GCash (QR link)"),
    "maya":  ("mayapay",     "Maya (redirect)"),
    "qrph":  ("mayaqrph",    "QRPH (QR link)"),
}

def _deposit_split(amt):
    """Split deposit amount into (amount_per, amount_num) — from PlaytimeConsole."""
    amt = int(amt)
    if amt % 100 == 0:
        return 100, amt // 100
    elif amt % 50 == 0:
        return 50, amt // 50
    else:
        return 10, max(amt // 10, 1)

def deposit(acct, channel_key, amount):
    ident, _ = DEPOSIT_CHANNELS[channel_key]
    a_per, a_num = _deposit_split(amount)
    body = {
        "token": acct["token"], "appPackageName": APP_PACKAGE,
        "appVersion": CLIENT_VERSION, "amount": amount, "identifier": ident,
        "config_id": 0, "amount_per": a_per, "amount_num": a_num,
        "back_bonus": 0, "ratio_to_bonus": 1,
        "platform": "android_1", "api_compat": 1,
    }
    ph = acct.get("phone")
    res = api_post("/api/v2/payment/balance-add", body,
                   acct["device_id"], suid=acct.get("suid"), phone=ph)
    if res.get("code") != 200:
        return None, f"deposit failed: {res.get('msg', res)}"
    d = res["data"]
    pay_url = d.get("paymentUrl")
    return pay_url, "OK"


def _launch_game(acct):
    """
    Launch flow:
    1. POST /api/v2/jili/login → game_url
    2. GET game_url (playGame.do?key=...) → 302 → game/load
    3. GET game/load → HTML with embedded GameLaunch URL
    4. GET GameLaunch → 302 redirect with JSESSIONID, userId, socket_server
    Returns dict with ws_url, jsession_id, user_id, table_id or None on failure.
    """
    token = acct["token"]
    device_id = acct["device_id"]
    phone = acct.get("phone")
    suid = acct.get("suid")

    # Step 1: jili/login (site mode terminal=128, same as ptgaming.py)
    _p("   Launching game...")
    res = api_post("/api/v2/jili/login",
                   {"token": token, "third_game_id": "402", "company_id": "10"},
                   device_id, suid=suid, phone=phone,
                   token=token, ca_type="PragmaticPlay")
    if res.get("code") not in (0, 200):
        _pe(f"   Launch failed: {res.get('msg', res)}")
        return None
    game_url = res.get("game_url", "")
    if not game_url:
        _pe("   No game_url returned")
        return None

    # Step 2: GET playGame.do → redirect → game/load
    try:
        r = _get_session(phone).get(game_url, allow_redirects=True, timeout=20)
    except Exception as e:
        _pe(f"   game_url fetch failed: {e}")
        return None

    # Step 3: Extract GameLaunch URL from HTML
    html = r.text
    # Find GameLaunch URL in the HTML
    match = re.search(r'(https://games\.pragmaticplaylive\.net/api/secure/GameLaunch\?[^"\'<>\s]+)', html)
    if not match:
        _pe("   Could not find GameLaunch URL in page")
        return None
    launch_url = match.group(1)
    launch_url = launch_url.replace("\\u0026", "&").replace("&amp;", "&")

    # Step 4: GET GameLaunch → 302 redirect with all params
    _browser_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Sec-Fetch-Site": "cross-site",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Dest": "iframe",
        "Upgrade-Insecure-Requests": "1",
    }
    try:
        # Use a clean session (no proxy) for Pragmatic Play's server
        # and PreparedRequest to prevent URL re-encoding
        from requests import Request, Session
        clean = Session()
        prepped = Request('GET', launch_url, headers=_browser_headers).prepare()
        prepped.url = launch_url  # Force exact URL, no re-encoding
        r2 = clean.send(prepped, allow_redirects=False, timeout=20)
    except Exception as e:
        _pe(f"   GameLaunch failed: {e}")
        return None

    if r2.status_code not in (301, 302):
        _pe(f"   GameLaunch returned {r2.status_code} (expected redirect)")
        return None

    location = r2.headers.get("Location", "")
    if not location:
        _pe("   No redirect from GameLaunch")
        return None

    params = parse_qs(urlparse(location).query)
    jsession = params.get("JSESSIONID", [None])[0] or params.get("token", [None])[0]
    user_id = params.get("userId", [None])[0]
    socket_server = params.get("socket_server", [None])[0]
    table_id = params.get("table_id", [None])[0]

    if not jsession or not user_id:
        _pe(f"   Missing session params: JSESSIONID={jsession}, userId={user_id}")
        return None

    if not socket_server:
        socket_server = "wss://gs24.pragmaticplaylive.net/game"

    return {
        "jsession_id": jsession,
        "user_id": user_id,
        "socket_server": socket_server,
        "table_id": table_id or "pwnhicogrzeodk79",
    }


# ============================================================
#  WEBSOCKET — MULTI-TABLE BACCARAT LOBBY
# ============================================================
class BaccaratLobby:
    """Connects to Pragmatic Play Live WS in multi-table mode.
    Receives data for all baccarat tables simultaneously."""

    def __init__(self, creds, bet_amount, stop_loss, take_profit, start_balance, phone="", min_streak=3, acct=None, strategy=5, max_concurrent=5):
        self.creds = creds
        self.phone = phone
        self._acct = acct or {}
        self.bet_amount = bet_amount
        self.base_bet = bet_amount
        self.stop_loss = stop_loss
        self.take_profit = take_profit
        self.start_balance = start_balance
        self.balance = start_balance
        self.min_streak = min_streak
        self.strategy = strategy  # 1-8

        # Table data
        self.tables = {}          # table_id -> {name, closed, betting_time, min, max}
        self.shoe_summary = {}    # table_id -> {banker, player, tie, total}
        self.shoe_history = {}    # table_id -> list of "B"/"P" (ties skipped)
        self.last_natural = {}    # table_id -> side_str if last result was 8 or 9
        self._last_natural_score = {}  # table_id -> score (8 or 9)
        self._last_loser_score = {}   # table_id -> loser's score
        self._card_scores = {}        # (table_id, game_id) -> {player: [], banker: []}
        self.table_order = []     # ordered list of table IDs
        self._config_order = []   # tableconfig names in arrival order (to map ID→name)

        # Game state
        self.current_games = {}   # table_id -> game_id
        self.betting_open = {}    # table_id -> bool
        self.ws = None
        self.running = False
        self.stop_flag = threading.Event()

        # Bet tracking — multiple simultaneous bets
        self.pending_bets = {}    # table_id -> {table_id, game_id, side_str, side_code, amount, accepted}
        self.max_concurrent = max_concurrent   # max simultaneous bets
        self.rounds = 0
        self.wins = 0
        self.losses = 0
        self.ties = 0
        self.net = 0.0
        self.consecutive_losses = 0
        self.table_losses = {}    # table_id -> consecutive losses (for per-table Martingale)
        self.table_wins = {}      # table_id -> consecutive wins (for reverse Martingale)
        self.global_step = 0      # global win-step for strategies 6/7/8 (tracks across tables)
        self._hotseat_breaks = {}  # table_id -> consecutive pattern breaks (strategy 8)
        self._hotseat_last_pred = {}  # table_id -> last predicted side (to track breaks)

        # Lock for thread-safe output
        self._lock = threading.Lock()
        self._pin_active = False
        self._saved = False  # prevent double-save

        # Live log file
        from datetime import datetime
        ts = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_dir = os.path.join(_SCRIPT_DIR, "results")
        os.makedirs(log_dir, exist_ok=True)
        self._log_file = os.path.join(log_dir, f"{phone}_{ts}.txt")
        with open(self._log_file, "w", encoding="utf-8") as f:
            f.write(f"ESCALERA RESULTS\n")
            f.write(f"{'='*50}\n")
            f.write(f"Account: {phone}\n")
            f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Balance: ₱{start_balance:,.2f}\n")
            f.write(f"Bet: ₱{bet_amount}  |  SL: ₱{stop_loss:,}  |  TP: ₱{take_profit:,}\n")
            strat_names = {1:"Streak/PingPong", 2:"OnlyTwo/Sandwich", 3:"Separated/Switch", 4:"Natural 9", 5:"Natural 8/9", 6:"2-Step Natural 8/9", 7:"3-Step Natural 8/9", 8:"Hotseat"}
            f.write(f"Strategy: {strat_names.get(self.strategy, '?')}\n")
            f.write(f"{'='*50}\n")

    # ---- Pinned status bar at the bottom ----
    def _pin_status(self):
        """Rewrite the pinned status line at the very bottom of terminal."""
        if not self._pin_active:
            return
        with self._lock:
            line = self._status_line()
            sys.stdout.write(f"\r{_ANSI_CLRLINE}{_ANSI_DIM}{line}{_ANSI_RESET}")
            sys.stdout.flush()

    def _print_above(self, msg):
        """Print a line ABOVE the pinned status bar."""
        with self._lock:
            if self._pin_active:
                sys.stdout.write(f"\r{_ANSI_CLRLINE}{msg}\n")
                line = self._status_line()
                sys.stdout.write(f"{_ANSI_CLRLINE}{_ANSI_DIM}{line}{_ANSI_RESET}")
                sys.stdout.flush()
            else:
                print(msg)

    def _log(self, line):
        """Append a line to the live results file."""
        try:
            with open(self._log_file, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    def _ws_url(self):
        base_table = self.creds["table_id"]
        jsid = quote(self.creds["jsession_id"], safe="")
        return (f"{self.creds['socket_server']}?"
                f"JSESSIONID={jsid}"
                f"&tableId={base_table}"
                f"&type=json"
                f"&multiTable=true"
                f"&mtbGroupId=4"
                f"&mtbInGame=true")

    def _send_ping(self, table_id):
        ts = int(time.time() * 1000)
        self.ws.send(f'<ping channel="table-{table_id}" time="{ts}"/>')

    def _send_bet(self, table_id, game_id, amount, side):
        """Send bet. side: 0=PLAYER, 1=BANKER. amount in PHP."""
        ts = int(time.time() * 1000)
        uid = self.creds["user_id"]
        xml = (f'<command channel="table-{table_id}">'
               f'<lpbet gm="mtb_desktop" gId="{game_id}" uId="{uid}" ck="{ts}" >'
               f'<bet amt="{amount}" bc="{side}" ck="{ts}"/>'
               f'</lpbet></command>')
        self.ws.send(xml)

    def _table_name(self, table_id):
        t = self.tables.get(table_id, {})
        name = t.get("name", table_id)
        # Clean up raw IDs: VIETNAMESE_SPEED_BACCARAT_1 → Vietnamese Speed Baccarat 1
        # Also handles random IDs like Cbcf6Qas8Fscb222
        name = name.replace("_", " ")
        if name.isupper() or name == table_id:
            name = name.title()
        return name

    def _hunt_best_table(self):
        """Find the table with the highest streak (most P or B wins).
        Returns (table_id, side_str, side_code, win_count, total, pct) or None."""
        best = None
        best_score = 0
        for tid, ss in self.shoe_summary.items():
            # Skip closed tables
            t = self.tables.get(tid, {})
            if t.get("closed") == "true":
                continue
            b = int(ss.get("banker", 0))
            p = int(ss.get("player", 0))
            total = int(ss.get("total", 0))
            if total < 3:
                continue  # skip tables with too few rounds
            if b > p and b > best_score:
                best = (tid, "BANKER", 1, b, total)
                best_score = b
            elif p > b and p > best_score:
                best = (tid, "PLAYER", 0, p, total)
                best_score = p
            elif p == b and p > best_score:
                # Tie in wins — pick BANKER (lower house edge)
                best = (tid, "BANKER", 1, b, total)
                best_score = b
        if best:
            tid, side_str, side_code, wins, total = best
            pct = int(wins / total * 100) if total else 0
            return tid, side_str, side_code, wins, total, pct
        return None

    def _status_line(self):
        live = sum(1 for tid in self.table_order
                   if self.tables.get(tid, {}).get("closed") != "true")
        if live == 0:
            live = len(self.shoe_summary)
        results = sum(1 for s in self.shoe_summary.values() if int(s.get('total',0))>0)
        net_s = f"+₱{self.net:,.0f}" if self.net >= 0 else f"-₱{abs(self.net):,.0f}"
        left = f"{_ANSI_YELLOW}scanning {live} tables ({results} with results){_ANSI_RESET}"
        right = (f"{_ANSI_GREEN}Bal ₱{self.balance:,.0f}{_ANSI_RESET}  "
                 f"{_ANSI_YELLOW}R{self.rounds}{_ANSI_RESET} "
                 f"{_ANSI_BLUE}W{self.wins}{_ANSI_RESET} "
                 f"{_ANSI_RED}L{self.losses}{_ANSI_RESET} "
                 f"T{self.ties}  "
                 f"{_ANSI_GREEN}Net {net_s}{_ANSI_RESET}")
        # For gap calc, use plain text lengths
        left_plain = f"scanning {live} tables ({results} with results)"
        right_plain = f"Bal P{self.balance:,.0f}  R{self.rounds} W{self.wins} L{self.losses} T{self.ties}  Net {net_s}"
        w = _get_terminal_width()
        gap = max(2, w - len(left_plain) - len(right_plain))
        return f"{left}{' ' * gap}{right}"

    def _on_message(self, ws, raw):
        try:
            data = json.loads(raw)
        except Exception:
            return  # XML pong or non-JSON

        # --- tablesorder ---
        if "tablesorder" in data:
            self.table_order = data["tablesorder"]
            return

        # --- tableconfig ---
        if "tableconfig" in data:
            tc = data["tableconfig"]
            name = tc.get("table_name", "")
            closed = tc.get("table_closed", "false")
            bet_time = tc.get("betting_time", "13")
            min_bet = tc.get("table_bet_min_limit", "10")
            max_bet = tc.get("table_bet_max_limit", "1000000")
            # Map config to table_id by arrival order
            idx = len(self._config_order)
            self._config_order.append(name)
            if idx < len(self.table_order):
                tid = self.table_order[idx]
                self.tables[tid] = {
                    "name": name, "closed": closed,
                    "betting_time": int(bet_time),
                    "min": int(min_bet), "max": int(max_bet),
                }
            return

        # --- subscribe ---
        if "subscribe" in data:
            sub = data["subscribe"]
            tid = sub.get("table", "")
            if tid:
                if tid not in self.table_order:
                    self.table_order.append(tid)
                if tid not in self.tables:
                    self.tables[tid] = {"name": tid, "closed": "false",
                                        "betting_time": 13, "min": 10, "max": 1000000}
            return

        # --- ShoeSummary ---
        if "ShoeSummary" in data:
            ss = data["ShoeSummary"]
            tid = ss.get("table", "")
            new_total = int(ss.get("totalGames", 0))
            old_total = int(self.shoe_summary.get(tid, {}).get("total", 0))
            b_count = int(ss.get("bankerWinCounter", 0))
            p_count = int(ss.get("playerWinCounter", 0))
            # New shoe or first time — reset/seed history from counts
            if new_total < old_total or tid not in self.shoe_history:
                # Seed history from summary counts (we don't know the order,
                # but we know the last result from which side has more)
                # Build a rough sequence: dominant side gets the tail
                hist = []
                if b_count > 0 and p_count > 0:
                    # Alternate then fill dominant at end
                    minor = "P" if b_count > p_count else "B"
                    major = "B" if b_count > p_count else "P"
                    minor_n = min(b_count, p_count)
                    major_n = max(b_count, p_count)
                    # Put minor first, then major streak at end
                    for _ in range(minor_n):
                        hist.append(minor)
                    for _ in range(major_n):
                        hist.append(major)
                elif b_count > 0:
                    hist = ["B"] * b_count
                elif p_count > 0:
                    hist = ["P"] * p_count
                self.shoe_history[tid] = hist
            self.shoe_summary[tid] = {
                "banker": b_count,
                "player": p_count,
                "tie": int(ss.get("tieCounter", 0)),
                "total": new_total,
            }
            # Make sure table entry exists
            if tid not in self.tables:
                self.tables[tid] = {"name": tid, "closed": "false",
                                    "betting_time": 13, "min": 10, "max": 1000000}
            # Only update status bar every few tables to avoid flicker
            if len(self.shoe_summary) % 5 == 0:
                self._pin_status()
            return

        # --- tableconfig with table field (some configs include it) ---
        # Already handled above

        # --- game (new round) ---
        if "game" in data:
            g = data["game"]
            tid = g.get("table", "")
            gid = g.get("id", "")
            if tid and gid:
                self.current_games[tid] = gid
            return

        # --- timer ---
        if "timer" in data:
            t = data["timer"]
            tid = t.get("table", "")
            val = int(t.get("value", 0))
            gid = t.get("id", "")
            if tid and gid:
                self.current_games[tid] = gid
            return

        # --- card (track both player/banker scores) ---
        if "card" in data:
            c = data["card"]
            tid = c.get("table", "")
            gid = c.get("game", "")
            place = c.get("place", "")  # "player" or "banker"
            sc = c.get("sc", "")        # e.g. "KD7", "7S1", "9D4"
            if tid and gid and place and sc:
                key = (tid, gid)
                if key not in self._card_scores:
                    self._card_scores[key] = {"player": [], "banker": []}
                # Card value: rank is sc[:-2], face cards (0/J/Q/K)=0, A=1, 2-9=face
                rank = sc[:-2]
                if rank in ("0", "J", "Q", "K"):
                    val = 0
                elif rank == "1":
                    val = 1
                else:
                    try: val = int(rank) % 10
                    except: val = 0
                self._card_scores[key][place].append(val)
            return

        # --- betsopen ---
        if "betsopen" in data:
            bo = data["betsopen"]
            tid = bo.get("table", "")
            gid = bo.get("game", "")
            self.betting_open[tid] = True
            if tid and gid:
                self.current_games[tid] = gid
            # --- HUNT: try to place a bet ---
            if not self.stop_flag.is_set():
                self._try_hunt_and_bet(tid, gid)
            return

        # --- betsclosed ---
        if "betsclosed" in data:
            bc = data["betsclosed"]
            tid = bc.get("table", "")
            self.betting_open[tid] = False
            return

        # --- bets (confirmation) ---
        if "bets" in data:
            b = data["bets"]
            # Find unconfirmed bet to match
            for tid, pb in list(self.pending_bets.items()):
                if not pb.get("accepted"):
                    if b.get("bc") == "true":
                        pb["accepted"] = True
                    else:
                        name = self._table_name(pb["table_id"])
                        self._print_above(f"{_ANSI_RED}✗ REJECTED {name} {pb['side_str']} ₱{pb['amount']}{_ANSI_RESET}")
                        del self.pending_bets[tid]
                    break
            return

        # --- gameresult ---
        if "gameresult" in data:
            gr = data["gameresult"]
            tid = gr.get("table", "")
            result = gr.get("result", "")  # "player", "banker", "tie"
            code = int(gr.get("code", -1))  # 0=player, 1=banker, 2=tie

            # Track history (skip ties)
            if result.upper() in ("BANKER", "PLAYER"):
                side = "B" if result.upper() == "BANKER" else "P"
                if tid not in self.shoe_history:
                    self.shoe_history[tid] = []
                self.shoe_history[tid].append(side)

                # Hotseat break tracking (strategy 8)
                if self.strategy == 8 and tid in self._hotseat_last_pred:
                    pred = self._hotseat_last_pred[tid]
                    actual = "BANKER" if side == "B" else "PLAYER"
                    if actual != pred:
                        self._hotseat_breaks[tid] = self._hotseat_breaks.get(tid, 0) + 1
                    else:
                        self._hotseat_breaks[tid] = 0  # reset on match
                    del self._hotseat_last_pred[tid]

            # Track natural 8/9 for betting strategy
            score = int(gr.get("score", 0))
            gid = gr.get("gameId", "")
            if score >= 8 and result.upper() in ("BANKER", "PLAYER"):
                self.last_natural[tid] = result.upper()
                self._last_natural_score[tid] = score
                # Calculate loser's score from card data
                key = (tid, gid)
                cards = self._card_scores.get(key, {})
                loser_side = "banker" if result.upper() == "PLAYER" else "player"
                loser_cards = cards.get(loser_side, [])
                if loser_cards:
                    self._last_loser_score[tid] = sum(loser_cards) % 10
                else:
                    self._last_loser_score[tid] = -1  # unknown
                # Cleanup old card data
                self._card_scores.pop(key, None)
            else:
                self.last_natural.pop(tid, None)
                self._last_natural_score.pop(tid, None)
                self._last_loser_score.pop(tid, None)
                # Cleanup card data for non-natural results
                gid2 = gr.get("gameId", "")
                self._card_scores.pop((tid, gid2), None)

            if tid in self.pending_bets:
                self._handle_result(tid, result, code)
            return

        # --- win ---
        if "win" in data:
            w = data["win"]
            tid = w.get("table", "")
            nwb = float(w.get("nwb", 0))
            if tid in self.pending_bets:
                bet = self.pending_bets[tid]
                name = self._table_name(bet["table_id"])
                side = bet["side_str"]
                amt = bet["amount"]
                outcome = bet.get("outcome", "")
                self.rounds += 1

                # Update balance FIRST, then display
                self.balance += nwb
                self.net += nwb

                # Confirmed line
                self._print_above(f"{_ANSI_GREEN}✓ confirmed {name} {side} ₱{amt}{_ANSI_RESET}")

                net_s = f"+₱{self.net:,.0f}" if self.net >= 0 else f"-₱{abs(self.net):,.0f}"

                if outcome == "tie":
                    self.ties += 1
                    self._print_above(f"{_ANSI_YELLOW}TIE  {name} {side} — bet returned{_ANSI_RESET}")
                    self._log(f"TIE  {name} {side} P{amt} — bet returned")
                elif outcome == "win":
                    self.wins += 1
                    self.table_losses[tid] = 0
                    # Reverse Martingale: global step progression
                    win_cap = 2 if self.strategy == 7 else 1
                    if self.global_step >= win_cap:
                        self.global_step = 0  # max step reached, reset
                    else:
                        self.global_step = min(self.global_step + 1, win_cap)  # clamp
                    self._print_above(
                        f"{_ANSI_BLUE}WIN  {name} {side} +₱{amt}{_ANSI_RESET}  "
                        f"{_ANSI_GREEN}Bal ₱{self.balance:,.2f}{_ANSI_RESET} "
                        f"{_ANSI_GREEN}▲ ₱{amt}{_ANSI_RESET}  "
                        f"({_ANSI_GREEN}net {net_s}{_ANSI_RESET})")
                    self._log(f"WIN  {name} {side} +P{amt}  Bal P{self.balance:,.2f} ▲ P{amt}  (net {net_s})")
                elif outcome == "loss":
                    self.losses += 1
                    self.consecutive_losses += 1
                    self.table_losses[tid] = self.table_losses.get(tid, 0) + 1
                    self.table_wins[tid] = 0
                    self.global_step = 0  # reset progression on loss
                    self._print_above(
                        f"{_ANSI_RED}LOSS {name} {side} -₱{amt}{_ANSI_RESET}  "
                        f"{_ANSI_GREEN}Bal ₱{self.balance:,.2f}{_ANSI_RESET} "
                        f"{_ANSI_RED}▼ ₱{amt}{_ANSI_RESET}  "
                        f"({_ANSI_GREEN}net {net_s}{_ANSI_RESET})")
                    self._log(f"LOSS {name} {side} -P{amt}  Bal P{self.balance:,.2f} ▼ P{amt}  (net {net_s})")
                else:
                    # outcome not set yet (win arrived before gameresult)
                    # just display with nwb
                    if nwb > 0:
                        self.wins += 1
                        self.table_losses[tid] = 0
                        win_cap2 = 2 if self.strategy == 7 else 1
                        if self.global_step >= win_cap2:
                            self.global_step = 0
                        else:
                            self.global_step = min(self.global_step + 1, win_cap2)  # clamp
                        self._print_above(
                            f"{_ANSI_BLUE}WIN  {name} {side} +₱{nwb:,.0f}{_ANSI_RESET}  "
                            f"{_ANSI_GREEN}Bal ₱{self.balance:,.2f}{_ANSI_RESET} "
                            f"{_ANSI_GREEN}▲ ₱{nwb:,.0f}{_ANSI_RESET}  "
                            f"({_ANSI_GREEN}net {net_s}{_ANSI_RESET})")
                        self._log(f"WIN  {name} {side} +P{nwb:,.0f}  Bal P{self.balance:,.2f} (net {net_s})")
                    elif nwb < 0:
                        self.losses += 1
                        self.consecutive_losses += 1
                        self.table_losses[tid] = self.table_losses.get(tid, 0) + 1
                        self.table_wins[tid] = 0
                        self.global_step = 0  # reset progression on loss
                        self._print_above(
                            f"{_ANSI_RED}LOSS {name} {side} -₱{abs(nwb):,.0f}{_ANSI_RESET}  "
                            f"{_ANSI_GREEN}Bal ₱{self.balance:,.2f}{_ANSI_RESET} "
                            f"{_ANSI_RED}▼ ₱{abs(nwb):,.0f}{_ANSI_RESET}  "
                            f"({_ANSI_GREEN}net {net_s}{_ANSI_RESET})")
                        self._log(f"LOSS {name} {side} -P{abs(nwb):,.0f}  Bal P{self.balance:,.2f} (net {net_s})")
                    else:
                        self.ties += 1
                        self._print_above(f"{_ANSI_YELLOW}TIE  {name} {side} — bet returned{_ANSI_RESET}")
                        self._log(f"TIE  {name} {side} P{amt} — bet returned")

                del self.pending_bets[tid]  # free up slot

                # Sync real balance EVERY round
                if self._acct:
                    try:
                        real_bal = get_balance(self._acct)
                        if real_bal is not None:
                            if abs(real_bal - self.balance) > 1:
                                self._print_above(f"{_ANSI_YELLOW}⚡ Balance sync: ₱{self.balance:,.0f} → ₱{real_bal:,.0f}{_ANSI_RESET}")
                            self.balance = real_bal
                            self.net = real_bal - self.start_balance
                    except Exception:
                        pass

                # Check SL/TP
                if self.stop_loss > 0 and self.balance <= self.stop_loss:
                    self._print_above(f"{_ANSI_RED}\n{'━'*50}{_ANSI_RESET}")
                    self._print_above(f"{_ANSI_RED}⛔ STOP LOSS hit! Balance: ₱{self.balance:,.2f}{_ANSI_RESET}")
                    self._log(f"⛔ STOP LOSS hit! Balance: P{self.balance:,.2f}")
                    self.stop_flag.set()
                elif self.take_profit > 0 and self.balance >= self.take_profit:
                    self._print_above(f"{_ANSI_GREEN}\n{'━'*50}{_ANSI_RESET}")
                    self._print_above(f"{_ANSI_GREEN}🎯 TAKE PROFIT hit! Balance: ₱{self.balance:,.2f}{_ANSI_RESET}")
                    self._log(f"🎯 TAKE PROFIT hit! Balance: P{self.balance:,.2f}")
                    self.stop_flag.set()
                elif self.balance < self.base_bet and not self.pending_bets:
                    self._print_above(f"{_ANSI_RED}\n{'━'*50}{_ANSI_RESET}")
                    self._print_above(f"{_ANSI_RED}⛔ Balance ₱{self.balance:,.2f} below minimum bet ₱{self.base_bet}. Stopping.{_ANSI_RESET}")
                    self._log(f"⛔ Balance P{self.balance:,.2f} below min bet P{self.base_bet}. Stopping.")
                    self.stop_flag.set()
            return

    def _detect_pattern(self, hist):
        """Detect betting pattern from shoe history.
        Returns (side_str, pattern_name) or (None, None).
        Patterns:
          streak  — 3+ same in a row → bet same side (BBB→B, PPP→P)
          jumping — 3+ alternating → bet opposite of last (PBP→B, BPB→P)
          pairs   — pair then switch → bet the new side (PPB→B, BBP→P, PPBB→B, BBPP→P)
        """
        n = len(hist)
        if n < self.min_streak:
            return None, None

        # 1. Streak — last min_streak results all same
        tail = hist[-self.min_streak:]
        if all(x == tail[0] for x in tail):
            side = "BANKER" if tail[0] == "B" else "PLAYER"
            return side, "streak"

        # 2. Jumping — last 3+ alternating (BPBP... or PBPB...)
        if n >= 3:
            jump = True
            for i in range(-2, 0):
                if hist[i] == hist[i - 1]:
                    jump = False
                    break
            # Also check the one before that if we have 3
            if jump and hist[-1] != hist[-2] and hist[-2] != hist[-3]:
                # Bet opposite of last
                bet_side = "BANKER" if hist[-1] == "P" else "PLAYER"
                return bet_side, "jumping"

        # 3. Pairs — PP then B (or BB then P), or PPBB, BBPP
        if n >= 3:
            # PPB → bet B, BBP → bet P
            if hist[-3] == hist[-2] and hist[-1] != hist[-2]:
                bet_side = "BANKER" if hist[-1] == "B" else "PLAYER"
                return bet_side, "pairs"
        if n >= 4:
            # PPBB → bet B, BBPP → bet P
            if hist[-4] == hist[-3] and hist[-2] == hist[-1] and hist[-3] != hist[-2]:
                bet_side = "BANKER" if hist[-1] == "B" else "PLAYER"
                return bet_side, "pairs"

        return None, None

    def _check_strategy(self, table_id):
        """Check if table matches the selected strategy. Returns (side_str, label) or (None, None)."""
        hist = self.shoe_history.get(table_id, [])

        # Strategy 1: Streak/PingPong — (PPPP) (BBBB) (PBPB) (BPBP)
        if self.strategy == 1:
            if len(hist) < 4:
                return None, None
            tail = hist[-4:]
            # Streak: PPPP or BBBB — bet same
            if all(x == tail[0] for x in tail):
                side = "BANKER" if tail[0] == "B" else "PLAYER"
                return side, "".join(tail)
            # PingPong: PBPB or BPBP — bet next in alternation
            if tail[0] != tail[1] and tail[1] != tail[2] and tail[2] != tail[3]:
                side = "BANKER" if tail[-1] == "P" else "PLAYER"
                return side, "".join(tail)
            return None, None

        # Strategy 2: OnlyTwo/Sandwich — (PBBPBB) (BPPBPP) (PPBBBPP) (BBPPPBB)
        if self.strategy == 2:
            if len(hist) < 6:
                return None, None
            t6 = hist[-6:]
            # PBBPBB → bet P, BPPBPP → bet B
            if t6[0] != t6[1] and t6[1] == t6[2] and t6[3] == t6[0] and t6[4] == t6[1] and t6[5] == t6[2]:
                side = "BANKER" if t6[0] == "B" else "PLAYER"
                return side, "".join(t6)
            # PPBBBPP pattern (need 7)
            if len(hist) >= 7:
                t7 = hist[-7:]
                # PPBBBPP → bet B, BBPPPBB → bet P
                if (t7[0] == t7[1] and t7[1] != t7[2] and t7[2] == t7[3] == t7[4]
                        and t7[5] == t7[0] and t7[6] == t7[1]):
                    side = "BANKER" if t7[2] == "B" else "PLAYER"
                    return side, "".join(t7)
            return None, None

        # Strategy 3: Separated/Switch — (PPPPBP) (BBBBPB) (PPPBPPP) (BBBPBBB)
        if self.strategy == 3:
            if len(hist) < 6:
                return None, None
            t6 = hist[-6:]
            # PPPPBP → bet P, BBBBPB → bet B
            if (t6[0] == t6[1] == t6[2] == t6[3] and t6[4] != t6[3] and t6[5] == t6[3]):
                side = "BANKER" if t6[0] == "B" else "PLAYER"
                return side, "".join(t6)
            # PPPBPPP or BBBPBBB (need 7)
            if len(hist) >= 7:
                t7 = hist[-7:]
                if (t7[0] == t7[1] == t7[2] and t7[3] != t7[2] and t7[4] == t7[0]
                        and t7[5] == t7[0] and t7[6] == t7[0]):
                    side = "BANKER" if t7[0] == "B" else "PLAYER"
                    return side, "".join(t7)
            return None, None

        # Strategy 4: Natural 9 only
        if self.strategy == 4:
            if table_id not in self.last_natural:
                return None, None
            # Check score — we stored side_str only when score >= 8
            # For natural 9 only, we need score == 9
            # We'll store score in last_natural_score dict
            score = self._last_natural_score.get(table_id, 0)
            if score == 9:
                side = self.last_natural[table_id]
                return side, f"natural9"
            return None, None

        # Strategy 5: Natural 8/9 (original)
        if self.strategy == 5:
            if table_id not in self.last_natural:
                return None, None
            side = self.last_natural[table_id]
            return side, "natural8/9"

        # Strategy 6: 2-Step Natural 8/9 — strict 8v4 and 9v5 only
        if self.strategy == 6:
            if table_id not in self.last_natural:
                return None, None
            score = self._last_natural_score.get(table_id, 0)
            loser = self._last_loser_score.get(table_id, -1)
            # Strictly 9v5 or 8v4 only
            if score == 9 and loser == 5:
                side = self.last_natural[table_id]
                return side, f"9v5"
            if score == 8 and loser == 4:
                side = self.last_natural[table_id]
                return side, f"8v4"
            return None, None

        # Strategy 7: 3-Step Natural 8/9 — strict 8v4 and 9v5 only, max 3 concurrent
        if self.strategy == 7:
            if table_id not in self.last_natural:
                return None, None
            score = self._last_natural_score.get(table_id, 0)
            loser = self._last_loser_score.get(table_id, -1)
            # Strictly 9v5 or 8v4 only
            if score == 9 and loser == 5:
                side = self.last_natural[table_id]
                return side, f"9v5"
            if score == 8 and loser == 4:
                side = self.last_natural[table_id]
                return side, f"8v4"
            return None, None

        # Strategy 8: Hotseat — pattern detection (streak/chop/stair)
        # Scan bead road for clear pattern, bet WITH the pattern
        if self.strategy == 8:
            if len(hist) < 8:
                return None, None
            tail = hist[-10:] if len(hist) >= 10 else hist[-8:]
            side_str, label = self._hotseat_detect(table_id, tail)
            return side_str, label

        return None, None

    def _hotseat_detect(self, table_id, tail):
        """Hotseat pattern detection — returns (side_str, label) or (None, None).
        Detects 3 pattern types on the bead road:
          1. Streak: 3+ same in a row → bet continuation
          2. Chop: alternating P-B-P-B → bet opposite of last
          3. Stair: pairs PPBBPPBB → bet based on pair position
        Requires 5 consecutive pattern matches before entry.
        Exits (returns None) after 2 consecutive pattern breaks.
        """
        if len(tail) < 6:
            return None, None

        # --- Detect pattern type from last 8-10 results ---
        # Count consecutive matches for each pattern type

        # 1. STREAK detection: check if last 5+ results follow streak behavior
        #    (runs of 3+ same side appearing)
        streak_matches = 0
        last5 = tail[-5:]
        if all(x == last5[0] for x in last5):
            # 5 in a row — strong streak
            streak_matches = 5
        elif all(x == tail[-4] for x in tail[-4:]):
            streak_matches = 4
        elif all(x == tail[-3] for x in tail[-3:]):
            streak_matches = 3

        if streak_matches >= 3:
            # Bet continuation of streak
            side = "BANKER" if tail[-1] == "B" else "PLAYER"
            # Check break count — if the last result broke a previous streak, skip
            breaks = self._hotseat_breaks.get(table_id, 0)
            if breaks >= 2:
                self._hotseat_breaks[table_id] = 0  # reset for next pattern
                return None, None
            return side, f"streak{streak_matches}"

        # 2. CHOP detection: alternating P-B-P-B-P
        chop_matches = 0
        for i in range(1, min(len(tail), 8)):
            if tail[-(i)] != tail[-(i+1)]:
                chop_matches += 1
            else:
                break
        if chop_matches >= 5:
            # Bet opposite of last result
            side = "BANKER" if tail[-1] == "P" else "PLAYER"
            breaks = self._hotseat_breaks.get(table_id, 0)
            if breaks >= 2:
                self._hotseat_breaks[table_id] = 0
                return None, None
            return side, f"chop{chop_matches}"

        # 3. STAIR/PAIRS detection: PPBBPPBB (pairs of 2 stepping)
        # Check if results form pairs: [PP][BB][PP][BB]...
        if len(tail) >= 6:
            pairs_ok = True
            pair_count = 0
            i = len(tail) - 1
            while i >= 1:
                if tail[i] == tail[i-1]:  # pair found
                    pair_count += 1
                    # Check this pair differs from next pair
                    if i >= 3 and tail[i-2] == tail[i-3] and tail[i] != tail[i-2]:
                        pair_count += 1
                        i -= 4
                        continue
                    elif i < 3:
                        break
                    else:
                        pairs_ok = False
                        break
                else:
                    pairs_ok = False
                    break

            if pairs_ok and pair_count >= 3:
                # We're in a stair pattern
                # If current pair count is 1 (just started new pair), bet same
                # If current pair count is 2 (pair complete), bet switch
                last_two = tail[-2:]
                if last_two[0] == last_two[1]:
                    # Pair complete — next should switch
                    side = "BANKER" if tail[-1] == "P" else "PLAYER"
                else:
                    # Mid-pair — next should match last
                    side = "BANKER" if tail[-1] == "B" else "PLAYER"
                breaks = self._hotseat_breaks.get(table_id, 0)
                if breaks >= 2:
                    self._hotseat_breaks[table_id] = 0
                    return None, None
                return side, f"stair{pair_count}"

        return None, None

    def _try_hunt_and_bet(self, open_table_id, game_id):
        """When betsopen fires, bet on this table if it has a matching pattern."""
        # Stop flag already set — don't place new bets
        if self.stop_flag.is_set():
            return
        # Already betting on this table
        if open_table_id in self.pending_bets:
            return
        # Max concurrent bets reached
        if len(self.pending_bets) >= self.max_concurrent:
            return
        # Strategy 7: throttle at 3 concurrent bets — wait for results before hunting more
        if self.strategy == 7 and len(self.pending_bets) >= 3:
            return

        # Check strategy
        side_str, label = self._check_strategy(open_table_id)
        if side_str is None:
            return
        side_code = 1 if side_str == "BANKER" else 0

        # Bet sizing depends on strategy
        if self.strategy == 6:
            # 2-Step: double after WIN (base→2x→reset) — global step
            step = min(self.global_step, 1)  # cap at 1 doubling
            table_bet = self.base_bet * (2 ** step)
        elif self.strategy == 7:
            # 3-Step: double after WIN (base→2x→4x→reset) — global step
            step = min(self.global_step, 2)  # cap at 2 doublings
            table_bet = self.base_bet * (2 ** step)
        else:
            # Reverse Martingale: double after WIN (base→2x→reset) — global step
            step = min(self.global_step, 1)  # cap at 1 doubling
            table_bet = self.base_bet * (2 ** step)

        # Check balance
        if self.balance < table_bet:
            return

        # Check table limits
        t = self.tables.get(open_table_id, {})
        min_bet = t.get("min", 10)
        max_bet = t.get("max", 1000000)
        actual_bet = max(min_bet, min(table_bet, max_bet))

        name = self._table_name(open_table_id)
        live = sum(1 for tid in self.shoe_summary
                   if self.tables.get(tid, {}).get("closed") != "true")

        hist_tail = "".join(self.shoe_history.get(open_table_id, [])[-8:])
        step_tag = f" step{self.global_step + 1}"
        self._print_above(f"{_ANSI_CYAN}→ HUNT {name} {side_str} ₱{actual_bet} ({label} {hist_tail}){step_tag}  [{live} live]{_ANSI_RESET}")
        self._log(f"→ HUNT {name} {side_str} P{actual_bet} ({label} {hist_tail}){step_tag}  [{live} live]")

        # Send bet
        self.pending_bets[open_table_id] = {
            "table_id": open_table_id,
            "game_id": game_id,
            "side_str": side_str,
            "side_code": side_code,
            "amount": actual_bet,
            "accepted": False,
        }
        # Hotseat: store prediction for break tracking
        if self.strategy == 8:
            self._hotseat_last_pred[open_table_id] = side_str
        self._send_bet(open_table_id, game_id, actual_bet, side_code)

    def _handle_result(self, tid, result, code):
        """Process game result for a pending bet on table tid.
        Only records the outcome — the WIN/LOSS line is printed by _handle_win
        after the server updates the balance."""
        bet = self.pending_bets.get(tid)
        if not bet:
            return

        result_upper = result.upper()
        bet_side = bet["side_str"]

        if result_upper == "TIE":
            bet["outcome"] = "tie"
        elif result_upper == bet_side:
            bet["outcome"] = "win"
        else:
            bet["outcome"] = "loss"

    def _on_error(self, ws, error):
        _pe(f"   WS error: {error}")

    def _on_close(self, ws, close_status, close_msg):
        if self.running and not self.stop_flag.is_set():
            _pw("   WS disconnected. Full re-login in 5s...")
            time.sleep(5)
            # Clear stale state
            self.shoe_summary.clear()
            self.shoe_history.clear()
            self.last_natural.clear()
            self._hotseat_breaks.clear()
            self._hotseat_last_pred.clear()
            self.tables.clear()
            self.pending_bets.clear()
            self.table_losses.clear()
            self.table_wins.clear()
            self.global_step = 0

            # Full re-login
            for attempt in range(5):
                try:
                    _pw(f"   Re-login attempt {attempt + 1}/5...")
                    keys = get_turnstile_keys(self._acct["device_id"])
                    if not keys:
                        _pe("   Failed captcha, retrying in 10s...")
                        time.sleep(10)
                        continue
                    result = login_password(self._acct["phone"],
                                            self._acct["password"],
                                            self._acct["device_id"], keys)
                    if result.get("_error") or not result.get("token"):
                        _pe(f"   Login failed: {result.get('_error', 'no token')}, retrying in 10s...")
                        time.sleep(10)
                        continue
                    # Update token
                    self._acct["token"] = result["token"]
                    self._acct["suid"] = result.get("suid")
                    # Re-launch game
                    new_creds = _launch_game(self._acct)
                    if not new_creds:
                        _pe("   Failed to launch game, retrying in 10s...")
                        time.sleep(10)
                        continue
                    # Update creds and reconnect WS
                    self.creds = new_creds
                    self._connect()
                    # Wait for tables to reload
                    for _ in range(30):
                        if len(self.shoe_summary) >= 5:
                            break
                        time.sleep(1)
                    live = sum(1 for tid in self.shoe_summary
                               if self.tables.get(tid, {}).get("closed") != "true")
                    _p(f"   Reconnected — {live} live tables found")
                    # Update balance
                    real_bal = get_balance(self._acct)
                    if real_bal is not None:
                        self.balance = real_bal
                        _p(f"   Balance: ₱{real_bal:,.2f}")
                    return
                except Exception as e:
                    _pe(f"   Reconnect error: {e}, retrying in 10s...")
                    time.sleep(10)
            _pe("   Failed to reconnect after 5 attempts. Stopping.")
            self.stop_flag.set()

    def _on_open(self, ws):
        _p("   Connected to Pragmatic Play Live!")
        # Start ping + status refresh thread
        def _pinger():
            tick = 0
            while self.running and not self.stop_flag.is_set():
                try:
                    base = self.creds["table_id"]
                    self._send_ping(base)
                except Exception:
                    pass
                tick += 1
                if tick % 3 == 0:  # refresh status bar every 30s
                    self._pin_status()
                time.sleep(10)
        threading.Thread(target=_pinger, daemon=True).start()

    def _connect(self):
        url = self._ws_url()
        self.ws = websocket.WebSocketApp(
            url,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
            on_open=self._on_open,
        )
        # Run WS in a thread
        wst = threading.Thread(target=self.ws.run_forever,
                               kwargs={"ping_interval": 0}, daemon=True)
        wst.start()

    def run(self):
        """Main loop — connect WS and wait for stop."""
        self.running = True
        atexit.register(self._save_results)  # auto-save on crash/window close
        print(f"\n{_ANSI_GREEN}{BAR} Running LIVE BACCARAT {BAR}{_ANSI_RESET}")
        strat_names = {1:"Streak/PingPong", 2:"OnlyTwo/Sandwich", 3:"Separated/Switch", 4:"Natural 9", 5:"Natural 8/9", 6:"2-Step Natural 8/9", 7:"3-Step Natural 8/9", 8:"Hotseat"}
        _p(f"HUNT TABLE — {strat_names.get(self.strategy, 'Natural 8/9')} Strategy")
        _p(f"Bet ₱{self.bet_amount}     SL: ₱{self.stop_loss:,}  TP: ₱{self.take_profit:,}")
        _p(f"Press s=Stop\n")

        self._connect()

        # Wait for tables to load
        _p("   Waiting for table data...")
        for _ in range(30):
            if len(self.shoe_summary) >= 5:
                break
            time.sleep(1)

        live = sum(1 for tid in self.shoe_summary
                   if self.tables.get(tid, {}).get("closed") != "true")
        _p(f"   Found {live} live tables with results")

        # Activate pinned status bar at bottom
        self._pin_active = True
        # Reserve bottom line: print blank + status
        print()  # extra line so pinned bar has space
        self._pin_status()

        # Wait for stop (s + Enter) or SL/TP
        try:
            if sys.stdin is None or not hasattr(sys.stdin, 'readline'):
                # GUI mode (pythonw) — no stdin, just wait on stop_flag
                while not self.stop_flag.is_set():
                    self.stop_flag.wait(1)
            else:
                while not self.stop_flag.is_set():
                    try:
                        inp = input()
                        if inp.strip().lower() == "s":
                            self._pin_active = False
                            _pw("\n   Stopping... waiting for pending bets...")
                            self.stop_flag.set()
                            break
                    except EOFError:
                        # GUI redirected stdout — wait on flag instead
                        while not self.stop_flag.is_set():
                            self.stop_flag.wait(1)
                        break
        except KeyboardInterrupt:
            self.stop_flag.set()

        # Wait for pending bets to resolve (up to 60s for multi-table)
        wait = 0
        while self.pending_bets and wait < 60:
            remaining = len(self.pending_bets)
            if wait % 5 == 0:
                _pw(f"   Waiting for {remaining} pending bet(s)...")
            time.sleep(1)
            wait += 1

        # Count unresolved bets as losses
        if self.pending_bets:
            unresolved = len(self.pending_bets)
            lost_amount = sum(b["amount"] for b in self.pending_bets.values())
            self.balance -= lost_amount
            self.net -= lost_amount
            self.losses += unresolved
            self.rounds += unresolved
            self._print_above(f"{_ANSI_RED}⚠ {unresolved} bets unresolved — counted as loss (₱{lost_amount:,}){_ANSI_RESET}")
            self.pending_bets.clear()

        self._pin_active = False
        self.running = False
        if self.ws:
            try:
                self.ws.close()
            except Exception:
                pass

        # Clear the pinned line
        sys.stdout.write(f"\033[9999;1H{_ANSI_CLRLINE}\n")
        sys.stdout.flush()
        self._show_summary()

    def _save_results(self):
        """Append summary to the live log file — safe to call multiple times, only saves once."""
        if self._saved or self.rounds == 0:
            return
        self._saved = True
        try:
            net_sign = "+" if self.net >= 0 else ""
            with open(self._log_file, "a", encoding="utf-8") as f:
                f.write(f"{'='*50}\n")
                f.write(f"Summary\n")
                f.write(f"Results: W{self.wins} L{self.losses} T{self.ties}  Net {net_sign}₱{self.net:,.0f}\n")
                f.write(f"₱{self.start_balance:,.2f} → ₱{self.balance:,.2f}\n")
                f.write(f"{'='*50}\n")
            _p(f"   Results saved: {self._log_file}")
        except Exception:
            pass  # best effort on crash

    def _show_summary(self):
        print(f"\n{_ANSI_GREEN}Summary{_ANSI_RESET}")
        _p(f"Results: W{self.wins} L{self.losses} T{self.ties}  "
           f"Net {'+' if self.net >= 0 else ''}₱{self.net:,.0f}")
        _p(f"₱{self.start_balance:,.2f} → ₱{self.balance:,.2f}")
        self._save_results()


# ============================================================
#  LICENSE SYSTEM (server-validated, machine-ID bound)
# ============================================================
_LICENSE_FILE = os.path.join(_SCRIPT_DIR, ".esc_license")
_LICENSE_BASE = "https://escalera-license.onrender.com/api/license"

def _get_machine_id():
    """Get a unique machine identifier (HWID)."""
    import platform
    raw = ""
    if platform.system() == "Windows":
        try:
            import subprocess
            out = subprocess.check_output(
                'wmic csproduct get UUID', shell=True, text=True, stderr=subprocess.DEVNULL)
            for line in out.strip().split('\n'):
                line = line.strip()
                if line and line != 'UUID':
                    raw = line; break
        except Exception:
            pass
    if not raw:
        for p in ['/etc/machine-id', '/var/lib/dbus/machine-id']:
            try:
                with open(p) as f:
                    raw = f.read().strip(); break
            except Exception:
                pass
    if not raw:
        import platform as _pl
        raw = f"{_pl.node()}-{os.environ.get('USERNAME', os.environ.get('USER', '?'))}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]

def _normalize_key(raw_key):
    """Normalize a pasted key."""
    clean = raw_key.strip().upper()
    k = clean.replace(" ", "").replace("-", "").replace("\t", "")
    if len(k) == 16 and all(c in "0123456789ABCDEF" for c in k):
        return "-".join(k[i:i+4] for i in range(0, 16, 4))
    return clean

def _license_post(endpoint, payload):
    """POST to license server with SSL fallback. Returns dict or None."""
    url = f"{_LICENSE_BASE}/{endpoint}"
    for verify in (True, False):
        try:
            r = requests.post(url, json=payload, timeout=30, verify=verify)
            return r.json()
        except Exception:
            continue
    return None

def _validate_server(key, hwid):
    """Call license server to validate. Returns dict or None on network error."""
    return _license_post("validate", {"key": key, "hwid": hwid, "version": "1.0"})

def _get_license_info():
    """Return license info dict: {valid, type, days_left, expires, secs_left}."""
    import datetime as _dt
    mid = _get_machine_id()
    now = _dt.datetime.now()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    info = {"valid": False, "type": None, "days_left": 0, "expires": "", "secs_left": 0}

    # Load local cache if exists
    data = {}
    if os.path.exists(_LICENSE_FILE):
        try:
            with open(_LICENSE_FILE) as f:
                data = json.load(f)
        except Exception:
            pass

    saved_key = data.get("key", "")
    ltype = data.get("type", "")

    # No saved key — need license
    if not saved_key or ltype not in ("license", "dev"):
        return info

    # Validate with server
    srv = _validate_server(saved_key, mid)
    if srv is not None:
        if srv.get("valid"):
            secs_left = srv.get("secs_left", 0)
            info.update(valid=True,
                        type=srv.get("type", "license"),
                        days_left=srv.get("days_left", 0),
                        secs_left=secs_left,
                        expires=srv.get("expires", ""))
            # Update local cache
            data["server_checked"] = now_str
            try:
                with open(_LICENSE_FILE, "w") as f:
                    json.dump(data, f)
            except Exception:
                pass
        else:
            info["type"] = srv.get("error", "invalid")
        return info
    else:
        # Server unreachable — allow offline grace (max 24h since last check)
        last_check = data.get("server_checked")
        if last_check:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    lc_dt = _dt.datetime.strptime(last_check, fmt); break
                except ValueError:
                    continue
            else:
                lc_dt = now
            offline_hrs = (now - lc_dt).total_seconds() / 3600
            if offline_hrs < 24:
                # Grace period — use server expiry from cache
                exp_str = data.get("expires", "")
                if exp_str:
                    try:
                        exp_date = _dt.datetime.strptime(exp_str, "%Y-%m-%d")
                        secs_left = (exp_date - now).total_seconds()
                        if secs_left > 0:
                            info.update(valid=True, type=ltype,
                                        days_left=int(secs_left / 86400) + 1,
                                        secs_left=secs_left,
                                        expires=exp_str)
                        else:
                            info["type"] = "license_expired"
                        return info
                    except ValueError:
                        pass
        info["type"] = "no_connection"
        return info


def _format_countdown(secs, use_days=False):
    """Format seconds into HH:MM:SS or Xd HH:MM:SS."""
    if secs <= 0:
        return "00:00:00"
    if use_days and secs >= 86400:
        d = int(secs // 86400)
        h = int((secs % 86400) // 3600)
        m = int((secs % 3600) // 60)
        s = int(secs % 60)
        return f"{d}d {h:02d}:{m:02d}:{s:02d}"
    h = int(secs // 3600)
    m = int((secs % 3600) // 60)
    s = int(secs % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def _show_license_status(info):
    """Show license status line under the banner with live countdown."""
    if info["type"] == "dev":
        print(f"   {_ANSI_GREEN}Premium (Developer){_ANSI_RESET}", flush=True)
        return
    elif info["type"] == "license":
        secs_left = info.get("secs_left", 0)
        for i in range(3):
            cd = _format_countdown(secs_left - i, use_days=True)
            print(f"\r   {_ANSI_GREEN}Premium — {cd} remaining{_ANSI_RESET}   ", end="", flush=True)
            if i < 2:
                time.sleep(1)
        print(flush=True)
        return


_DEV_MACHINES = {"8f67629be7f3bf5b"}

def _verify_license():
    """Check license: machine-ID bound key, server-validated. No trial."""
    import datetime as _dt
    mid = _get_machine_id()
    if mid in _DEV_MACHINES:
        _p("   Developer mode — license bypassed")
        return {"valid": True, "type": "dev", "days_left": 9999, "expires": "never"}
    now_str = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    info = _get_license_info()

    if info["valid"]:
        return info

    if info["type"] == "license_expired":
        _pe(f"   License expired")
    elif info["type"] == "no_connection":
        _pe(f"   Cannot reach license server. Check your internet.")
    elif info["type"] == "wrong_device":
        _pe(f"   This key is registered to another device.")
    elif info["type"] and info["type"] not in (None, ""):
        _pe(f"   {info['type']}")

    # Ask for license key
    print(f"\n   {_ANSI_RED}License Required{_ANSI_RESET}")
    print(f"   {_ANSI_YELLOW}Machine ID: {mid}{_ANSI_RESET}")
    print(f"   {_ANSI_DIM}Send this Machine ID to the developer to get your key.{_ANSI_RESET}\n")
    for attempt in range(3):
        try:
            key_raw = input("   Enter license key: ")
        except (EOFError, KeyboardInterrupt):
            break
        key = _normalize_key(key_raw)
        if not key:
            continue
        # Validate key with server
        srv = _validate_server(key, mid)
        if srv is None:
            _pe(f"   Cannot reach license server. Try again later.")
            continue
        if srv.get("valid"):
            ltype = srv.get("type", "license")
            try:
                with open(_LICENSE_FILE, "w") as f:
                    json.dump({"key": key, "type": ltype,
                               "mid": mid, "expires": srv.get("expires", ""),
                               "server_checked": now_str}, f)
            except Exception:
                pass
            if ltype == "dev":
                _p("   Developer mode activated!")
            else:
                _p(f"   License activated! {srv.get('days_left', '?')} days "
                   f"(expires {srv.get('expires', '?')})")
            return _get_license_info()
        remaining = 2 - attempt
        err_msg = srv.get("error", "rejected")
        if err_msg == "wrong_device":
            _pe(f"   This key is registered to another device.")
        else:
            _pe(f"   Invalid key. ({err_msg})")
        if remaining > 0:
            print(f"   {_ANSI_DIM}{remaining} attempt(s) left.{_ANSI_RESET}")
    input("\n   Press Enter to exit...")
    return False


# ============================================================
#  MAIN
# ============================================================
def _proxy_menu():
    """Let user set/change/remove proxy. Capsolver is built-in, not affected."""
    global PROXY
    # Load saved proxy
    saved_proxy = ""
    if os.path.exists(_PROXY_FILE_ESC):
        try:
            with open(_PROXY_FILE_ESC) as f:
                saved_proxy = f.read().strip()
        except Exception:
            pass
    elif os.path.exists(_PROXY_FILE):
        try:
            with open(_PROXY_FILE) as f:
                saved_proxy = f.read().strip()
        except Exception:
            pass

    if saved_proxy:
        PROXY = saved_proxy
        _session.proxies = {"http": PROXY, "https": PROXY}
        _p(f"   Proxy: ON")
        print(f"   {_ANSI_DIM}[C] Change proxy  [R] Remove proxy  [Enter] Continue{_ANSI_RESET}", flush=True)
        try:
            choice = input(f"   ").strip().upper()
        except (EOFError, KeyboardInterrupt):
            return
        if choice == "R":
            PROXY = None
            _session.proxies = {}
            # Remove saved proxy files
            for pf in (_PROXY_FILE_ESC, _PROXY_FILE):
                try:
                    if os.path.exists(pf):
                        os.remove(pf)
                except Exception:
                    pass
            _pw("   Proxy removed!")
        elif choice == "C":
            print(f"   {_ANSI_CYAN}Format: http://user:pass@host:port{_ANSI_RESET}")
            try:
                new_proxy = input(f"   Proxy URL: ").strip()
            except (EOFError, KeyboardInterrupt):
                return
            if new_proxy:
                PROXY = new_proxy
                _session.proxies = {"http": PROXY, "https": PROXY}
                try:
                    with open(_PROXY_FILE_ESC, "w") as f:
                        f.write(new_proxy)
                except Exception:
                    pass
                _p("   Proxy saved!")
        return

    # No proxy — offer to set one
    _p("   Proxy: OFF")
    print(f"   {_ANSI_DIM}[P] Set proxy  [Enter] Skip{_ANSI_RESET}", flush=True)
    try:
        choice = input(f"   ").strip().upper()
    except (EOFError, KeyboardInterrupt):
        return
    if choice == "P":
        print(f"   {_ANSI_CYAN}Format: http://user:pass@host:port{_ANSI_RESET}")
        try:
            new_proxy = input(f"   Proxy URL: ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if new_proxy:
            PROXY = new_proxy
            _session.proxies = {"http": PROXY, "https": PROXY}
            try:
                with open(_PROXY_FILE_ESC, "w") as f:
                    f.write(new_proxy)
            except Exception:
                pass
            _p("   Proxy saved!")


def main(lic_info=None):
    _clear()
    G = _ANSI_GREEN
    R = _ANSI_RESET
    Y = _ANSI_YELLOW
    D = _ANSI_DIM
    mid = _get_machine_id()
    print(f"""
{G}███████╗███████╗ ██████╗ █████╗ ██╗     ███████╗██████╗  █████╗{R}
{G}██╔════╝██╔════╝██╔════╝██╔══██╗██║     ██╔════╝██╔══██╗██╔══██╗{R}
{G}█████╗  ███████╗██║     ███████║██║     █████╗  ██████╔╝███████║{R}
{G}██╔══╝  ╚════██║██║     ██╔══██║██║     ██╔══╝  ██╔══██╗██╔══██║{R}
{G}███████╗███████║╚██████╗██║  ██║███████╗███████╗██║  ██║██║  ██║{R}
{G}╚══════╝╚══════╝ ╚═════╝╚═╝  ╚═╝╚══════╝╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝{R}
{G}Live Baccarat Table Hunter v1.0{R}
""")
    # License status with live countdown
    if lic_info:
        _show_license_status(lic_info)
    # Machine ID
    print(f"   {D}Machine ID: {mid}{R}", flush=True)
    print()

    # Proxy menu
    _proxy_menu()

    # Login
    print()
    phone = input(f"   {_ANSI_WHITE}Log in: {_ANSI_RESET}").strip()
    if not phone:
        return

    saved = load_accounts().get(phone, {})
    pw = saved.get("password", "")
    if not pw:
        pw = input(f"   {_ANSI_WHITE}Password: {_ANSI_RESET}").strip()
        if not pw:
            _pe("   No password provided")
            return

    device_id = saved.get("device_id") or ''.join(random.choices(string.ascii_lowercase + string.digits, k=16))
    keys = get_turnstile_keys(device_id)
    if not keys:
        _pe("   Failed to get captcha keys")
        return
    result = login_password(phone, pw, device_id, keys)
    if result.get("_error"):
        _pe(f"   Login failed: {result['_error']}")
        return
    if not result.get("token"):
        _pe("   Login failed: no token")
        return

    acct = {"phone": phone, "token": result["token"],
            "suid": result.get("suid"), "device_id": device_id,
            "password": pw}
    bal = get_balance(acct)
    if bal is None:
        _pe("   Can't get balance after login")
        return

    print()
    _p(f"   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    _p(f"   Account: {_ANSI_CYAN}{phone}{_ANSI_RESET}")
    _p(f"   Balance: {_ANSI_CYAN}₱{bal:,.2f}{_ANSI_RESET}")
    _p(f"   ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    # Menu after login
    while True:
        print()
        _p("   ◈ 1. Play Live Baccarat")
        _p("   ◈ 2. Deposit")
        _p("   ◈ 0. Exit")
        ch = input("   > ").strip()

        if ch == "0":
            return

        elif ch == "2":
            # --- Deposit ---
            print()
            _p("   Deposit Channel:")
            _p("     1. QRPH (QR link)")
            _p("     2. Maya (redirect)")
            _p("     3. GCash (QR link)")
            _p("     0. Back")
            dc = input("   > ").strip()
            ck = {"1": "qrph", "2": "maya", "3": "gcash"}.get(dc)
            if not ck:
                continue
            amt = input("   Amount (₱): ").strip()
            try:
                amt = int(amt)
            except Exception:
                _pe("   Invalid amount")
                continue
            pay_url, msg = deposit(acct, ck, amt)
            _p(f"   {msg}")
            if pay_url:
                _p(f"   PAY: {pay_url}")
                try:
                    import webbrowser
                    webbrowser.open(pay_url)
                    _p("   (Opened in browser)")
                except Exception:
                    pass
                input("\n   Press Enter after payment...")
            bal = get_balance(acct) or bal
            _p(f"   Balance: ₱{bal:,.2f}")

        elif ch == "1":
            # --- Play Live Baccarat ---
            bal = get_balance(acct) or bal
            if bal < 10:
                _pe("   Balance too low to play (min ₱10)")
                continue

            print()
            bet_input = input(f"   Bet amount (default 10, min 10): ").strip()
            bet_amount = int(bet_input) if bet_input else 10
            bet_amount = max(10, min(bet_amount, 100000))

            sl_input = input(f"   Stop Loss balance (default {int(bal/2)}): ").strip()
            stop_loss = int(sl_input) if sl_input else int(bal / 2)

            tp_input = input(f"   Take Profit target balance (default {int(bal*2)}): ").strip()
            take_profit = int(tp_input) if tp_input else int(bal * 2)

            mc_input = input(f"   Max concurrent bets (5-45, default 5): ").strip()
            max_conc = int(mc_input) if mc_input else 5
            max_conc = max(5, min(max_conc, 45))

            _p(f"\n   Bet: ₱{bet_amount}  |  SL: ₱{stop_loss:,}  |  TP: ₱{take_profit:,}  |  Max Bets: {max_conc}")

            _p(f"\n   Select Strategy:")
            _p(f"   [1] (PPPP) (BBBB) (PBPB) (BPBP)")
            _p(f"   [2] (PBBPBB) (BPPBPP) (PPBBBPP) (BBPPPBB)")
            _p(f"   [3] (PPPPBP) (BBBBPB) (PPPBPPP) (BBBPBBB)")
            _p(f"   [4] Natural 9")
            _p(f"   [5] Natural 8/9")
            _p(f"   [6] 2-Step Natural 8/9")
            _p(f"   [7] 3-Step Natural 8/9")
            _p(f"   [8] Hotseat (Streak/Chop/Stair)")
            strat_input = input(f"   Choice (default 5): ").strip()
            strategy = int(strat_input) if strat_input in ("1","2","3","4","5","6","7","8") else 5

            confirm = input("\n   Start? (y/n): ").strip().lower()
            if confirm not in ("y", "yes", ""):
                continue

            # Launch game
            creds = _launch_game(acct)
            if not creds:
                _pe("   Failed to launch game.")
                continue

            lobby = BaccaratLobby(creds, bet_amount, stop_loss, take_profit, bal, phone, acct=acct, strategy=strategy, max_concurrent=max_conc)
            lobby.run()

            # After game ends, fetch real balance
            real_bal = get_balance(acct)
            if real_bal is not None:
                bal = real_bal
                _p(f"\n   {_ANSI_CYAN}Real Balance: ₱{bal:,.2f}{_ANSI_RESET}")
            else:
                bal = lobby.balance


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--keygen":
        print("   Keygen moved to server. Use the admin API endpoint.")
        sys.exit(0)
    else:
        lic_info = _verify_license()
        if not lic_info:
            sys.exit(1)
        try:
            main(lic_info)
        except KeyboardInterrupt:
            print("\n   Interrupted.")
        except Exception as e:
            print(f"\n   Error: {e}")
        input("\n   Press Enter to exit...")
