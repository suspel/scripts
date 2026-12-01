#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ESCALERA GUI — Elegant Desktop App wrapper
===========================================
Separate GUI that wraps escalera.py logic.
Run this instead of escalera.py for the desktop experience.
"""

import tkinter as tk
from tkinter import ttk, messagebox
import threading, os, sys, json, time, io, queue, re, base64, tempfile
from datetime import datetime

# --- Import everything from escalera.py (same folder) ---
_SCRIPT_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
sys.path.insert(0, _SCRIPT_DIR)
os.chdir(_SCRIPT_DIR)

try:
    from escalera import (
        _get_machine_id, _get_license_info, _validate_server, _normalize_key,
        _DEV_MACHINES, _LICENSE_FILE, _LICENSE_BASE,
        load_accounts, get_turnstile_keys, login_password, get_balance,
        deposit, _launch_game, BaccaratLobby, _load_proxy, PROXY,
        _PROXY_FILE, _PROXY_FILE_ESC, _session,
        _SCRIPT_DIR as ESC_SCRIPT_DIR
    )
except ImportError as e:
    print(f"[!] Cannot import escalera.py: {e}")
    print("    Make sure escalera.py is in the same folder.")
    input("Press Enter to exit...")
    sys.exit(1)

# ============================================================
#  THEME — V2 Dark Elegant (Teal/Blue)
# ============================================================
COLORS = {
    "bg":           "#060810",
    "bg_card":      "#0f1220",
    "bg_input":     "#0c0f1a",
    "bg_hover":     "#161b2e",
    "accent":       "#00e5b0",
    "accent_dim":   "#00a080",
    "accent_glow":  "#00ffc8",
    "accent2":      "#0088ff",
    "red":          "#ff4d6a",
    "red_dim":      "#cc3355",
    "yellow":       "#ffc040",
    "blue":         "#4da6ff",
    "text":         "#f0f2f8",
    "text_dim":     "#6a7090",
    "text_muted":   "#3a3f58",
    "border":       "#1a1e30",
    "success":      "#00e5b0",
    "warning":      "#ffc040",
    "error":        "#ff4d6a",
    "player":       "#4da6ff",
    "banker":       "#ff4d6a",
    "tie":          "#00d4aa",
}

FONT_FAMILY = "Segoe UI"
FONTS = {
    "title":    (FONT_FAMILY, 28, "bold"),
    "subtitle": (FONT_FAMILY, 12, ""),
    "heading":  (FONT_FAMILY, 15, "bold"),
    "body":     (FONT_FAMILY, 11, ""),
    "body_b":   (FONT_FAMILY, 11, "bold"),
    "small":    (FONT_FAMILY, 9, ""),
    "small_b":  (FONT_FAMILY, 9, "bold"),
    "mono":     ("Consolas", 11, ""),
    "mono_sm":  ("Consolas", 10, ""),
    "big_num":  (FONT_FAMILY, 32, "bold"),
    "mid_num":  (FONT_FAMILY, 20, "bold"),
    "btn":      (FONT_FAMILY, 11, "bold"),
    "logo":     (FONT_FAMILY, 42, "bold"),
    "logo_sm":  (FONT_FAMILY, 18, "bold"),
    "badge":    (FONT_FAMILY, 9, "bold"),
    "version":  (FONT_FAMILY, 8, ""),
    "stat_lbl": (FONT_FAMILY, 10, "bold"),
    "stat_val": (FONT_FAMILY, 12, "bold"),
    "log_hdr":  (FONT_FAMILY, 11, "bold"),
}

VERSION = "1.6.3"

# Auto-update from GitHub releases (suspel/scripts is public)
GITHUB_REPO = "suspel/scripts"
GITHUB_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
EXE_NAME = "ESCALERA.exe"  # Name of the exe in GitHub release assets

# Embedded icon (base64-encoded .ico) so the exe is fully self-contained
_ICON_B64 = (
    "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"
)


class HoverButton(tk.Frame):
    """Modern flat button with hover effect."""
    def __init__(self, parent, text="", command=None, bg=None, fg=None,
                 width=200, height=42, radius=8, font=None, **kw):
        self._bg = bg or COLORS["accent"]
        self._fg = fg or "#000000"
        self._hover_bg = self._lighten(self._bg, 20)
        self._font = font or FONTS["btn"]
        self._command = command
        self._enabled = True
        super().__init__(parent, bg=parent["bg"], **kw)

        self._btn = tk.Label(self, text=text, bg=self._bg, fg=self._fg,
                             font=self._font, cursor="hand2",
                             padx=20, pady=10, anchor="center")
        self._btn.pack(fill="x", ipadx=width//6, ipady=height//8)

        self._btn.bind("<Enter>", self._on_enter)
        self._btn.bind("<Leave>", self._on_leave)
        self._btn.bind("<ButtonRelease-1>", lambda e: self._command() if self._command and self._enabled else None)

    def _on_enter(self, e):
        if self._enabled:
            self._btn.config(bg=self._hover_bg)

    def _on_leave(self, e):
        if self._enabled:
            self._btn.config(bg=self._bg)
        else:
            self._btn.config(bg=COLORS["bg_input"])

    def set_text(self, text):
        self._btn.config(text=text)

    def set_enabled(self, enabled):
        self._enabled = enabled
        if enabled:
            self._btn.config(cursor="hand2", bg=self._bg, fg=self._fg)
        else:
            self._btn.config(cursor="arrow", bg=COLORS["bg_input"], fg=COLORS["yellow"])

    @staticmethod
    def _lighten(hex_color, amount):
        hex_color = hex_color.lstrip('#')
        r = min(255, int(hex_color[0:2], 16) + amount)
        g = min(255, int(hex_color[2:4], 16) + amount)
        b = min(255, int(hex_color[4:6], 16) + amount)
        return f"#{r:02x}{g:02x}{b:02x}"


class StyledEntry(tk.Frame):
    """Entry with label and styling."""
    def __init__(self, parent, label="", show="", bg_override=None, **kw):
        card_bg = bg_override or COLORS["bg_card"]
        super().__init__(parent, bg=card_bg)
        if label:
            tk.Label(self, text=label, bg=card_bg, fg=COLORS["text_dim"],
                     font=FONTS["small_b"], anchor="w").pack(fill="x", pady=(0,6))
        self._var = tk.StringVar()
        self.entry = tk.Entry(self, textvariable=self._var, bg=COLORS["bg_input"],
                              fg=COLORS["text"], insertbackground=COLORS["accent"],
                              font=FONTS["body"], relief="flat", bd=0,
                              highlightthickness=1, highlightcolor=COLORS["accent"],
                              highlightbackground=COLORS["border"],
                              show=show)
        self.entry.pack(fill="x", ipady=10, padx=1)

    def get(self):
        return self._var.get().strip()

    def set(self, val):
        self._var.set(val)


class StyledCombo(tk.Frame):
    """Combobox with label."""
    def __init__(self, parent, label="", values=None, default=""):
        super().__init__(parent, bg=COLORS["bg_card"])
        if label:
            tk.Label(self, text=label, bg=COLORS["bg_card"], fg=COLORS["text_dim"],
                     font=FONTS["small_b"], anchor="w").pack(fill="x", pady=(0,6))
        self._var = tk.StringVar(value=default)
        self.combo = ttk.Combobox(self, textvariable=self._var, values=values or [],
                                  state="readonly", font=FONTS["body"])
        self.combo.pack(fill="x")

    def get(self):
        return self._var.get()


# ============================================================
#  MAIN APP
# ============================================================
class EscaleraApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("ESCALERA")
        self.root.geometry("1000x680")
        self.root.minsize(860, 600)
        self.root.configure(bg=COLORS["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Set window icon from embedded base64 (fully self-contained)
        try:
            ico_data = base64.b64decode(_ICON_B64)
            tmp = tempfile.NamedTemporaryFile(suffix=".ico", delete=False)
            tmp.write(ico_data)
            tmp.close()
            self.root.iconbitmap(tmp.name)
            self._ico_tmp = tmp.name  # prevent GC, cleanup on exit
        except Exception:
            pass

        # State
        self.acct = None
        self.balance = 0
        self.phone = ""
        self.lobby = None
        self.game_thread = None
        self.log_queue = queue.Queue()
        self._ansi_re = re.compile(r'\033\[[0-9;]*[A-Za-z]|\r')
        self._session_history = []     # In-memory only — gone when app closes
        self._session_start_time = None

        # Style ttk widgets
        self._style_ttk()

        # Container
        self.container = tk.Frame(self.root, bg=COLORS["bg"])
        self.container.pack(fill="both", expand=True)

        # Load proxy before showing login
        _load_proxy()

        # Show update check screen, then proceed to login
        self._show_update_screen()

    def _style_ttk(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TCombobox",
                         fieldbackground=COLORS["bg_input"],
                         background=COLORS["bg_input"],
                         foreground=COLORS["text"],
                         arrowcolor=COLORS["text_dim"],
                         bordercolor=COLORS["border"],
                         lightcolor=COLORS["bg_input"],
                         darkcolor=COLORS["bg_input"])
        style.map("TCombobox",
                   fieldbackground=[("readonly", COLORS["bg_input"])],
                   foreground=[("readonly", COLORS["text"])])

    def _clear(self):
        for w in self.container.winfo_children():
            w.destroy()

    # ---- AUTO-UPDATE ----

    def _show_update_screen(self):
        """Show update check splash before login."""
        self._clear()
        frame = tk.Frame(self.container, bg=COLORS["bg"])
        frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(frame, text="ESCALERA", bg=COLORS["bg"], fg=COLORS["accent"],
                 font=FONTS["logo"]).pack(pady=(0,4))
        tk.Label(frame, text="LIVE BACCARAT TABLE HUNTER", bg=COLORS["bg"],
                 fg=COLORS["text_dim"], font=FONTS["subtitle"]).pack(pady=(0,28))

        self._upd_card = tk.Frame(frame, bg=COLORS["bg_card"], padx=36, pady=28,
                                   highlightbackground=COLORS["border"], highlightthickness=1)
        self._upd_card.pack()

        # Spinner
        self._upd_spinner_lbl = tk.Label(self._upd_card, text="⟳", bg=COLORS["bg_card"],
                                          fg=COLORS["accent"], font=(FONT_FAMILY, 24, ""))
        self._upd_spinner_lbl.pack(pady=(0,12))
        self._spin_angle = 0
        self._animate_spinner()

        self._upd_title = tk.Label(self._upd_card, text="Checking for updates...",
                                    bg=COLORS["bg_card"], fg=COLORS["text"],
                                    font=FONTS["body_b"])
        self._upd_title.pack(pady=(0,4))

        self._upd_sub = tk.Label(self._upd_card, text=f"v{VERSION}",
                                  bg=COLORS["bg_card"], fg=COLORS["text_dim"],
                                  font=FONTS["small"])
        self._upd_sub.pack()

        # Progress bar (hidden initially)
        self._upd_progress_frame = tk.Frame(self._upd_card, bg=COLORS["bg_card"])
        self._upd_progress_canvas = tk.Canvas(self._upd_progress_frame, height=6,
                                               bg=COLORS["bg_input"], highlightthickness=0)
        self._upd_progress_canvas.pack(fill="x", pady=(12,4))
        self._upd_progress_text = tk.Label(self._upd_progress_frame, text="",
                                            bg=COLORS["bg_card"], fg=COLORS["text_dim"],
                                            font=FONTS["small"])
        self._upd_progress_text.pack()

        # Start check in background
        threading.Thread(target=self._check_for_updates, daemon=True).start()

    def _animate_spinner(self):
        """Simple text spinner animation."""
        chars = "⟳"
        try:
            self._upd_spinner_lbl.config(text=chars)
            self._spin_angle = (self._spin_angle + 1) % 4
            self.root.after(200, self._animate_spinner)
        except tk.TclError:
            pass

    def _check_for_updates(self):
        """Check GitHub releases for a newer version."""
        import urllib.request, urllib.error
        try:
            req = urllib.request.Request(GITHUB_API_URL,
                                         headers={"Accept": "application/vnd.github.v3+json",
                                                  "User-Agent": "ESCALERA-Updater"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode())

            tag = data.get("tag_name", "").lstrip("vV")
            if not tag:
                self.root.after(0, lambda: self._proceed_to_login("Up to date"))
                return

            # Compare versions
            def ver_tuple(v):
                parts = []
                for p in v.split("."):
                    try: parts.append(int(p))
                    except ValueError: parts.append(0)
                return tuple(parts)

            if ver_tuple(tag) <= ver_tuple(VERSION):
                self.root.after(0, lambda: self._proceed_to_login("Up to date"))
                return

            # Find exe asset in release
            download_url = None
            asset_size = 0
            for asset in data.get("assets", []):
                name = asset.get("name", "")
                if name.lower().endswith(".exe"):
                    download_url = asset.get("browser_download_url")
                    asset_size = asset.get("size", 0)
                    break

            if not download_url:
                self.root.after(0, lambda: self._proceed_to_login("No exe in release"))
                return

            # Update found — start download
            self.root.after(0, lambda: self._start_download(tag, download_url, asset_size))

        except Exception as e:
            # Network error — skip update, go to login
            self.root.after(0, lambda: self._proceed_to_login(f"Check skipped"))

    def _start_download(self, new_ver, url, total_size):
        """Show download progress and start downloading."""
        self._upd_title.config(text=f"Updating to v{new_ver}...")
        self._upd_sub.config(text=f"v{VERSION} → v{new_ver}")
        self._upd_progress_frame.pack(fill="x", pady=(8,0))

        threading.Thread(target=self._do_download,
                         args=(new_ver, url, total_size), daemon=True).start()

    def _do_download(self, new_ver, url, total_size):
        """Download the new exe and replace the current one."""
        import urllib.request
        try:
            # Determine current exe path
            if getattr(sys, '__compiled__', False):
                exe_path = os.path.abspath(sys.argv[0])
            else:
                # Running as .py — save next to script
                exe_path = os.path.join(_SCRIPT_DIR, EXE_NAME)

            tmp_path = exe_path + ".update"

            req = urllib.request.Request(url, headers={"User-Agent": "ESCALERA-Updater"})
            resp = urllib.request.urlopen(req, timeout=60)
            downloaded = 0
            chunk_size = 65536

            with open(tmp_path, "wb") as f:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    pct = (downloaded / total_size * 100) if total_size > 0 else 0
                    mb = downloaded / (1024 * 1024)
                    def _update_progress(p=pct, m=mb):
                        try:
                            self._upd_progress_canvas.delete("all")
                            w = self._upd_progress_canvas.winfo_width() or 300
                            fill_w = int(w * p / 100)
                            self._upd_progress_canvas.create_rectangle(
                                0, 0, fill_w, 6, fill=COLORS["accent"], outline="")
                            self._upd_progress_text.config(
                                text=f"Downloading... {m:.1f} MB ({p:.0f}%)")
                        except tk.TclError:
                            pass
                    self.root.after(0, _update_progress)

            # Replace exe
            if getattr(sys, '__compiled__', False):
                # Running as compiled exe — swap files
                old_path = exe_path + ".old"
                try:
                    if os.path.exists(old_path):
                        os.remove(old_path)
                    os.rename(exe_path, old_path)
                    os.rename(tmp_path, exe_path)
                except Exception:
                    # Fallback: rename tmp to exe directly
                    try:
                        os.remove(exe_path)
                    except Exception:
                        pass
                    os.rename(tmp_path, exe_path)

                # Show done and restart
                def _done():
                    self._upd_title.config(text=f"Updated to v{new_ver} ✓", fg=COLORS["accent"])
                    self._upd_sub.config(text="Restarting...", fg=COLORS["yellow"])
                    self._upd_progress_frame.pack_forget()
                    # Restart after 1.5s
                    self.root.after(1500, lambda: self._restart_app(exe_path))
                self.root.after(0, _done)
            else:
                # Running as .py — just save and proceed
                self.root.after(0, lambda: self._proceed_to_login(f"Downloaded v{new_ver}"))

        except Exception as e:
            # Download failed — skip and continue
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass
            self.root.after(0, lambda: self._proceed_to_login("Update failed, skipping"))

    def _restart_app(self, exe_path):
        """Restart the application after update."""
        import subprocess
        try:
            subprocess.Popen([exe_path], cwd=_SCRIPT_DIR)
        except Exception:
            pass
        self.root.destroy()
        sys.exit(0)

    def _proceed_to_login(self, status_msg=""):
        """Done checking — show status briefly then go to login."""
        try:
            self._upd_spinner_lbl.config(text="✓", fg=COLORS["accent"])
            self._upd_title.config(text=status_msg or "Up to date", fg=COLORS["accent"])
            self._upd_sub.config(text=f"v{VERSION} · Loading...")
        except tk.TclError:
            pass

        # Brief delay then show login
        self.root.after(800, self._init_login)

    def _init_login(self):
        """Reset license if needed and show login screen."""
        # Reset saved license for new version (forces re-activation)
        try:
            if os.path.exists(_LICENSE_FILE):
                with open(_LICENSE_FILE) as f:
                    saved = json.load(f)
                if saved.get("gui_version") != VERSION:
                    os.remove(_LICENSE_FILE)
        except Exception:
            pass

        # Check license and go to login
        mid = _get_machine_id()
        if mid in _DEV_MACHINES:
            self._show_login(lic_info={"valid": True, "type": "dev"})
        else:
            info = _get_license_info()
            self._show_login(lic_info=info)

    # ---- SCREENS ----

    def _show_login(self, lic_info=None):
        """Login screen with integrated license key section."""
        self._clear()
        self._lic_info = lic_info
        mid = _get_machine_id()
        is_dev = mid in _DEV_MACHINES
        is_valid = is_dev or (lic_info and lic_info.get("valid"))
        self._key_open = False

        frame = tk.Frame(self.container, bg=COLORS["bg"])
        frame.place(relx=0.5, rely=0.5, anchor="center")

        # Logo
        tk.Label(frame, text="ESCALERA", bg=COLORS["bg"], fg=COLORS["accent"],
                 font=FONTS["logo"]).pack(pady=(0,4))

        # Tagline
        tk.Label(frame, text="LIVE BACCARAT TABLE HUNTER", bg=COLORS["bg"],
                 fg=COLORS["text_dim"], font=FONTS["subtitle"]).pack(pady=(0,12))

        # License badge with dot
        badge_frame = tk.Frame(frame, bg=COLORS["bg"])
        badge_frame.pack(pady=(0,28))

        badge_dot_canvas = tk.Canvas(badge_frame, width=8, height=8,
                                      bg=COLORS["bg"], highlightthickness=0)
        badge_dot_canvas.pack(side="left", padx=(0,6))

        if is_dev:
            badge_text = "DEVELOPER"
            badge_color = COLORS["accent"]
        elif is_valid and lic_info.get("type") == "license":
            days = lic_info.get("days_left", 0)
            badge_text = f"PREMIUM — {days} days left"
            badge_color = COLORS["accent"]
        elif is_valid:
            badge_text = "LICENSED"
            badge_color = COLORS["accent"]
        else:
            # Not activated / expired / wrong device
            badge_text = "NOT ACTIVATED"
            badge_color = COLORS["red"]

        badge_dot_canvas.create_oval(1, 1, 7, 7, fill=badge_color, outline="")
        self._badge_label = tk.Label(badge_frame, text=badge_text, bg=COLORS["bg"],
                                      fg=badge_color, font=FONTS["badge"])
        self._badge_label.pack(side="left")

        # Card
        card = tk.Frame(frame, bg=COLORS["bg_card"], padx=36, pady=32,
                        highlightbackground=COLORS["border"], highlightthickness=1)
        card.pack()
        self._login_card = card

        # ── Login fields (grayed out when not activated) ──
        self._login_fields_frame = tk.Frame(card, bg=COLORS["bg_card"])
        self._login_fields_frame.pack(fill="x")

        # Phone
        self._phone_entry = StyledEntry(self._login_fields_frame, label="Phone Number")
        self._phone_entry.pack(fill="x", pady=(0,14))

        # Password
        self._pw_entry = StyledEntry(self._login_fields_frame, label="Password", show="●")
        self._pw_entry.pack(fill="x", pady=(0,2))
        self._pw_entry.entry.bind("<Return>", lambda e: self._do_login())

        # Show/hide password toggle
        self._pw_visible = False
        def _toggle_pw():
            self._pw_visible = not self._pw_visible
            self._pw_entry.entry.config(show="" if self._pw_visible else "●")
            pw_toggle.config(text="HIDE" if self._pw_visible else "SHOW")
        pw_toggle = tk.Label(self._login_fields_frame, text="SHOW", bg=COLORS["bg_card"],
                             fg=COLORS["accent2"], font=FONTS["small_b"],
                             cursor="hand2")
        pw_toggle.pack(anchor="e", pady=(2,12))
        pw_toggle.bind("<ButtonRelease-1>", lambda e: _toggle_pw())

        # ── License Key section (collapsible) ──
        if not is_dev:
            key_sep = tk.Frame(card, bg=COLORS["border"], height=1)
            key_sep.pack(fill="x", pady=(0,12))

            # Toggle header
            key_header = tk.Frame(card, bg=COLORS["bg_card"], cursor="hand2")
            key_header.pack(fill="x")

            if is_valid:
                key_label_text = "LICENSE KEY"
                key_label_color = COLORS["text_dim"]
            else:
                err_type = lic_info.get("type", "") if lic_info else ""
                if err_type == "license_expired":
                    key_label_text = "⚠ LICENSE EXPIRED — ENTER NEW KEY"
                elif err_type == "wrong_device":
                    key_label_text = "⚠ WRONG DEVICE — ENTER KEY"
                else:
                    key_label_text = "⚠ ENTER LICENSE KEY"
                key_label_color = COLORS["red"]

            self._key_label = tk.Label(key_header, text=key_label_text,
                                        bg=COLORS["bg_card"], fg=key_label_color,
                                        font=FONTS["small_b"])
            self._key_label.pack(side="left")

            self._key_arrow = tk.Label(key_header, text="▼", bg=COLORS["bg_card"],
                                        fg=COLORS["text_dim"], font=FONTS["small"])
            self._key_arrow.pack(side="right")

            # Key body (expandable)
            self._key_body = tk.Frame(card, bg=COLORS["bg_card"])
            # Don't pack yet — controlled by toggle

            # Key input row
            key_row = tk.Frame(self._key_body, bg=COLORS["bg_card"])
            key_row.pack(fill="x", pady=(10,8))

            self._key_entry = StyledEntry(key_row, label="")
            self._key_entry.pack(side="left", fill="x", expand=True, padx=(0,8))
            self._key_entry.entry.config(font=("Consolas", 11, ""))
            self._key_entry.entry.bind("<Return>", lambda e: self._activate_key())

            HoverButton(key_row, text="ACTIVATE", command=self._activate_key,
                        bg=COLORS["yellow"], fg="#000000",
                        width=100, height=36, font=FONTS["small_b"]).pack(side="right")

            # Machine ID row
            mid_row = tk.Frame(self._key_body, bg=COLORS["bg_card"])
            mid_row.pack(fill="x", pady=(0,4))
            tk.Label(mid_row, text="Machine ID:", bg=COLORS["bg_card"],
                     fg=COLORS["text_dim"], font=FONTS["small"]).pack(side="left")
            tk.Label(mid_row, text=mid, bg=COLORS["bg_card"],
                     fg=COLORS["yellow"], font=("Consolas", 9, "")).pack(side="left", padx=(6,0))

            # Status label
            self._key_status = tk.Label(self._key_body, text="", bg=COLORS["bg_card"],
                                         fg=COLORS["text_dim"], font=FONTS["small"])
            self._key_status.pack(anchor="w", pady=(4,0))

            # Bind toggle
            for w in [key_header, self._key_label, self._key_arrow]:
                w.bind("<ButtonRelease-1>", lambda e: self._toggle_key_section())

            # Auto-open if not activated
            if not is_valid:
                self._toggle_key_section()

        # ── Login button ──
        self._login_btn = HoverButton(card, text="LOGIN", command=self._do_login,
                    bg=COLORS["accent"], fg="#000000",
                    width=320, height=46)
        self._login_btn.pack(pady=(16,0))

        self._login_status = tk.Label(card, text="", bg=COLORS["bg_card"],
                                      fg=COLORS["text_dim"], font=FONTS["small"])
        self._login_status.pack(pady=(12,0))

        # Gray out login if not activated
        if not is_valid and not is_dev:
            self._set_login_enabled(False)

        # Footer row: proxy + version
        footer = tk.Frame(frame, bg=COLORS["bg"])
        footer.pack(pady=(20,0))

        proxy_frame = tk.Frame(footer, bg=COLORS["bg"])
        proxy_frame.pack(side="left", padx=(0,24))

        proxy_text = "Proxy: ON" if PROXY else "Proxy: OFF"
        proxy_fg = COLORS["accent"] if PROXY else COLORS["text_muted"]

        if PROXY:
            pc = tk.Canvas(proxy_frame, width=8, height=8, bg=COLORS["bg"], highlightthickness=0)
            pc.pack(side="left", padx=(0,5))
            pc.create_oval(1, 1, 7, 7, fill=COLORS["accent"], outline="")

        tk.Label(proxy_frame, text=proxy_text, bg=COLORS["bg"],
                 fg=proxy_fg, font=FONTS["small"]).pack(side="left")

        tk.Label(footer, text=f"v{VERSION}", bg=COLORS["bg"],
                 fg=COLORS["text_muted"], font=FONTS["version"]).pack(side="left")

        tk.Label(footer, text="TG: @suspel", bg=COLORS["bg"],
                 fg=COLORS["text_dim"], font=FONTS["small"]).pack(side="left", padx=(24,0))

    def _toggle_key_section(self):
        """Expand/collapse the license key section."""
        self._key_open = not self._key_open
        if self._key_open:
            self._key_body.pack(fill="x", before=self._login_btn)
            self._key_arrow.config(text="▲")
        else:
            self._key_body.pack_forget()
            self._key_arrow.config(text="▼")

    def _set_login_enabled(self, enabled):
        """Enable/disable login fields and button."""
        state = "normal" if enabled else "disabled"
        try:
            self._phone_entry.entry.config(state=state)
            self._pw_entry.entry.config(state=state)
            self._login_btn.set_enabled(enabled)
        except Exception:
            pass

    def _activate_key(self):
        """Activate license key from the login screen."""
        raw = self._key_entry.get()
        if not raw:
            return
        key = _normalize_key(raw)
        mid = _get_machine_id()
        self._key_status.config(text="Validating...", fg=COLORS["yellow"])
        self.root.update()

        def _do():
            srv = _validate_server(key, mid)
            self.root.after(0, lambda: self._handle_activation(srv, key, mid))

        threading.Thread(target=_do, daemon=True).start()

    def _handle_activation(self, srv, key, mid):
        """Handle license activation result."""
        if srv is None:
            self._key_status.config(text="Cannot reach license server. Try again.",
                                    fg=COLORS["red"])
            return
        if srv.get("valid"):
            ltype = srv.get("type", "license")
            try:
                with open(_LICENSE_FILE, "w") as f:
                    json.dump({"key": key, "type": ltype, "mid": mid,
                               "expires": srv.get("expires", ""),
                               "gui_version": VERSION,
                               "server_checked": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}, f)
            except Exception:
                pass
            # Update UI without reloading the whole screen
            info = _get_license_info()
            days = info.get("days_left", 30)
            self._key_status.config(text=f"✓ License activated — Premium {days} days",
                                    fg=COLORS["accent"])
            self._badge_label.config(text=f"PREMIUM — {days} days left",
                                     fg=COLORS["accent"])
            self._key_label.config(text="LICENSE KEY", fg=COLORS["text_dim"])
            self._set_login_enabled(True)
            # Auto-collapse key section after 1.5s
            self.root.after(1500, lambda: self._toggle_key_section() if self._key_open else None)
        else:
            err = srv.get("error", "rejected")
            if err == "wrong_device":
                msg = "This key is registered to another device."
            elif err == "license_expired":
                msg = "This license has expired."
            else:
                msg = f"Invalid key ({err})"
            self._key_status.config(text=msg, fg=COLORS["red"])

    def _do_login(self):
        phone = self._phone_entry.get()
        pw = self._pw_entry.get()
        if not phone or not pw:
            self._login_status.config(text="Phone and password required.", fg=COLORS["red"])
            return
        self._login_status.config(text="Logging in...", fg=COLORS["yellow"])
        self.root.update()

        def _login_thread():
            import random, string
            saved = load_accounts().get(phone, {})
            device_id = saved.get("device_id") or ''.join(
                random.choices(string.ascii_lowercase + string.digits, k=16))
            keys = get_turnstile_keys(device_id)
            if not keys:
                self.root.after(0, lambda: self._login_status.config(
                    text="Failed to get captcha keys", fg=COLORS["red"]))
                return
            result = login_password(phone, pw, device_id, keys)
            if result.get("_error"):
                self.root.after(0, lambda: self._login_status.config(
                    text=f"Login failed: {result['_error']}", fg=COLORS["red"]))
                return
            if not result.get("token"):
                self.root.after(0, lambda: self._login_status.config(
                    text="Login failed: no token", fg=COLORS["red"]))
                return
            acct = {"phone": phone, "token": result["token"],
                    "suid": result.get("suid"), "device_id": device_id,
                    "password": pw}
            bal = get_balance(acct)
            if bal is None:
                self.root.after(0, lambda: self._login_status.config(
                    text="Cannot get balance after login", fg=COLORS["red"]))
                return
            self.acct = acct
            self.balance = bal
            self.phone = phone
            self.root.after(0, self._show_dashboard)

        threading.Thread(target=_login_thread, daemon=True).start()

    def _show_dashboard(self):
        """Main dashboard — V2 style."""
        self._clear()

        # ── Top bar ──
        topbar = tk.Frame(self.container, bg=COLORS["bg_card"], height=56)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)

        # Logo left
        tk.Label(topbar, text="ESCALERA", bg=COLORS["bg_card"],
                 fg=COLORS["accent"], font=FONTS["logo_sm"]).pack(
                     side="left", padx=(20, 0))

        # Separator line
        tk.Frame(topbar, bg=COLORS["border"], width=1).pack(
            side="left", fill="y", padx=16, pady=12)

        # Right side — account info
        right_top = tk.Frame(topbar, bg=COLORS["bg_card"])
        right_top.pack(side="right", padx=20)

        self._bal_label = tk.Label(right_top, text=f"₱{self.balance:,.2f}",
                                   bg=COLORS["bg_card"], fg=COLORS["accent"],
                                   font=FONTS["mid_num"])
        self._bal_label.pack(side="right")

        self._start_bal = self.balance
        tk.Label(right_top, text=f"Start: ₱{self._start_bal:,.2f}",
                 bg=COLORS["bg_card"], fg=COLORS["text_dim"],
                 font=FONTS["body"]).pack(side="right", padx=(0,16))

        tk.Label(right_top, text=self.phone, bg=COLORS["bg_card"],
                 fg=COLORS["text_dim"], font=("Consolas", 11, "")).pack(
                     side="right", padx=(0,16))

        # ── Main area ──
        main = tk.Frame(self.container, bg=COLORS["bg"])
        main.pack(fill="both", expand=True, padx=16, pady=14)

        # Left — Settings panel
        left = tk.Frame(main, bg=COLORS["bg_card"], padx=20, pady=18,
                        highlightbackground=COLORS["border"], highlightthickness=1)
        left.pack(side="left", fill="y", padx=(0,12))
        left.configure(width=260)
        left.pack_propagate(False)

        tk.Label(left, text="GAME SETTINGS", bg=COLORS["bg_card"],
                 fg=COLORS["text_dim"], font=FONTS["log_hdr"]).pack(
                     anchor="w", pady=(0,14))

        self._bet_entry = StyledEntry(left, label="Bet Amount (₱)")
        self._bet_entry.set("10")
        self._bet_entry.pack(fill="x", pady=(0,8))

        self._sl_entry = StyledEntry(left, label="Stop Loss (₱)")
        self._sl_entry.set(str(int(self.balance / 2)))
        self._sl_entry.pack(fill="x", pady=(0,8))

        self._tp_entry = StyledEntry(left, label="Take Profit (₱)")
        self._tp_entry.set(str(int(self.balance * 2)))
        self._tp_entry.pack(fill="x", pady=(0,8))

        self._mc_entry = StyledEntry(left, label="Max Concurrent (5-45)")
        self._mc_entry.set("5")
        self._mc_entry.pack(fill="x", pady=(0,8))

        strategies = [
            "1 — Streak/PingPong",
            "2 — OnlyTwo/Sandwich",
            "3 — Separated/Switch",
            "4 — Natural 9",
            "5 — Natural 8/9",
            "6 — 2-Step Natural 8/9",
            "7 — 3-Step Natural 8/9",
            "8 — Hotseat (Streak/Chop/Stair)",
        ]
        self._strat_combo = StyledCombo(left, label="Strategy", values=strategies,
                                        default="5 — Natural 8/9")
        self._strat_combo.pack(fill="x", pady=(0,16))

        # Spacer
        tk.Frame(left, bg=COLORS["bg_card"]).pack(fill="both", expand=True)

        # Buttons
        self._start_btn = HoverButton(left, text="▶  START HUNTING", command=self._start_game,
                    bg=COLORS["accent"], fg="#000000", width=220, height=44)
        self._start_btn.pack(fill="x", pady=(0,8))

        self._stop_btn = HoverButton(left, text="■  STOP", command=self._stop_game,
                    bg=COLORS["red"], fg="#ffffff", width=220, height=38)
        self._stop_btn.pack(fill="x", pady=(0,8))

        HoverButton(left, text="DEPOSIT", command=self._show_deposit,
                    bg=COLORS["bg_input"], fg=COLORS["text"],
                    width=220, height=36).pack(fill="x")

        # ── Right — Live Log panel ──
        right = tk.Frame(main, bg=COLORS["bg_card"],
                         highlightbackground=COLORS["border"], highlightthickness=1)
        right.pack(side="left", fill="both", expand=True)

        # Stats bar
        stats_bar = tk.Frame(right, bg=COLORS["bg_card"])
        stats_bar.pack(fill="x", padx=14, pady=(12,6))

        tk.Label(stats_bar, text="LIVE LOG", bg=COLORS["bg_card"],
                 fg=COLORS["text_dim"], font=FONTS["log_hdr"]).pack(side="left")

        self._stats_frame = tk.Frame(stats_bar, bg=COLORS["bg_card"])
        self._stats_frame.pack(side="right")
        self._stat_labels = {}
        for key, label, color in [
            ("rounds", "R", COLORS["text"]),
            ("wins", "W", COLORS["accent"]),
            ("losses", "L", COLORS["red"]),
            ("ties", "T", COLORS["text_dim"]),
            ("net", "Net", COLORS["yellow"]),
        ]:
            tk.Label(self._stats_frame, text=f"{label}:", bg=COLORS["bg_card"],
                     fg=COLORS["text_dim"], font=FONTS["stat_lbl"]).pack(side="left", padx=(10,2))
            lbl = tk.Label(self._stats_frame, text="0", bg=COLORS["bg_card"],
                           fg=color, font=FONTS["stat_val"])
            lbl.pack(side="left")
            self._stat_labels[key] = lbl

        # Separator
        tk.Frame(right, bg=COLORS["border"], height=1).pack(fill="x", padx=14)

        # Log text area
        log_frame = tk.Frame(right, bg=COLORS["bg_card"])
        log_frame.pack(fill="both", expand=True, padx=14, pady=(6,4))

        self._log_text = tk.Text(log_frame, bg=COLORS["bg_input"], fg=COLORS["text"],
                                  font=FONTS["mono"], relief="flat", bd=0,
                                  highlightthickness=0, wrap="none",
                                  insertbackground=COLORS["accent"],
                                  state="disabled", padx=12, pady=8)
        scrollbar = ttk.Scrollbar(log_frame, command=self._log_text.yview)
        self._log_text.configure(yscrollcommand=scrollbar.set)
        self._log_text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Configure text tags
        self._log_text.tag_configure("green", foreground=COLORS["accent"])
        self._log_text.tag_configure("green_b", foreground=COLORS["accent"], font=("Consolas", 11, "bold"))
        self._log_text.tag_configure("red", foreground=COLORS["red"])
        self._log_text.tag_configure("red_b", foreground=COLORS["red"], font=("Consolas", 11, "bold"))
        self._log_text.tag_configure("yellow", foreground=COLORS["yellow"])
        self._log_text.tag_configure("blue", foreground=COLORS["blue"])
        self._log_text.tag_configure("dim", foreground=COLORS["text_dim"])
        self._log_text.tag_configure("player", foreground=COLORS["player"])
        self._log_text.tag_configure("banker", foreground=COLORS["banker"])
        self._log_text.tag_configure("tie_b", foreground=COLORS["tie"], font=("Consolas", 11, "bold"))

        # Scanning status bar (pinned bottom)
        scan_frame = tk.Frame(right, bg=COLORS["bg_input"], height=28)
        scan_frame.pack(fill="x", padx=14, pady=(0,14))
        scan_frame.pack_propagate(False)

        # Pulsing dot
        self._scan_dot = tk.Canvas(scan_frame, width=10, height=10,
                                    bg=COLORS["bg_input"], highlightthickness=0)
        self._scan_dot.pack(side="left", padx=(8,4), pady=0)
        self._scan_dot_item = self._scan_dot.create_oval(2, 2, 8, 8,
                                                          fill=COLORS["accent"], outline="")
        self._pulse_scan_dot()

        self._scan_label = tk.Label(scan_frame, text="Ready",
                                     bg=COLORS["bg_input"], fg=COLORS["text_dim"],
                                     font=FONTS["mono_sm"], anchor="w")
        self._scan_label.pack(side="left", fill="x", padx=(0,8), pady=2)

        # ── Session Summary + History (hidden until game ends) ──
        self._summary_frame = tk.Frame(right, bg=COLORS["bg_card"])
        # NOT packed yet — shown on game end

        # Tab bar
        self._stab_bar = tk.Frame(self._summary_frame, bg=COLORS["bg_input"])
        self._stab_bar.pack(fill="x", padx=14, pady=(8,0))

        self._stab_session = tk.Label(self._stab_bar, text="  SESSION  ",
                                       bg=COLORS["bg_card"], fg=COLORS["accent"],
                                       font=FONTS["small_b"], cursor="hand2",
                                       padx=10, pady=5)
        self._stab_session.pack(side="left", padx=(0,2))

        self._stab_history = tk.Label(self._stab_bar, text="  HISTORY  ",
                                       bg=COLORS["bg_input"], fg=COLORS["text_muted"],
                                       font=FONTS["small_b"], cursor="hand2",
                                       padx=10, pady=5)
        self._stab_history.pack(side="left")

        self._stab_session.bind("<ButtonRelease-1>", lambda e: self._switch_summary_tab("session"))
        self._stab_history.bind("<ButtonRelease-1>", lambda e: self._switch_summary_tab("history"))

        # Session content
        self._session_panel = tk.Frame(self._summary_frame, bg=COLORS["bg_card"])
        self._session_panel.pack(fill="x", padx=14, pady=(6,10))

        # History content
        self._history_panel = tk.Frame(self._summary_frame, bg=COLORS["bg_card"])
        # NOT packed — shown when history tab clicked

        self._log("ESCALERA ready. Configure settings and press START.", "green")

    def _pulse_scan_dot(self):
        """Animate the scanning dot."""
        if not hasattr(self, '_scan_dot'):
            return
        try:
            current = self._scan_dot.itemcget(self._scan_dot_item, 'fill')
            new_fill = COLORS["bg_input"] if current == COLORS["accent"] else COLORS["accent"]
            self._scan_dot.itemconfig(self._scan_dot_item, fill=new_fill)
            self.root.after(800, self._pulse_scan_dot)
        except tk.TclError:
            pass  # Widget destroyed

    def _log(self, msg, tag=None):
        """Append a message to the log text area."""
        self._log_text.configure(state="normal")
        ts = datetime.now().strftime("%H:%M:%S")
        if tag:
            self._log_text.insert("end", f"[{ts}] ", "dim")
            self._log_text.insert("end", f"{msg}\n", tag)
        else:
            self._log_text.insert("end", f"[{ts}] {msg}\n")
        self._log_text.see("end")
        self._log_text.configure(state="disabled")

    def _start_game(self):
        """Launch the baccarat lobby."""
        try:
            bet = int(self._bet_entry.get() or "10")
            bet = max(10, min(bet, 100000))
        except ValueError:
            bet = 10

        try:
            sl = int(self._sl_entry.get() or str(int(self.balance/2)))
        except ValueError:
            sl = int(self.balance / 2)

        try:
            tp = int(self._tp_entry.get() or str(int(self.balance*2)))
        except ValueError:
            tp = int(self.balance * 2)

        try:
            mc = int(self._mc_entry.get() or "5")
            mc = max(5, min(mc, 45))
        except ValueError:
            mc = 5

        strat_str = self._strat_combo.get()
        strategy = int(strat_str.split(" ")[0]) if strat_str else 5

        self._log(f"Launching game... Bet: ₱{bet} | SL: ₱{sl:,} | TP: ₱{tp:,} | Max: {mc}", "yellow")
        self._log(f"Strategy: {strat_str}", "yellow")

        self._session_start_time = time.time()
        self._session_strategy = strat_str

        self._start_btn.set_text("●  RUNNING")
        self._start_btn.set_enabled(False)
        self._scan_label.config(text="Connecting...", fg=COLORS["yellow"])

        # Hide summary section from previous session
        try:
            self._summary_frame.pack_forget()
        except Exception:
            pass

        def _game_thread():
            try:
                creds = _launch_game(self.acct)
                if not creds:
                    self.root.after(0, lambda: self._log("Failed to launch game.", "red"))
                    def _fail():
                        self._start_btn.set_text("▶  START HUNTING")
                        self._start_btn.set_enabled(True)
                    self.root.after(0, _fail)
                    return

                self.root.after(0, lambda: self._log("Connected! Scanning tables...", "green"))

                self.lobby = BaccaratLobby(
                    creds, bet, sl, tp, self.balance, self.phone,
                    acct=self.acct, strategy=strategy, max_concurrent=mc
                )

                self._start_log_capture()
                self.lobby.run()
            except Exception as e:
                def _err(msg=str(e)):
                    self._log(f"Error: {msg}", "red")
                    self._start_btn.set_text("▶  START HUNTING")
                    self._start_btn.set_enabled(True)
                self.root.after(0, _err)
                return

            # Game ended
            real_bal = get_balance(self.acct)
            if real_bal is not None:
                self.balance = real_bal
            else:
                self.balance = self.lobby.balance

            self.root.after(0, lambda: self._on_game_end())

        self.game_thread = threading.Thread(target=_game_thread, daemon=True)
        self.game_thread.start()

    def _start_log_capture(self):
        """Capture print output and redirect to GUI log via batched queue."""
        self._log_queue = queue.Queue()

        class LogRedirector(io.TextIOBase):
            def __init__(self, q, ansi_re):
                self._q = q
                self._buf = ""
                self._ansi_re = ansi_re

            def write(self, s):
                self._buf += s
                while "\n" in self._buf:
                    line, self._buf = self._buf.split("\n", 1)
                    clean = self._ansi_re.sub('', line).strip()
                    if clean:
                        self._q.put(clean)
                return len(s)

            def flush(self):
                pass

        sys.stdout = LogRedirector(self._log_queue, self._ansi_re)
        self._poll_log_queue()

    def _parse_and_display(self, raw_line):
        """Parse a raw output line, route to log or scanning status bar."""
        scan_match = re.search(r'scanning\s+(\d+)\s+tables\s+\((\d+)\s+with results\)', raw_line)
        if scan_match:
            total, live = scan_match.group(1), scan_match.group(2)
            self._scan_label.config(text=f"scanning {total} tables ({live} with results)",
                                     fg=COLORS["text_dim"])
            bal_m = re.search(r'Bal\s+[₱P]([\d,]+(?:\.\d+)?)', raw_line)
            if bal_m and self.lobby:
                try:
                    bal_val = float(bal_m.group(1).replace(',', ''))
                    self._bal_label.config(text=f"₱{bal_val:,.2f}")
                except: pass
            self._update_stats()
            action_match = re.search(r'(→ HUNT|✓ confirmed|WIN |LOSS |TIE |KWIN |KLOSS|KTIE)', raw_line)
            if action_match:
                parts = re.split(r'scanning\s+\d+\s+tables\s+\(\d+\s+with results\)\s*', raw_line)
                action_text = parts[-1].strip() if parts else ""
                action_text = re.sub(r'Bal\s+[₱P][\d,.]+\s+R\d+\s+W\d+\s+L\d+\s+T\d+\s+Net\s+[+\-₱P\d,.]+', '', action_text).strip()
                if action_text:
                    self._display_action(action_text)
            return

        if re.match(r'^Bal\s+[₱P]', raw_line):
            return

        self._display_action(raw_line)

    def _display_action(self, text):
        """Display a clean action line in the log with proper coloring."""
        text = re.sub(r'Bal\s+[₱P][\d,.]+\s+R\d+\s+W\d+\s+L\d+\s+T\d+\s+Net\s+[+\-₱P\d,.]+', '', text).strip()
        text = text.replace('[2K', '').strip()
        text = re.sub(r'^\d+\s+tables\s+\(\d+\s+with results\)\s*', '', text).strip()
        if not text:
            return

        self._log_text.configure(state="normal")

        ll = text.lower()
        if 'win ' in ll or 'KWIN' in text or '2KWIN' in text:
            clean = re.sub(r'2KWIN\s+', 'WIN  ', text)
            clean = re.sub(r'KWIN\s+', 'WIN  ', clean)
            self._log_text.insert("end", f"  ✓ {clean}\n", "green_b")
        elif 'loss' in ll or 'KLOSS' in text or '2KLOSS' in text:
            clean = re.sub(r'2KLOSS\s+', 'LOSS ', text)
            clean = re.sub(r'KLOSS\s+', 'LOSS ', clean)
            self._log_text.insert("end", f"  ✗ {clean}\n", "red_b")
        elif 'tie ' in ll or 'KTIE' in text or '2KTIE' in text:
            clean = re.sub(r'2KTIE\s+', 'TIE  ', text)
            clean = re.sub(r'KTIE\s+', 'TIE  ', clean)
            self._log_text.insert("end", f"  ● {clean}\n", "tie_b")
        elif '→ HUNT' in text or '2K→' in text:
            clean = text.replace('2K→', '→')
            self._log_text.insert("end", f"  {clean}\n", "yellow")
        elif '✓ confirmed' in text or '2K✓' in text:
            clean = text.replace('2K✓', '✓')
            self._log_text.insert("end", f"  {clean}\n", "blue")
        elif 'balance sync' in ll or '⚡' in text:
            clean = re.sub(r'2K⚡', '⚡', text)
            self._log_text.insert("end", f"  {clean}\n", "dim")
        elif text.startswith('━') or 'Running LIVE' in text:
            self._log_text.insert("end", f"{'━' * 60}\n", "dim")
        elif 'stopping' in ll:
            self._log_text.insert("end", f"  ■ {text}\n", "yellow")
        elif 'summary' in ll or 'results:' in ll:
            self._log_text.insert("end", f"  {text}\n", "dim")
        else:
            self._log_text.insert("end", f"  {text}\n")

        line_count = int(self._log_text.index("end-1c").split(".")[0])
        if line_count > 300:
            self._log_text.delete("1.0", f"{line_count - 300}.0")
        self._log_text.see("end")
        self._log_text.configure(state="disabled")

    def _poll_log_queue(self):
        """Drain log queue in batches every 100ms."""
        batch = []
        try:
            for _ in range(50):
                batch.append(self._log_queue.get_nowait())
        except queue.Empty:
            pass

        if batch:
            for raw_line in batch:
                self._parse_and_display(raw_line)

        self.root.after(100, self._poll_log_queue)

    def _update_stats(self):
        """Update the stats bar from lobby data."""
        if not self.lobby:
            return
        rounds = self.lobby.wins + self.lobby.losses + self.lobby.ties
        self._stat_labels["rounds"].config(text=str(rounds))
        self._stat_labels["wins"].config(text=str(self.lobby.wins))
        self._stat_labels["losses"].config(text=str(self.lobby.losses))
        self._stat_labels["ties"].config(text=str(self.lobby.ties))
        net = self.lobby.net
        net_str = f"₱{net:+,.0f}"
        net_color = COLORS["accent"] if net >= 0 else COLORS["red"]
        self._stat_labels["net"].config(text=net_str, fg=net_color)
        self._bal_label.config(text=f"₱{self.lobby.balance:,.2f}")

    def _stop_game(self):
        if self.lobby and self.lobby.running and not getattr(self, '_stopping', False):
            self._stopping = True
            self.lobby.stop_flag.set()
            self._stop_btn.set_enabled(False)
            self._log("Stopping... Please wait ~60 seconds for all active pending bets to settle.", "yellow")
            self._scan_label.config(text="Stopping — waiting for pending bets...", fg=COLORS["yellow"])

    def _on_game_end(self):
        sys.stdout = sys.__stdout__
        self._stopping = False
        w = self.lobby.wins if self.lobby else 0
        l = self.lobby.losses if self.lobby else 0
        t = self.lobby.ties if self.lobby else 0
        net = self.lobby.net if self.lobby else 0
        bal = self.lobby.balance if self.lobby else self.balance
        self._bal_label.config(text=f"₱{bal:,.2f}")
        self._log("─" * 40, "dim")
        self._log(f"Session ended  W:{w}  L:{l}  T:{t}  Net: ₱{net:+,.0f}  Balance: ₱{bal:,.2f}",
                  "green" if net >= 0 else "red")
        self._log("─" * 40, "dim")
        self._start_btn.set_text("▶  START HUNTING")
        self._start_btn.set_enabled(True)
        self._stop_btn.set_enabled(True)
        self._scan_label.config(text="Stopped", fg=COLORS["text_dim"])

        # Build session record and show summary
        duration_secs = time.time() - self._session_start_time if self._session_start_time else 0
        tables_scanned = len(getattr(self.lobby, 'active_tables', {})) if self.lobby else 0
        session_rec = {
            "date": datetime.now().strftime("%b %d, %Y — %I:%M %p"),
            "strategy": getattr(self, '_session_strategy', '?'),
            "duration": duration_secs,
            "start_bal": self._start_bal,
            "end_bal": bal,
            "net": net,
            "wins": w,
            "losses": l,
            "ties": t,
            "tables": tables_scanned,
        }
        self._session_history.insert(0, session_rec)
        self._show_session_summary(session_rec)

    def _format_duration(self, secs):
        """Format seconds into Xh Xm."""
        m = int(secs // 60)
        h = m // 60
        m = m % 60
        if h > 0:
            return f"{h}h {m:02d}m"
        return f"{m}m"

    def _show_session_summary(self, rec):
        """Populate and show the session summary panel."""
        # Clear previous content
        for w in self._session_panel.winfo_children():
            w.destroy()

        net = rec["net"]
        is_pos = net >= 0
        net_color = COLORS["accent"] if is_pos else COLORS["red"]
        sign = "+" if is_pos else ""
        total_bets = rec["wins"] + rec["losses"]
        wr = (rec["wins"] / total_bets * 100) if total_bets > 0 else 0
        pct = ((net / rec["start_bal"]) * 100) if rec["start_bal"] > 0 else 0
        pct_sign = "+" if pct >= 0 else ""

        p = self._session_panel

        # Net profit row
        profit_frame = tk.Frame(p, bg=COLORS["bg_card"])
        profit_frame.pack(fill="x", pady=(4,8))
        tk.Label(profit_frame, text="NET PROFIT", bg=COLORS["bg_card"],
                 fg=COLORS["text_muted"], font=FONTS["small_b"]).pack(anchor="w")
        val_row = tk.Frame(profit_frame, bg=COLORS["bg_card"])
        val_row.pack(anchor="w")
        tk.Label(val_row, text=f"{sign}₱{abs(net):,.0f}", bg=COLORS["bg_card"],
                 fg=net_color, font=FONTS["big_num"]).pack(side="left")
        tk.Label(val_row, text=f" {pct_sign}{pct:.1f}%", bg=COLORS["bg_card"],
                 fg=net_color, font=FONTS["body_b"]).pack(side="left", padx=(8,0))

        # Balance row
        bal_frame = tk.Frame(p, bg=COLORS["bg_input"], padx=12, pady=6)
        bal_frame.pack(fill="x", pady=(0,8))
        tk.Label(bal_frame, text=f"Start: ₱{rec['start_bal']:,.0f}", bg=COLORS["bg_input"],
                 fg=COLORS["text_dim"], font=FONTS["mono_sm"]).pack(side="left")
        tk.Label(bal_frame, text="→", bg=COLORS["bg_input"],
                 fg=COLORS["text_muted"], font=FONTS["body"]).pack(side="left", padx=10)
        tk.Label(bal_frame, text=f"End: ₱{rec['end_bal']:,.0f}", bg=COLORS["bg_input"],
                 fg=COLORS["text"], font=FONTS["mono_sm"]).pack(side="left")

        # Stats row (3 boxes)
        stats_row = tk.Frame(p, bg=COLORS["bg_card"])
        stats_row.pack(fill="x", pady=(0,8))
        for val, lbl, clr in [
            (total_bets, "BETS", COLORS["text"]),
            (rec["wins"], "WINS", COLORS["accent"]),
            (rec["losses"], "LOSSES", COLORS["red"]),
        ]:
            box = tk.Frame(stats_row, bg=COLORS["bg_input"], padx=8, pady=4)
            box.pack(side="left", fill="x", expand=True, padx=(0,4))
            tk.Label(box, text=str(val), bg=COLORS["bg_input"],
                     fg=clr, font=FONTS["mid_num"]).pack()
            tk.Label(box, text=lbl, bg=COLORS["bg_input"],
                     fg=COLORS["text_muted"], font=("Segoe UI", 8, "bold")).pack()

        # Win rate bar
        wr_frame = tk.Frame(p, bg=COLORS["bg_card"])
        wr_frame.pack(fill="x", pady=(0,8))
        wr_labels = tk.Frame(wr_frame, bg=COLORS["bg_card"])
        wr_labels.pack(fill="x")
        tk.Label(wr_labels, text=f"Win rate: {wr:.1f}%", bg=COLORS["bg_card"],
                 fg=COLORS["text_dim"], font=FONTS["small"]).pack(side="left")
        tk.Label(wr_labels, text=f"{rec['wins']}W / {rec['losses']}L", bg=COLORS["bg_card"],
                 fg=COLORS["text_dim"], font=FONTS["small"]).pack(side="right")

        bar_canvas = tk.Canvas(wr_frame, height=8, bg=COLORS["bg_input"],
                               highlightthickness=0)
        bar_canvas.pack(fill="x", pady=(4,0))
        bar_canvas.update_idletasks()
        bw = bar_canvas.winfo_width() or 300
        win_w = int(bw * wr / 100) if total_bets > 0 else 0
        bar_canvas.create_rectangle(0, 0, win_w, 8, fill=COLORS["accent"], outline="")
        bar_canvas.create_rectangle(win_w, 0, bw, 8, fill=COLORS["red"], outline="")

        # Info chips
        chips_frame = tk.Frame(p, bg=COLORS["bg_card"])
        chips_frame.pack(fill="x", pady=(0,2))
        strat_short = rec["strategy"].split(" — ")[0] if " — " in rec["strategy"] else rec["strategy"]
        for txt in [
            f"Strategy: {strat_short}",
            f"Duration: {self._format_duration(rec['duration'])}",
            f"Tables: {rec['tables']}",
        ]:
            chip = tk.Label(chips_frame, text=txt, bg=COLORS["bg_input"],
                            fg=COLORS["text_dim"], font=FONTS["small"],
                            padx=8, pady=3)
            chip.pack(side="left", padx=(0,6))

        # Show the summary frame
        self._summary_frame.pack(fill="x", before=None)
        self._switch_summary_tab("session")

    def _switch_summary_tab(self, tab):
        """Switch between SESSION and HISTORY tabs."""
        if tab == "session":
            self._stab_session.config(bg=COLORS["bg_card"], fg=COLORS["accent"])
            self._stab_history.config(bg=COLORS["bg_input"], fg=COLORS["text_muted"])
            self._session_panel.pack(fill="x", padx=14, pady=(6,10))
            self._history_panel.pack_forget()
        else:
            self._stab_session.config(bg=COLORS["bg_input"], fg=COLORS["text_muted"])
            self._stab_history.config(bg=COLORS["bg_card"], fg=COLORS["accent"])
            self._session_panel.pack_forget()
            self._rebuild_history()
            self._history_panel.pack(fill="x", padx=14, pady=(6,10))

    def _rebuild_history(self):
        """Rebuild history rows from in-memory session list."""
        for w in self._history_panel.winfo_children():
            w.destroy()

        if not self._session_history:
            tk.Label(self._history_panel, text="No sessions yet", bg=COLORS["bg_card"],
                     fg=COLORS["text_muted"], font=FONTS["small"]).pack(pady=10)
            return

        for rec in self._session_history[:20]:  # Keep last 20 visible
            row = tk.Frame(self._history_panel, bg=COLORS["bg_input"], padx=10, pady=6)
            row.pack(fill="x", pady=(0,4))

            left = tk.Frame(row, bg=COLORS["bg_input"])
            left.pack(side="left", fill="x", expand=True)
            tk.Label(left, text=rec["date"], bg=COLORS["bg_input"],
                     fg=COLORS["text_dim"], font=FONTS["small"]).pack(anchor="w")
            strat_short = rec["strategy"].split(" — ")[0] if " — " in rec["strategy"] else rec["strategy"]
            tk.Label(left, text=f"{strat_short} · {self._format_duration(rec['duration'])}",
                     bg=COLORS["bg_input"], fg=COLORS["text_muted"],
                     font=("Segoe UI", 8, "")).pack(anchor="w")

            right = tk.Frame(row, bg=COLORS["bg_input"])
            right.pack(side="right")
            net = rec["net"]
            is_pos = net >= 0
            sign = "+" if is_pos else ""
            tk.Label(right, text=f"{sign}₱{abs(net):,.0f}", bg=COLORS["bg_input"],
                     fg=COLORS["accent"] if is_pos else COLORS["red"],
                     font=("Consolas", 12, "bold")).pack(anchor="e")
            total = rec["wins"] + rec["losses"]
            wr = (rec["wins"] / total * 100) if total > 0 else 0
            tk.Label(right, text=f"{total} bets · {wr:.1f}% WR",
                     bg=COLORS["bg_input"], fg=COLORS["text_muted"],
                     font=("Segoe UI", 8, "")).pack(anchor="e")

    def _show_deposit(self):
        """Show deposit dialog."""
        win = tk.Toplevel(self.root)
        win.title("Deposit")
        win.geometry("380x360")
        win.configure(bg=COLORS["bg_card"])
        win.transient(self.root)
        win.grab_set()

        tk.Label(win, text="DEPOSIT", bg=COLORS["bg_card"],
                 fg=COLORS["text"], font=FONTS["heading"]).pack(pady=(24,18))

        channels = ["QRPH (QR)", "Maya", "GCash (QR)"]
        ch_combo = StyledCombo(win, label="Channel", values=channels, default="QRPH (QR)")
        ch_combo.pack(fill="x", padx=32, pady=(0,12))

        amt_entry = StyledEntry(win, label="Amount (₱)")
        amt_entry.pack(fill="x", padx=32, pady=(0,20))

        status_lbl = tk.Label(win, text="", bg=COLORS["bg_card"],
                              fg=COLORS["text_dim"], font=FONTS["small"])
        status_lbl.pack(pady=(0,10))

        def _do_deposit():
            ch_map = {"QRPH (QR)": "qrph", "Maya": "maya", "GCash (QR)": "gcash"}
            ck = ch_map.get(ch_combo.get(), "qrph")
            try:
                amt = int(amt_entry.get())
            except ValueError:
                status_lbl.config(text="Invalid amount", fg=COLORS["red"])
                return
            status_lbl.config(text="Processing...", fg=COLORS["yellow"])
            win.update()

            def _dep_thread():
                pay_url, msg = deposit(self.acct, ck, amt)
                def _update():
                    if pay_url:
                        status_lbl.config(text="Opening payment link...", fg=COLORS["accent"])
                        try:
                            import webbrowser
                            webbrowser.open(pay_url)
                        except Exception:
                            pass
                        self._log(f"Deposit: {msg}", "green")
                    else:
                        status_lbl.config(text=msg, fg=COLORS["red"])
                    bal = get_balance(self.acct)
                    if bal is not None:
                        self.balance = bal
                        self._bal_label.config(text=f"₱{self.balance:,.2f}")
                self.root.after(0, _update)

            threading.Thread(target=_dep_thread, daemon=True).start()

        HoverButton(win, text="DEPOSIT", command=_do_deposit,
                    bg=COLORS["accent"], fg="#000000",
                    width=300, height=42).pack()

    def _on_close(self):
        if self.lobby and self.lobby.running:
            self.lobby.stop_flag.set()
        sys.stdout = sys.__stdout__
        # Clean up temp icon file
        try:
            if hasattr(self, "_ico_tmp") and os.path.exists(self._ico_tmp):
                os.remove(self._ico_tmp)
        except Exception:
            pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# ============================================================
#  ENTRY POINT
# ============================================================
if __name__ == "__main__":
    app = EscaleraApp()
    app.run()
