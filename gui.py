# ============================================================
# LangX - Programming Language Detector   (gui.py)
# Cross-platform (Windows / macOS / Linux) animated dashboard.
#
# Run:   python gui.py        (macOS/Linux: python3 gui.py)
# Linux only, if tkinter is missing:  sudo apt install python3-tk
# Optional: pip install tkinterdnd2   -> drag & drop a file onto the editor
# ============================================================

import math
import re
import sys
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import ttk, filedialog
    from tkinter import font as tkfont
except ImportError:                       # no tkinter on this computer: open the website version instead
    print("tkinter is not installed here, so the desktop window cannot open.")
    print("Starting the website version instead (same detector, runs in your browser)...")
    import app
    sys.exit(app.main([]))

import evaluate
from engine import (EXTENSIONS, KEYWORDS, LANG_COLORS as BASE_LANG_COLORS, LANG_INFO, LANG_SHORT,
                    LANGUAGES, SAMPLES, analyze, keyword_points, noise_spans, read_text_file)
from report import save_report, to_text
from storage import storage

IS_MAC = sys.platform == "darwin"


# ============================================================
# LOOK AND FEEL  (two themes; apply_theme() fills the globals below)
# ============================================================

THEMES = {
    "dark": dict(
        BG="#070b1a", PANEL="#0d1530", PANEL2="#14204a", BORDER="#1e3a8a", FG="#e6eaf5",
        MUTED="#8b95b5", DIM="#3a4668", NODE_BG="#0a1128", NODE_FILL="#101a3c",
        CYAN="#22d3ee", PURPLE="#a855f7", ORANGE="#f97316", SEL="#27407f",
        OK="#4ade80", WARN="#facc15", BAD="#f87171", ERR_BG="#4a1d2b",
        EDGE_OFF="#26324f", EDGE_LOSER="#2c3a5e", CHART_GRID="#1a2750", CHART_BASE="#33417a",
        NOISE_FG="#5b6b8c", CLEAN_FG="#a5b4fc",
        TOK_WORD="#7dd3fc", TOK_NUM="#fbbf24", TOK_SYM="#cbd5e1", TOK_OP="#f472b6",
        AMB_GRID="#0c1834", AMB_A="#0a1128", AMB_B="#16476a", AMB_NODE="#16476a", AMB_RING="#101d3b",
        PHASE_ROOT="#38bdf8", PHASE_NOISE="#f472b6", PHASE_LEXER="#22d3ee",
        PHASE_PARSER="#a78bfa", PHASE_SCORE="#fbbf24", LANG_DARKEN=0.0),
    "light": dict(
        BG="#eef2fb", PANEL="#ffffff", PANEL2="#e1e8f8", BORDER="#b9c6ea", FG="#16203a",
        MUTED="#5b6785", DIM="#b4bdd6", NODE_BG="#f3f6fc", NODE_FILL="#e9eefb",
        CYAN="#0891b2", PURPLE="#9333ea", ORANGE="#ea580c", SEL="#bcd0ff",
        OK="#15803d", WARN="#b45309", BAD="#b91c1c", ERR_BG="#fdd8dd",
        EDGE_OFF="#cdd6ee", EDGE_LOSER="#bcc6e2", CHART_GRID="#dde4f4", CHART_BASE="#9fb0dc",
        NOISE_FG="#8a95b4", CLEAN_FG="#4338ca",
        TOK_WORD="#0369a1", TOK_NUM="#b45309", TOK_SYM="#475569", TOK_OP="#be185d",
        AMB_GRID="#e4eaf8", AMB_A="#ffffff", AMB_B="#a9bde6", AMB_NODE="#b9c8ea", AMB_RING="#dbe3f6",
        PHASE_ROOT="#0284c7", PHASE_NOISE="#db2777", PHASE_LEXER="#0891b2",
        PHASE_PARSER="#7c3aed", PHASE_SCORE="#d97706", LANG_DARKEN=0.38),
}
THEME_NAME = "dark"

# these names are (re)assigned by apply_theme()
BG = PANEL = PANEL2 = BORDER = FG = MUTED = DIM = NODE_BG = NODE_FILL = ""
CYAN = PURPLE = ORANGE = SEL = OK = WARN = BAD = ERR_BG = ""
EDGE_OFF = EDGE_LOSER = CHART_GRID = CHART_BASE = NOISE_FG = CLEAN_FG = ""
TOK_WORD = TOK_NUM = TOK_SYM = TOK_OP = ""
AMB_GRID = AMB_A = AMB_B = AMB_NODE = AMB_RING = ""
LANG_COLORS = {}
PHASES = []          # (key, label, letter, color)

LAST_STEP = 5
FRAME_MS = 33          # animation speed (about 30 frames per second)
PLAY_MS = 600          # time between pipeline steps when playing
HISTORY_IDLE_MS = 1800 # typing must pause this long before it is saved to the history

# fonts are chosen at start-up, because every OS has different ones
UI_FONT = "TkDefaultFont"
MONO_FONT = "TkFixedFont"

NAV_KEYS = {"Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next", "Shift_L", "Shift_R",
            "Control_L", "Control_R", "Alt_L", "Alt_R", "Caps_Lock", "Escape", "Meta_L", "Meta_R",
            "Command", "Super_L", "Super_R"}


