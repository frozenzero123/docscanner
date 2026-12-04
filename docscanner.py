#!/usr/bin/env python3
"""
简易扫描仪 - Simple Scanner v3.8.1
支持手动双面扫描、ADF批量扫描，输出PDF
deb包: LoongArch64 | 脚本安装: 全架构通用
作者: frozenzero123
GitHub: https://github.com/frozenzero123/docscanner
"""

import os
import sys
import io
import re
import json
import glob
import base64
import subprocess
import shutil
import threading
import socket
import tempfile
import time
from pathlib import Path
from datetime import datetime
from urllib.request import urlopen
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    from PIL import ImageTk
    HAS_IMAGETK = True
except ImportError:
    HAS_IMAGETK = False

# PyMuPDF — 用于正确生成 PDF (设置正确页面尺寸 + 高质量图像嵌入)
try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

VERSION = "3.8.1"
APP_NAME = "简易扫描仪"
CONFIG_DIR = Path.home() / ".config" / "docscanner"
CONFIG_FILE = CONFIG_DIR / "settings.json"

PAPER_SIZES = {
    "A4": (210, 297),
    "A3": (297, 420),
    "Letter": (216, 279),
    "Legal": (216, 356),
}

# PDF 页面标准尺寸 (单位: 点, 1pt = 1/72 英寸)
PDF_PAGE_SIZES_PT = {
    "A4": (595.28, 841.89),
    "A3": (841.89, 1190.55),
    "Letter": (612.0, 792.0),
    "Legal": (612.0, 1008.0),
}

RESOLUTIONS = ["100", "150", "200", "300", "600", "1200", "2400"]
COLOR_MODES = ["Color", "Gray", "Lineart"]
SCAN_SOURCES = [
    ("ADF 输稿器", "ADF"),
    ("平板", "Flatbed"),
]

# PDF 压缩档位: 影响 JPEG quality 和 可选下采样比例
# scale=1.0 表示保持扫描时的目标 DPI 像素，scale<1.0 则先缩到更小再存
COMPRESS_PRESETS = [
    # 显示名  quality  scale  说明
    ("无损",  None, 1.0,  "纯无损 FlateDecode (仅PDF)"),
    ("极高",  95,   1.0,  "近无损 JPEG q=95"),
    ("较高",  85,   1.0,  "高画质 JPEG"),
    ("标准",  65,   1.0,  "画质和体积平衡"),
    ("较小",  50,   0.7,  "明显缩小 (约原版 40%)"),
    ("最小",  35,   0.5,  "体积最小 (约原版 15%)"),
]
# 图片专用档位 (不含"无损", 因为 PNG 本身就是无损, 想更小要靠缩放)
IMG_PRESETS = [p for p in COMPRESS_PRESETS if p[0] != "无损"]

# 兼容新旧 Pillow 版本
try:
    LANCZOS = Image.Resampling.LANCZOS
except AttributeError:
    LANCZOS = Image.LANCZOS

# ── 配色 ──
C_BG        = "#f0f2f5"
C_CARD      = "#ffffff"
C_PRIMARY   = "#2563eb"
C_PRIMARY_H = "#1d4ed8"
C_PRIMARY_L = "#dbeafe"
C_SUCCESS   = "#16a34a"
C_DANGER    = "#dc2626"
C_WARN      = "#d97706"
C_TEXT      = "#1e293b"
C_TEXT_SEC  = "#64748b"
C_BORDER    = "#e2e8f0"
C_FRONT_BG  = "#eff6ff"
C_BACK_BG   = "#fef2f2"
C_FRONT_BD  = "#3b82f6"
C_BACK_BD   = "#ef4444"
C_PLACEHOLDER = "#cbd5e1"

# AI 生成的应用图标 (64x64 PNG, base64)
ICON_B64 = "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"


def load_app_icon():
    """加载应用图标: 优先 AI 生成的, 回退到 PIL 绘制的"""
    # 方式1: 从安装路径加载 256x256 PNG
    icon_paths = [
        "/usr/share/icons/hicolor/256x256/apps/docscanner.png",
        "/opt/docscanner/icon.png",
    ]
    for path in icon_paths:
        try:
            img = Image.open(path)
            if HAS_IMAGETK:
                return ImageTk.PhotoImage(img)
            else:
                fd, tmp = tempfile.mkstemp(suffix=".ppm")
                img.save(tmp, "PPM")
                os.close(fd)
                photo = tk.PhotoImage(file=tmp)
                os.unlink(tmp)
                return photo
        except:
            pass
    # 方式2: 从 base64 加载
    try:
        img = Image.open(io.BytesIO(base64.b64decode(ICON_B64)))
        if HAS_IMAGETK:
            return ImageTk.PhotoImage(img)
        else:
            fd, tmp = tempfile.mkstemp(suffix=".ppm")
            img.save(tmp, "PPM")
            os.close(fd)
            photo = tk.PhotoImage(file=tmp)
            os.unlink(tmp)
            return photo
    except:
        pass
    # 方式3: PIL 绘制
    try:
        size = 64
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([2, 2, size-2, size-2], radius=14, fill=C_PRIMARY)
        draw.rounded_rectangle([14, 12, size-14, 28], radius=4, fill=C_PRIMARY_L)
        draw.rectangle([18, 22, size-18, 25], fill=C_PRIMARY)
        draw.rounded_rectangle([14, 32, size-14, 52], radius=4, fill="#dbeafe")
        draw.rectangle([22, 36, size-22, 50], fill="white")
        for y in [40, 44, 48]:
            draw.rectangle([25, y, size-25, y+1], fill="#93c5fd")
        draw.ellipse([size-20, 15, size-14, 21], fill=C_SUCCESS)
        if HAS_IMAGETK:
            return ImageTk.PhotoImage(img)
        else:
            fd, tmp = tempfile.mkstemp(suffix=".ppm")
            img.save(tmp, "PPM")
            os.close(fd)
            photo = tk.PhotoImage(file=tmp)
            os.unlink(tmp)
            return photo
    except:
        return None


class SaveDialog(tk.Toplevel):
    """自定义保存对话框"""
    def __init__(self, parent, page_count, default_name):
        super().__init__(parent)
        self.title("保存文件")
        self.geometry("520x400")
        self.resizable(False, False)
        self.configure(bg=C_BG)
        self.transient(parent)
        self.grab_set()
        self.result = None

        # 标题
        header = tk.Frame(self, bg=C_PRIMARY, height=50)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="保存扫描文档", font=("", 14, "bold"),
                 bg=C_PRIMARY, fg="white").pack(side="left", padx=15, pady=8)

        # 内容
        body = tk.Frame(self, bg=C_CARD, padx=20, pady=16)
        body.pack(fill="both", expand=True)

        # 文件名
        tk.Label(body, text="文件名", font=("", 10, "bold"),
                 bg=C_CARD, fg=C_TEXT).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.name_var = tk.StringVar(value=default_name)
        name_entry = ttk.Entry(body, textvariable=self.name_var, font=("", 11), width=40)
        name_entry.grid(row=1, column=0, columnspan=3, sticky="we", pady=(0, 12))
        name_entry.focus_set()
        name_entry.select_range(0, "end")

        # 保存位置
        tk.Label(body, text="保存位置", font=("", 10, "bold"),
                 bg=C_CARD, fg=C_TEXT).grid(row=2, column=0, sticky="w", pady=(0, 4))
        self.dir_var = tk.StringVar(value=str(Path.home() / "桌面"))
        dir_entry = ttk.Entry(body, textvariable=self.dir_var, font=("", 10), width=35)
        dir_entry.grid(row=3, column=0, columnspan=2, sticky="we", padx=(0, 6))
        ttk.Button(body, text="浏览...", command=self._browse).grid(row=3, column=2, padx=(6, 0))

        # 格式
        tk.Label(body, text="输出格式", font=("", 10, "bold"),
                 bg=C_CARD, fg=C_TEXT).grid(row=4, column=0, sticky="w", pady=(12, 4))
        self.fmt_var = tk.StringVar(value="PDF")
        fmt_frame = tk.Frame(body, bg=C_CARD)
        fmt_frame.grid(row=5, column=0, columnspan=3, sticky="w")
        for fmt in ["PDF", "PNG 图片", "JPEG 图片"]:
            rb = tk.Radiobutton(fmt_frame, text=fmt, value=fmt, variable=self.fmt_var,
                                bg=C_CARD, fg=C_TEXT, activebackground=C_CARD,
                                selectcolor=C_CARD, font=("", 10))
            rb.pack(side="left", padx=(0, 20))

        # 信息
        info = tk.Frame(body, bg=C_PRIMARY_L, padx=12, pady=8)
        info.grid(row=6, column=0, columnspan=3, sticky="we", pady=(14, 0))
        tk.Label(info, text=f"  共 {page_count} 页  |  正面 + 背面自动交替合并",
                 font=("", 9), bg=C_PRIMARY_L, fg=C_PRIMARY).pack()

        body.columnconfigure(0, weight=1)

        # 底部按钮
        btn_bar = tk.Frame(self, bg=C_BG, padx=20, pady=10)
        btn_bar.pack(fill="x", side="bottom")
        ttk.Button(btn_bar, text="取消", command=self._cancel,
                  style="Custom.TButton").pack(side="right", padx=(6, 0))
        ttk.Button(btn_bar, text="保存", command=self._save,
                  style="Success.TButton").pack(side="right")

        self.bind("<Return>", lambda e: self._save())
        self.bind("<Escape>", lambda e: self._cancel())

    def _browse(self):
        d = filedialog.askdirectory(title="选择保存位置", initialdir=self.dir_var.get())
        if d:
            self.dir_var.set(d)

    def _save(self):
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "请输入文件名", parent=self)
            return
        d = self.dir_var.get().strip()
        if not os.path.isdir(d):
            try:
                os.makedirs(d, exist_ok=True)
            except:
                messagebox.showerror("错误", f"无法创建目录: {d}", parent=self)
                return
        fmt = self.fmt_var.get()
        if fmt == "PDF":
            ext = ".pdf"
        elif fmt == "PNG 图片":
            ext = ""
        else:
            ext = ""
        if not name.endswith(ext) and ext:
            name = name + ext
        self.result = (os.path.join(d, name), fmt)
        self.destroy()

    def _cancel(self):
        self.result = None
        self.destroy()


class ThumbnailItem:
    """单个缩略图项"""
    def __init__(self, parent, image, page_num, side, rotate_cb, delete_cb, index, root,
                 undo_cb=None, tools_cb=None):
        self.image = image
        self.page_num = page_num
        self.side = side
        self.index = index
        self.rotate_cb = rotate_cb
        self.delete_cb = delete_cb
        self.undo_cb = undo_cb
        self.tools_cb = tools_cb
        self._rotations = 0       # 旋转计数 (0=纵向, 奇数=横版)
        self._landscape = False
        self._photo = None
        self.root = root

        bg = C_FRONT_BG if side == "front" else C_BACK_BG
        border = C_FRONT_BD if side == "front" else C_BACK_BD

        self.frame = tk.Frame(parent, bg=C_CARD, bd=0, highlightthickness=2,
                              highlightbackground=border, highlightcolor=border)

        inner = tk.Frame(self.frame, bg=C_CARD, padx=6, pady=4)
        inner.pack(fill="both", expand=True)

        tk.Label(inner, text=f"第 {page_num} 页", font=("", 9, "bold"),
                 bg=C_CARD, fg=C_TEXT).pack()

        thumb = image.copy()
        thumb.thumbnail((130, 180), LANCZOS)
        self._set_photo(thumb)
        self.img_label = tk.Label(inner, bg=C_CARD)
        self.img_label.pack(pady=3)
        self._update_label()

        side_text = "正面" if side == "front" else "背面"
        tag_color = C_FRONT_BD if side == "front" else C_BACK_BD
        tk.Label(inner, text=side_text, font=("", 8), bg=bg, fg=tag_color,
                 padx=8, pady=1).pack()

        btn_frame = tk.Frame(inner, bg=C_CARD)
        btn_frame.pack(pady=2)
        ttk.Button(btn_frame, text="⟳", command=self._on_rotate,
                   style="Small.TButton", width=3).pack(side="left", padx=1)
        ttk.Button(btn_frame, text="↶", command=self._on_undo,
                   style="Small.TButton", width=3).pack(side="left", padx=1)
        ttk.Button(btn_frame, text="⚙", command=self._on_tools,
                   style="Small.TButton", width=3).pack(side="left", padx=1)
        ttk.Button(btn_frame, text="✕", command=self._on_delete,
                   style="Danger.TButton", width=3).pack(side="left", padx=1)

    def _on_undo(self):
        if self.undo_cb:
            self.undo_cb(self.index, self.side)

    def _on_tools(self):
        if self.tools_cb:
            self.tools_cb(self.index, self.side)

    def _set_photo(self, thumb):
        if HAS_IMAGETK:
            self._photo = ImageTk.PhotoImage(thumb)
        else:
            fd, tmp = tempfile.mkstemp(suffix=".ppm")
            thumb.save(tmp, "PPM")
            os.close(fd)
            self._photo = tk.PhotoImage(file=tmp)
            os.unlink(tmp)

    def _update_label(self):
        if self._photo:
            self.img_label.config(image=self._photo)
            self.img_label.image = self._photo

    def _on_rotate(self):
        self.rotate_cb(self.index, self.side)

    def _on_delete(self):
        self.delete_cb(self.index, self.side)

    def update_image(self, image):
        self.image = image
        thumb = image.copy()
        thumb.thumbnail((130, 180), LANCZOS)
        self._set_photo(thumb)
        self._update_label()

    def destroy(self):
        self.frame.destroy()


class ScannerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"{APP_NAME}  v{VERSION}")
        self.root.geometry("1180x820")
        self.root.minsize(950, 640)
        self.root.configure(bg=C_BG)

        # 应用图标
        self._icon_photo = load_app_icon()
        if self._icon_photo:
            try:
                self.root.iconphoto(True, self._icon_photo)
            except:
                pass

        self.front_pages = []
        self.back_pages = []
        self.scanning = False
        self.scanners = []
        self._settings = {}

        self._load_settings()
        self._setup_styles()
        self._build_ui()
        self._refresh_thumbnails("front")
        self._refresh_thumbnails("back")
        self._refresh_scanners()

    def _load_settings(self):
        """从配置文件加载上次设置"""
        try:
            with open(CONFIG_FILE, "r") as f:
                self._settings = json.load(f)
        except:
            self._settings = {}

    def _save_settings(self):
        """保存当前设置"""
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            data = {
                "resolution": self.res_var.get(),
                "color_mode": self.color_var.get(),
                "paper_size": self.paper_var.get(),
                "scan_source": self.source_var.get(),
                "manual_device": self.manual_device_var.get(),
                "back_order": self.back_order_var.get(),
                "pdf_compress_level": self.pdf_compress_var.get(),
                "img_compress_level": self.img_compress_var.get(),
            }
            with open(CONFIG_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except:
            pass

    def _setup_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except:
            pass

        style.configure(".", font=("", 10), background=C_BG, foreground=C_TEXT)

        style.configure("Primary.TButton", font=("", 10, "bold"),
                        foreground="white", background=C_PRIMARY,
                        borderwidth=0, focusthickness=0, padding=(12, 6))
        style.map("Primary.TButton",
                  background=[("active", C_PRIMARY_H), ("disabled", "#94a3b8")])

        style.configure("Front.TButton", font=("", 10, "bold"),
                        foreground="white", background=C_FRONT_BD,
                        borderwidth=0, focusthickness=0, padding=(12, 6))
        style.map("Front.TButton",
                  background=[("active", "#2563eb"), ("disabled", "#94a3b8")])

        style.configure("Back.TButton", font=("", 10, "bold"),
                        foreground="white", background=C_BACK_BD,
                        borderwidth=0, focusthickness=0, padding=(12, 6))
        style.map("Back.TButton",
                  background=[("active", "#b91c1c"), ("disabled", "#94a3b8")])

        style.configure("Stop.TButton", font=("", 10, "bold"),
                        foreground="white", background=C_DANGER,
                        borderwidth=0, focusthickness=0, padding=(12, 6))
        style.map("Stop.TButton",
                  background=[("active", "#991b1b"), ("disabled", "#94a3b8")])

        style.configure("Success.TButton", font=("", 10, "bold"),
                        foreground="white", background=C_SUCCESS,
                        borderwidth=0, focusthickness=0, padding=(12, 6))
        style.map("Success.TButton",
                  background=[("active", "#15803d"), ("disabled", "#94a3b8")])

        style.configure("Danger.TButton", font=("", 10),
                        foreground=C_DANGER, background=C_CARD,
                        borderwidth=1, focusthickness=0, padding=(12, 6))
        style.map("Danger.TButton",
                  background=[("active", "#fee2e2")])

        style.configure("Small.TButton", font=("", 9),
                        foreground=C_TEXT_SEC, background=C_CARD,
                        borderwidth=1, focusthickness=0, padding=(12, 6))
        style.map("Small.TButton",
                  background=[("active", "#e2e8f0")])

        style.configure("Custom.TButton", font=("", 10),
                        foreground=C_TEXT, background=C_CARD,
                        borderwidth=1, focusthickness=0, padding=(12, 6))
        style.map("Custom.TButton",
                  background=[("active", "#e2e8f0")])

        style.configure("Undo.TButton", font=("", 10),
                        foreground=C_WARN, background=C_CARD,
                        borderwidth=1, focusthickness=0, padding=(12, 6))
        style.map("Undo.TButton",
                  background=[("active", "#fef3c7")])

        style.configure("Card.TFrame", background=C_CARD)
        style.configure("Bg.TFrame", background=C_BG)
        style.configure("Custom.TEntry", padding=(6, 4))

        # 下拉框样式 — 白底蓝边
        style.configure("TCombobox",
                        fieldbackground=C_CARD,
                        background=C_PRIMARY,
                        foreground=C_TEXT,
                        borderwidth=1,
                        relief="solid",
                        padding=(6, 4),
                        arrowcolor="white",
                        darkcolor=C_BORDER,
                        lightcolor=C_BORDER)
        style.map("TCombobox",
                  fieldbackground=[("readonly", C_CARD)],
                  foreground=[("readonly", C_TEXT)],
                  background=[("active", C_PRIMARY_H)],
                  bordercolor=[("focus", C_PRIMARY)])
        # 下拉箭头按钮
        style.configure("TCombobox.Dropdown.Button",
                        background=C_PRIMARY,
                        foreground="white",
                        borderwidth=0,
                        arrowcolor="white")
        style.map("TCombobox.Dropdown.Button",
                  background=[("active", C_PRIMARY_H)])

    def _build_ui(self):
        # 菜单
        menubar = tk.Menu(self.root, bg=C_CARD, fg=C_TEXT, activebackground=C_PRIMARY,
                          activeforeground="white", bd=0)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0, bg=C_CARD, fg=C_TEXT,
                            activebackground=C_PRIMARY, activeforeground="white")
        file_menu.add_command(label="保存为 PDF", command=self._save_pdf, accelerator="Ctrl+S")
        file_menu.add_command(label="保存为图片", command=self._save_images)
        file_menu.add_command(label="导入图片", command=self._import_images)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit, accelerator="Ctrl+Q")
        menubar.add_cascade(label="文件", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=0, bg=C_CARD, fg=C_TEXT,
                            activebackground=C_PRIMARY, activeforeground="white")
        help_menu.add_command(label="使用说明", command=self._show_help)
        help_menu.add_command(label="关于", command=self._show_about)
        menubar.add_cascade(label="帮助", menu=help_menu)

        self.root.bind("<Control-s>", lambda e: self._save_pdf())
        self.root.bind("<Control-q>", lambda e: self.root.quit())
        self.root.bind("<F5>", lambda e: self._scan_page("front"))

        outer = ttk.Frame(self.root, style="Bg.TFrame")
        outer.pack(fill="both", expand=True)

        main = tk.Frame(outer, bg=C_BG, padx=16, pady=12)
        main.pack(fill="both", expand=True)

        # ── 标题栏 ──
        header = tk.Frame(main, bg=C_BG)
        header.pack(fill="x", pady=(0, 14))

        tk.Label(header, text=APP_NAME, font=("", 18, "bold"),
                 bg=C_BG, fg=C_TEXT).pack(side="left")
        badge = tk.Frame(header, bg=C_PRIMARY_L, padx=8, pady=2)
        badge.pack(side="left", padx=10, pady=(8, 0))
        tk.Label(badge, text=f"v{VERSION}", font=("", 8, "bold"),
                 bg=C_PRIMARY_L, fg=C_PRIMARY).pack()
        tk.Label(header, text="手动双面扫描  |  SANE / eSCL",
                 font=("", 9), bg=C_BG, fg=C_TEXT_SEC).pack(side="left", pady=(10, 0))

        # ── 设置卡片 ──
        settings_card = self._make_card(main)
        settings_card.pack(fill="x", pady=(0, 10))
        settings_inner = tk.Frame(settings_card, bg=C_CARD, padx=16, pady=12)
        settings_inner.pack(fill="x")

        tk.Label(settings_inner, text="扫描设置", font=("", 11, "bold"),
                 bg=C_CARD, fg=C_PRIMARY).grid(row=0, column=0, columnspan=10, sticky="w", pady=(0, 8))

        # 第一行: 扫描仪
        r1 = tk.Frame(settings_inner, bg=C_CARD)
        r1.grid(row=1, column=0, columnspan=10, sticky="we", pady=2)
        r1.columnconfigure(1, weight=1)

        tk.Label(r1, text="扫描仪", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC,
                 width=8, anchor="center").grid(row=0, column=0, sticky="we", padx=(0, 4))
        self.scanner_var = tk.StringVar()
        self.scanner_combo = ttk.Combobox(r1, textvariable=self.scanner_var)
        self.scanner_combo.grid(row=0, column=1, sticky="we", padx=4)
        ttk.Button(r1, text="刷新", command=self._refresh_scanners,
                   style="Custom.TButton").grid(row=0, column=2, padx=3)
        ttk.Button(r1, text="eSCL", command=self._discover_escl,
                   style="Custom.TButton").grid(row=0, column=3, padx=3)

        # 第二行: 手动设备
        r2 = tk.Frame(settings_inner, bg=C_CARD)
        r2.grid(row=2, column=0, columnspan=10, sticky="we", pady=2)
        r2.columnconfigure(1, weight=1)

        tk.Label(r2, text="手动设备", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC,
                 width=8, anchor="center").grid(row=0, column=0, sticky="we", padx=(0, 4))
        self.manual_device_var = tk.StringVar(value=self._settings.get("manual_device", ""))
        manual_entry = ttk.Entry(r2, textvariable=self.manual_device_var)
        manual_entry.grid(row=0, column=1, sticky="we", padx=4)
        manual_entry.bind("<Return>", lambda e: self._use_manual_device())
        ttk.Button(r2, text="使用", command=self._use_manual_device,
                   style="Primary.TButton").grid(row=0, column=2, padx=4)
        tk.Label(r2, text="填入设备名后点「使用」", font=("", 8), bg=C_CARD, fg=C_TEXT_SEC).grid(row=0, column=3, sticky="w", padx=4)

        # ── 参数区: 两行, 避免一行塞不下 ──
        r3 = tk.Frame(settings_inner, bg=C_CARD)
        r3.grid(row=3, column=0, columnspan=10, sticky="we", pady=2)

        # row=0: 扫描参数
        tk.Label(r3, text="分辨率", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC,
                 width=8, anchor="center").grid(row=0, column=0, sticky="we", padx=(0, 4))
        self.res_var = tk.StringVar(value=self._settings.get("resolution", "300"))
        ttk.Combobox(r3, textvariable=self.res_var, values=RESOLUTIONS, width=5,
                     state="readonly").grid(row=0, column=1, padx=4)
        tk.Label(r3, text="DPI", font=("", 8), bg=C_CARD, fg=C_TEXT_SEC).grid(row=0, column=2)

        tk.Label(r3, text="颜色", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC).grid(row=0, column=3, sticky="e", padx=(14, 4))
        self.color_var = tk.StringVar(value=self._settings.get("color_mode", "Color"))
        ttk.Combobox(r3, textvariable=self.color_var, values=COLOR_MODES, width=7,
                     state="readonly").grid(row=0, column=4, padx=4)

        tk.Label(r3, text="纸张", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC).grid(row=0, column=5, sticky="e", padx=(14, 4))
        self.paper_var = tk.StringVar(value=self._settings.get("paper_size", "A4"))
        ttk.Combobox(r3, textvariable=self.paper_var, values=list(PAPER_SIZES.keys()),
                     width=7, state="readonly").grid(row=0, column=6, padx=4)

        tk.Label(r3, text="来源", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC).grid(row=0, column=7, sticky="e", padx=(14, 4))
        self.source_var = tk.StringVar(value=self._settings.get("scan_source", "平板"))
        ttk.Combobox(r3, textvariable=self.source_var,
                     values=[s[0] for s in SCAN_SOURCES], width=10,
                     state="readonly").grid(row=0, column=8, padx=4)

        tk.Label(r3, text="背面页序", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC).grid(row=0, column=9, sticky="e", padx=(14, 4))
        self.back_order_var = tk.StringVar(value=self._settings.get("back_order", "倒序"))
        back_order_cb = ttk.Combobox(r3, textvariable=self.back_order_var,
                     values=["倒序", "正序"], width=6,
                     state="readonly")
        back_order_cb.grid(row=0, column=10, padx=4)
        back_order_cb.bind("<<ComboboxSelected>>", lambda e: self._on_back_order_changed())

        # PDF 压缩也放这行 (最右边, tooltip 说明)
        tk.Label(r3, text="PDF", font=("", 9), bg=C_CARD, fg=C_PRIMARY,
                 width=3, anchor="e").grid(row=0, column=11, padx=(14, 2))
        self.pdf_compress_var = tk.StringVar(value=self._settings.get("pdf_compress_level", "标准"))
        self.pdf_compress_cb = ttk.Combobox(r3, textvariable=self.pdf_compress_var,
                     values=[p[0] for p in COMPRESS_PRESETS], width=7,
                     state="readonly")
        self.pdf_compress_cb.grid(row=0, column=12, padx=2)
        self._add_tooltip(self.pdf_compress_cb,
                          "PDF 画质档位\n无损 = 纯 FlateDecode, 体积最小清晰度不变\n标准 = JPEG q=65, 体积/画质平衡\n最小 = q=35+缩放0.5, 体积最小")

        # img_compress_var 保留给内部使用 (不再显示在主界面)
        self.img_compress_var = tk.StringVar(value=self._settings.get("img_compress_level", "标准"))

        # ── 操作按钮 ──
        btn_card = self._make_card(main)
        btn_card.pack(fill="x", pady=(0, 10))
        btn_inner = tk.Frame(btn_card, bg=C_CARD, padx=16, pady=10)
        btn_inner.pack(fill="x")

        self.scan_front_btn = ttk.Button(btn_inner, text="扫描正面",
                                        command=lambda: self._scan_page("front"),
                                        style="Front.TButton")
        self.scan_front_btn.pack(side="left", padx=4)

        self.scan_back_btn = ttk.Button(btn_inner, text="扫描背面",
                                       command=lambda: self._scan_page("back"),
                                       style="Back.TButton")
        self.scan_back_btn.pack(side="left", padx=4)

        # 停止扫描按钮 (ADF多页时显示)
        self.stop_btn = ttk.Button(btn_inner, text="停止扫描",
                                   command=self._stop_scanning,
                                   style="Stop.TButton")
        # 默认隐藏, 扫描时显示

        ttk.Button(btn_inner, text="↶ 撤回", command=self._undo_last_action,
                   style="Undo.TButton").pack(side="left", padx=4)
        ttk.Button(btn_inner, text="↷ 恢复", command=self._redo_last_action,
                   style="Undo.TButton").pack(side="left", padx=4)

        tk.Frame(btn_inner, width=2, bg=C_BORDER).pack(side="left", fill="y", padx=10)

        ttk.Button(btn_inner, text="保存", command=self._save_pdf,
                   style="Success.TButton").pack(side="left", padx=4)
        ttk.Button(btn_inner, text="导入图片", command=self._import_images,
                   style="Custom.TButton").pack(side="left", padx=4)
        ttk.Button(btn_inner, text="清空", command=self._clear_all,
                   style="Danger.TButton").pack(side="left", padx=4)

        tk.Frame(btn_inner, width=2, bg=C_BORDER).pack(side="left", fill="y", padx=10)
        ttk.Button(btn_inner, text="说明", command=self._show_help,
                   style="Custom.TButton").pack(side="left", padx=4)

        # ── 缩略图区 ──
        thumb_container = tk.Frame(main, bg=C_BG)
        thumb_container.pack(fill="both", expand=True, pady=(0, 8))
        thumb_container.columnconfigure(0, weight=1)
        thumb_container.columnconfigure(1, weight=1)

        # 正面
        front_card, _ = self._make_side_card(thumb_container, "正面页", "第 1, 3, 5, 7... 页",
                                           C_FRONT_BD, C_FRONT_BG)
        front_card.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        self.front_wrapper = tk.Frame(front_card, bg=C_FRONT_BG)
        self.front_wrapper.pack(fill="both", expand=True, padx=4, pady=4)

        # Canvas + 水平滚动条 — 支持多页横向滚动
        self.front_canvas = tk.Canvas(self.front_wrapper, bg=C_FRONT_BG,
                                       highlightthickness=0, bd=0, height=340)
        front_scroll = ttk.Scrollbar(self.front_wrapper, orient="horizontal",
                                      command=self.front_canvas.xview)
        self.front_canvas.configure(xscrollcommand=front_scroll.set)
        self.front_canvas.pack(side="top", fill="both", expand=True)
        front_scroll.pack(side="bottom", fill="x")
        self.front_inner = tk.Frame(self.front_canvas, bg=C_FRONT_BG)
        self.front_canvas_window = self.front_canvas.create_window(
            (0, 0), window=self.front_inner, anchor="nw")
        # 内部 Frame 高度跟 Canvas 高度
        self.front_canvas.bind("<Configure>",
            lambda e: self.front_canvas.itemconfig(
                self.front_canvas_window, height=e.height))
        # scrollregion 跟随内容变化
        self.front_inner.bind("<Configure>",
            lambda e: self.front_canvas.configure(
                scrollregion=self.front_canvas.bbox("all")))
        # 鼠标滚轮横向滚动
        self.front_canvas.bind("<Enter>",
            lambda e: self._bind_wheel(self.front_canvas))
        self.front_canvas.bind("<Leave>",
            lambda e: self._unbind_wheel())
        self.front_thumbs = []

        # 背面
        back_card, self.back_subtitle_label = self._make_side_card(thumb_container, "背面页", "倒序合并 (翻转整叠)",
                                   C_BACK_BD, C_BACK_BG)
        back_card.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        self.back_wrapper = tk.Frame(back_card, bg=C_BACK_BG)
        self.back_wrapper.pack(fill="both", expand=True, padx=4, pady=4)

        self.back_canvas = tk.Canvas(self.back_wrapper, bg=C_BACK_BG,
                                      highlightthickness=0, bd=0, height=340)
        back_scroll = ttk.Scrollbar(self.back_wrapper, orient="horizontal",
                                     command=self.back_canvas.xview)
        self.back_canvas.configure(xscrollcommand=back_scroll.set)
        self.back_canvas.pack(side="top", fill="both", expand=True)
        back_scroll.pack(side="bottom", fill="x")
        self.back_inner = tk.Frame(self.back_canvas, bg=C_BACK_BG)
        self.back_canvas_window = self.back_canvas.create_window(
            (0, 0), window=self.back_inner, anchor="nw")
        self.back_canvas.bind("<Configure>",
            lambda e: self.back_canvas.itemconfig(
                self.back_canvas_window, height=e.height))
        self.back_inner.bind("<Configure>",
            lambda e: self.back_canvas.configure(
                scrollregion=self.back_canvas.bbox("all")))
        self.back_canvas.bind("<Enter>",
            lambda e: self._bind_wheel(self.back_canvas))
        self.back_canvas.bind("<Leave>",
            lambda e: self._unbind_wheel())
        self.back_thumbs = []

        # 进度条
        self.progress = ttk.Progressbar(main, mode="indeterminate")

        # 状态栏
        status_frame = tk.Frame(main, bg=C_CARD, bd=0, highlightthickness=1,
                                highlightbackground=C_BORDER, highlightcolor=C_BORDER)
        status_frame.pack(fill="x")
        self.status_var = tk.StringVar(value="就绪 — 请放置文档后点击「扫描正面」")
        self.status_label = tk.Label(status_frame, textvariable=self.status_var,
                                     font=("", 9), bg=C_CARD, fg=C_TEXT_SEC,
                                     anchor="w", padx=12, pady=6)
        self.status_label.pack(fill="x")

    def _make_card(self, parent):
        return tk.Frame(parent, bg=C_CARD, bd=0, highlightthickness=1,
                        highlightbackground=C_BORDER, highlightcolor=C_BORDER)

    def _make_side_card(self, parent, title, subtitle, border_color, bg_color):
        card = tk.Frame(parent, bg=C_CARD, bd=0, highlightthickness=2,
                        highlightbackground=border_color, highlightcolor=border_color)
        header = tk.Frame(card, bg=border_color)
        header.pack(fill="x")
        tk.Label(header, text=f"  {title}", font=("", 10, "bold"),
                 bg=border_color, fg="white", pady=4).pack(side="left", padx=4)
        sub_label = tk.Label(header, text=f"{subtitle}  ", font=("", 8),
                 bg=border_color, fg="#e0e7ff")
        sub_label.pack(side="right", padx=4)
        return card, sub_label

    def _set_status(self, text, color=None):
        self.status_var.set(text)
        self.status_label.config(fg=color or C_TEXT_SEC)

    def _add_tooltip(self, widget, text):
        """给任意 tk 控件加 hover 提示 (鼠标悬停 0.6s 后显示, 移走自动消失)"""
        tip = {"win": None, "after_id": None, "text": text, "widget": widget}
        def _on_enter(_e=None):
            if tip["after_id"]:
                widget.after_cancel(tip["after_id"])
            tip["after_id"] = widget.after(600, _show)
        def _on_leave(_e=None):
            if tip["after_id"]:
                widget.after_cancel(tip["after_id"])
                tip["after_id"] = None
            if tip["win"]:
                tip["win"].destroy(); tip["win"] = None
        def _show():
            if not widget.winfo_exists():
                return
            x = widget.winfo_rootx() + 10
            y = widget.winfo_rooty() + widget.winfo_height() + 4
            tw = tw_ = tk.Toplevel(widget)
            tw.wm_overrideredirect(True)
            tw.wm_geometry(f"+{x}+{y}")
            tk.Label(tw, text=tip["text"], bg="#fef9c3", fg="#713f12",
                     font=("", 9), relief="solid", bd=1, padx=8, pady=3,
                     justify="left").pack()
            tip["win"] = tw
        widget.bind("<Enter>", _on_enter)
        widget.bind("<Leave>", _on_leave)

    def _refresh_scanners(self):
        self._set_status("正在检测扫描仪...")
        self.root.update()
        try:
            result = subprocess.run(["scanimage", "-L"], capture_output=True, text=True, timeout=45)
            scanners = []
            output = result.stdout + result.stderr
            for line in output.split("\n"):
                bt = line.find("`")
                if bt < 0:
                    continue
                sq = line.find("'", bt + 1)
                if sq < 0:
                    continue
                device = line[bt+1:sq]
                if not device:
                    continue
                rest = line[sq+1:].strip()
                if rest.lower().startswith("is a "):
                    desc = rest[6:].strip()
                else:
                    desc = rest
                scanners.append((device, f"{device} - {desc}"))
            self.scanners = scanners
            self.scanner_combo["values"] = [s[1] for s in scanners]
            if scanners:
                self.scanner_var.set(scanners[0][1])
                self._set_status(f"检测到 {len(scanners)} 个扫描仪: {scanners[0][0]}", C_SUCCESS)
            else:
                self.scanner_var.set("")
                self._set_status("SANE 未检测到扫描仪，点击「eSCL」搜索，或在手动设备栏填入: lenovo3:net1;dev0", C_WARN)
        except FileNotFoundError:
            self._set_status("未安装 scanimage，请运行: sudo apt install sane-utils", C_DANGER)
        except subprocess.TimeoutExpired:
            self._set_status("检测超时，请在「手动设备」栏填入: lenovo3:net1;dev0", C_WARN)
        except Exception as e:
            self._set_status(f"检测失败: {e}", C_DANGER)

    def _discover_escl(self):
        self._set_status("正在搜索网络扫描仪 (eSCL)...")
        self.root.update()
        self.progress.pack(fill="x", pady=(4, 0))
        self.progress.start()

        def do_discover():
            found = []
            try:
                result = subprocess.run(
                    ["avahi-browse", "-r", "-t", "_uscan._tcp"],
                    capture_output=True, text=True, timeout=10
                )
                lines = result.stdout.split("\n")
                ip = None
                port = 80
                for line in lines:
                    if "=" in line and "address" in line.lower():
                        parts = line.split("=")
                        if len(parts) >= 2:
                            ip = parts[1].strip().split("[")[0].strip()
                    if "port" in line.lower() and "=" in line:
                        parts = line.split("=")
                        if len(parts) >= 2:
                            try:
                                port = int(parts[1].strip().split()[0])
                            except:
                                pass
                if ip:
                    device = f"escl:http://{ip}:{port}"
                    found.append((device, f"eSCL 网络扫描仪 ({ip}:{port})"))
            except:
                pass

            if not found:
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    s.connect(("8.8.8.8", 80))
                    my_ip = s.getsockname()[0]
                    s.close()
                    subnet = ".".join(my_ip.split(".")[:3])
                    self.root.after(0, lambda: self._set_status(f"正在扫描 {subnet}.1-254 ..."))
                    for i in range(1, 255):
                        ip = f"{subnet}.{i}"
                        for port in [80, 8080, 9100]:
                            try:
                                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                                sock.settimeout(0.3)
                                result = sock.connect_ex((ip, port))
                                sock.close()
                                if result == 0 and port in [80, 8080]:
                                    device = f"escl:http://{ip}:{port}"
                                    try:
                                        r = urlopen(f"http://{ip}:{port}/eSCL/ScannerStatus", timeout=1)
                                        if r.status == 200:
                                            found.append((device, f"eSCL 网络扫描仪 ({ip}:{port})"))
                                            break
                                    except:
                                        found.append((device, f"网络设备 ({ip}:{port})"))
                                        break
                            except:
                                pass
                except:
                    pass
            self.root.after(0, lambda: self._on_escl_discovered(found))

        thread = threading.Thread(target=do_discover, daemon=True)
        thread.start()

    def _on_escl_discovered(self, found):
        self.progress.stop()
        self.progress.pack_forget()
        if found:
            existing = set(d for d, _ in self.scanners)
            for device, desc in found:
                if device not in existing:
                    self.scanners.append((device, desc))
                    existing.add(device)
            self.scanner_combo["values"] = [s[1] for s in self.scanners]
            if self.scanners:
                self.scanner_var.set(self.scanners[-1][1])
            self._set_status(f"共检测到 {len(self.scanners)} 个扫描仪", C_SUCCESS)
        else:
            self._set_status("未找到 eSCL 扫描仪。请在「手动设备」栏填入: lenovo3:net1;dev0", C_WARN)

    def _use_manual_device(self):
        """确认使用手动输入的设备名"""
        device = self.manual_device_var.get().strip()
        if not device:
            messagebox.showwarning("提示", "请先在输入框中填写设备名\n\n示例: lenovo3:net1;dev0")
            return
        self._save_settings()
        # 添加到扫描仪列表
        existing = set(d for d, _ in self.scanners)
        if device not in existing:
            self.scanners.append((device, f"{device} (手动)"))
            existing.add(device)
            self.scanner_combo["values"] = [s[1] for s in self.scanners]
        # 选中
        for d, desc in self.scanners:
            if d == device:
                self.scanner_var.set(desc)
                break
        self._set_status(f"已切换到设备: {device}", C_SUCCESS)

    def _get_scanner_device(self):
        manual = self.manual_device_var.get().strip()
        if manual:
            return manual
        selected = self.scanner_var.get()
        for device, desc in self.scanners:
            if desc == selected:
                return device
        return None

    def _scan_page(self, side):
        if self.scanning:
            return
        self._save_settings()
        device = self._get_scanner_device()
        if not device:
            messagebox.showwarning("提示",
                "请先选择扫描仪或在「手动设备」栏填写设备名\n\n"
                "示例:\n"
                "  lenovo3:net1;dev0\n"
                "  escl:http://192.168.0.169:80")
            return

        self.scanning = True
        self._stop_scan = False
        self.scan_front_btn.config(state="disabled")
        self.scan_back_btn.config(state="disabled")

        # 判断是否 ADF 模式, 显示停止按钮
        source_name = self.source_var.get()
        source_val = None
        for name, val in SCAN_SOURCES:
            if name == source_name:
                source_val = val
                break
        if source_val and "ADF" in source_val.upper():
            self.stop_btn.pack(side="left", padx=4)

        side_text = "正面" if side == "front" else "背面"
        self._set_status(f"正在扫描{side_text}... 请稍候", C_PRIMARY)
        self.progress.pack(fill="x", pady=(4, 0))
        self.progress.start()

        def do_scan():
            try:
                paper = self.paper_var.get()
                paper_dims = PAPER_SIZES.get(paper)
                source_name = self.source_var.get()
                source_val = None
                for name, val in SCAN_SOURCES:
                    if name == source_name:
                        source_val = val
                        break

                # 探测设备实际支持的 mode 名称 — 避免 Color/24bit Color/RGB 等不一致问题
                mode_val = self.color_var.get()
                mode_map = {
                    "Color": ["--mode", "Color"],
                    "Gray": ["--mode", "Gray"],
                    "Lineart": ["--mode", "Lineart"],
                }
                # 通用 mode 名称映射
                mode_aliases = {
                    "Color": ["Color", "24bit Color", "RGB", "color"],
                    "Gray": ["Gray", "8bit Gray", "Grayscale", "gray"],
                    "Lineart": ["Lineart", "Black & White", "Black and White", "Monochrome", "lineart"],
                }
                # 先探测设备支持哪些 mode
                detected_modes = []
                try:
                    cap_result = subprocess.run(
                        ["scanimage", "-d", device, "--help"],
                        capture_output=True, text=True, timeout=10
                    )
                    help_text = (cap_result.stdout + cap_result.stderr).lower()
                    # 在 --mode 参数的选项列表中找可用值
                    for line in help_text.split("\n"):
                        if "--mode" in line and "[" in line:
                            matches = re.findall(r"'([^']+)'", line)
                            detected_modes = [m for m in matches]
                            break
                except Exception:
                    pass

                # 根据探测结果选最佳 mode 参数
                full_mode = None
                if detected_modes:
                    for alias in mode_aliases.get(mode_val, [mode_val]):
                        if alias in detected_modes:
                            full_mode = ["--mode", alias]
                            break
                if not full_mode:
                    full_mode = mode_map.get(mode_val, ["--mode", mode_val])

                # ── option_sets 构造 (所有组都带 --resolution, 除非标了"保底") ──
                res_str = self.res_var.get()
                option_sets = []

                # 组 1: 完整参数 (resolution + mode + source + -x/-y)
                full = ["--resolution", res_str] + full_mode
                if source_val:
                    full.extend(["--source", source_val])
                if paper_dims:
                    w, h = paper_dims
                    full.extend(["-x", str(w), "-y", str(h)])
                option_sets.append(("完整(res+mode+src+xy)", full))

                # 组 2: 无 mode (让 scanimage 自己选 mode)
                no_mode = ["--resolution", res_str]
                if source_val:
                    no_mode.extend(["--source", source_val])
                if paper_dims:
                    no_mode.extend(["-x", str(w), "-y", str(h)])
                option_sets.append(("无mode(res+src+xy)", no_mode))

                # 组 3: 无 source (用默认 source)
                no_src = ["--resolution", res_str] + full_mode
                if paper_dims:
                    no_src.extend(["-x", str(w), "-y", str(h)])
                option_sets.append(("无src(res+mode+xy)", no_src))

                # 组 4: 只有 resolution + -x/-y (source/mode 全丢)
                no_mode_src = ["--resolution", res_str]
                if paper_dims:
                    no_mode_src.extend(["-x", str(w), "-y", str(h)])
                option_sets.append(("最简(res+xy)", no_mode_src))

                # ── 以下是不带 resolution 的保底组 (仅当前面全部失败才用) ──
                # 保底 A: 所有参数除 resolution
                fallback_a = [] + full_mode
                if source_val:
                    fallback_a.extend(["--source", source_val])
                if paper_dims:
                    fallback_a.extend(["-x", str(w), "-y", str(h)])
                option_sets.append(("保底(无res)", fallback_a))

                # 保底 B: 只 -x/-y
                fallback_b = []
                if paper_dims:
                    fallback_b.extend(["-x", str(w), "-y", str(h)])
                option_sets.append(("保底(仅xy)", fallback_b))

                # 保底 C: 完全空 (设备默认所有)
                option_sets.append(("保底(全默认)", []))

                is_adf = source_val and "ADF" in source_val.upper()
                used_label = ""
                last_error = ""
                page_count = 0
                max_pages = 200

                if is_adf:
                    # ── ADF 多页批量扫描 (优先用 --batch 模式) ──
                    tmpdir = tempfile.mkdtemp(prefix="docscan_")
                    batch_pattern = os.path.join(tmpdir, "page_%04d.pnm")

                    self.root.after(0, lambda: self._set_status(
                        f"正在批量扫描{side_text}... (ADF进稿器, --batch模式)", C_PRIMARY))

                    batch_ok = False
                    for label, opts in option_sets:
                        if self._stop_scan:
                            break
                        # 清理旧文件
                        for old in glob.glob(os.path.join(tmpdir, "page_*.pnm")):
                            try:
                                os.unlink(old)
                            except:
                                pass
                        cmd = ["scanimage", "-d", device, "--format", "pnm",
                               "--batch=" + batch_pattern, "--batch-count=200"] + opts
                        try:
                            result = subprocess.run(cmd, capture_output=True, timeout=600)
                            page_files = sorted(glob.glob(os.path.join(tmpdir, "page_*.pnm")))
                            if page_files:
                                used_label = label
                                batch_ok = True
                                break
                            last_error = result.stderr.decode("utf-8", errors="replace").strip()
                            stderr_lower = last_error.lower()
                            if any(k in stderr_lower for k in ["failed", "invalid", "unknown", "not support"]):
                                continue
                            else:
                                break
                        except subprocess.TimeoutExpired:
                            last_error = "批量扫描超时(600秒)"
                            continue

                    if batch_ok:
                        # ── 读取 --batch 生成的文件 ──
                        page_files = sorted(glob.glob(os.path.join(tmpdir, "page_*.pnm")))
                        for pf in page_files:
                            if self._stop_scan:
                                break
                            try:
                                img = Image.open(pf)
                                img = self._resize_to_target_dpi(img)
                                scan_dpi = int(self.res_var.get())
                                img.info['dpi'] = (scan_dpi, scan_dpi)
                                # 不跳过空白页，全部保留，用户可在预览中手动删除
                                if side == "front":
                                    self.front_pages.append(img)
                                else:
                                    self.back_pages.append(img)
                                page_count += 1
                                self.root.after(0, lambda: self._refresh_thumbnails(side))
                                self.root.after(0, lambda n=page_count: self._set_status(
                                    f"已扫描{side_text} {n} 页...", C_PRIMARY))
                            except Exception:
                                continue
                            finally:
                                try:
                                    os.unlink(pf)
                                except:
                                    pass
                    else:
                        # ── 回退: 循环扫描 + 长延迟 ──
                        self.root.after(0, lambda: self._set_status(
                            f"正在循环扫描{side_text}... (ADF进稿器, 回退模式)", C_PRIMARY))

                        while page_count < max_pages and not self._stop_scan:
                            self.root.after(0, lambda n=page_count+1: self._set_status(
                                f"正在扫描{side_text}第 {n} 页... (ADF进稿器)", C_PRIMARY))

                            result = None
                            for label, opts in option_sets:
                                if self._stop_scan:
                                    break
                                cmd = ["scanimage", "-d", device, "--format", "pnm"] + opts
                                try:
                                    result = subprocess.run(cmd, capture_output=True, timeout=180)
                                    if result.returncode == 0 and result.stdout:
                                        if not used_label:
                                            used_label = label
                                        break
                                    last_error = result.stderr.decode("utf-8", errors="replace").strip()
                                    stderr_lower = last_error.lower()
                                    if any(k in stderr_lower for k in [
                                        "no document", "feeder", "no paper",
                                        "empty", "out of"
                                    ]):
                                        result = None
                                        break
                                    if any(k in stderr_lower for k in ["failed", "invalid", "unknown"]):
                                        continue
                                    else:
                                        break
                                except subprocess.TimeoutExpired:
                                    last_error = "扫描超时(180秒)"
                                    continue

                            if self._stop_scan:
                                break
                            if not result or result.returncode != 0 or not result.stdout:
                                break

                            img = Image.open(io.BytesIO(result.stdout))
                            img = self._resize_to_target_dpi(img)
                            scan_dpi = int(self.res_var.get())
                            img.info['dpi'] = (scan_dpi, scan_dpi)
                            # 不跳过空白页，全部保留，用户可在预览中手动删除
                            if side == "front":
                                self.front_pages.append(img)
                            else:
                                self.back_pages.append(img)
                            page_count += 1
                            self.root.after(0, lambda: self._refresh_thumbnails(side))
                            self.root.after(0, lambda n=page_count: self._set_status(
                                f"已扫描{side_text} {n} 页, 继续扫描...", C_PRIMARY))
                            # 等 3 秒让进稿器送纸
                            time.sleep(3)

                    try:
                        os.rmdir(tmpdir)
                    except:
                        pass

                    if page_count == 0:
                        raise Exception(
                            f"扫描失败: {last_error}" if last_error
                            else "ADF为空，请放入文档后重试")

                    total = len(self.front_pages) + len(self.back_pages)
                    self.root.after(0, lambda: self._set_status(
                        f"扫描完成 [{used_label}] — 正面 {len(self.front_pages)} 页, "
                        f"背面 {len(self.back_pages)} 页, 共 {total} 页", C_SUCCESS))

                else:
                    # ── 平板单页扫描 ──
                    result = None
                    scan_dpi = int(self.res_var.get())
                    target_px_w = int(paper_dims[0] / 25.4 * scan_dpi) if paper_dims else 0
                    target_px_h = int(paper_dims[1] / 25.4 * scan_dpi) if paper_dims else 0
                    dpi_verified = False

                    for label, opts in option_sets:
                        cmd = ["scanimage", "-d", device, "--format", "pnm"] + opts
                        self.root.after(0, lambda l=label: self._set_status(
                            f"正在扫描{side_text}... [{l}] (可能需要10-60秒)", C_PRIMARY))
                        try:
                            result = subprocess.run(cmd, capture_output=True, timeout=180)
                            if result.returncode == 0 and result.stdout:
                                # ── DPI 验证: 用输出图像像素尺寸反推 ──
                                try:
                                    _chk_img = Image.open(io.BytesIO(result.stdout))
                                    _w, _h = _chk_img.size
                                    # 图像像素尺寸 / 纸张mm × 25.4 = 反推 DPI
                                    if paper_dims:
                                        est_dpi_x = _w / paper_dims[0] * 25.4
                                        est_dpi_y = _h / paper_dims[1] * 25.4
                                        est_dpi = (est_dpi_x + est_dpi_y) / 2
                                        print(f"[DocScanner] [{label}] 输出 {_w}x{_h} → 反推 DPI ≈ {est_dpi:.0f} (目标 {scan_dpi})")
                                        # 如果反推 DPI 比目标低 15% 以上, 说明 resolution 没生效 → 继续试下一组
                                        if est_dpi < scan_dpi * 0.85:
                                            print(f"[DocScanner] [{label}] DPI 不对, 跳过继续试下一组")
                                            last_error = f"DPI 验证失败: 实际 {est_dpi:.0f}, 目标 {scan_dpi}"
                                            result = None
                                            continue
                                except Exception as _ve:
                                    print(f"[DocScanner] DPI 验证异常: {_ve}")

                                used_label = label
                                dpi_verified = True
                                break
                            last_error = result.stderr.decode("utf-8", errors="replace").strip()
                            # 只要还有输出或 error, 都继续试下一组 — 不要轻易 break
                            if result.returncode != 0:
                                continue
                            if not result.stdout:
                                continue
                        except subprocess.TimeoutExpired:
                            last_error = "扫描超时(180秒)"
                            continue

                    if not result or result.returncode != 0 or not result.stdout:
                        raise Exception(
                            f"扫描失败: {last_error}" if last_error else "扫描失败: 未知错误")

                    img = Image.open(io.BytesIO(result.stdout))

                    # 强制缩放到目标 DPI 尺寸，避免扫描仪输出过高分辨率导致 PDF 巨大
                    img = self._resize_to_target_dpi(img)

                    # DPI 元数据直接用用户选择的目标值
                    img.info['dpi'] = (scan_dpi, scan_dpi)
                    actual_dpi_note = scan_dpi

                    if side == "front":
                        self.front_pages.append(img)
                    else:
                        self.back_pages.append(img)

                    self.root.after(0, lambda: self._refresh_thumbnails(side))
                    total = len(self.front_pages) + len(self.back_pages)
                    self.root.after(0, lambda: self._set_status(
                        f"扫描完成 [{used_label}] — 正面 {len(self.front_pages)} 页, "
                        f"背面 {len(self.back_pages)} 页, 共 {total} 页", C_SUCCESS))

            except subprocess.TimeoutExpired:
                self.root.after(0, lambda: messagebox.showerror("超时", "扫描超时(180秒)，请重试"))
                self.root.after(0, lambda: self._set_status("扫描超时", C_DANGER))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("扫描错误", str(e)))
                self.root.after(0, lambda: self._set_status(f"扫描失败: {e}", C_DANGER))
            finally:
                self.root.after(0, self._scan_done)

        thread = threading.Thread(target=do_scan, daemon=True)
        thread.start()

    def _stop_scanning(self):
        """用户点击停止扫描"""
        self._stop_scan = True
        self._set_status("正在停止扫描...", C_DANGER)

    def _scan_done(self):
        self.scanning = False
        self._stop_scan = False
        self.scan_front_btn.config(state="normal")
        self.scan_back_btn.config(state="normal")
        self.stop_btn.pack_forget()
        self.progress.stop()
        self.progress.pack_forget()

    def _resize_to_target_dpi(self, img):
        """
        把扫描得到的图缩放到「纸张尺寸 × 用户选择DPI」的目标像素。
        扫描仪经常输出比目标更高的实际分辨率，直接存原图会导致预览和PDF都巨大。
        """
        try:
            paper = self.paper_var.get() if hasattr(self, "paper_var") else "A4"
            paper_mm = PAPER_SIZES.get(paper, PAPER_SIZES["A4"])
            dpi = int(self.res_var.get()) if hasattr(self, "res_var") else 300

            # 目标像素 (mm / 25.4 * dpi)
            target_w = int(paper_mm[0] / 25.4 * dpi)
            target_h = int(paper_mm[1] / 25.4 * dpi)

            # 方向对齐：如果图像方向和纸张方向不一致，交换目标宽高
            img_ratio = img.width / max(img.height, 1)
            paper_ratio = paper_mm[0] / paper_mm[1]
            if (img_ratio > 1) != (paper_ratio > 1):
                target_w, target_h = target_h, target_w

            tol = 0.05
            dw = abs(img.width - target_w) / max(target_w, 1)
            dh = abs(img.height - target_h) / max(target_h, 1)
            if max(dw, dh) > tol:
                try:
                    _filter = getattr(Image, "Resampling", None)
                    _filter = _filter.LANCZOS if _filter else Image.LANCZOS
                except Exception:
                    _filter = Image.BICUBIC
                img = img.resize((target_w, target_h), _filter)
        except Exception as _e:
            print(f"[DocScanner] 缩放失败，使用原图: {_e}")
        return img

    def _is_blank_image(self, img):
        """检测图片是否为空白页 (ADF空了之后可能返回空白图)"""
        try:
            # 缩小图片加速检测
            small = img.copy()
            small.thumbnail((100, 140), LANCZOS)
            # 转灰度
            gray = small.convert("L")
            # 统计像素值
            pixels = list(gray.getdata())
            total = len(pixels)
            white = sum(1 for p in pixels if p > 240)
            # 98% 以上白色 = 空白页
            return (white / total) > 0.98
        except Exception:
            return False

    def _bind_wheel(self, canvas):
        """绑定鼠标滚轮横向滚动"""
        self._wheel_canvas = canvas
        canvas.bind_all("<Button-4>", self._on_wheel)
        canvas.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self):
        """解绑鼠标滚轮"""
        if hasattr(self, '_wheel_canvas'):
            self._wheel_canvas.unbind_all("<Button-4>")
            self._wheel_canvas.unbind_all("<Button-5>")
            del self._wheel_canvas

    def _on_wheel(self, event):
        """鼠标滚轮 → 横向滚动"""
        if hasattr(self, '_wheel_canvas'):
            if event.num == 4:
                self._wheel_canvas.xview_scroll(-3, "units")
            elif event.num == 5:
                self._wheel_canvas.xview_scroll(3, "units")

    def _is_blank_image(self, img):
        """检测图片是否为空白页（超过98%白色像素）"""
        try:
            gray = img.convert("L")
            small = gray.resize((100, 140))
            pixels = list(small.getdata())
            white_count = sum(1 for p in pixels if p > 240)
            return white_count / len(pixels) > 0.98
        except:
            return False

    def _refresh_thumbnails(self, side):
        """刷新缩略图 — 清空容器所有子控件后重建, 最可靠方式"""
        if side == "front":
            container = self.front_inner
            pages = self.front_pages
            bg = C_FRONT_BG
            bd_color = C_FRONT_BD
            side_text = "正面"
            side_color = C_PRIMARY
        else:
            container = self.back_inner
            pages = self.back_pages
            bg = C_BACK_BG
            bd_color = C_BACK_BD
            side_text = "背面"
            side_color = C_BACK_BD

        # 1. 清空容器内所有子控件 (包括旧的空状态标签和缩略图)
        for child in container.winfo_children():
            child.destroy()

        # 2. 没有页面 → 显示空状态
        if not pages:
            empty = tk.Label(container,
                             text="暂无扫描\n\n点击「扫描%s」开始\n或「导入图片」加载已有文件" % side_text,
                             font=("", 11), bg=bg, fg=C_PLACEHOLDER,
                             justify="center", width=40, height=15)
            empty.pack(pady=60)
            return

        # 3. 有页面 → 逐个创建缩略图
        for i, img in enumerate(pages):
            if side == "front":
                page_num = (i + 1) * 2 - 1
            else:
                total_back = len(pages)
                if self.back_order_var.get() == "倒序":
                    page_num = (total_back - i) * 2
                else:
                    page_num = (i + 1) * 2

            # 缩略图卡片
            card = tk.Frame(container, bg=C_CARD, bd=0,
                            highlightthickness=2,
                            highlightbackground=bd_color,
                            highlightcolor=bd_color)
            card.pack(side="left", padx=5, pady=5)

            # 页码
            tk.Label(card, text=f"第 {page_num} 页", font=("", 9, "bold"),
                     bg=C_CARD, fg=C_TEXT).pack(pady=(4, 2))

            # 缩略图图片 — 四级降级确保显示
            thumb = img.copy()
            thumb.thumbnail((130, 180), LANCZOS)
            img_shown = False
            # 方式0: ImageTk.PhotoImage (PIL 原生, 质量最好)
            if HAS_IMAGETK:
                try:
                    photo = ImageTk.PhotoImage(thumb)
                    img_label = tk.Label(card, image=photo, bg=C_CARD)
                    img_label.image = photo
                    img_label.pack(pady=2)
                    img_shown = True
                except Exception:
                    pass
            # 方式1: base64 PNG data (最自包含)
            if not img_shown:
                try:
                    buf = io.BytesIO()
                    thumb.convert("RGB").save(buf, format="PNG")
                    b64 = base64.b64encode(buf.getvalue())
                    photo = tk.PhotoImage(data=b64, format="png")
                    img_label = tk.Label(card, image=photo, bg=C_CARD,
                                          width=130, height=180)
                    img_label.image = photo
                    img_label.pack(pady=2)
                    img_shown = True
                except Exception as e1:
                    pass
            # 方式2: GIF 文件 (Tk 原生支持)
            if not img_shown:
                try:
                    thumb_p = thumb.convert("P", palette=Image.ADAPTIVE, colors=256)
                    fd, tmp = tempfile.mkstemp(suffix=".gif")
                    thumb_p.save(tmp, "GIF")
                    os.close(fd)
                    photo = tk.PhotoImage(file=tmp)
                    os.unlink(tmp)
                    img_label = tk.Label(card, image=photo, bg=C_CARD,
                                          width=130, height=180)
                    img_label.image = photo
                    img_label.pack(pady=2)
                    img_shown = True
                except Exception as e2:
                    pass
            # 方式3: 都失败 → 显示错误
            if not img_shown:
                tk.Label(card, text="[图片无法显示]",
                         bg=C_CARD, fg="red", font=("", 9),
                         width=18, height=8).pack(pady=2)
            # 调试: 图片尺寸
            tk.Label(card, text=f"{img.size[0]}x{img.size[1]} {img.mode}",
                     font=("", 7), bg=C_CARD, fg=C_TEXT_SEC).pack()

            # 正面/背面标签
            tk.Label(card, text=side_text, font=("", 8),
                     bg=C_CARD, fg=side_color).pack()

            # 旋转/工具/删除 按钮 (汉字版, 撤回放主界面上方)
            btn_frame = tk.Frame(card, bg=C_CARD)
            btn_frame.pack(pady=2)
            ttk.Button(btn_frame, text="旋转", width=5,
                       command=lambda idx=i, s=side: self._rotate_page(idx, s),
                       style="Small.TButton"
                       ).pack(side="left", padx=1)
            ttk.Button(btn_frame, text="工具", width=5,
                       command=lambda idx=i, s=side: self._open_tools_panel(idx, s),
                       style="Small.TButton"
                       ).pack(side="left", padx=1)
            ttk.Button(btn_frame, text="删除", width=5,
                       style="Danger.TButton",
                       command=lambda idx=i, s=side: self._delete_page(idx, s)
                       ).pack(side="left", padx=1)

        # 刷新完缩略图后把滚动条归位到左侧, 避免还停在之前的滚动位置
        canvas = self.front_canvas if side == "front" else self.back_canvas
        canvas.update_idletasks()
        canvas.xview_moveto(0)

    def _view_image(self, img):
        """用系统默认图片查看器打开原图"""
        try:
            fd, tmp = tempfile.mkstemp(suffix=".png")
            img.save(tmp, "PNG")
            os.close(fd)
            subprocess.Popen(["xdg-open", tmp])
            self._set_status(f"已打开原图 {img.size[0]}x{img.size[1]}")
        except Exception as e:
            messagebox.showerror("错误", f"无法打开图片: {e}")

    def _rotate_page(self, index, side):
        # 先 push 进 undo 栈
        self._push_undo(side, index)
        if side == "front":
            self.front_pages[index] = self.front_pages[index].rotate(-90, expand=True)
            self._refresh_thumbnails("front")
        else:
            self.back_pages[index] = self.back_pages[index].rotate(-90, expand=True)
            self._refresh_thumbnails("back")
        self._set_status(f"已旋转第 {index + 1} 页")

    def _push_undo(self, side, index):
        """操作前把当前状态 push 进 undo 栈"""
        if not hasattr(self, "_undo_stacks"):
            self._undo_stacks = {"front": {}, "back": {}}
        pages = self.front_pages if side == "front" else self.back_pages
        stack = self._undo_stacks[side].setdefault(index, [])
        # 限制栈深度 20, 避免内存爆
        if len(stack) >= 20:
            stack.pop(0)
        stack.append(pages[index].copy() if hasattr(pages[index], 'copy') else pages[index])

    def _undo_page(self, index, side):
        """撤回上一步操作"""
        if not hasattr(self, "_undo_stacks"):
            self._undo_stacks = {"front": {}, "back": {}}
        stack = self._undo_stacks.get(side, {}).get(index, [])
        if not stack:
            messagebox.showinfo("提示", "这页还没有可撤回的操作")
            return
        pages = self.front_pages if side == "front" else self.back_pages
        pages[index] = stack.pop()
        if side == "front":
            self._refresh_thumbnails("front")
        else:
            self._refresh_thumbnails("back")
        self._set_status(f"已撤回第 {index + 1} 页的上一步操作")

    def _open_tools_panel(self, index, side):
        """图像工具面板: 内部维护独立 undo 栈, 撤回只影响本面板操作"""
        pages = self.front_pages if side == "front" else self.back_pages
        orig_img = pages[index]

        # ── 面板自己的 undo 栈 (独立于主界面页面栈) ──
        tool_history = [orig_img.copy()]  # 所有破坏性操作都 push 这里
        tool_idx = [0]  # 当前位置, 用列表包装以便闭包修改

        # 滑块只做"live 叠加", 不 push undo; 破坏性操作才 push

        win = tk.Toplevel(self.root)
        win.title(f"图像工具 — 第 {index + 1} 页")
        win.geometry("780x640")
        win.minsize(740, 600)
        win.configure(bg=C_BG)
        win.transient(self.root)

        # 左侧: 实时预览 + 缩放按钮条 (3:2 比例 — 左 3 右 2)
        left = tk.Frame(win, bg=C_CARD, width=420, height=580)
        left.pack(side="left", padx=14, pady=14)
        left.pack_propagate(False)

        tk.Label(left, text="预览", font=("", 9), bg=C_CARD,
                 fg=C_TEXT_SEC).pack(anchor="w", padx=4, pady=(2, 0))

        preview_canvas = tk.Canvas(left, bg="#0f172a", highlightthickness=0)
        preview_canvas.pack(fill="both", expand=True, padx=6, pady=4)

        # 底部缩放控制条
        zoom_bar = tk.Frame(left, bg=C_CARD)
        zoom_bar.pack(fill="x", padx=6, pady=(0, 4))
        _zoom_pct = [0]          # 0 = "适应窗口" 模式; 正数 = 百分比 (20~600)
        _fit_mode = [True]       # 是否在 fit 模式 (窗口 resize 时自动重新 fit)
        _photo_ref = [None]

        _zoom_lbl = tk.Label(zoom_bar, text="适应", font=("", 9, "bold"),
                             bg=C_CARD, fg=C_PRIMARY, width=5)
        _zoom_lbl.pack(side="right")

        def _zkbd(txt, cmd):
            return tk.Button(zoom_bar, text=txt, command=cmd,
                             bg=C_CARD, relief="solid", bd=1, cursor="hand2",
                             font=("", 9), padx=4, pady=1)

        def _redraw_preview():
            cur = _apply_sliders(_base_img())
            cw, ch = cur.size
            W = preview_canvas.winfo_width()
            H = preview_canvas.winfo_height()
            if W < 20 or H < 20:
                win.after(50, _redraw_preview); return

            # fit 模式 or 图像太大 (超过 canvas 两倍) → 自动按比例充满画布
            if _fit_mode[0] or cw > W * 2 or ch > H * 2:
                fit = min(W / cw, H / ch) * 0.95  # 95% 充满, 留极小边距
                nw = max(1, int(cw * fit))
                nh = max(1, int(ch * fit))
                _zoom_pct[0] = max(5, int(fit * 100))
                _fit_mode[0] = True
            else:
                s = _zoom_pct[0] / 100
                nw = max(1, int(cw * s))
                nh = max(1, int(ch * s))
                _fit_mode[0] = False

            thumb = cur.resize((nw, nh), LANCZOS)
            if HAS_IMAGETK:
                photo = ImageTk.PhotoImage(thumb)
            else:
                buf = io.BytesIO()
                thumb.convert("RGB").save(buf, format="PNG")
                photo = tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
            _photo_ref[0] = photo
            preview_canvas.delete("all")
            preview_canvas.create_image(W // 2, H // 2, image=photo)
            if _fit_mode[0]:
                _zoom_lbl.config(text=f"适应 {_zoom_pct[0]}%")
            else:
                _zoom_lbl.config(text=f"{_zoom_pct[0]}%")

        def _set_zoom(v):
            """设置缩放百分比. v=0 表示 fit 模式."""
            if v == 0:
                _fit_mode[0] = True
            else:
                _zoom_pct[0] = max(5, min(600, v))
                _fit_mode[0] = False
            _redraw_preview()

        _zkbd("100%", lambda: _set_zoom(100)).pack(side="right", padx=(2, 0))
        _zkbd("适应", lambda: _set_zoom(0) or None).pack(side="right", padx=(2, 0))
        _zkbd("+", lambda: _set_zoom(_zoom_pct[0] + 15)).pack(side="right", padx=(2, 0))
        _zkbd("−", lambda: _set_zoom(_zoom_pct[0] - 15)).pack(side="right")
        tk.Label(zoom_bar, text="缩放:", font=("", 8),
                 bg=C_CARD, fg=C_TEXT_SEC).pack(side="left")

        preview_canvas.bind("<Configure>", lambda e: _redraw_preview())
        preview_canvas.bind("<Enter>", lambda e: preview_canvas.focus_set())
        preview_canvas.bind("<MouseWheel>",
                            lambda e: _set_zoom(_zoom_pct[0] + (15 if e.delta > 0 else -15)))
        preview_canvas.bind("<Button-4>", lambda e: _set_zoom(_zoom_pct[0] + 15))
        preview_canvas.bind("<Button-5>", lambda e: _set_zoom(_zoom_pct[0] - 15))

        # ── 滑块状态 ──
        brightness_var = tk.DoubleVar(value=1.0)
        contrast_var   = tk.DoubleVar(value=1.0)
        sat_var        = tk.DoubleVar(value=1.0)

        def _base_img():
            """当前 undo 栈顶部的基础图 (不含滑块调节)"""
            return tool_history[tool_idx[0]]

        def _apply_sliders(base):
            """把滑块调节烧到 base 图上, 返回新图 (不 push undo)"""
            tmp = base.copy()
            if brightness_var.get() != 1.0:
                tmp = ImageEnhance.Brightness(tmp).enhance(brightness_var.get())
            if contrast_var.get() != 1.0:
                tmp = ImageEnhance.Contrast(tmp).enhance(contrast_var.get())
            if sat_var.get() != 1.0:
                tmp = ImageEnhance.Color(tmp).enhance(sat_var.get())
            return tmp

        def _live_preview(*_args):
            """滑块变化时实时预览"""
            _redraw_preview()

        def _push_destructive(new_img):
            """破坏性操作后, 先把当前滑块调节烧进去, push 栈, 滑块重置"""
            baked = _apply_sliders(new_img)  # 把滑块调节也"固化"
            tool_history.append(baked.copy())
            tool_idx[0] = len(tool_history) - 1
            # 滑块重置
            brightness_var.set(1.0); contrast_var.set(1.0); sat_var.set(1.0)
            _live_preview()

        # ── 右侧: 控制面板 (scrollable, 分三段) ──
        right = tk.Frame(win, bg=C_CARD)
        right.pack(side="right", padx=14, pady=14, fill="y", expand=True)

        # ── 图像调节段 ──
        tk.Label(right, text="图像调节", font=("", 11, "bold"),
                 bg=C_CARD, fg=C_PRIMARY).pack(anchor="w", pady=(0, 4))

        def _make_slider(parent, label, var, lo, hi):
            row = tk.Frame(parent, bg=C_CARD)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=label, font=("", 9), bg=C_CARD, fg=C_TEXT_SEC,
                     width=6, anchor="w").pack(side="left")
            v_lbl = tk.Label(row, text="1.00", font=("", 8),
                             bg=C_CARD, fg=C_TEXT_SEC, width=4)
            def _on_change(_v, _v_lbl=v_lbl):
                _v_lbl.config(text=f"{float(var.get()):.2f}")
                _live_preview()
            ttk.Scale(row, from_=lo, to=hi, variable=var, orient="horizontal",
                      command=_on_change).pack(side="left", fill="x", expand=True, padx=4)
            v_lbl.pack(side="left")

        _make_slider(right, "亮度", brightness_var, 0.5, 2.0)
        _make_slider(right, "对比度", contrast_var, 0.5, 2.0)
        _make_slider(right, "饱和度", sat_var, 0.0, 2.0)

        def _reset_sliders():
            brightness_var.set(1.0); contrast_var.set(1.0); sat_var.set(1.0)

        ttk.Button(right, text="↺ 重置滑块", command=_reset_sliders
                   ).pack(anchor="w", pady=(4, 0))

        # ── 旋转 / 翻转 ──
        tk.Label(right, text="旋转翻转", font=("", 11, "bold"),
                 bg=C_CARD, fg=C_PRIMARY).pack(anchor="w", pady=(14, 4))

        rot_frame = tk.Frame(right, bg=C_CARD)
        rot_frame.pack(fill="x")

        def _btn(parent, text, cmd, color=None):
            b = ttk.Button(parent, text=text, command=cmd)
            return b

        def _rot(angle):
            """PIL rotate(正角度)=逆时针; 顺时针用负数"""
            _push_destructive(_base_img().rotate(angle, expand=True))

        def _flip(axis):
            mode = Image.FLIP_LEFT_RIGHT if axis == "h" else Image.FLIP_TOP_BOTTOM
            _push_destructive(_base_img().transpose(mode))

        ttk.Button(rot_frame, text="↻ 顺时针 90°", command=lambda: _rot(-90)
                   ).pack(side="left", fill="x", expand=True, padx=(0, 2))
        ttk.Button(rot_frame, text="↺ 逆时针 90°", command=lambda: _rot(90)
                   ).pack(side="left", fill="x", expand=True, padx=2)

        rot_frame2 = tk.Frame(right, bg=C_CARD)
        rot_frame2.pack(fill="x", pady=(2, 0))
        ttk.Button(rot_frame2, text="⇋ 水平翻转", command=lambda: _flip("h")
                   ).pack(side="left", fill="x", expand=True, padx=(0, 2))
        ttk.Button(rot_frame2, text="⇵ 垂直翻转", command=lambda: _flip("v")
                   ).pack(side="left", fill="x", expand=True, padx=2)

        # ── 扫描优化 ──
        tk.Label(right, text="扫描优化", font=("", 11, "bold"),
                 bg=C_CARD, fg=C_PRIMARY).pack(anchor="w", pady=(14, 4))

        scan_frame = tk.Frame(right, bg=C_CARD)
        scan_frame.pack(fill="x")

        def _autocontrast():
            """直方图自动拉伸, 扫描件去灰雾"""
            from PIL import ImageOps
            _push_destructive(ImageOps.autocontrast(_base_img(), cutoff=1))

        def _binarize():
            """黑白二值化, 扫描件必用"""
            gray = _base_img().convert("L")
            # 简单阈值 128; Otsu 太复杂, 给用户一个默认好用的
            _push_destructive(gray.point(lambda p: 255 if p > 128 else 0, "L").convert("RGB"))

        def _denoise_light():
            """轻微去噪 (中值滤波 3x3), 扫描件斑点"""
            from PIL import ImageFilter
            _push_destructive(_base_img().filter(ImageFilter.MedianFilter(3)))

        ttk.Button(scan_frame, text="⚡ 自动增强", command=_autocontrast
                   ).pack(side="left", padx=(0, 2))
        ttk.Button(scan_frame, text="◐ 黑白二值", command=_binarize
                   ).pack(side="left", padx=2)
        ttk.Button(scan_frame, text="☁ 轻微去噪", command=_denoise_light
                   ).pack(side="left", padx=2)

        # ── 智能裁边 ──
        tk.Label(right, text="裁边 & 识别", font=("", 11, "bold"),
                 bg=C_CARD, fg=C_PRIMARY).pack(anchor="w", pady=(14, 4))

        def _crop_white_black_borders():
            gray = _base_img().convert("L")
            w, h = gray.size
            px = gray.load()
            top = 0
            while top < h - 1 and all(25 <= px[x, top] <= 230 for x in range(0, w, max(1, w // 50))):
                top += 1
            bottom = h - 1
            while bottom > top and all(25 <= px[x, bottom] <= 230 for x in range(0, w, max(1, w // 50))):
                bottom -= 1
            left_c = 0
            while left_c < w - 1 and all(25 <= px[left_c, y] <= 230 for y in range(0, h, max(1, h // 50))):
                left_c += 1
            right_c = w - 1
            while right_c > left_c and all(25 <= px[right_c, y] <= 230 for y in range(0, h, max(1, h // 50))):
                right_c -= 1
            top = max(0, top - 2); bottom = min(h - 1, bottom + 2)
            left_c = max(0, left_c - 2); right_c = min(w - 1, right_c + 2)
            if bottom - top < 50 or right_c - left_c < 50:
                messagebox.showinfo("提示", "没检测到可裁的黑/白边")
                return
            _push_destructive(_base_img().crop((left_c, top, right_c + 1, bottom + 1)))

        action_frame = tk.Frame(right, bg=C_CARD)
        action_frame.pack(fill="x")

        ttk.Button(action_frame, text="✂ 一键裁边", command=_crop_white_black_borders
                   ).pack(side="left", padx=(0, 2))

        def _run_ocr_thread():
            if shutil.which("tesseract") is None:
                self.root.after(0, lambda: messagebox.showinfo("OCR",
                    "系统未安装 tesseract-ocr\n\n请先:\nsudo apt install tesseract-ocr tesseract-ocr-chi-sim"))
                return
            self.root.after(0, lambda: self._set_status("OCR 识别中, 请稍候...", C_WARN))
            try:
                fd, tmp = tempfile.mkstemp(suffix=".png")
                os.close(fd)
                # OCR 用的是当前面板预览的图 (含滑块调节和破坏性操作)
                current = _apply_sliders(_base_img())
                current.save(tmp, "PNG")
                result = subprocess.run(["tesseract", tmp, "stdout", "-l", "chi_sim+eng"],
                                        capture_output=True, text=True, timeout=120)
                os.unlink(tmp)
                text = result.stdout.strip() or "(未识别到文字)"
                self.root.after(0, lambda: self._show_ocr_result(text, index))
            except subprocess.TimeoutExpired:
                self.root.after(0, lambda: messagebox.showerror("OCR", "识别超时"))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("OCR 错误", str(e)))

        ttk.Button(action_frame, text="🔍 OCR 识别",
                   command=lambda: threading.Thread(target=_run_ocr_thread, daemon=True).start()
                   ).pack(side="left", padx=2)

        # ── 撤回 (面板内部的!) ──
        tk.Label(right, text="历史", font=("", 11, "bold"),
                 bg=C_CARD, fg=C_PRIMARY).pack(anchor="w", pady=(14, 4))

        undo_row = tk.Frame(right, bg=C_CARD)
        undo_row.pack(fill="x")

        def _undo_tool():
            if tool_idx[0] > 0:
                tool_idx[0] -= 1
                brightness_var.set(1.0); contrast_var.set(1.0); sat_var.set(1.0)
                _live_preview()
            else:
                messagebox.showinfo("提示", "已经是最初状态了, 没东西可撤回")

        def _redo_tool():
            if tool_idx[0] < len(tool_history) - 1:
                tool_idx[0] += 1
                brightness_var.set(1.0); contrast_var.set(1.0); sat_var.set(1.0)
                _live_preview()
            else:
                messagebox.showinfo("提示", "已经是最新状态了")

        ttk.Button(undo_row, text="↶ 撤回", command=_undo_tool).pack(side="left", padx=(0, 2))
        ttk.Button(undo_row, text="↷ 重做", command=_redo_tool).pack(side="left", padx=2)

        # ── 底部: 应用 / 取消 ──
        bottom = tk.Frame(right, bg=C_CARD)
        bottom.pack(side="bottom", pady=(20, 0), fill="x")

        def _apply_changes():
            nonlocal orig_img
            # 先把当前滑块调节烧到顶部 undo 图上
            final = _apply_sliders(_base_img())
            changed = (final.size != orig_img.size) or (list(final.getdata()) != list(orig_img.getdata()))
            # 为了快速判断"有没有变化": 先裁边/旋转这类会改 size, 直接当 changed
            changed = changed or (len(tool_history) > 1) or brightness_var.get() != 1.0 or contrast_var.get() != 1.0 or sat_var.get() != 1.0
            if changed:
                self._push_undo(side, index)
                pages[index] = final
                orig_img = final
            self._refresh_thumbnails(side)
            win.destroy()
            self._set_status(f"第 {index + 1} 页工具面板已应用" if changed else f"第 {index + 1} 页已关闭 (无变化)")

        ttk.Button(bottom, text="✓ 应用", style="Primary.TButton",
                   command=_apply_changes, width=10).pack(side="left", padx=4)
        ttk.Button(bottom, text="取消",
                   command=win.destroy, width=8).pack(side="left", padx=4)

        win.after(80, _redraw_preview)

    def _show_ocr_result(self, text, page_index):
        """可复制的 OCR 结果窗口 — 手动绑定 Ctrl+A"""
        win = tk.Toplevel(self.root)
        win.title(f"OCR — 第 {page_index + 1} 页")
        win.geometry("540x440")
        win.configure(bg=C_BG)
        win.transient(self.root)

        top = tk.Frame(win, bg=C_CARD)
        top.pack(fill="x", padx=12, pady=(12, 4))
        tk.Label(top, text=f"识别到 {len(text)} 字符 — Ctrl+A 全选 / Ctrl+C 复制",
                 font=("", 9), bg=C_CARD, fg=C_TEXT_SEC).pack(side="left")

        txt = tk.Text(win, font=("Monospace", 10), wrap="word",
                      bg="#ffffff", fg=C_TEXT, relief="solid", bd=1,
                      padx=12, pady=8, undo=True, maxundo=50)
        txt.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        txt.insert("1.0", text)
        txt.config(state="normal")

        # 手动绑定 Ctrl+A — 麒麟中文环境下 <<SelectAll>> 事件可能不通
        def _select_all_cb(*_e):
            txt.tag_remove("sel", "1.0", "end")
            txt.tag_add("sel", "1.0", "end")
            txt.mark_set("insert", "1.0")
            txt.see("insert")
            return "break"  # 阻止默认行为 (有些 Tk 版本 Ctrl+A 会取消 sel)
        txt.bind("<Control-a>", _select_all_cb)
        txt.bind("<Control-A>", _select_all_cb)

        def _copy_all():
            txt.focus_set()
            txt.event_generate("<<Copy>>")
            self._set_status("OCR 文字已复制")

        def _copy_selection():
            txt.focus_set()
            try:
                txt.event_generate("<<Copy>>")
                self._set_status("选中内容已复制")
            except Exception:
                pass

        def _deselect():
            txt.tag_remove("sel", "1.0", "end")

        btns = tk.Frame(win, bg=C_CARD)
        btns.pack(fill="x", padx=12, pady=(0, 12))
        ttk.Button(btns, text="复制全部", command=_copy_all).pack(side="right", padx=4)
        ttk.Button(btns, text="取消选中", command=_deselect).pack(side="right", padx=4)
        ttk.Button(btns, text="关闭", command=win.destroy).pack(side="right", padx=4)

        # 延迟自动全选 + 聚焦, 让用户进来就能 Ctrl+C
        win.after(200, lambda: (_select_all_cb(), txt.focus_set(), win.grab_set() if False else None))

        self._set_status(f"OCR 识别完成, 识别到 {len(text)} 字符")

    def _delete_page(self, index, side):
        # 先 push 进 undo 栈 (标记这是删除操作, 撤回时要插回去)
        self._push_undo(side, index, op_type="delete")
        if side == "front":
            del self.front_pages[index]
            self._refresh_thumbnails("front")
        else:
            del self.back_pages[index]
            self._refresh_thumbnails("back")
        total = len(self.front_pages) + len(self.back_pages)
        self._set_status(f"已删除 — 正面 {len(self.front_pages)} 页, 背面 {len(self.back_pages)} 页, 共 {total} 页", C_WARN)

    def _push_undo(self, side, index, op_type="modify"):
        """操作前把当前状态 push 进 undo 栈, 同时清空 redo 栈"""
        # 新操作 = 清空 redo
        for s in ("front", "back"):
            if hasattr(self, f"_delete_redos_{s}"):
                delattr(self, f"_delete_redos_{s}")
        if hasattr(self, "_redo_stacks"):
            self._redo_stacks = {"front": {}, "back": {}}

        if not hasattr(self, "_undo_stacks"):
            self._undo_stacks = {"front": {}, "back": {}}
        pages = self.front_pages if side == "front" else self.back_pages
        if op_type == "delete":
            deleted = pages[index]
            entry = {"type": "delete", "index": index, "page": deleted}
            stack = getattr(self, f"_delete_undos_{side}", [])
            if len(stack) >= 20: stack.pop(0)
            stack.append(entry)
            setattr(self, f"_delete_undos_{side}", stack)
        else:
            stack = self._undo_stacks[side].setdefault(index, [])
            if len(stack) >= 20: stack.pop(0)
            entry = {"type": "modify", "page": pages[index].copy() if hasattr(pages[index], 'copy') else pages[index]}
            stack.append(entry)

    def _undo_page(self, index, side):
        """撤回上一步 — 同时 push 到 redo 栈"""
        if not hasattr(self, "_redo_stacks"):
            self._redo_stacks = {"front": {}, "back": {}}

        delete_stack = getattr(self, f"_delete_undos_{side}", [])
        if delete_stack:
            entry = delete_stack.pop()
            pages = self.front_pages if side == "front" else self.back_pages
            pages.insert(entry["index"], entry["page"])
            setattr(self, f"_delete_undos_{side}", delete_stack)
            # push redo
            redo_del = getattr(self, f"_delete_redos_{side}", [])
            redo_del.append({"index": entry["index"], "page": entry["page"]})
            setattr(self, f"_delete_redos_{side}", redo_del)
            self._refresh_thumbnails(side)
            self._set_status(f"已恢复第 {entry['index'] + 1} 页")
            return

        if not hasattr(self, "_undo_stacks"):
            self._undo_stacks = {"front": {}, "back": {}}
        stack = self._undo_stacks.get(side, {}).get(index, [])
        if not stack:
            messagebox.showinfo("提示", "这页还没有可撤回的操作")
            return
        entry = stack.pop()
        pages = self.front_pages if side == "front" else self.back_pages
        # push redo
        redo_stack = self._redo_stacks[side].setdefault(index, [])
        redo_stack.append({"page": pages[index].copy() if hasattr(pages[index], 'copy') else pages[index]})
        pages[index] = entry["page"]
        self._refresh_thumbnails(side)
        self._set_status(f"已撤回第 {index + 1} 页的上一步操作")

    def _redo_page(self, index, side):
        """恢复 (redo)"""
        if not hasattr(self, "_redo_stacks"):
            self._redo_stacks = {"front": {}, "back": {}}

        # delete redo (撤回删除 → redo = 重新删)
        redo_del = getattr(self, f"_delete_redos_{side}", [])
        if redo_del:
            entry = redo_del.pop()
            pages = self.front_pages if side == "front" else self.back_pages
            if entry["index"] < len(pages):
                pages.pop(entry["index"])
            setattr(self, f"_delete_redos_{side}", redo_del)
            self._refresh_thumbnails(side)
            self._set_status(f"已重新删除第 {entry['index'] + 1} 页 (恢复)")
            return

        stack = self._redo_stacks.get(side, {}).get(index, [])
        if not stack:
            messagebox.showinfo("提示", "没有可恢复的操作")
            return
        entry = stack.pop()
        pages = self.front_pages if side == "front" else self.back_pages
        pages[index] = entry["page"]
        self._refresh_thumbnails(side)
        self._set_status(f"已恢复第 {index + 1} 页的修改")

    def _undo_last_action(self):
        """全局撤回"""
        for side in ("front", "back"):
            delete_stack = getattr(self, f"_delete_undos_{side}", [])
            if delete_stack:
                self._undo_page(delete_stack[-1]["index"], side)
                return

        for side in ("front", "back"):
            for idx, stack in sorted(self._undo_stacks.get(side, {}).items()):
                if stack:
                    self._undo_page(idx, side)
                    return

        self._set_status("没有可撤回的操作", C_WARN)

    def _redo_last_action(self):
        """全局恢复"""
        for side in ("front", "back"):
            redo_del = getattr(self, f"_delete_redos_{side}", [])
            if redo_del:
                self._redo_page(redo_del[-1]["index"], side)
                return

        for side in ("front", "back"):
            for idx, stack in sorted(self._redo_stacks.get(side, {}).items()):
                if stack:
                    self._redo_page(idx, side)
                    return

        self._set_status("没有可恢复的操作", C_WARN)

    def _get_merged_pages(self):
        pages = []
        backs = list(self.back_pages)
        if self.back_order_var.get() == "倒序":
            backs.reverse()
        for i in range(max(len(self.front_pages), len(backs))):
            if i < len(self.front_pages):
                pages.append(self.front_pages[i])
            if i < len(backs):
                pages.append(backs[i])
        return pages

    def _on_back_order_changed(self):
        """背面页序切换时更新副标题和缩略图页码"""
        order = self.back_order_var.get()
        if order == "倒序":
            self.back_subtitle_label.config(text="倒序合并 (翻转整叠)  ")
        else:
            self.back_subtitle_label.config(text="正序合并 (逐张翻页)  ")
        self._refresh_thumbnails("back")

    def _enhance_scan_image(self, img):
        """图像后处理: 色彩平衡 / 对比度 / 亮度 / 降噪"""
        try:
            # 1. 轻微降噪 — 抑制扫描噪点
            img = img.filter(ImageFilter.MedianFilter(size=3))
            # 2. 对比度增强 — 让文字更清晰
            enhancer = ImageEnhance.Contrast(img)
            img = enhancer.enhance(1.15)
            # 3. 亮度微调 — 让纸更白
            enhancer = ImageEnhance.Brightness(img)
            img = enhancer.enhance(1.03)
            # 4. 锐化 — 补偿扫描模糊
            img = img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=3))
        except Exception:
            pass
        return img

    def _get_pdf_compress_params(self):
        """把 pdf_compress_var 选的档位解析成 (quality, scale)"""
        name = self.pdf_compress_var.get() if hasattr(self, "pdf_compress_var") else "标准"
        for n, q, s, _d in COMPRESS_PRESETS:
            if n == name:
                return q, s
        return 65, 1.0

    def _get_img_compress_params(self):
        """把 img_compress_var 选的档位解析成 (quality, scale)"""
        name = self.img_compress_var.get() if hasattr(self, "img_compress_var") else "标准"
        for n, q, s, _d in IMG_PRESETS:
            if n == name:
                return q, s
        return 65, 1.0

    # 兼容旧调用
    def _get_compress_params(self):
        return self._get_pdf_compress_params()

    def _get_pdf_compress_level_name(self):
        return self.pdf_compress_var.get() if hasattr(self, "pdf_compress_var") else "标准"

    def _get_img_compress_level_name(self):
        return self.img_compress_var.get() if hasattr(self, "img_compress_var") else "标准"

    def _get_compress_level_name(self):
        return self._get_pdf_compress_level_name()

    def _apply_compress_scale(self, img, scale):
        """按压缩档位的 scale 再缩小图像 (仅当 scale < 1.0 时生效)"""
        if scale >= 0.999:
            return img
        try:
            new_w = max(1, int(img.width * scale))
            new_h = max(1, int(img.height * scale))
            _filter = getattr(Image, "Resampling", None)
            _filter = _filter.LANCZOS if _filter else Image.LANCZOS
            return img.resize((new_w, new_h), _filter)
        except Exception:
            return img

    def _save_pdf(self):
        pages = self._get_merged_pages()
        if not pages:
            messagebox.showwarning("提示", "没有扫描的页面，请先扫描")
            return
        default_name = f"scan_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        dialog = SaveDialog(self.root, len(pages), default_name)
        self.root.wait_window(dialog)
        if not dialog.result:
            return
        filepath, fmt = dialog.result
        try:
            pdf_note = ""
            quality, scale = self._get_pdf_compress_params()   # PDF 档位
            self._set_status(f"正在保存 {fmt} ({len(pages)} 页, PDF={self._get_pdf_compress_level_name()})...", C_PRIMARY)
            self.root.update()
            if fmt == "PDF":
                paper = self.paper_var.get()
                # 任何一页是横版 (宽 > 高), 整份 PDF 页面方向就换过来
                page_w_pt, page_h_pt = PDF_PAGE_SIZES_PT.get(paper, PDF_PAGE_SIZES_PT["A4"])
                _has_landscape = any(p.size[0] > p.size[1] for p in pages)
                if _has_landscape:
                    page_w_pt, page_h_pt = max(page_w_pt, page_h_pt), min(page_w_pt, page_h_pt)

                # quality=None 表示"无损档" → 强制走 raw pixmap + FlateDecode
                _force_raw_pixmap = (quality is None)

                if HAS_PYMUPDF:
                    try:
                        try:
                            _vtuple = tuple(int(x) for x in str(fitz.version[0]).split('.')[:2])
                        except Exception:
                            _vtuple = (1, 16)

                        if _force_raw_pixmap:
                            # 无损档: 不管 fitz 版本都必须走 raw pixmap (纯 FlateDecode)
                            print(f"[DocScanner] 无损档, 强制 raw_pixmap + FlateDecode (fitz {_vtuple})")
                            self._save_pdf_pymupdf(filepath, pages, page_w_pt, page_h_pt,
                                                   quality=None, scale=scale)
                        elif _vtuple >= (1, 18):
                            # 新版 fitz: raw pixmap + deflate=True (最优)
                            print(f"[DocScanner] 新版 fitz {_vtuple}, 走 raw_pixmap (q={quality}, scale={scale})")
                            self._save_pdf_pymupdf(filepath, pages, page_w_pt, page_h_pt, quality, scale)
                        else:
                            # 老版 fitz (麒麟 1.16): Pillow 生成 JPEG + img2pdf 合并
                            # (绕开 fitz 嵌图 API 的 libjpeg 版本 bug, 体积也最小)
                            print(f"[DocScanner] 老版 fitz {_vtuple}, 走 Pillow/img2pdf (q={quality}, scale={scale})")
                            self._save_pdf_pil_jpeg(filepath, pages, page_w_pt, page_h_pt, quality, scale)
                    except Exception as _pdf_err:
                        import traceback as _tb
                        print(f"[DocScanner] PyMuPDF 保存失败, 回退 PIL: {_pdf_err}")
                        _tb.print_exc()
                        self._write_pdf_log(_pdf_err, _tb.format_exc())
                        self._save_pdf_fallback(filepath, pages, page_w_pt, page_h_pt, quality, scale)
                        pdf_note = f" (PyMuPDF失败已回退: {_pdf_err})"
                else:
                    self._save_pdf_fallback(filepath, pages, page_w_pt, page_h_pt, quality, scale)

            elif fmt in ("PNG 图片", "JPEG 图片", "TIFF 图片", "BMP 图片"):
                # 图片保存: 弹小对话框让用户选质量 (不跟 PDF 档位绑死)
                img_q, img_scale = self._ask_image_save_params(fmt, quality, scale)
                if img_q is None and img_scale is None:
                    return  # 用户取消
                prefix = filepath
                for i, img in enumerate(pages):
                    img = self._apply_compress_scale(img, img_scale)
                    if fmt == "JPEG 图片":
                        if img.mode == "RGBA":
                            img = img.convert("RGB")
                        img.save(f"{prefix}_page_{i+1:03d}.jpg", "JPEG",
                                 quality=img_q, optimize=True, progressive=True)
                    elif fmt == "PNG 图片":
                        # 像素缩得小 (scale<0.9) 时转 palette 256色, 体积再减一半
                        if img_scale is not None and img_scale < 0.9 and img.mode in ("RGB", "RGBA"):
                            img = img.convert("P", palette=Image.ADAPTIVE, colors=256)
                        img.save(f"{prefix}_page_{i+1:03d}.png", "PNG", optimize=True)
                    elif fmt == "TIFF 图片":
                        img.save(f"{prefix}_page_{i+1:03d}.tif", "TIFF")
                    elif fmt == "BMP 图片":
                        img.save(f"{prefix}_page_{i+1:03d}.bmp", "BMP")
                saved_dir = Path(f"{prefix}_page_001.jpg").parent
                size_kb = sum(p.stat().st_size for p in saved_dir.glob(f"{Path(prefix).name}_page_*.jpg")) / 1024
                self._set_status(f"已保存 {len(pages)} 张图片到 {saved_dir}/", C_SUCCESS)
                messagebox.showinfo("成功", f"已保存 {len(pages)} 张图片到:\n{saved_dir}")
                return

            self._set_status(f"已保存: {filepath} ({len(pages)} 页){pdf_note}", C_SUCCESS)
            messagebox.showinfo("成功", f"已保存 {len(pages)} 页到:\n{filepath}{pdf_note}")
        except Exception as e:
            messagebox.showerror("保存失败", str(e))
            self._set_status(f"保存失败: {e}", C_DANGER)

    def _ask_image_save_params(self, fmt, default_q, default_scale):
        """图片保存时弹个小对话框让用户选质量 (不跟 PDF 档位绑死)"""
        dlg = tk.Toplevel(self.root)
        dlg.title("图片保存参数")
        dlg.configure(bg=C_BG)
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.resizable(False, False)

        result = {"q": None, "scale": None}

        frame = tk.Frame(dlg, bg=C_CARD, padx=20, pady=18)
        frame.pack(padx=12, pady=12)

        tk.Label(frame, text=f"保存 {fmt}", font=("", 11, "bold"),
                 bg=C_CARD, fg=C_PRIMARY).pack(anchor="w", pady=(0, 10))

        # 质量滑块 — 只对 JPEG 有意义, 其他格式隐藏
        is_jpeg = (fmt == "JPEG 图片")
        if is_jpeg:
            row1 = tk.Frame(frame, bg=C_CARD)
            row1.pack(fill="x", pady=4)
            tk.Label(row1, text="JPEG 质量", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC,
                     width=10, anchor="w").pack(side="left")
            q_var = tk.DoubleVar(value=default_q if default_q else 85)
            q_scale = ttk.Scale(row1, from_=30, to=100, variable=q_var, orient="horizontal")
            q_scale.pack(side="left", fill="x", expand=True, padx=4)
            q_val_label = tk.Label(row1, text=f"{int(q_var.get())}", font=("", 9),
                                    bg=C_CARD, fg=C_TEXT_SEC, width=4)
            q_val_label.pack(side="left")
            q_scale.configure(command=lambda v: q_val_label.config(text=f"{int(float(v))}"))
        else:
            q_var = tk.DoubleVar(value=85)  # 占位, 实际不用

        row2 = tk.Frame(frame, bg=C_CARD)
        row2.pack(fill="x", pady=4)
        tk.Label(row2, text="像素缩放", font=("", 9), bg=C_CARD, fg=C_TEXT_SEC,
                 width=10, anchor="w").pack(side="left")
        scale_var = tk.DoubleVar(value=default_scale if default_scale else 1.0)
        scale_scale = ttk.Scale(row2, from_=0.5, to=1.0, variable=scale_var, orient="horizontal")
        scale_scale.pack(side="left", fill="x", expand=True, padx=4)
        scale_val_label = tk.Label(row2, text=f"{scale_var.get():.2f}x", font=("", 9),
                                    bg=C_CARD, fg=C_TEXT_SEC, width=6)
        scale_val_label.pack(side="left")
        scale_scale.configure(command=lambda v: scale_val_label.config(text=f"{float(v):.2f}x"))

        hint_text = {
            "JPEG 图片": "JPEG 质量 80~90 = 画质好体积适中；60 以下体积骤降但可能糊。像素缩放 = 缩小后再存, 进一步减体积",
            "PNG 图片": "PNG 本身无损, 不看质量值; 像素缩放可缩到 0.85x 减体积",
            "TIFF 图片": "TIFF 默认无压缩, 像素缩放可减体积",
            "BMP 图片": "BMP 完全不压缩, 只能靠像素缩放减体积",
        }.get(fmt, "调好后点确定保存")
        tk.Label(frame, text=hint_text, font=("", 8), bg=C_CARD, fg=C_TEXT_SEC,
                 wraplength=340, justify="left").pack(anchor="w", pady=(8, 2))

        def _ok():
            result["q"] = int(q_var.get()) if is_jpeg else None  # None = 非 JPEG 不设 quality
            result["scale"] = round(scale_var.get(), 2)
            dlg.destroy()

        def _cancel():
            result["q"] = None
            result["scale"] = None  # 两个都是 None 才表示取消
            dlg.destroy()

        btn_row = tk.Frame(frame, bg=C_CARD)
        btn_row.pack(side="bottom", pady=(12, 0))
        ttk.Button(btn_row, text="✓ 确定", style="Primary.TButton",
                   command=_ok, width=10).pack(side="left", padx=4)
        ttk.Button(btn_row, text="取消",
                   command=_cancel, width=8).pack(side="left", padx=4)

        dlg.wait_window()
        return result["q"], result["scale"]

    def _write_pdf_log(self, err, tb_text):
        """把 PDF 保存异常写到用户主目录, 方便排查"""
        try:
            log_path = os.path.expanduser("~/docscanner_pdf_error.log")
            with open(log_path, "w", encoding="utf-8") as f:
                f.write(f"fitz version: {getattr(fitz, 'version', '?')}\n")
                f.write(f"error: {err}\n\n")
                f.write(tb_text)
        except Exception:
            pass

    def _save_pdf_pymupdf(self, filepath, pages, page_w_pt, page_h_pt, quality=85, scale=1.0):
        """
        用 PyMuPDF 生成正确 PDF, 兼容麒麟 fitz 1.16.11 (2020老版) ~ 最新版.

        ── 历史问题回顾 ────────────────────────────────────────────────────
        v3.7.0 新版 fitz (>=1.18) 用 JPEG filename 嵌入, PDF 体积小 (DCTDecode).
        v3.7.4 发现 fitz 1.16.11 的 insertImage 内部 JPEG 解析有 bug
               (filename/stream 两种方式都抛 KeyError: 'width'),
               改成一律用 raw pixmap 绕过解码器.
        ★ 但 raw pixmap 对彩色/照片页面体积巨大! (600DPI 彩色照片单页 1.5 MB+)
          因为 raw pixmap 走 FlateDecode, 对照片的随机像素压缩率很低.
          而 JPEG 走 DCTDecode, 对照片压缩效果好得多.

        ── 本版本策略 ──────────────────────────────────────────────────────
        1. **新版 fitz (>=1.18)**: 一律 raw pixmap + deflate=True
           ★ 实测比任何 JPEG/PNG filename 路径都好!
             (纯文字 29 KB vs JPEG 318 KB @ A4 300DPI;
              彩色照片 635 KB vs JPEG 657 KB;
              600DPI 差距更大: 105 KB vs 1333 KB 纯文字!)
           原因: fitz 对 filename 路径的 JPEG 文件 bytes 原封不动塞进
                 PDF, 再外层加 FlateDecode, 变成 DCTDecode+FlateDecode 双重过滤;
                 而 raw pixmap 直接 FlateDecode RGB 原始数据, 更高效.

        2. **老版 fitz (1.16~1.17, 麒麟自带 1.16.11)**:
           - JPEG filename/stream 路径有 KeyError: 'width' bug (v3.7.4 发现)
           - 优先尝试 PNG filename (bug 只提 JPEG, PNG 走不同解码路径, 大概率 OK)
           - PNG 失败 → raw pixmap (v3.7.4 原有兜底方案)

        3. 所有 JPEG 统一 q=85 (视觉无损, 体积比原 q=95 小 25%),
           智能 subsampling (文字 4:2:0, 彩色 4:2:2).
        4. doc.save(deflate=True, garbage=4) 开启 deflate + 对象清理.
        """
        import io as _io
        import tempfile, os as _os

        # ── 版本判断 ──
        try:
            _vtuple = tuple(int(x) for x in str(fitz.version[0]).split('.')[:2])
        except Exception:
            _vtuple = (1, 16)
        _is_new_fitz = _vtuple >= (1, 18)

        dpi = float(self.res_var.get())
        doc = fitz.open()
        _page_meth = "new_page" if hasattr(doc, "new_page") else "newPage"

        # RGB 色彩空间: 1.16 用 fitz.Colorspace(fitz.CS_RGB)
        _cs = getattr(fitz, "csRGB", None)
        if _cs is None:
            _cs = fitz.Colorspace(getattr(fitz, "CS_RGB", 3))

        # ── 关键：按用户选择的 DPI + 纸张尺寸固定 PDF 内图像像素 ──
        # 扫描仪可能输出比目标 DPI 大很多的原图，若直接嵌入 PDF，
        # 文件里存的是原图像素，会导致 PDF 体积暴增（1 页 10MB+）。
        # 这里在嵌入前把图像缩放到目标像素尺寸，保证体积可控。
        _paper = getattr(self, "paper_var", None)
        _paper_mm = PAPER_SIZES.get(_paper.get() if _paper else "A4", PAPER_SIZES["A4"])
        _dpi = float(self.res_var.get())
        _target_w = int(_paper_mm[0] / 25.4 * _dpi)
        _target_h = int(_paper_mm[1] / 25.4 * _dpi)

        def _new_page():
            _fn = getattr(doc, _page_meth)
            _err = None
            for _call in (
                lambda: _fn(width=page_w_pt, height=page_h_pt),
                lambda: _fn(-1, page_w_pt, page_h_pt),
            ):
                try:
                    return _call()
                except Exception as _e:
                    _err = _e
            raise RuntimeError(f"新建 PDF 页面失败: {_err}")

        def _make_pixmap(w, h, raw):
            """构造 RGB Pixmap, 兼容两套构造签名"""
            try:
                return fitz.Pixmap(_cs, w, h, raw, False)
            except Exception:
                pix = fitz.Pixmap(_cs, w, h)
                pix.samples = raw
                return pix

        def _insert_via_file(page, img, fmt, ext, errs, quality=None, subsampling=None):
            """
            Pillow 编码到临时文件 → fitz insert_image(filename=...).
            fitz 内部直接把文件 bytes 塞进 PDF stream.
            """
            buf = _io.BytesIO()
            save_kwargs = {'format': fmt, 'optimize': True}
            if quality is not None:
                save_kwargs['quality'] = quality
            if subsampling is not None:
                save_kwargs['subsampling'] = subsampling
            try:
                img.save(buf, **save_kwargs)
            except Exception as _e:
                errs.append(f"Pillow编码({fmt}): {_e}")
                return False

            tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
            tmp.write(buf.getvalue()); tmp.close()
            buf.close()
            try:
                for mname in ("insertImage", "insert_image"):
                    if not hasattr(page, mname):
                        continue
                    ifn = getattr(page, mname)
                    for _call in (
                        lambda fn=ifn: fn(page.rect, filename=tmp.name),
                        lambda fn=ifn: fn(page.rect, tmp.name),
                    ):
                        try:
                            _call()
                            return True
                        except Exception as _e:
                            errs.append(f"{mname}({fmt}): {type(_e).__name__}: {_e}")
            finally:
                try: _os.unlink(tmp.name)
                except Exception:
                    pass
            return False

        def _insert_via_stream(page, img, fmt, errs, quality=None, subsampling=None):
            """
            Pillow 编码到内存 bytes → fitz insert_image(stream=...).
            老版 fitz 的 JPEG filename 路径有 libjpeg 版本 bug，
            stream 方式可能绕过文件读取/解析环节，直接嵌入 JPEG bytes。
            """
            buf = _io.BytesIO()
            save_kwargs = {'format': fmt, 'optimize': True}
            if quality is not None:
                save_kwargs['quality'] = quality
            if subsampling is not None:
                save_kwargs['subsampling'] = subsampling
            try:
                img.save(buf, **save_kwargs)
            except Exception as _e:
                errs.append(f"Pillow编码({fmt}): {_e}")
                return False

            data = buf.getvalue()
            buf.close()
            try:
                for mname in ("insertImage", "insert_image"):
                    if not hasattr(page, mname):
                        continue
                    ifn = getattr(page, mname)
                    for _call in (
                        lambda fn=ifn: fn(page.rect, stream=data),
                        lambda fn=ifn: fn(page.rect, stream=data, keep_proportion=True),
                    ):
                        try:
                            _call()
                            return True
                        except Exception as _e:
                            errs.append(f"{mname}(stream,{fmt}): {type(_e).__name__}: {_e}")
            finally:
                pass
            return False

        def _insert_raw_pixmap(page, img, errs):
            """
            raw pixmap 路径: 原始 RGB 像素 → fitz.Pixmap → insert_image(pixmap=...).
            新版 fitz 对其做 FlateDecode, 比任何 filename 路径都高效.
            老版 fitz 作为所有 filename 路径失败后的最后保底 (v3.7.4 原方案).
            """
            w, h = img.size
            raw = img.tobytes("raw", "RGB")
            pix = _make_pixmap(w, h, raw)
            for mname in ("insertImage", "insert_image"):
                if not hasattr(page, mname):
                    continue
                ifn = getattr(page, mname)
                try:
                    ifn(page.rect, pixmap=pix)
                    return True
                except Exception as _e:
                    errs.append(f"{mname}(pixmap): {_e}")
            return False

        for img in pages:
            if img.mode != "RGB":
                img = img.convert("RGB")

            # 强制缩放到目标 DPI 像素尺寸，避免扫描仪输出超高分辨率导致 PDF 巨大
            # 允许 5% 容差，避免不必要的重采样
            _tol = 0.05
            _dw = abs(img.width - _target_w) / max(_target_w, 1)
            _dh = abs(img.height - _target_h) / max(_target_h, 1)
            if max(_dw, _dh) > _tol:
                try:
                    _filter = getattr(Image, "Resampling", None)
                    _filter = _filter.LANCZOS if _filter else Image.LANCZOS
                except Exception:
                    _filter = Image.BICUBIC
                img = img.resize((_target_w, _target_h), _filter)

            # 压缩档位: 再按 scale 缩小，进一步减体积
            img = self._apply_compress_scale(img, scale)

            if not img.info.get('dpi'):
                img.info['dpi'] = (dpi, dpi)

            page = _new_page()
            _ins_errs = []
            _ok = False

            if _is_new_fitz or quality is None:
                # ── 新版 fitz (>=1.18) 或 无损档 (quality=None): ──
                # 一律 raw pixmap + deflate=True (纯 FlateDecode)
                # 无损档时, 不管 fitz 版本都必须走 raw pixmap
                _ok = _insert_raw_pixmap(page, img, _ins_errs)
                if not _ok and quality is not None:
                    # 非无损时才回退 JPEG (无损档不能用 JPEG)
                    _ok = _insert_via_file(page, img, 'JPEG', '.jpg', _ins_errs,
                                           quality=quality, subsampling=1)
                    if not _ok:
                        _ok = _insert_via_file(page, img, 'PNG', '.png', _ins_errs)
            else:
                # ── 老版 fitz (1.16~1.17, 麒麟), 非无损档: ──
                # 3.7.9 原样: raw pixmap 最稳, 再试 stream JPEG, 再试 PNG filename
                _ok = _insert_raw_pixmap(page, img, _ins_errs)
                if not _ok:
                    _ok = _insert_via_stream(page, img, 'JPEG', _ins_errs,
                                             quality=quality, subsampling=1)
                if not _ok:
                    _ok = _insert_via_file(page, img, 'PNG', '.png', _ins_errs)
                if not _ok:
                    _ok = _insert_via_file(page, img, 'JPEG', '.jpg', _ins_errs,
                                           quality=quality, subsampling=1)

            if not _ok:
                raise RuntimeError("嵌入图像失败: " + " | ".join(_ins_errs))

        # garbage=4 清理未用 PDF 对象, deflate=True 压缩 PDF 内部流
        doc.save(filepath, deflate=True, garbage=4)
        doc.close()

    def _save_pdf_pil_jpeg(self, filepath, pages, page_w_pt, page_h_pt, quality=85, scale=1.0):
        """
        老版 fitz (1.16~1.17) 专用路径：
        优先用系统 img2pdf；没有则用 Pillow 生成 JPEG 压缩单页 PDF，再用 fitz 合并。
        绕过 fitz 老版 libjpeg 版本不兼容的 bug，获得 DCTDecode 小体积。
        """
        import tempfile as _tf
        import shutil as _shutil
        import subprocess as _sp

        dpi = float(self.res_var.get())
        tmpdir = _tf.mkdtemp(prefix="docscanner_pdf_")
        jpg_files = []
        try:
            # 1) 先把每页按 scale 缩小，再转成 JPEG
            for i, img in enumerate(pages):
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img = self._apply_compress_scale(img, scale)
                jpg_path = os.path.join(tmpdir, f"page_{i:04d}.jpg")
                img.save(jpg_path, "JPEG", quality=quality, optimize=True, dpi=(dpi, dpi))
                jpg_files.append(jpg_path)
                print(f"[DocScanner] 第{i+1}页 JPEG(q={quality},scale={scale}): {os.path.getsize(jpg_path)/1024:.1f} KB, 尺寸{img.size}")

            # 2) 优先尝试 img2pdf (效果最好)
            has_img2pdf = _sp.run(["which", "img2pdf"], capture_output=True).returncode == 0
            if has_img2pdf:
                print("[DocScanner] 使用 img2pdf 合并 JPEG 为 PDF")
                cmd = ["img2pdf", "--output", filepath] + jpg_files
                r = _sp.run(cmd, capture_output=True, text=True)
                if r.returncode == 0 and os.path.exists(filepath):
                    print(f"[DocScanner] img2pdf 成功: {os.path.getsize(filepath)/1024:.1f} KB")
                    return
                print(f"[DocScanner] img2pdf 失败: {r.stderr}")

            # 3) 回退: Pillow 生成单页 PDF + fitz 合并
            print("[DocScanner] 使用 Pillow 单页 PDF + fitz 合并")
            tmp_files = []
            for jpg_path in jpg_files:
                img = Image.open(jpg_path)
                tmp_path = os.path.join(tmpdir, f"page_{os.path.basename(jpg_path)[:-4]}.pdf")
                img.save(tmp_path, "PDF", resolution=dpi, quality=quality, optimize=True)
                tmp_files.append(tmp_path)
                print(f"[DocScanner] Pillow 单页 PDF: {os.path.getsize(tmp_path)/1024:.1f} KB")

            doc = fitz.open()
            for tmp_path in tmp_files:
                src = fitz.open(tmp_path)
                try:
                    _insert_fn = getattr(doc, "insert_pdf", None)
                    if _insert_fn is None:
                        _insert_fn = getattr(doc, "insertPDF", None)
                    if _insert_fn is None:
                        raise RuntimeError("fitz 没有 insert_pdf/insertPDF 方法")
                    _insert_fn(src)
                finally:
                    src.close()
            doc.save(filepath, deflate=True, garbage=4)
            doc.close()
            print(f"[DocScanner] 最终 PDF: {os.path.getsize(filepath)/1024:.1f} KB")
        finally:
            _shutil.rmtree(tmpdir, ignore_errors=True)

    def _save_pdf_fallback(self, filepath, pages, page_w_pt, page_h_pt, quality=85, scale=1.0):
        """PyMuPDF 不可用时的回退: PIL + 手动设置页面尺寸"""
        # PIL PDF save 不支持单页设置不同页面尺寸, 所以我们需要 hack
        # 策略: 把第一页保存为正确尺寸, 后续页通过 append_images 追加
        # 但 PIL 的 append_images 不支持 per-page size, 所以我们改为
        # 让图像尺寸按 DPI 缩放到目标页面像素尺寸后再保存

        dpi = float(self.res_var.get())
        target_px_w = int(page_w_pt / 72 * dpi)
        target_px_h = int(page_h_pt / 72 * dpi)

        rgb_pages = []
        for img in pages:
            if img.mode != "RGB":
                img = img.convert("RGB")
            # 如果图像尺寸和目标差距太大, 缩放到标准纸张 DPI 尺寸
            # 允许 5% 容差, 避免不必要的缩放损失质量
            if abs(img.width - target_px_w) / max(img.width, 1) > 0.05:
                img = img.resize((target_px_w, target_px_h), LANCZOS)
            img = self._apply_compress_scale(img, scale)
            img.info['dpi'] = (dpi, dpi)
            rgb_pages.append(img)

        # PIL PDF save: 用 resolution 参数告诉 PIL DPI, 这样它会正确计算页面尺寸
        # 但是 PIL 对多页 PDF 的 resolution 处理有 bug — 只对第一页生效
        # 所以我们单页保存, 多页则用另一种方式
        if len(rgb_pages) == 1:
            rgb_pages[0].save(filepath, "PDF", resolution=dpi, quality=quality, optimize=True)
        else:
            # 多页: 先保存第一页带 resolution, 然后追加 — 但 PIL 会让后续页尺寸可能不对
            # 更安全: 逐页生成 PDF, 然后用 pdfunite 合并 (如果可用)
            # 这里先尽力而为, 同时提示用户安装 pymupdf
            first = rgb_pages[0].copy()
            first.save(filepath, "PDF", save_all=True, append_images=rgb_pages[1:], resolution=dpi, quality=quality, optimize=True)
            self.root.after(0, lambda: self._set_status(
                f"PDF 已保存 (建议安装 python3-fitz 以获得正确页面尺寸)", C_WARN))

    def _save_images(self):
        """保存为多图文件, 支持自定义基名 + 格式, 复用 PDF 压缩档位"""
        pages = self._get_merged_pages()
        if not pages:
            messagebox.showwarning("提示", "没有扫描的页面")
            return

        # 默认名: scan_时间戳_第1页.png
        default_name = f"scan_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        # 弹出保存对话框, 用户输入基名 + 选择格式
        filetypes = [
            ("PNG 图片 (*.png)",  "*.png"),
            ("JPEG 图片 (*.jpg)", "*.jpg *.jpeg"),
            ("TIFF 图片 (*.tif)", "*.tif *.tiff"),
            ("BMP 图片 (*.bmp)",  "*.bmp"),
        ]
        default_ext = ".png"
        selected = filedialog.asksaveasfilename(
            title="保存图片 (输入基名, 每页自动加 _page_001 后缀)",
            initialdir=str(Path.home() / "桌面"),
            initialfile=f"{default_name}{default_ext}",
            defaultextension=default_ext,
            filetypes=filetypes,
        )
        if not selected:
            return

        # 解析基名 + 后缀
        base_path = Path(selected)
        base_stem = base_path.stem        # 用户输入的基名
        ext = base_path.suffix.lower() or ".png"
        if ext == ".jpeg":
            ext = ".jpg"

        # 根据扩展名确定 PIL 格式
        fmt_map = {".png": "PNG", ".jpg": "JPEG", ".tif": "TIFF", ".tiff": "TIFF", ".bmp": "BMP"}
        pil_fmt = fmt_map.get(ext, "PNG")

        # 取图片档位的 q/scale
        quality, scale = self._get_img_compress_params()

        try:
            # 用对话框同目录放所有图片
            out_dir = base_path.parent
            saved = []
            for i, img in enumerate(pages):
                filepath = out_dir / f"{base_stem}_page_{i+1:03d}{ext}"

                # JPEG 支持 q, 其他格式走 scale
                out_img = self._apply_compress_scale(img, scale)
                if pil_fmt == "JPEG":
                    out_img.convert("RGB").save(
                        filepath, pil_fmt, quality=quality, optimize=True, progressive=True
                    )
                else:
                    out_img.save(filepath, pil_fmt)

                saved.append(filepath)

            size_kb = sum(p.stat().st_size for p in saved) / 1024
            self._set_status(
                f"已保存 {len(pages)} 张{pil_fmt}图片到 {out_dir.name}/  (共 {size_kb:.0f} KB, 档位: {self._get_compress_level_name()})",
                C_SUCCESS,
            )
            # 只在多页时显示后缀说明, 单页直接给完整路径
            if len(saved) == 1:
                messagebox.showinfo("成功", f"已保存到:\n{saved[0]}")
            else:
                messagebox.showinfo(
                    "成功",
                    f"已保存 {len(pages)} 张图片到:\n{out_dir}\n\n"
                    f"命名规则: {base_stem}_page_001{ext} ... {base_stem}_page_{len(pages):03d}{ext}\n"
                    f"格式: {pil_fmt}{'  q=' + str(quality) if pil_fmt=='JPEG' else ''}  像素缩放: {int(scale*100)}%",
                )
        except Exception as e:
            messagebox.showerror("保存失败", str(e))
            self._set_status(f"保存失败: {e}", C_DANGER)

    def _import_images(self):
        files = filedialog.askopenfilenames(
            title="选择图片文件",
            filetypes=[("图片文件", "*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.pnm")],
            initialdir=str(Path.home() / "桌面"))
        if not files:
            return
        for f in files:
            try:
                img = Image.open(f)
                self.front_pages.append(img)
            except Exception as e:
                messagebox.showerror("导入失败", f"无法读取 {f}:\n{e}")
        self._refresh_thumbnails("front")
        total = len(self.front_pages) + len(self.back_pages)
        self._set_status(f"已导入 {len(files)} 张图片 — 共 {total} 页")

    def _clear_all(self):
        if not self.front_pages and not self.back_pages:
            return
        if messagebox.askyesno("确认", "确定要清空所有扫描的页面吗？"):
            self.front_pages.clear()
            self.back_pages.clear()
            self._refresh_thumbnails("front")
            self._refresh_thumbnails("back")
            self._set_status("已清空所有页面", C_WARN)

    def _show_help(self):
        help_text = """使用说明

1. 扫描仪检测
   - 点击「刷新」检测 SANE 扫描仪
   - 点击「eSCL」搜索网络扫描仪 (AirPrint)
   - 或在「手动设备」栏直接填写设备名:
     lenovo3:net1;dev0
     escl:http://192.168.0.169:80

2. 扫描来源
   - 自动: 不指定来源，用驱动默认值
   - ADF 输稿器: 自动进纸，适合多页文档
   - 平板: 手动放在玻璃上，一页一页扫

3. 手动双面扫描流程
   1) 扫描所有奇数页(1,3,5...) -> 扫描正面
   2) 翻转文档，扫描所有偶数页(2,4,6...) -> 扫描背面
   3) 点击「保存 PDF」自动交替合并

   背面页序说明:
   - 倒序(默认): 适合翻转整叠纸张
     先扫3张正面(1,3,5), 整叠翻转后扫背面
     背面出来的顺序是6,4,2, 程序自动倒序后合并
   - 正序: 适合逐张翻页
     每张纸先扫正面再翻面扫背面, 背面顺序与正面一致

4. 单面扫描
   只用「扫描正面」扫描所有页面，然后「保存 PDF」

5. ADF 批量扫描
   来源选「ADF 输稿器」放入多页文档，点「扫描正面」
   程序连续扫描全部页面（含空白页），扫完后可在预览中手动删除空白页

6. 快捷键
   F5: 扫描正面 | Ctrl+S: 保存 PDF | Ctrl+Q: 退出

7. 每页可单独旋转或删除

8. 自动适配
   程序会自动适配扫描仪支持的参数
   如果某个参数不被支持会自动去掉重试

9. PDF 输出
   已修复 PDF 页面尺寸 — 现在生成标准 A4/Letter 页面
   建议安装 python3-fitz (PyMuPDF) 获得最佳效果:
     sudo apt install python3-fitz
"""
        messagebox.showinfo("使用说明", help_text)

    def _show_about(self):
        messagebox.showinfo("关于",
            f"{APP_NAME}  v{VERSION}\n\n"
            "支持手动双面扫描、ADF批量扫描，输出 PDF\n"
            "支持 SANE / eSCL (AirPrint) 协议\n"
            "支持 1200/2400 DPI 高清扫描\n"
            "修复 PDF 页面尺寸，推荐安装 python3-fitz\n"
            "deb包: LoongArch64 | 脚本安装: 全架构通用\n\n"
            "作者: frozenzero123\n"
            "GitHub: https://github.com/frozenzero123/docscanner\n\n"
            "Python3 + tkinter + Pillow + SANE\n\n"
            "本软件由 Trae AI 指令辅助生成")


def main():
    root = tk.Tk()
    app = ScannerApp(root)
    root.protocol("WM_DELETE_WINDOW", lambda: (app._save_settings(), root.destroy()))
    root.mainloop()


if __name__ == "__main__":
    main()