def lerp_color(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def apply_theme(name):
    """Fill the colour globals from THEMES[name]. Language colours get darker on the light theme."""
    global THEME_NAME, LANG_COLORS, PHASES
    if name not in THEMES:
        name = "dark"
    THEME_NAME = name
    theme = THEMES[name]
    globals().update({k: v for k, v in theme.items() if k != "LANG_DARKEN"})
    darken = theme["LANG_DARKEN"]
    LANG_COLORS = {lang: (lerp_color(col, "#000000", darken) if darken else col)
                   for lang, col in BASE_LANG_COLORS.items()}
    PHASES = [("root", "Source", "{}", theme["PHASE_ROOT"]),
              ("noise", "Noise", "N", theme["PHASE_NOISE"]),
              ("lexer", "Lexer", "L", theme["PHASE_LEXER"]),
              ("parser", "Parser", "P", theme["PHASE_PARSER"]),
              ("score", "Scoring", "S", theme["PHASE_SCORE"])]


apply_theme("dark")


def pick_font(candidates, fallback):
    available = set(tkfont.families())
    for name in candidates:
        if name in available:
            return name
    return fallback


def init_fonts():
    global UI_FONT, MONO_FONT
    UI_FONT = pick_font(
        ["Segoe UI", "SF Pro Text", "Helvetica Neue", "Ubuntu", "Cantarell",
         "Noto Sans", "DejaVu Sans", "Arial"],
        tkfont.nametofont("TkDefaultFont").actual("family"))
    MONO_FONT = pick_font(
        ["Consolas", "Menlo", "SF Mono", "Cascadia Mono", "DejaVu Sans Mono",
         "Liberation Mono", "Ubuntu Mono", "Courier New"],
        tkfont.nametofont("TkFixedFont").actual("family"))


def F(size, bold=False):
    return (UI_FONT, size, "bold") if bold else (UI_FONT, size)


def M(size, bold=False):
    return (MONO_FONT, size, "bold") if bold else (MONO_FONT, size)


def point_on_path(points, f):
    """Point at fraction f (0..1) along a polyline [(x, y), ...]."""
    lengths = [math.dist(points[i], points[i + 1]) for i in range(len(points) - 1)]
    total = sum(lengths)
    if total == 0:
        return points[0]
    target = f * total
    for i, seg in enumerate(lengths):
        if target <= seg or i == len(lengths) - 1:
            k = 0 if seg == 0 else min(target / seg, 1)
            (x1, y1), (x2, y2) = points[i], points[i + 1]
            return x1 + (x2 - x1) * k, y1 + (y2 - y1) * k
        target -= seg


class Btn(tk.Label):
    """A flat button made from a Label.
    (The normal tk.Button ignores colours on macOS, a Label looks the same everywhere.)"""

    def __init__(self, parent, text, command, color, fg=None):
        if fg is None:
            fg = FG if color == PANEL2 else "#ffffff"
        super().__init__(parent, text=text, bg=color, fg=fg, padx=12, pady=5,
                         cursor="hand2", font=F(9, True))
        self.base = color
        self.command = command
        self.bind("<Enter>", lambda e: self.config(bg=lerp_color(self.base, "#808080" if THEME_NAME == "light" else "#ffffff", 0.18)))
        self.bind("<Leave>", lambda e: self.config(bg=self.base))
        self.bind("<ButtonRelease-1>", self._click)

    def _click(self, event):
        # only fire if the mouse is still over the button
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.command()


class App:
    def __init__(self, root, dnd_flag=None):
        self.root = root
        self.dnd_flag = dnd_flag                 # tkinterdnd2's DND_FILES, or None
        self.after_id = None      # waits a moment while typing
        self.play_job = None      # pipeline step timer
        self.hist_job = None      # waits until typing pauses, then saves to history
        self.data = None
        self.step = 0

        self.settings = storage.load_settings()
        self.theme = THEME_NAME
        self.filename = None      # file name of the opened file (gives the extension hint)
        self.source = "Typed code"
        self.history_entries = []

        # ---- animation state ----
        self.motion = bool(self.settings["motion"])
        self.t = 0.0              # animation clock (seconds)
        self.frame = 0
        self.bars = {lang: 0.0 for lang in LANGUAGES}        # bar heights now
        self.bar_goal = {lang: 0.0 for lang in LANGUAGES}    # bar heights wanted
        self.strip_ids = []

        root.title("LangX - Language Detection Suite")
        root.geometry("1440x840")
        root.minsize(1100, 680)

        self.build_ui()

        mod = "Command" if IS_MAC else "Control"
        root.bind(f"<{mod}-o>", lambda e: self.open_file())

        self.refresh_history()
        self.update_result()
        if storage.last_error:
            self.status.config(text=storage.last_error)
        self.animate()

    def build_ui(self):
        """Builds every widget. Called once at start and again when the theme changes."""
        root = self.root
        root.configure(bg=BG)

        # Ambient animated backdrop: subtle drifting particles and network lines.
        # This Canvas sits behind the application widgets and runs continuously.
        self.ambient = tk.Canvas(root, bg=BG, highlightthickness=0, bd=0)
        self.ambient.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.ambient.lower()
        self.ambient_particles = []
        self.ambient_size = (0, 0)
        self._init_ambient()

        self.setup_styles()
        self.build_header()
        self.build_status()

        body = tk.Frame(root, bg=BG)
        body.pack(fill="both", expand=True, padx=12, pady=(8, 6))
        body.columnconfigure(0, weight=3, minsize=340)
        body.columnconfigure(1, weight=4, minsize=420)
        body.columnconfigure(2, weight=3, minsize=400)
        body.rowconfigure(0, weight=1)

        self.build_left(body)
        self.build_middle(body)
        self.build_right(body)

    # ---------- styles ----------
    def setup_styles(self):
        s = ttk.Style()
        s.theme_use("clam")      # 'clam' exists on every OS and allows colours
        s.configure("Treeview", background=NODE_BG, fieldbackground=NODE_BG,
                    foreground=FG, rowheight=23, borderwidth=0)
        s.configure("Treeview.Heading", background=PANEL2, foreground=MUTED,
                    borderwidth=0, relief="flat", font=F(9, True))
        s.map("Treeview", background=[("selected", SEL)], foreground=[("selected", FG)])
        s.map("Treeview.Heading", background=[("active", PANEL2)])
        s.configure("TNotebook", background=PANEL, borderwidth=0)
        s.configure("TNotebook.Tab", background=NODE_BG, foreground=MUTED,
                    padding=(8, 5), borderwidth=0, font=F(8, True))
        s.map("TNotebook.Tab",
              background=[("selected", BORDER)],
              foreground=[("selected", "#ffffff" if THEME_NAME == "dark" else FG)])
        s.configure("Vertical.TScrollbar", background=PANEL2, troughcolor=NODE_BG,
                    borderwidth=0, arrowcolor=MUTED)
        s.configure("Horizontal.TScrollbar", background=PANEL2, troughcolor=NODE_BG,
                    borderwidth=0, arrowcolor=MUTED)
        s.configure("Trace.Horizontal.TProgressbar", troughcolor=PANEL2,
                    background=CYAN, borderwidth=0, thickness=6)

    # ---------- reusable pieces ----------
    def panel(self, parent, title):
        outer = tk.Frame(parent, bg=PANEL, highlightbackground=BORDER,
                         highlightcolor=BORDER, highlightthickness=1)
        head = tk.Frame(outer, bg=PANEL)
        head.pack(fill="x")
        tk.Label(head, text=title, bg=PANEL, fg=FG,
                 font=F(10, True)).pack(side="left", padx=12, pady=(8, 6))
        dot = tk.Label(head, text="●", bg=PANEL, fg=CYAN, font=F(8))
        dot.pack(side="right", padx=10)
        self.live_dots.append(dot)
        body = tk.Frame(outer, bg=PANEL)
        body.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        return outer, body, head

    def make_table(self, parent, columns, widths):
        frame = tk.Frame(parent, bg=NODE_BG)
        table = ttk.Treeview(frame, columns=[c[0] for c in columns], show="headings")
        for (key, title), w in zip(columns, widths):
            table.heading(key, text=title)
            table.column(key, width=w, anchor="w")
        sb = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        table.pack(side="left", fill="both", expand=True)
        for lang, color in LANG_COLORS.items():
            table.tag_configure(lang, foreground=color)
        table.tag_configure("WORD", foreground=TOK_WORD)
        table.tag_configure("NUMBER", foreground=TOK_NUM)
        table.tag_configure("SYMBOL", foreground=TOK_SYM)
        table.tag_configure("OPERATOR", foreground=TOK_OP)
        table.tag_configure("BAD", foreground=BAD)
        return frame, table

    # ---------- header + status ----------
    def build_header(self):
        self.live_dots = []       # little blinking dots on every card
        self.strip_ids = []

        head = tk.Frame(self.root, bg=PANEL)
        head.pack(fill="x")

        self.logo = tk.Canvas(head, width=44, height=44, bg=PANEL, highlightthickness=0)
        self.logo.pack(side="left", padx=(16, 8), pady=8)
        self.logo.create_oval(4, 4, 40, 40, outline=CYAN, width=2)
        self.logo_arc = self.logo.create_arc(1, 1, 43, 43, start=0, extent=70,
                                             style="arc", outline=PURPLE, width=3)
        self.logo.create_text(22, 22, text="X", fill=CYAN, font=F(16, True))

        box = tk.Frame(head, bg=PANEL)
        box.pack(side="left", pady=8)
        title = tk.Frame(box, bg=PANEL)
        title.pack(anchor="w")
        tk.Label(title, text="LangX", bg=PANEL, fg=CYAN,
                 font=F(17, True)).pack(side="left")
        tk.Label(title, text="  Language Detection Suite", bg=PANEL, fg=FG,
                 font=F(17)).pack(side="left")
        tk.Label(box, text=f"A mini compiler: Noise removal  >  Lexer  >  Parser  >  Scoring"
                           f"      ({len(LANGUAGES)} languages)",
                 bg=PANEL, fg=MUTED, font=F(9)).pack(anchor="w")

        right = tk.Frame(head, bg=PANEL)
        right.pack(side="right", padx=16)
        self.motion_btn = Btn(right, "Motion: ON" if self.motion else "Motion: OFF",
                              self.toggle_motion, PANEL2)
        self.motion_btn.pack(side="right", padx=(8, 0))
        self.theme_btn = Btn(right, "Light theme" if self.theme == "dark" else "Dark theme",
                             self.switch_theme, PANEL2)
        self.theme_btn.pack(side="right", padx=(8, 0))
        Btn(right, "Accuracy report", self.show_accuracy, PANEL2).pack(side="right")

        # thin moving gradient line under the header
        self.strip = tk.Canvas(self.root, height=3, bg=BG, highlightthickness=0)
        self.strip.pack(fill="x")
        self.strip.bind("<Configure>", self.build_strip)

    STRIP_PARTS = 90

    def strip_color(self, u):
        stops = [CYAN, PURPLE, ORANGE, CYAN]            # loops back to the start
        t = (u % 1.0) * 3
        idx = min(int(t), 2)
        return lerp_color(stops[idx], stops[idx + 1], t - idx)

    def build_strip(self, event=None):
        c = self.strip
        c.delete("all")
        w = max(c.winfo_width(), 2)
        n = self.STRIP_PARTS
        self.strip_ids = [
            c.create_rectangle(i * w / n, 0, (i + 1) * w / n + 1, 3, width=0)
            for i in range(n)]
        self.paint_strip()

    def paint_strip(self):
        phase = self.t * 0.12
        for i, item in enumerate(self.strip_ids):
            color = self.strip_color(i / self.STRIP_PARTS + phase)
            self.strip.itemconfigure(item, fill=color)

    def build_status(self):
        self.status = tk.Label(self.root, text="Ready", bg=PANEL, fg=MUTED,
                               anchor="w", padx=14, pady=4, font=F(9))
        self.status.pack(side="bottom", fill="x")

    # ---------- left: code input ----------
    def build_left(self, body):
        card, inner, head = self.panel(body, "Code Input")
        card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        top = tk.Frame(inner, bg=PANEL)
        top.pack(fill="x", pady=(0, 8))
        self.samples_btn = Btn(top, "Try a sample  v", lambda: self.popup_samples(), PANEL2)
        self.samples_btn.pack(side="left")
        self.file_label = tk.Label(top, text="", bg=PANEL, fg=MUTED, font=F(8), anchor="e")
        self.file_label.pack(side="right", fill="x", expand=True, padx=(8, 0))

        frame = tk.Frame(inner, bg=NODE_BG)
        frame.pack(fill="both", expand=True)
        self.editor = tk.Text(frame, bg=NODE_BG, fg=FG, insertbackground=FG,
                              font=M(12), relief="flat", undo=True,
                              padx=12, pady=12, wrap="none",
                              selectbackground=SEL)
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.editor.yview)
        self.editor.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.editor.pack(side="left", fill="both", expand=True)
        self.editor.bind("<KeyRelease>", self.on_key)
        self.editor.bind("<<Paste>>", lambda e: self.on_type(True, "Pasted code"))
        for lang, color in LANG_COLORS.items():
            self.editor.tag_configure(f"kw_{lang}", foreground=color)
        self.editor.tag_configure("noise", foreground=NOISE_FG)
        self.editor.tag_configure("err", background=ERR_BG)
        self.editor.tag_lower("err")

        self.try_enable_drop()

        bottom = tk.Frame(inner, bg=PANEL)
        bottom.pack(fill="x", pady=(8, 0))
        tk.Label(bottom, text="Keywords coloured, problem lines shaded",
                 bg=PANEL, fg=MUTED, font=F(8)).pack(side="left")
        Btn(bottom, "Clear", self.clear_code, PANEL2).pack(side="right", padx=(6, 0))
        self.recent_btn = Btn(bottom, "Recent  v", lambda: self.popup_recent(), PANEL2)
        self.recent_btn.pack(side="right", padx=(6, 0))
        Btn(bottom, "Open File", self.open_file, PANEL2).pack(side="right")

    # ---------- middle: pipeline tree + execution trace ----------
    def build_middle(self, body):
        mid = tk.Frame(body, bg=BG)
        mid.grid(row=0, column=1, sticky="nsew", padx=6)

        card, inner, head = self.panel(mid, "Compiler Pipeline Tree")
        card.pack(fill="both", expand=True)
        self.tree_canvas = tk.Canvas(inner, bg=NODE_BG, highlightthickness=0, height=380)
        self.tree_canvas.pack(fill="both", expand=True)
        self.tree_canvas.bind("<Configure>", lambda e: self.draw_tree())

        card2, inner2, head2 = self.panel(mid, "Execution Trace")
        card2.pack(fill="x", pady=(8, 0))
        self.trace_text = tk.Text(inner2, bg=NODE_BG, fg=MUTED, relief="flat",
                                  font=M(10), height=7, padx=10, pady=8,
                                  wrap="word", state="disabled")
        self.trace_text.pack(fill="x")
        self.trace_text.tag_configure("done", foreground=MUTED)
        self.trace_text.tag_configure("now", foreground=OK, font=M(10, True))

        self.progress = ttk.Progressbar(inner2, style="Trace.Horizontal.TProgressbar",
                                        maximum=LAST_STEP)
        self.progress.pack(fill="x", pady=(8, 6))

        controls = tk.Frame(inner2, bg=PANEL)
        controls.pack(fill="x")
        Btn(controls, "< Step", self.step_back, PANEL2).pack(side="left")
        self.play_btn = Btn(controls, "> Play", self.toggle_play, CYAN, fg="#04121a")
        self.play_btn.pack(side="left", padx=6)
        Btn(controls, "Step >", self.step_next, PANEL2).pack(side="left")
        self.step_label = tk.Label(controls, text="Step 0 / 5", bg=PANEL, fg=MUTED,
                                   font=F(9))
        self.step_label.pack(side="right")

    # ---------- right: result + details ----------
    def build_right(self, body):
        right = tk.Frame(body, bg=BG)
        right.grid(row=0, column=2, sticky="nsew", padx=(6, 0))

        card, inner, head = self.panel(right, "Detected Language")
        card.pack(fill="x")
        Btn(head, "Copy", self.copy_result, PANEL2).pack(side="right", padx=(0, 4), pady=3)
        Btn(head, "Export", self.export_result, PANEL2).pack(side="right", padx=(0, 4), pady=3)

        top = tk.Frame(inner, bg=PANEL)
        top.pack(fill="x")
        self.stripe = tk.Frame(top, bg=MUTED, width=6)
        self.stripe.pack(side="left", fill="y")
        txt = tk.Frame(top, bg=PANEL)
        txt.pack(side="left", padx=12, fill="x", expand=True)
        self.result_label = tk.Label(txt, text="-", bg=PANEL, fg=FG, font=F(28, True))
        self.result_label.pack(anchor="w")
        self.detail_label = tk.Label(txt, text="", bg=PANEL, fg=MUTED, font=F(10), anchor="w")
        self.detail_label.pack(anchor="w", fill="x")
        self.warn_label = tk.Label(txt, text="", bg=PANEL, fg=WARN, font=F(9), anchor="nw",
                                   justify="left", wraplength=330, height=3)
        self.warn_label.pack(anchor="w", fill="x", pady=(2, 0))

        self.rank_labels = []
        rank_box = tk.Frame(inner, bg=PANEL)
        rank_box.pack(fill="x", pady=(6, 0))
        for i in range(3):
            lab = tk.Label(rank_box, text="", bg=PANEL, fg=MUTED, font=M(10), anchor="w")
            lab.pack(fill="x")
            self.rank_labels.append(lab)

        self.chart = tk.Canvas(inner, bg=NODE_BG, highlightthickness=0, height=150)
        self.chart.pack(fill="x", pady=(8, 0))
        self.chart.bind("<Configure>", lambda e: self.draw_chart())

        card2, inner2, head2 = self.panel(right, "Phase Details")
        card2.pack(fill="both", expand=True, pady=(8, 0))
        tabs = ttk.Notebook(inner2)
        tabs.pack(fill="both", expand=True)

        t_tokens = tk.Frame(tabs, bg=PANEL)
        t_parser = tk.Frame(tabs, bg=PANEL)
        t_score = tk.Frame(tabs, bg=PANEL)
        t_syntax = tk.Frame(tabs, bg=PANEL)
        t_stats = tk.Frame(tabs, bg=PANEL)
        t_hist = tk.Frame(tabs, bg=PANEL)
        t_clean = tk.Frame(tabs, bg=PANEL)
        tabs.add(t_tokens, text="Lexer")
        tabs.add(t_parser, text="Parser")
        tabs.add(t_score, text="Score")
        tabs.add(t_syntax, text="Syntax")
        tabs.add(t_stats, text="Stats")
        tabs.add(t_hist, text="History")
        tabs.add(t_clean, text="Clean")

        self.count_label = tk.Label(t_tokens, text="0 tokens", bg=PANEL, fg=MUTED,
                                    font=F(9), anchor="e")
        self.count_label.pack(fill="x", pady=(6, 4), padx=4)
        frame, self.table = self.make_table(
            t_tokens, [("token", "Token"), ("type", "Type")], [200, 120])
        frame.pack(fill="both", expand=True)

        frame, self.struct_table = self.make_table(
            t_parser,
            [("check", "Structure check"), ("found", "Found"), ("effect", "Effect")],
            [120, 130, 130])
        frame.pack(fill="x", pady=(8, 0))
        tk.Label(t_parser, text="Special patterns found", bg=PANEL, fg=FG,
                 font=F(9, True)).pack(anchor="w", pady=(10, 4), padx=4)
        frame2, self.pattern_table = self.make_table(
            t_parser, [("pattern", "Pattern"), ("lang", "Language"), ("pts", "Pts")],
            [190, 70, 40])
        frame2.pack(fill="both", expand=True)

        frame, self.score_table = self.make_table(
            t_score,
            [("lang", "Language"), ("word", "Keyword"), ("count", "Times"), ("pts", "Pts")],
            [80, 130, 50, 50])
        frame.pack(fill="both", expand=True, pady=(8, 0))

        self.syntax_label = tk.Label(t_syntax, text="", bg=PANEL, fg=MUTED, font=F(9), anchor="w")
        self.syntax_label.pack(fill="x", pady=(6, 4), padx=4)
        frame, self.syntax_table = self.make_table(
            t_syntax, [("line", "Line"), ("problem", "Problem")], [50, 330])
        frame.pack(fill="both", expand=True)
        self.syntax_table.bind("<Double-1>", lambda e: self.jump_to_issue())

        frame, self.stats_table = self.make_table(
            t_stats, [("metric", "Metric"), ("value", "Value")], [200, 120])
        frame.pack(fill="both", expand=True, pady=(8, 0))

        bar = tk.Frame(t_hist, bg=PANEL)
        bar.pack(fill="x", pady=(6, 4))
        Btn(bar, "Open", self.history_open, PANEL2).pack(side="left")
        Btn(bar, "Clear all", self.history_clear, PANEL2).pack(side="left", padx=6)
        self.hist_label = tk.Label(bar, text="", bg=PANEL, fg=MUTED, font=F(8))
        self.hist_label.pack(side="right")
        frame, self.hist_table = self.make_table(
            t_hist, [("time", "Time"), ("source", "Source"), ("result", "Result"), ("conf", "Conf.")],
            [105, 120, 70, 55])
        frame.pack(fill="both", expand=True)
        self.hist_table.bind("<Double-1>", lambda e: self.history_open())

        self.noise_text = tk.Text(t_clean, bg=NODE_BG, fg=CLEAN_FG, relief="flat",
                                  font=M(10), padx=8, pady=8,
                                  wrap="none", state="disabled")
        self.noise_text.pack(fill="both", expand=True, pady=(8, 0))

    # ============================================================
    # AMBIENT BACKGROUND (continuous subtle motion)
    # ============================================================
    def _init_ambient(self):
        self.ambient.delete("all")
        w = max(self.root.winfo_width(), 1100)
        h = max(self.root.winfo_height(), 680)
        self.ambient_size = (w, h)
        # Seeded positions are not needed; keep movement deterministic-ish and gentle.
        self.ambient_particles = []
        for i in range(34):
            x = (i * 137.0 + 83) % w
            y = (i * 91.0 + 47) % h
            vx = ((i % 5) - 2) * 0.18
            vy = (((i + 2) % 5) - 2) * 0.12
            r = 1.3 + (i % 3) * 0.5
            self.ambient_particles.append([x, y, vx, vy, r])
        self.ambient.bind("<Configure>", self._ambient_resize)

    def _ambient_resize(self, event):
        if event.width > 50 and event.height > 50:
            self.ambient_size = (event.width, event.height)

    def _paint_ambient(self):
        c = self.ambient
        w, h = self.ambient_size
        if w < 100 or h < 100:
            return
        c.delete("ambient")
        # Faint grid lines
        spacing = 64
        drift = (self.t * 8) % spacing
        for x in range(-spacing, w + spacing, spacing):
            c.create_line(x + drift, 0, x + drift, h, fill=AMB_GRID, width=1, tags="ambient")
        for y in range(-spacing, h + spacing, spacing):
            c.create_line(0, y + drift, w, y + drift, fill=AMB_GRID, width=1, tags="ambient")
        pts = self.ambient_particles
        # Nearby connections
        for i, p in enumerate(pts):
            for q in pts[i + 1:]:
                dist = math.dist((p[0], p[1]), (q[0], q[1]))
                if dist < 145:
                    alpha = max(0.08, 1 - dist / 145)
                    color = lerp_color(AMB_A, AMB_B, alpha * 0.55)
                    c.create_line(p[0], p[1], q[0], q[1], fill=color, width=1, tags="ambient")
        # Softly pulsing nodes
        pulse = (math.sin(self.t * 1.5) + 1) / 2
        for p in pts:
            r = p[4] + pulse * 0.7
            c.create_oval(p[0]-r, p[1]-r, p[0]+r, p[1]+r,
                          fill=AMB_NODE, outline="", tags="ambient")
        # Two slow accent rings in the background
        cx, cy = w * 0.50, h * 0.52
        radius = 210 + math.sin(self.t * 0.55) * 16
        c.create_oval(cx-radius, cy-radius, cx+radius, cy+radius,
                      outline=AMB_RING, width=1, tags="ambient")
        c.create_oval(cx-radius*1.18, cy-radius*1.18, cx+radius*1.18, cy+radius*1.18,
                      outline=AMB_RING, width=1, tags="ambient")
        # Drift particles continuously
        for p in pts:
            p[0] += p[2]
            p[1] += p[3]
            if p[0] < 0 or p[0] > w: p[2] *= -1
            if p[1] < 0 or p[1] > h: p[3] *= -1

    # ============================================================
    # ANIMATION LOOP  (runs about 30 times per second)
    # ============================================================
    def animate(self):
        if self.motion:
            self.t += FRAME_MS / 1000
            self.frame += 1

            # logo ring spins
            self.logo.itemconfigure(self.logo_arc, start=-(self.t * 140) % 360)

            # header line slides colours (every 3rd frame is enough)
            if self.frame % 3 == 0:
                self.paint_strip()

            # card dots blink
            if self.frame % 5 == 0:
                glow = (math.sin(self.t * 3) + 1) / 2
                col = lerp_color(DIM, CYAN, glow)
                for dot in self.live_dots:
                    dot.config(fg=col)

            # bars grow smoothly toward their goal
            moving = False
            for lang in self.bars:
                diff = self.bar_goal[lang] - self.bars[lang]
                if abs(diff) > 0.05:
                    self.bars[lang] += diff * 0.2
                    moving = True
                else:
                    self.bars[lang] = self.bar_goal[lang]
            if moving:
                self.draw_chart()

            self.draw_tree()
            self._paint_ambient()
        self.root.after(FRAME_MS, self.animate)

    def toggle_motion(self):
        self.motion = not self.motion
        self.motion_btn.config(text="Motion: ON" if self.motion else "Motion: OFF")
        storage.save_settings(motion=self.motion)
        if not self.motion:                 # jump bars to the end and draw one still frame
            self.bars = dict(self.bar_goal)
            self.draw_chart()
            self.draw_tree()

    # ============================================================
    # THEME SWITCH (rebuilds the widgets with the other colour set)
    # ============================================================
    def switch_theme(self):
        new = "light" if self.theme == "dark" else "dark"
        code = self.editor.get("1.0", "end-1c")
        for job in (self.after_id, self.play_job, self.hist_job):     # old widgets are about to disappear
            if job:
                self.root.after_cancel(job)
        self.after_id = self.play_job = self.hist_job = None

        self.theme = new
        apply_theme(new)
        storage.save_settings(theme=new)

        for child in list(self.root.winfo_children()):
            child.destroy()
        self.build_ui()
        self.editor.insert("1.0", code)
        self.refresh_history()
        self.update_result()
        self.status.config(text=f"{new.capitalize()} theme")

    # ============================================================
    # PIPELINE TREE (drawn on a canvas)
    # ============================================================
    def node_state(self, idx):
        if self.data is None:
            return "pending"
        if idx == self.step:
            return "active"
        return "done" if idx < self.step else "pending"

    def draw_tree(self):
        c = self.tree_canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 80 or h < 120:
            return

        data = self.data
        t = self.t if self.motion else 0
        top = 34
        spacing = (h - top - 96) / 3
        rows = [top + i * spacing for i in range(4)]
        r = 22

        pos = {"root": (w * 0.5, rows[0]),
               "noise": (w * 0.2, rows[1]),
               "lexer": (w * 0.5, rows[1]),
               "parser": (w * 0.8, rows[1]),
               "score": (w * 0.5, rows[2])}

        # bottom row = the three best candidates (top-3 ranking)
        rank_keys = ["rank0", "rank1", "rank2"]
        rank_lang = {}
        for i, key in enumerate(rank_keys):
            pos[key] = (w * (0.2 + 0.3 * i), rows[3])
            entry = data["ranking"][i] if data else None
            rank_lang[key] = entry["lang"] if entry and entry["score"] > 0 else None

        if data:
            detail = {
                "root": f"{data['lines']} lines",
                "noise": f"{data['removed']} removed",
                "lexer": f"{len(data['tokens'])} tokens",
                "parser": f"{len(data['hits'])} patterns",
                "score": f"{data['total']} pts",
            }
        else:
            detail = {k: "-" for k in ("root", "noise", "lexer", "parser", "score")}

        phase_idx = {"root": 0, "noise": 1, "lexer": 2, "parser": 3, "score": 4}
        phase_color = {k: col for k, lab, let, col in PHASES}

        def color_of(key):
            if key in phase_idx:
                st = self.node_state(phase_idx[key])
                return phase_color[key] if st != "pending" else DIM
            st = self.node_state(5)
            lang = rank_lang.get(key)
            if st == "pending" or lang is None:
                return DIM
            if data and data["winner"] and lang != data["winner"]:
                return EDGE_LOSER
            return LANG_COLORS[lang]

        def bottom_of(key):
            x, y = pos[key]
            return x, y + r + 8 + 36

        def top_of(key):
            x, y = pos[key]
            return x, y - r

        # 1) edges + moving data packets (drawn first, nodes go on top)
        edges = [("root", "noise"), ("root", "lexer"), ("root", "parser"),
                 ("noise", "score"), ("lexer", "score"), ("parser", "score")]
        edges += [("score", key) for key in rank_keys]
        for n, (a, b) in enumerate(edges):
            x1, y1 = bottom_of(a)
            x2, y2 = top_of(b)
            col = color_of(b)
            if col == DIM:
                col = EDGE_OFF
            is_winner_edge = bool(b in rank_keys and data and data["winner"]
                                  and data["winner"] == rank_lang[b] and self.step >= 5)
            midy = (y1 + y2) / 2
            path = [(x1, y1), (x1, midy), (x2, midy), (x2, y2)]
            c.create_line(*[v for p in path for v in p], fill=col,
                          width=3 if is_winner_edge else 2)

            # packets travel along the line once the data has reached this edge
            target_idx = phase_idx.get(b, 5)
            flowing = (data is not None and self.step >= target_idx
                       and col != EDGE_OFF and col != EDGE_LOSER)
            if flowing and self.motion:
                speed = 0.55 if not is_winner_edge else 0.9
                for k in range(2):
                    f = (t * speed + k * 0.5 + n * 0.137) % 1.0
                    for trail in range(3):          # head + two fading tail dots
                        ft = f - trail * 0.035
                        if ft < 0:
                            continue
                        px, py = point_on_path(path, ft)
                        size = 4 - trail
                        tint = lerp_color("#ffffff" if THEME_NAME == "dark" else NODE_BG, col, trail / 3)
                        c.create_oval(px - size, py - size, px + size, py + size,
                                      fill=tint, outline="")

        # 2) nodes
        detail_text = dict(detail)
        for key in rank_keys:
            lang = rank_lang[key]
            detail_text[key] = f"{data['scores'][lang]} pts" if (data and lang) else "-"
            if lang and data["winner"] == lang and self.step >= 5:
                detail_text[key] += "  *"

        def draw_node(key, label, inner_text, state, col):
            x, y = pos[key]
            pulse = (math.sin(t * 5) + 1) / 2          # 0..1, breathing effect
            if state == "active":
                grow = 4 + pulse * 7
                c.create_oval(x - r - grow - 5, y - r - grow - 5,
                              x + r + grow + 5, y + r + grow + 5,
                              outline=lerp_color(col, NODE_BG, 0.65), width=1)
                c.create_oval(x - r - grow, y - r - grow, x + r + grow, y + r + grow,
                              outline=lerp_color(col, NODE_BG, 0.3 + 0.4 * (1 - pulse)),
                              width=2)
            elif data is None and key == "root":       # invite the user to type
                grow = 3 + pulse * 6
                c.create_oval(x - r - grow, y - r - grow, x + r + grow, y + r + grow,
                              outline=lerp_color(PHASES[0][3], NODE_BG, 0.5 + 0.4 * pulse),
                              width=1)
            c.create_oval(x - r, y - r, x + r, y + r, outline=col, width=2,
                          fill=NODE_FILL if col != DIM else NODE_BG)
            c.create_text(x, y, text=inner_text, fill=col, font=F(11, True))
            bw = 50
            boxtop = y + r + 8
            c.create_rectangle(x - bw, boxtop, x + bw, boxtop + 36,
                               outline=col, fill=NODE_BG)
            c.create_text(x, boxtop + 11, text=label,
                          fill=FG if col != DIM else DIM, font=F(8, True))
            c.create_text(x, boxtop + 25, text=detail_text[key], fill=col, font=F(8))

        for key, label, letter, col in PHASES:
            idx = phase_idx[key]
            draw_node(key, label, letter, self.node_state(idx), color_of(key))

        for i, key in enumerate(rank_keys):
            lang = rank_lang[key]
            st = self.node_state(5)
            if st == "active" and data and data["winner"] and lang != data["winner"]:
                st = "done"
            label = f"#{i + 1} {lang}" if lang else f"#{i + 1}"
            draw_node(key, label, LANG_SHORT[lang] if lang else "?", st, color_of(key))

        if data is None:
            c.create_text(w / 2, h - 14, text="Type or paste code to see the pipeline",
                          fill=MUTED, font=F(9))

    # ============================================================
    # BAR GRAPH (percentage of each language)
    # ============================================================
    def set_bar_goals(self):
        data = self.data
        for lang in LANGUAGES:
            share = 0.0
            if data and data["total"]:
                share = data["scores"][lang] / data["total"] * 100
            self.bar_goal[lang] = share
        if not self.motion:
            self.bars = dict(self.bar_goal)

    def draw_chart(self):
        c = self.chart
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 120 or h < 100:
            return

        data = self.data
        langs = list(LANGUAGES)
        left, right_pad, top, bottom = 34, 8, 20, 30
        plot_h = h - top - bottom
        plot_w = w - left - right_pad
        base = top + plot_h

        c.create_text(8, 9, text="Language match (%)", anchor="w",
                      fill=MUTED, font=F(8, True))

        for pct in (0, 50, 100):
            y = base - plot_h * pct / 100
            c.create_line(left, y, w - right_pad, y,
                          fill=CHART_GRID if pct else CHART_BASE)
            c.create_text(left - 5, y, text=f"{pct}", anchor="e", fill=DIM, font=F(7))

        slot = plot_w / len(langs)
        bar_w = min(40, slot * 0.62)
        for i, lang in enumerate(langs):
            cx = left + slot * (i + 0.5)
            score = data["scores"][lang] if data else 0
            share = self.bars[lang]                 # animated value
            is_win = bool(data and data["winner"] == lang)
            color = LANG_COLORS[lang]
            if data and data["winner"] and not is_win:
                color = lerp_color(color, NODE_BG, 0.55)

            bar_h = plot_h * share / 100
            if share > 0.4:
                c.create_rectangle(cx - bar_w / 2, base - bar_h, cx + bar_w / 2, base,
                                   fill=color,
                                   outline=LANG_COLORS[lang] if is_win else color,
                                   width=2 if is_win else 1)
                if is_win and self.motion:          # shimmering line on the winner
                    glow = (math.sin(self.t * 4) + 1) / 2
                    c.create_line(cx - bar_w / 2, base - bar_h, cx + bar_w / 2, base - bar_h,
                                  fill=lerp_color(LANG_COLORS[lang], "#ffffff", glow * 0.8),
                                  width=3)
            else:
                c.create_rectangle(cx - bar_w / 2, base - 2, cx + bar_w / 2, base,
                                   fill=DIM, outline=DIM)

            if share > 0.4:
                c.create_text(cx, base - bar_h - 8, text=f"{share:.0f}",
                              fill=FG if (is_win or not data or not data["winner"]) else MUTED,
                              font=F(9 if is_win else 7, True))
            c.create_text(cx, base + 10, text=LANG_SHORT[lang], fill=LANG_COLORS[lang],
                          font=F(7, True))
            c.create_text(cx, base + 21, text=str(score), fill=MUTED, font=F(6))

    # ============================================================
    # EXECUTION TRACE (step by step)
    # ============================================================
    def trace_messages(self):
        d = self.data
        k = d["kinds"]
        s = d["scores"]
        if d["winner"]:
            final = (f"Result: {d['winner']} ({d['confidence']} confidence, "
                     f"{d['percent']:.1f}% share, margin {d['margin']:.0f}%)")
        elif d["result"] == "Not sure":
            final = f"Result: not sure, tie between {d['tie'][0]} and {d['tie'][1]}"
        elif d["result"] == "Not code":
            final = "Result: not code - this looks like plain text"
        else:
            final = "Result: unknown - doesn't match any supported language"
        top = [f"{r['lang']} {r['score']}" for r in d["ranking"][:4] if r["score"]]
        return [
            f"Input: {d['lines']} line(s) received",
            f"Noise remover: {d['removed']} string/comment part(s) removed",
            f"Lexer: {len(d['tokens'])} tokens (WORD {k['WORD']}, NUMBER {k['NUMBER']}, "
            f"SYMBOL {k['SYMBOL']}, OPERATOR {k['OPERATOR']})",
            f"Parser: braces {'balanced' if d['balanced'] else 'NOT balanced'}, "
            f"{len(d['hits'])} special pattern(s), {len(d['syntax_issues'])} syntax issue(s)",
            "Scoring: " + (" | ".join(top) if top else "no points for any language"),
            final,
        ]

    def set_step(self, step):
        self.step = max(0, min(LAST_STEP, step))
        self.progress["value"] = self.step
        self.step_label.config(text=f"Step {self.step} / {LAST_STEP}")

        self.trace_text.config(state="normal")
        self.trace_text.delete("1.0", "end")
        if self.data is None:
            self.trace_text.insert("end", "Waiting for code...", "done")
        else:
            msgs = self.trace_messages()
            for i in range(self.step + 1):
                tag = "now" if i == self.step else "done"
                mark = ">> " if i == self.step else "   "
                self.trace_text.insert("end", mark + msgs[i] + "\n", tag)
        self.trace_text.config(state="disabled")
        self.draw_tree()

    def step_next(self):
        self.stop_play()
        if self.data is not None:
            self.set_step(self.step + 1)

    def step_back(self):
        self.stop_play()
        if self.data is not None:
            self.set_step(self.step - 1)

    def toggle_play(self):
        if self.play_job is not None:
            self.stop_play()
            return
        if self.data is None:
            return
        if self.step >= LAST_STEP:
            self.set_step(0)
        self.start_play()

    def start_play(self):
        self.play_btn.config(text="|| Pause")
        self.play_job = self.root.after(PLAY_MS, self.play_tick)

    def play_tick(self):
        if self.step < LAST_STEP:
            self.set_step(self.step + 1)
            self.play_job = self.root.after(PLAY_MS, self.play_tick)
        else:
            self.stop_play()

    def stop_play(self):
        if self.play_job is not None:
            self.root.after_cancel(self.play_job)
            self.play_job = None
        self.play_btn.config(text="> Play")

    # ============================================================
    # ACTIONS
    # ============================================================
    def on_key(self, event):
        if event.keysym in NAV_KEYS:                # moving the cursor is not editing
            return
        self.on_type(False, "Typed code")

    def on_type(self, animate, source=None):
        """Typing = instant result. Paste = result with the pipeline animation."""
        if source:
            self.source = source
        if self.after_id:
            self.root.after_cancel(self.after_id)
        self.after_id = self.root.after(250, lambda: self.update_result(animate))

    def set_code(self, text, source, filename=None):
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.source = source
        self.filename = filename
        self.file_label.config(text=filename or "")
        self.update_result(animate=True)

    def clear_code(self):
        self.editor.delete("1.0", "end")
        self.filename = None
        self.source = "Typed code"
        self.file_label.config(text="")
        self.update_result()

    def load_sample(self, lang):
        self.set_code(SAMPLES[lang], f"Sample: {lang}")

    def popup_menu(self, button, items):
        """items: list of (label, command) or None for a separator."""
        menu = tk.Menu(self.root, tearoff=0, bg=PANEL2, fg=FG, activebackground=BORDER,
                       activeforeground="#ffffff" if THEME_NAME == "dark" else FG, bd=0, font=F(9))
        for item in items:
            if item is None:
                menu.add_separator()
            else:
                menu.add_command(label=item[0], command=item[1])
        try:
            menu.tk_popup(button.winfo_rootx(), button.winfo_rooty() + button.winfo_height())
        finally:
            menu.grab_release()

    def popup_samples(self):
        self.popup_menu(self.samples_btn,
                        [(lang, lambda l=lang: self.load_sample(l)) for lang in LANGUAGES])

    def popup_recent(self):
        recent = storage.load_settings()["recent_files"]
        if not recent:
            items = [("(no recent files yet)", lambda: None)]
        else:
            items = [(f"{Path(p).name}   -   {Path(p).parent}", lambda p=p: self.open_path(p))
                     for p in recent]
            items += [None, ("Clear recent list", self.clear_recent)]
        self.popup_menu(self.recent_btn, items)

    def clear_recent(self):
        storage.clear_recent_files()
        self.status.config(text="Recent files cleared")

    def code_extensions(self):
        exts = sorted(EXTENSIONS) + [".txt"]
        return " ".join("*" + e for e in exts)

    def open_file(self):
        folder = storage.load_settings()["last_folder"]
        options = {"title": "Choose a code file",
                   "filetypes": [("Code files", self.code_extensions()), ("All files", "*.*")]}
        if folder and Path(folder).is_dir():
            options["initialdir"] = folder
        path = filedialog.askopenfilename(**options)
        if path:
            self.open_path(path)

    def open_path(self, path):
        path = str(path)
        try:
            text = read_text_file(path)
        except OSError as err:
            self.status.config(text=f"Could not open file: {err}")
            return
        storage.add_recent_file(path)
        self.set_code(text, path, Path(path).name)
        self.status.config(text=f"Opened: {path}")

    # ---- drag & drop (only when the optional tkinterdnd2 package is installed) ----
    def try_enable_drop(self):
        if not self.dnd_flag:
            return
        try:
            self.editor.drop_target_register(self.dnd_flag)
            self.editor.dnd_bind("<<Drop>>", self.on_drop)
        except Exception:                           # never let an optional feature break the app
            self.dnd_flag = None

    def on_drop(self, event):
        paths = self.root.tk.splitlist(event.data)
        if paths:
            self.open_path(paths[0])

    # ---- export / copy ----
    def source_label(self):
        return self.filename or self.source

    def export_result(self):
        if self.data is None:
            self.status.config(text="Nothing to export yet - type or paste some code first")
            return
        folder = storage.load_settings()["last_folder"]
        options = {"title": "Save report", "defaultextension": ".txt", "initialfile": "langx_report.txt",
                   "filetypes": [("Text report", "*.txt"), ("JSON report", "*.json")]}
        if folder and Path(folder).is_dir():
            options["initialdir"] = folder
        path = filedialog.asksaveasfilename(**options)
        if not path:
            return
        try:
            kind = save_report(self.data, path, self.source_label())
        except OSError as err:
            self.status.config(text=f"Could not save report: {err}")
            return
        self.status.config(text=f"Saved {kind.upper()} report: {path}")

    def copy_result(self):
        if self.data is None:
            self.status.config(text="Nothing to copy yet")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(to_text(self.data, self.source_label()))
        self.status.config(text="Report copied to the clipboard")

    # ---- history ----
    def schedule_history(self):
        if self.hist_job:
            self.root.after_cancel(self.hist_job)
        self.hist_job = self.root.after(HISTORY_IDLE_MS, self.record_history)

    def record_history(self):
        self.hist_job = None
        if self.data is None:
            return
        code = self.editor.get("1.0", "end-1c")
        if storage.add_history(code, self.data, self.source_label()):
            self.refresh_history()

    def refresh_history(self):
        self.history_entries = storage.load_history()
        self.hist_table.delete(*self.hist_table.get_children())
        for i, e in enumerate(self.history_entries):
            tags = (e["result"],) if e["result"] in LANG_COLORS else ()
            self.hist_table.insert(
                "", "end", iid=str(i),
                values=(e["time"].replace("T", " ")[5:16], str(e["source"])[-22:], e["result"], e["confidence"]),
                tags=tags)
        enabled = "on" if storage.load_settings()["history_enabled"] else "off"
        self.hist_label.config(text=f"{len(self.history_entries)} saved (history {enabled})")

    def history_open(self):
        sel = self.hist_table.selection()
        if not sel:
            self.status.config(text="Select a history row first")
            return
        entry = self.history_entries[int(sel[0])]
        self.set_code(entry.get("code", ""), f"History: {entry['source']}")
        if entry.get("code_truncated"):
            self.status.config(text="Only the first part of this code was stored in the history")

    def history_clear(self):
        storage.clear_history()
        self.refresh_history()
        self.status.config(text="History cleared")

    # ---- syntax issues ----
    def jump_to_issue(self):
        sel = self.syntax_table.selection()
        if not sel or self.data is None:
            return
        line = int(self.syntax_table.item(sel[0], "values")[0])
        self.editor.see(f"{line}.0")
        self.editor.mark_set("insert", f"{line}.0")
        self.editor.focus_set()

    # ---- accuracy window ----
    def show_accuracy(self):
        win = tk.Toplevel(self.root)
        win.title("LangX - Accuracy report")
        win.configure(bg=BG)
        win.geometry("820x640")
        bar = tk.Frame(win, bg=BG)
        bar.pack(fill="x", padx=12, pady=(10, 4))
        holder = tk.Frame(win, bg=NODE_BG)
        holder.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        text = tk.Text(holder, bg=NODE_BG, fg=FG, font=M(10), relief="flat", padx=12, pady=10,
                       wrap="none", state="disabled")
        ysb = ttk.Scrollbar(holder, orient="vertical", command=text.yview)
        xsb = ttk.Scrollbar(holder, orient="horizontal", command=text.xview)
        text.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        ysb.pack(side="right", fill="y")
        xsb.pack(side="bottom", fill="x")
        text.pack(side="left", fill="both", expand=True)
        last = {"result": None}

        def run():
            try:
                result = evaluate.evaluate_dataset()
                body = evaluate.format_report(result)
            except (OSError, FileNotFoundError) as err:
                result, body = None, f"Could not run the accuracy report:\n{err}"
            last["result"] = result
            text.config(state="normal")
            text.delete("1.0", "end")
            text.insert("1.0", body)
            text.config(state="disabled")

        def save_csv():
            if not last["result"]:
                return
            path = filedialog.asksaveasfilename(parent=win, defaultextension=".csv",
                                                initialfile="confusion_matrix.csv",
                                                filetypes=[("CSV", "*.csv")])
            if path:
                try:
                    evaluate.write_csv(last["result"], path)
                    self.status.config(text=f"Saved confusion matrix: {path}")
                except OSError as err:
                    self.status.config(text=f"Could not save CSV: {err}")

        Btn(bar, "Re-run", run, CYAN, fg="#04121a").pack(side="left")
        Btn(bar, "Save matrix as CSV", save_csv, PANEL2).pack(side="left", padx=6)
        run()

    # ---- editor colouring ----
    def highlight_editor(self, code, winner, issues=()):
        for tag in ["noise", "err"] + [f"kw_{l}" for l in LANG_COLORS]:
            self.editor.tag_remove(tag, "1.0", "end")
        if len(code) > 30000:
            return
        single = True if not winner else LANG_INFO[winner]["single_quote_strings"]
        spans = noise_spans(code, single)
        for a, b in spans:
            self.editor.tag_add("noise", f"1.0+{a}c", f"1.0+{b}c")
        for issue in issues:
            self.editor.tag_add("err", f"{issue['line']}.0", f"{issue['line']}.end")
        if not winner:
            return
        words = KEYWORDS[winner]
        ci = LANG_INFO[winner]["case_insensitive"]
        lowered = {w.lower() for w in words} if ci else None
        for m in re.finditer(r'[A-Za-z_][A-Za-z0-9_]*', code):
            word = m.group()
            if (word.lower() not in lowered) if ci else (word not in words):
                continue
            if any(a <= m.start() < b for a, b in spans):
                continue
            self.editor.tag_add(f"kw_{winner}", f"1.0+{m.start()}c", f"1.0+{m.end()}c")

    def reset_tables(self):
        for t in (self.table, self.struct_table, self.pattern_table, self.score_table,
                  self.syntax_table, self.stats_table):
            t.delete(*t.get_children())

    def show_ranking(self, data):
        for i, lab in enumerate(self.rank_labels):
            entry = data["ranking"][i] if data else None
            if entry and entry["score"] > 0:
                lab.config(text=f"{i + 1}. {entry['lang']:<11}{entry['score']:>4} pts {entry['share']:>5.1f}%",
                           fg=LANG_COLORS[entry["lang"]])
            else:
                lab.config(text=f"{i + 1}. -", fg=DIM)

    def update_result(self, animate=False):
        code = self.editor.get("1.0", "end-1c").replace("\r\n", "\n")
        self.stop_play()
        self.reset_tables()
        self.noise_text.config(state="normal")
        self.noise_text.delete("1.0", "end")

        if code.strip() == "":
            self.data = None
            self.result_label.config(text="-", fg=FG)
            self.stripe.config(bg=MUTED)
            self.detail_label.config(text="Paste or type code, or try a sample", fg=MUTED)
            self.warn_label.config(text="")
            self.show_ranking(None)
            self.set_bar_goals()
            self.draw_chart()
            self.count_label.config(text="0 tokens")
            self.syntax_label.config(text="")
            self.noise_text.config(state="disabled")
            self.highlight_editor("", None)
            self.status.config(text="Ready")
            self.set_step(0)
            return

        data = analyze(code, self.filename)
        self.data = data

        result = data["result"]
        if result == "Unknown":
            self.result_label.config(text="Unknown", fg=MUTED)
            self.stripe.config(bg=MUTED)
            self.detail_label.config(text="Doesn't match any supported language", fg=MUTED)
        elif result == "Not sure":
            a, b = data["tie"]
            self.result_label.config(text="Not sure", fg=WARN)
            self.stripe.config(bg=WARN)
            self.detail_label.config(text=f"Tie between {a} and {b}", fg=WARN)
        elif result == "Not code":
            self.result_label.config(text="Not code", fg=MUTED)
            self.stripe.config(bg=MUTED)
            self.detail_label.config(text="Looks like plain text, not source code", fg=MUTED)
        else:
            level_color = {"High": OK, "Medium": WARN, "Low": BAD}[data["confidence"]]
            self.result_label.config(text=result, fg=LANG_COLORS[result])
            self.stripe.config(bg=LANG_COLORS[result])
            self.detail_label.config(
                text=f"{data['confidence']} confidence  |  {data['percent']:.0f}% share  |  "
                     f"margin {data['margin']:.0f}%", fg=level_color)
        warnings = data["warnings"]
        self.warn_label.config(text="\n".join("! " + w for w in warnings[:3]),
                               fg=BAD if data["confidence"] == "Low" else WARN)

        self.show_ranking(data)
        self.set_bar_goals()
        self.draw_chart()

        self.noise_text.insert("1.0", data["clean"])
        self.noise_text.config(state="disabled")

        for text, kind in data["tokens"][:1500]:
            self.table.insert("", "end", values=(text, kind), tags=(kind,))
        self.count_label.config(text=f"{len(data['tokens'])} tokens")

        for check, found, effect in data["struct_rows"]:
            self.struct_table.insert("", "end", values=(check, found, effect),
                                     tags=("BAD",) if effect.startswith("NOT") else ())
        for desc, lang, pts in data["hits"]:
            self.pattern_table.insert("", "end", values=(desc, lang, f"+{pts}"),
                                      tags=(lang,))
        if not data["hits"]:
            self.pattern_table.insert("", "end", values=("none found", "", ""))

        for lang in LANGUAGES:
            for word, count in sorted(data["matches"][lang].items()):
                self.score_table.insert(
                    "", "end",
                    values=(lang, word, count, keyword_points(lang, word) * count),
                    tags=(lang,))

        issues = data["syntax_issues"]
        if not data["winner"]:
            self.syntax_label.config(text="Syntax is only checked once a language is detected", fg=MUTED)
        elif issues:
            self.syntax_label.config(text=f"{len(issues)} possible problem(s) - double-click a row to jump to it",
                                     fg=BAD)
        else:
            self.syntax_label.config(text="No syntax problems found (brackets, quotes"
                                          + (", indentation)" if data["winner"] == "Python" else ")"), fg=OK)
        for issue in issues:
            self.syntax_table.insert("", "end", values=(issue["line"], issue["message"]), tags=("BAD",))

        for metric, value in data["stats"].items():
            self.stats_table.insert("", "end", values=(metric, value))

        self.highlight_editor(code, data["winner"], issues)
        self.status.config(
            text=f"{data['lines']} lines, {len(data['tokens'])} tokens analysed")
        self.schedule_history()

        if animate and self.motion:
            # replay the whole pipeline from the start, bars grow from 0
            self.bars = {lang: 0.0 for lang in self.bars}
            self.set_step(0)
            self.start_play()
        else:
            self.set_step(LAST_STEP)


def main():
    settings = storage.load_settings()
    dnd_flag = None
    try:                                              # optional: drag & drop support
        from tkinterdnd2 import TkinterDnD, DND_FILES
        root = TkinterDnD.Tk()
        dnd_flag = DND_FILES
    except Exception:
        root = tk.Tk()
    init_fonts()                  # must run after Tk() is created
    apply_theme(settings["theme"])
    App(root, dnd_flag)
    root.mainloop()


if __name__ == "__main__":
    main()
