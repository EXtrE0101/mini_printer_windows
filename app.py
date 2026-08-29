"""
WalkPrint Studio - Standalone Desktop Application for Mini Bluetooth Thermal Printers.
Defaults to ESC/POS mode with automatic 6-line (144px) bottom tear-off cut space.
"""

import sys
import os
import json
import asyncio
import threading
import datetime
import subprocess
import ctypes
from typing import Optional, List, Dict, Any, Union

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk

# Local modules
from image_processor import (
    process_image,
    render_text_to_image,
    generate_qr_image,
    generate_calibration_strip,
    image_to_raw_bitmap_rows,
    PRINTER_WIDTH,
)
from printer_driver import PrinterDriver, DiscoveredPrinter

# Enable Windows High-DPI Awareness
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "printers_config.json")
ICON_FILE = os.path.join(BASE_DIR, "app_icon.ico")

# Modern Palette
BG_MAIN = "#F8FAFC"
BG_CARD = "#FFFFFF"
PRIMARY_COLOR = "#2563EB"
PRIMARY_HOVER = "#1D4ED8"
TEXT_MAIN = "#0F172A"
TEXT_MUTED = "#64748B"
BORDER_COLOR = "#E2E8F0"
ACCENT_GREEN = "#10B981"
ACCENT_RED = "#EF4444"
ACCENT_AMBER = "#F59E0B"


class AsyncBleWorker:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        self.driver = PrinterDriver()

    def _run_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def run_coro(self, coro, callback=None, err_callback=None):
        async def _wrapper():
            try:
                res = await coro
                if callback:
                    callback(res)
            except Exception as e:
                if err_callback:
                    err_callback(e)
                else:
                    print(f"Async error: {e}")

        asyncio.run_coroutine_threadsafe(_wrapper(), self.loop)


class WalkPrintApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("WalkPrint Studio - Bluetooth Thermal Printer (ESC/POS)")
        self.geometry("1180x820")
        self.minsize(1040, 720)
        self.configure(bg=BG_MAIN)

        if os.path.exists(ICON_FILE):
            try:
                self.iconbitmap(ICON_FILE)
            except Exception:
                pass

        try:
            myappid = "walkprint.studio.desktop.v1"
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except Exception:
            pass

        self.ble_worker = AsyncBleWorker()
        self.driver = self.ble_worker.driver

        self.config_data = self._load_config()
        # Set ESC/POS as default
        self.driver.protocol_mode = self.config_data.get("default_protocol", "escpos")

        self.discovered_printers: List[DiscoveredPrinter] = []
        self.is_scanning = False
        self.is_printing = False
        self.cancel_print_flag = False

        self.current_preview_pil: Optional[Image.Image] = None
        self.current_preview_tk: Optional[ImageTk.PhotoImage] = None
        self.selected_image_path: Optional[str] = None

        self._setup_styles()
        self._create_widgets()
        self._refresh_saved_devices_list()

        # Initial auto-scan for COM3
        self.after(500, self.start_ble_scan)
        self.update_preview()

    def _load_config(self) -> Dict[str, Any]:
        default_cfg = {
            "saved_printers": [
                {"name": "WalkPrint (Bluetooth)", "mac": "COM3", "protocol": "escpos"}
            ],
            "last_connected_mac": "COM3",
            "default_protocol": "escpos",
            "default_energy": 120,
            "packet_delay_ms": 8,
            "end_feed_lines": 6
        }
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    return {**default_cfg, **json.load(f)}
            except Exception:
                pass
        return default_cfg

    def _save_config(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, indent=2)
        except Exception as e:
            self.log(f"Error saving config: {e}")

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background=BG_MAIN)
        style.configure("Card.TFrame", background=BG_CARD, relief="flat")
        style.configure("TLabel", background=BG_CARD, foreground=TEXT_MAIN, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=BG_CARD, foreground=TEXT_MUTED, font=("Segoe UI", 9))
        style.configure("Header.TLabel", background=BG_MAIN, foreground=TEXT_MAIN, font=("Segoe UI", 16, "bold"))
        style.configure("Section.TLabel", background=BG_CARD, foreground=TEXT_MAIN, font=("Segoe UI", 11, "bold"))

        style.configure("Primary.TButton", background=PRIMARY_COLOR, foreground="white", font=("Segoe UI", 10, "bold"), borderwidth=0, padding=7)
        style.map("Primary.TButton", background=[("active", PRIMARY_HOVER), ("disabled", "#94A3B8")])

        style.configure("Success.TButton", background=ACCENT_GREEN, foreground="white", font=("Segoe UI", 9, "bold"), borderwidth=0, padding=5)
        style.map("Success.TButton", background=[("active", "#059669"), ("disabled", "#94A3B8")])

        style.configure("Danger.TButton", background=ACCENT_RED, foreground="white", font=("Segoe UI", 9, "bold"), borderwidth=0, padding=5)
        style.map("Danger.TButton", background=[("active", "#DC2626"), ("disabled", "#94A3B8")])

        style.configure("TNotebook", background=BG_MAIN, tabmargins=[0, 0, 0, 0], borderwidth=0)
        style.configure("TNotebook.Tab", background="#E2E8F0", foreground=TEXT_MAIN, padding=[18, 9], font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab", background=[("selected", BG_CARD)], foreground=[("selected", PRIMARY_COLOR)])

    def _create_widgets(self):
        self._create_header_bar()

        content_frame = ttk.Frame(self, padding=12)
        content_frame.pack(fill="both", expand=True)

        left_col = ttk.Frame(content_frame)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 12))

        self.notebook = ttk.Notebook(left_col)
        self.notebook.pack(fill="both", expand=True)

        self._create_text_tab()
        self._create_image_tab()
        self._create_qr_tab()
        self._create_control_panel_tab()

        self.notebook.bind("<<NotebookTabChanged>>", lambda e: self.update_preview())

        right_col = ttk.Frame(content_frame, style="Card.TFrame", padding=14)
        right_col.pack(side="right", fill="y")
        self._create_preview_panel(right_col)

        self._create_status_bar()

    def _create_header_bar(self):
        header_frame = tk.Frame(self, bg=BG_MAIN, height=65, padx=16, pady=8)
        header_frame.pack(fill="x", side="top")

        title_box = tk.Frame(header_frame, bg=BG_MAIN)
        title_box.pack(side="left", fill="y")
        lbl_icon = tk.Label(title_box, text="🖨️", font=("Segoe UI Emoji", 20), bg=BG_MAIN)
        lbl_icon.pack(side="left", padx=(0, 8))

        lbl_title = ttk.Label(title_box, text="WalkPrint Studio", style="Header.TLabel")
        lbl_title.pack(side="left")

        bt_box = tk.Frame(header_frame, bg=BG_MAIN)
        bt_box.pack(side="right", fill="y")

        self.lbl_status_indicator = tk.Label(
            bt_box,
            text="● Disconnected",
            fg=ACCENT_RED,
            bg="#FEE2E2",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=4,
            relief="solid",
            bd=0
        )
        self.lbl_status_indicator.pack(side="left", padx=8)

        self.device_combo_var = tk.StringVar(value="Searching ports...")
        self.device_combo = ttk.Combobox(
            bt_box,
            textvariable=self.device_combo_var,
            state="readonly",
            width=30,
            font=("Segoe UI", 9)
        )
        self.device_combo.pack(side="left", padx=4)

        self.btn_scan = ttk.Button(bt_box, text="🔍 Scan", command=self.start_ble_scan)
        self.btn_scan.pack(side="left", padx=4)

        self.btn_connect = ttk.Button(bt_box, text="🔗 Connect", style="Primary.TButton", command=self.toggle_connection)
        self.btn_connect.pack(side="left", padx=4)

    # -------------------------------------------------------------
    # TAB 1: Text & Notes
    # -------------------------------------------------------------
    def _create_text_tab(self):
        tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=14)
        self.notebook.add(tab, text=" 📝 Text & Notes ")

        tool_frame = ttk.Frame(tab, style="Card.TFrame")
        tool_frame.pack(fill="x", pady=(0, 8))

        ttk.Label(tool_frame, text="Size:").pack(side="left", padx=(0, 4))
        self.var_font_size = tk.IntVar(value=24)
        size_spin = ttk.Spinbox(tool_frame, from_=12, to=48, increment=2, textvariable=self.var_font_size, width=4, command=self.update_preview)
        size_spin.pack(side="left", padx=(0, 10))
        self.var_font_size.trace_add("write", lambda *a: self.update_preview())

        ttk.Label(tool_frame, text="Align:").pack(side="left", padx=(0, 4))
        self.var_align = tk.StringVar(value="left")
        align_combo = ttk.Combobox(tool_frame, textvariable=self.var_align, values=["left", "center", "right"], state="readonly", width=7)
        align_combo.pack(side="left", padx=(0, 10))
        align_combo.bind("<<ComboboxSelected>>", lambda e: self.update_preview())

        self.var_bold = tk.BooleanVar(value=False)
        chk_bold = ttk.Checkbutton(tool_frame, text="Bold", variable=self.var_bold, command=self.update_preview)
        chk_bold.pack(side="left", padx=(0, 8))

        self.var_text_invert = tk.BooleanVar(value=False)
        chk_inv = ttk.Checkbutton(tool_frame, text="Invert", variable=self.var_text_invert, command=self.update_preview)
        chk_inv.pack(side="left", padx=(0, 8))

        self.var_divider = tk.BooleanVar(value=False)
        chk_div = ttk.Checkbutton(tool_frame, text="Bottom Line", variable=self.var_divider, command=self.update_preview)
        chk_div.pack(side="left", padx=(0, 8))

        btn_bar = ttk.Frame(tab, style="Card.TFrame")
        btn_bar.pack(fill="x", pady=(0, 6))

        btn_time = ttk.Button(btn_bar, text="🕒 Timestamp", command=self._insert_timestamp)
        btn_time.pack(side="left", padx=(0, 4))

        btn_dash = ttk.Button(btn_bar, text="--- Divider", command=self._insert_divider)
        btn_dash.pack(side="left", padx=(0, 4))

        ttk.Label(btn_bar, text="Template:").pack(side="left", padx=(10, 4))
        self.var_template = tk.StringVar(value="Choose Template...")
        template_combo = ttk.Combobox(
            btn_bar,
            textvariable=self.var_template,
            values=["Daily To-Do", "Shopping List", "Mini Receipt", "Meeting Memo"],
            state="readonly",
            width=14
        )
        template_combo.pack(side="left", padx=(0, 4))
        template_combo.bind("<<ComboboxSelected>>", self._apply_template)

        self.text_editor = tk.Text(
            tab,
            wrap="word",
            font=("Segoe UI", 11),
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=BORDER_COLOR
        )
        self.text_editor.pack(fill="both", expand=True, pady=(4, 0))
        self.text_editor.insert("1.0", "WALKPRINT THERMAL PRINTER\n================================\nHello! ESC/POS mode is active.\n\n✨ Features:\n- 384 dots width (57mm roll)\n- 6-Line tear-off blank margin\n- Photos & QR codes\n- Connected on COM3\n\nHappy Printing!\n")
        self.text_editor.bind("<KeyRelease>", lambda e: self.update_preview())

    def _insert_timestamp(self):
        now_str = datetime.datetime.now().strftime("[%Y-%m-%d %H:%M:%S]\n")
        self.text_editor.insert(tk.INSERT, now_str)
        self.update_preview()

    def _insert_divider(self):
        self.text_editor.insert(tk.INSERT, "\n--------------------------------\n")
        self.update_preview()

    def _apply_template(self, event=None):
        tpl = self.var_template.get()
        date_str = datetime.datetime.now().strftime("%b %d, %Y")
        if tpl == "Daily To-Do":
            content = f"📋 TODAY'S GOALS ({date_str})\n================================\n[ ] Task 1: \n[ ] Task 2: \n[ ] Task 3: \n[ ] Important Note: \n\nHave a productive day!"
        elif tpl == "Shopping List":
            content = f"🛒 SHOPPING LIST\n================================\n[ ] Milk & Eggs\n[ ] Fresh Bread\n[ ] Coffee Beans\n[ ] Fruits\n--------------------------------\nTotal items: 4"
        elif tpl == "Mini Receipt":
            content = f"☕ COFFEE SHOP\nDate: {date_str}\n================================\n1x Espresso Double   $3.50\n1x Croissant         $2.80\n--------------------------------\nTOTAL:               $6.30\n\nThank you for visiting!"
        elif tpl == "Meeting Memo":
            content = f"📌 MEETING SUMMARY\nDate: {date_str}\nTopic: \n--------------------------------\n• Attendees: \n• Key Decisions: \n• Action Items: \n"
        else:
            return

        self.text_editor.delete("1.0", tk.END)
        self.text_editor.insert("1.0", content)
        self.update_preview()

    # -------------------------------------------------------------
    # TAB 2: Image & Photo Studio
    # -------------------------------------------------------------
    def _create_image_tab(self):
        tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=14)
        self.notebook.add(tab, text=" 🖼️ Photo & Image ")

        file_frame = ttk.Frame(tab, style="Card.TFrame")
        file_frame.pack(fill="x", pady=(0, 10))

        btn_browse = ttk.Button(file_frame, text="📁 Choose Image...", style="Primary.TButton", command=self._choose_image_file)
        btn_browse.pack(side="left", padx=(0, 10))

        self.lbl_image_file = ttk.Label(file_frame, text="No image selected", style="Muted.TLabel")
        self.lbl_image_file.pack(side="left", fill="x", expand=True)

        adj_frame = ttk.LabelFrame(tab, text=" Image Adjustments & Dithering ", padding=10)
        adj_frame.pack(fill="x", pady=(0, 10))

        dither_box = ttk.Frame(adj_frame)
        dither_box.pack(fill="x", pady=(0, 8))
        ttk.Label(dither_box, text="Dithering Algorithm:").pack(side="left", padx=(0, 10))

        self.var_dither = tk.StringVar(value="floyd_steinberg")
        dither_combo = ttk.Combobox(
            dither_box,
            textvariable=self.var_dither,
            values=["floyd_steinberg", "atkinson", "bayer", "threshold"],
            state="readonly",
            width=16
        )
        dither_combo.pack(side="left", padx=(0, 10))
        dither_combo.bind("<<ComboboxSelected>>", lambda e: self.update_preview())

        self.var_img_invert = tk.BooleanVar(value=False)
        chk_img_inv = ttk.Checkbutton(dither_box, text="Invert Colors", variable=self.var_img_invert, command=self.update_preview)
        chk_img_inv.pack(side="left", padx=(10, 0))

        b_box = ttk.Frame(adj_frame)
        b_box.pack(fill="x", pady=4)
        ttk.Label(b_box, text="Brightness:", width=12).pack(side="left")
        self.var_brightness = tk.DoubleVar(value=1.0)
        scale_b = ttk.Scale(b_box, from_=0.2, to=2.0, variable=self.var_brightness, command=lambda v: self.update_preview())
        scale_b.pack(side="left", fill="x", expand=True, padx=8)

        c_box = ttk.Frame(adj_frame)
        c_box.pack(fill="x", pady=4)
        ttk.Label(c_box, text="Contrast:", width=12).pack(side="left")
        self.var_contrast = tk.DoubleVar(value=1.0)
        scale_c = ttk.Scale(c_box, from_=0.2, to=3.0, variable=self.var_contrast, command=lambda v: self.update_preview())
        scale_c.pack(side="left", fill="x", expand=True, padx=8)

        t_box = ttk.Frame(adj_frame)
        t_box.pack(fill="x", pady=4)
        ttk.Label(t_box, text="B&W Cutoff:", width=12).pack(side="left")
        self.var_threshold = tk.IntVar(value=128)
        scale_t = ttk.Scale(t_box, from_=10, to=245, variable=self.var_threshold, command=lambda v: self.update_preview())
        scale_t.pack(side="left", fill="x", expand=True, padx=8)

        btn_reset = ttk.Button(adj_frame, text="↺ Reset Sliders", command=self._reset_image_sliders)
        btn_reset.pack(anchor="e", pady=(6, 0))

    def _choose_image_file(self):
        path = filedialog.askopenfilename(
            title="Select Image to Print",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp *.webp *.gif"), ("All files", "*.*")]
        )
        if path:
            self.selected_image_path = path
            self.lbl_image_file.config(text=os.path.basename(path), foreground=TEXT_MAIN)
            self.update_preview()

    def _reset_image_sliders(self):
        self.var_brightness.set(1.0)
        self.var_contrast.set(1.0)
        self.var_threshold.set(128)
        self.var_img_invert.set(False)
        self.var_dither.set("floyd_steinberg")
        self.update_preview()

    # -------------------------------------------------------------
    # TAB 3: QR Code & Barcode
    # -------------------------------------------------------------
    def _create_qr_tab(self):
        tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=14)
        self.notebook.add(tab, text=" 📱 QR Code ")

        ttk.Label(tab, text="QR Code Content (URL, Text, Wi-Fi):", style="Section.TLabel").pack(anchor="w", pady=(0, 4))

        self.qr_entry = ttk.Entry(tab, font=("Segoe UI", 11))
        self.qr_entry.pack(fill="x", pady=(0, 10))
        self.qr_entry.insert(0, "https://github.com")
        self.qr_entry.bind("<KeyRelease>", lambda e: self.update_preview())

        ttk.Label(tab, text="Bottom Caption Label (Optional):").pack(anchor="w", pady=(0, 4))
        self.qr_caption_entry = ttk.Entry(tab, font=("Segoe UI", 10))
        self.qr_caption_entry.pack(fill="x", pady=(0, 10))
        self.qr_caption_entry.insert(0, "Scan to visit website")
        self.qr_caption_entry.bind("<KeyRelease>", lambda e: self.update_preview())

        size_box = ttk.Frame(tab, style="Card.TFrame")
        size_box.pack(fill="x", pady=(0, 10))
        ttk.Label(size_box, text="QR Size:").pack(side="left", padx=(0, 8))
        self.var_qr_size = tk.IntVar(value=7)
        qr_spin = ttk.Spinbox(size_box, from_=4, to=12, textvariable=self.var_qr_size, width=4, command=self.update_preview)
        qr_spin.pack(side="left")
        self.var_qr_size.trace_add("write", lambda *a: self.update_preview())

        preset_frame = ttk.LabelFrame(tab, text=" Quick Presets ", padding=10)
        preset_frame.pack(fill="x", pady=(10, 0))

        btn_wifi = ttk.Button(preset_frame, text="📶 Wi-Fi QR Preset", command=self._preset_wifi)
        btn_wifi.pack(side="left", padx=4)

        btn_vcard = ttk.Button(preset_frame, text="👤 Contact Card", command=self._preset_vcard)
        btn_vcard.pack(side="left", padx=4)

    def _preset_wifi(self):
        self.qr_entry.delete(0, tk.END)
        self.qr_entry.insert(0, "WIFI:T:WPA;S:MyHomeWiFi;P:Password123;;")
        self.qr_caption_entry.delete(0, tk.END)
        self.qr_caption_entry.insert(0, "Scan to Connect to Wi-Fi")
        self.update_preview()

    def _preset_vcard(self):
        self.qr_entry.delete(0, tk.END)
        self.qr_entry.insert(0, "BEGIN:VCARD\nVERSION:3.0\nN:Doe;John\nFN:John Doe\nTEL:+1234567890\nEND:VCARD")
        self.qr_caption_entry.delete(0, tk.END)
        self.qr_caption_entry.insert(0, "Contact Card")
        self.update_preview()

    # -------------------------------------------------------------
    # TAB 4: 🎛️ Control Panel & Device Manager
    # -------------------------------------------------------------
    def _create_control_panel_tab(self):
        tab = ttk.Frame(self.notebook, style="Card.TFrame", padding=14)
        self.notebook.add(tab, text=" 🎛️ Control Panel ")

        cp_left = ttk.Frame(tab, style="Card.TFrame")
        cp_left.pack(side="left", fill="both", expand=True, padx=(0, 8))

        cp_right = ttk.Frame(tab, style="Card.TFrame")
        cp_right.pack(side="right", fill="both", expand=True, padx=(8, 0))

        # Add Printer
        add_frame = ttk.LabelFrame(cp_left, text=" ➕ Add / Register Printer ", padding=10)
        add_frame.pack(fill="x", pady=(0, 10))

        row1 = ttk.Frame(add_frame)
        row1.pack(fill="x", pady=2)
        ttk.Label(row1, text="Device Name / Nickname:", width=22).pack(side="left")
        self.entry_add_name = ttk.Entry(row1)
        self.entry_add_name.pack(side="left", fill="x", expand=True)
        self.entry_add_name.insert(0, "WalkPrint (COM3)")

        row2 = ttk.Frame(add_frame)
        row2.pack(fill="x", pady=4)
        ttk.Label(row2, text="Port / MAC Address:", width=22).pack(side="left")
        self.entry_add_mac = ttk.Entry(row2)
        self.entry_add_mac.pack(side="left", fill="x", expand=True)
        self.entry_add_mac.insert(0, "COM3")

        btn_add_box = ttk.Frame(add_frame)
        btn_add_box.pack(fill="x", pady=(4, 0))

        btn_save_dev = ttk.Button(btn_add_box, text="💾 Save to My Printers", style="Success.TButton", command=self._add_manual_device)
        btn_save_dev.pack(side="left", padx=(0, 6))

        btn_fill_scan = ttk.Button(btn_add_box, text="📋 Use Selected from Scan", command=self._fill_from_scan)
        btn_fill_scan.pack(side="left")

        # Saved Printers
        list_frame = ttk.LabelFrame(cp_left, text=" 📋 Saved Printer Profiles ", padding=10)
        list_frame.pack(fill="both", expand=True, pady=(0, 10))

        columns = ("name", "mac", "protocol")
        self.tree_saved = ttk.Treeview(list_frame, columns=columns, show="headings", height=5, selectmode="browse")
        self.tree_saved.heading("name", text="Printer Name")
        self.tree_saved.heading("mac", text="Port / MAC")
        self.tree_saved.heading("protocol", text="Protocol")
        self.tree_saved.column("name", width=120)
        self.tree_saved.column("mac", width=120)
        self.tree_saved.column("protocol", width=80)
        self.tree_saved.pack(fill="both", expand=True, pady=(0, 6))

        saved_btn_box = ttk.Frame(list_frame)
        saved_btn_box.pack(fill="x")

        btn_connect_saved = ttk.Button(saved_btn_box, text="🔗 Connect Selected", style="Primary.TButton", command=self._connect_saved_device)
        btn_connect_saved.pack(side="left", padx=(0, 6))

        btn_delete_saved = ttk.Button(saved_btn_box, text="🗑️ Remove", style="Danger.TButton", command=self._delete_saved_device)
        btn_delete_saved.pack(side="left")

        # Windows Shortcuts
        win_frame = ttk.LabelFrame(cp_right, text=" 🖥️ Windows System Control Panel ", padding=10)
        win_frame.pack(fill="x", pady=(0, 10))

        btn_win_bt = ttk.Button(win_frame, text="⚙️ Open Windows Bluetooth Settings", command=self._open_windows_bluetooth)
        btn_win_bt.pack(fill="x", pady=2)

        btn_win_printers = ttk.Button(win_frame, text="🖨️ Open Windows Devices & Printers Panel", command=self._open_windows_printers)
        btn_win_printers.pack(fill="x", pady=2)

        btn_win_devmgr = ttk.Button(win_frame, text="📟 Open Windows Device Manager", command=self._open_windows_devmgmt)
        btn_win_devmgr.pack(fill="x", pady=2)

        # Hardware & Speed Tuning
        hw_frame = ttk.LabelFrame(cp_right, text=" 🧪 Hardware Tuning & Calibration ", padding=10)
        hw_frame.pack(fill="x", pady=(0, 10))

        row_p = ttk.Frame(hw_frame)
        row_p.pack(fill="x", pady=3)
        ttk.Label(row_p, text="Protocol:", width=14).pack(side="left")
        self.var_protocol = tk.StringVar(value=self.config_data.get("default_protocol", "escpos"))
        proto_combo = ttk.Combobox(row_p, textvariable=self.var_protocol, values=["escpos", "walkprint"], state="readonly", width=14)
        proto_combo.pack(side="left")
        proto_combo.bind("<<ComboboxSelected>>", self._on_protocol_change)

        row_e = ttk.Frame(hw_frame)
        row_e.pack(fill="x", pady=3)
        ttk.Label(row_e, text="Heat Density:", width=14).pack(side="left")
        self.var_energy = tk.IntVar(value=self.config_data.get("default_energy", 120))
        scale_e = ttk.Scale(row_e, from_=50, to=255, variable=self.var_energy, command=self._on_energy_change)
        scale_e.pack(side="left", fill="x", expand=True, padx=4)

        row_d = ttk.Frame(hw_frame)
        row_d.pack(fill="x", pady=3)
        ttk.Label(row_d, text="Packet Delay:", width=14).pack(side="left")
        self.var_delay = tk.IntVar(value=self.config_data.get("packet_delay_ms", 8))
        scale_d = ttk.Scale(row_d, from_=2, to=30, variable=self.var_delay, command=self._on_delay_change)
        scale_d.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_delay_val = ttk.Label(row_d, text="8 ms")
        self.lbl_delay_val.pack(side="right")

        row_f = ttk.Frame(hw_frame)
        row_f.pack(fill="x", pady=3)
        ttk.Label(row_f, text="Tear-off Margin:", width=14).pack(side="left")
        self.var_end_feed = tk.IntVar(value=self.config_data.get("end_feed_lines", 6))
        scale_f = ttk.Scale(row_f, from_=3, to=15, variable=self.var_end_feed, command=self._on_end_feed_change)
        scale_f.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_feed_val = ttk.Label(row_f, text=f"{self.var_end_feed.get()} lines")
        self.lbl_feed_val.pack(side="right")

        hw_btn_box = ttk.Frame(hw_frame)
        hw_btn_box.pack(fill="x", pady=(8, 0))

        btn_calib = ttk.Button(hw_btn_box, text="🏁 Print Calibration Strip", style="Primary.TButton", command=self._print_calibration_strip)
        btn_calib.pack(side="left", padx=(0, 6))

        btn_feed_10 = ttk.Button(hw_btn_box, text="📄 Feed 10 Lines", command=lambda: self.feed_paper(10))
        btn_feed_10.pack(side="left")

        # Console Log Box
        log_frame = ttk.LabelFrame(cp_right, text=" 📊 Activity Log & Packets ", padding=8)
        log_frame.pack(fill="both", expand=True)

        self.log_text = tk.Text(log_frame, height=6, font=("Consolas", 9), bg="#1E293B", fg="#34D399", bd=0)
        self.log_text.pack(fill="both", expand=True)

    def _refresh_saved_devices_list(self):
        for item in self.tree_saved.get_children():
            self.tree_saved.delete(item)

        saved = self.config_data.get("saved_printers", [])
        for dev in saved:
            self.tree_saved.insert("", tk.END, values=(dev.get("name", "Printer"), dev.get("mac", ""), dev.get("protocol", "escpos")))

    def _add_manual_device(self):
        name = self.entry_add_name.get().strip() or "Thermal Printer"
        mac = self.entry_add_mac.get().strip()
        if not mac or len(mac) < 3:
            messagebox.showwarning("Invalid Address", "Please enter a valid COM port (e.g. COM3) or Bluetooth address.")
            return

        saved = self.config_data.get("saved_printers", [])
        for d in saved:
            if d.get("mac", "").lower() == mac.lower():
                d["name"] = name
                d["protocol"] = self.var_protocol.get()
                self._save_config()
                self._refresh_saved_devices_list()
                messagebox.showinfo("Updated", f"Updated saved printer '{name}'!")
                return

        saved.append({
            "name": name,
            "mac": mac,
            "protocol": self.var_protocol.get()
        })
        self.config_data["saved_printers"] = saved
        self._save_config()
        self._refresh_saved_devices_list()
        self.log(f"Saved printer '{name}' ({mac}) to Control Panel.")
        messagebox.showinfo("Saved", f"Printer '{name}' registered in Control Panel!")

    def _fill_from_scan(self):
        idx = self.device_combo.current()
        if idx >= 0 and idx < len(self.discovered_printers):
            dev = self.discovered_printers[idx]
            self.entry_add_name.delete(0, tk.END)
            self.entry_add_name.insert(0, dev.name or "WalkPrint")
            self.entry_add_mac.delete(0, tk.END)
            self.entry_add_mac.insert(0, dev.address)
        else:
            messagebox.showinfo("No Scan Selection", "Please scan and select a device from the top bar dropdown first.")

    def _connect_saved_device(self):
        sel = self.tree_saved.selection()
        if not sel:
            messagebox.showwarning("Select Saved Printer", "Please select a printer from the list first.")
            return

        item = self.tree_saved.item(sel[0])
        values = item.get("values", [])
        if len(values) >= 2:
            dev_name = values[0]
            mac = values[1]
            proto = values[2] if len(values) > 2 else "escpos"

            self.var_protocol.set(proto)
            if hasattr(self, 'combo_preview_proto'):
                self.combo_preview_proto.set(proto)
            self.driver.protocol_mode = proto
            self.log(f"Connecting to saved device: {dev_name} ({mac})...")
            self._connect_to_address(mac, dev_name)

    def _delete_saved_device(self):
        sel = self.tree_saved.selection()
        if not sel:
            return

        item = self.tree_saved.item(sel[0])
        mac = item.get("values", [])[1]
        saved = [d for d in self.config_data.get("saved_printers", []) if d.get("mac") != mac]
        self.config_data["saved_printers"] = saved
        self._save_config()
        self._refresh_saved_devices_list()
        self.log(f"Removed device {mac} from saved list.")

    def _open_windows_bluetooth(self):
        try:
            self.log("Opening Windows Bluetooth Settings...")
            subprocess.Popen(["start", "ms-settings:bluetooth"], shell=True)
        except Exception as e:
            self.log(f"Error opening Bluetooth settings: {e}")

    def _open_windows_printers(self):
        try:
            self.log("Opening Windows Devices and Printers Control Panel...")
            subprocess.Popen(["control", "printers"], shell=True)
        except Exception as e:
            self.log(f"Error opening Windows printers: {e}")

    def _open_windows_devmgmt(self):
        try:
            self.log("Opening Windows Device Manager...")
            subprocess.Popen(["devmgmt.msc"], shell=True)
        except Exception as e:
            self.log(f"Error opening Device Manager: {e}")

    def _on_protocol_change(self, event=None):
        proto = self.var_protocol.get()
        self.driver.protocol_mode = proto
        self.config_data["default_protocol"] = proto
        if hasattr(self, 'combo_preview_proto') and self.combo_preview_proto.get() != proto:
            self.combo_preview_proto.set(proto)
        self._save_config()
        self.log(f"Protocol mode set to: {self.driver.protocol_mode.upper()}")

    def _on_preview_proto_change(self, event=None):
        proto = self.combo_preview_proto.get()
        self.var_protocol.set(proto)
        self.driver.protocol_mode = proto
        self.config_data["default_protocol"] = proto
        self._save_config()
        self.log(f"Protocol switched to: {proto.upper()}")

    def _on_energy_change(self, val):
        energy = int(float(val))
        self.driver.energy_level = energy
        self.config_data["default_energy"] = energy
        self._save_config()

    def _on_delay_change(self, val):
        ms = int(float(val))
        self.driver.packet_delay = ms / 1000.0
        self.lbl_delay_val.config(text=f"{ms} ms")
        self.config_data["packet_delay_ms"] = ms
        self._save_config()

    def _on_end_feed_change(self, val):
        lines = int(float(val))
        self.driver.end_feed_lines = lines
        self.lbl_feed_val.config(text=f"{lines} lines")
        self.config_data["end_feed_lines"] = lines
        self._save_config()

    def _print_calibration_strip(self):
        if not self.driver.is_connected:
            messagebox.showwarning("Printer Not Connected", "Please turn ON your WalkPrint printer and click Connect first.")
            return

        self.log("Generating diagnostic & density calibration strip...")
        calib_img = generate_calibration_strip(PRINTER_WIDTH)
        self.current_preview_pil = calib_img
        self.update_preview()
        self.start_print_job()

    def log(self, msg: str):
        def _append():
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            self.log_text.insert(tk.END, f"[{ts}] {msg}\n")
            self.log_text.see(tk.END)
        self.after(0, _append)

    # -------------------------------------------------------------
    # Live Preview Panel
    # -------------------------------------------------------------
    def _create_preview_panel(self, parent):
        ttk.Label(parent, text="📜 Live Paper Roll Preview", style="Section.TLabel").pack(anchor="w", pady=(0, 2))
        ttk.Label(parent, text="384-dot Thermal Simulation", style="Muted.TLabel").pack(anchor="w", pady=(0, 6))

        proto_bar = ttk.Frame(parent, style="Card.TFrame")
        proto_bar.pack(fill="x", pady=(0, 6))
        ttk.Label(proto_bar, text="Mode:", style="Muted.TLabel").pack(side="left", padx=(0, 4))
        self.combo_preview_proto = ttk.Combobox(
            proto_bar,
            values=["escpos", "walkprint"],
            state="readonly",
            width=12
        )
        self.combo_preview_proto.set(self.driver.protocol_mode)
        self.combo_preview_proto.pack(side="left", fill="x", expand=True)
        self.combo_preview_proto.bind("<<ComboboxSelected>>", self._on_preview_proto_change)

        preview_container = tk.Frame(parent, bg="#CBD5E1", bd=2, relief="sunken", width=340, height=440)
        preview_container.pack(fill="both", expand=True, pady=(0, 8))
        preview_container.pack_propagate(False)

        self.preview_canvas = tk.Canvas(preview_container, bg="white", highlightthickness=0)
        self.preview_scrollbar = ttk.Scrollbar(preview_container, orient="vertical", command=self.preview_canvas.yview)
        self.preview_canvas.configure(yscrollcommand=self.preview_scrollbar.set)

        self.preview_scrollbar.pack(side="right", fill="y")
        self.preview_canvas.pack(side="left", fill="both", expand=True)

        self.btn_print = ttk.Button(
            parent,
            text="🖨️  PRINT TO WALKPRINT",
            style="Primary.TButton",
            command=self.start_print_job
        )
        self.btn_print.pack(fill="x", pady=(0, 4))

        act_box = ttk.Frame(parent, style="Card.TFrame")
        act_box.pack(fill="x")

        btn_feed_quick = ttk.Button(
            act_box,
            text="📄 Feed Paper",
            command=lambda: self.feed_paper(6)
        )
        btn_feed_quick.pack(side="left", fill="x", expand=True, padx=(0, 2))

        btn_test_quick = ttk.Button(
            act_box,
            text="🏁 Test Strip",
            command=self._print_calibration_strip
        )
        btn_test_quick.pack(side="right", fill="x", expand=True, padx=(2, 0))

    def _create_status_bar(self):
        status_frame = tk.Frame(self, bg="#E2E8F0", height=28, padx=12)
        status_frame.pack(fill="x", side="bottom")

        self.lbl_status_msg = tk.Label(status_frame, text="Ready", bg="#E2E8F0", fg=TEXT_MAIN, font=("Segoe UI", 9))
        self.lbl_status_msg.pack(side="left")

        self.progress_bar = ttk.Progressbar(status_frame, orient="horizontal", mode="determinate", length=220)
        self.progress_bar.pack(side="right", padx=(8, 0))

    def update_preview(self):
        current_tab_idx = self.notebook.index(self.notebook.select()) if self.notebook.winfo_exists() else 0

        if current_tab_idx == 0:
            raw_text = self.text_editor.get("1.0", tk.END).rstrip("\n")
            if not raw_text:
                raw_text = " "
            img = render_text_to_image(
                text=raw_text,
                target_width=PRINTER_WIDTH,
                font_size=self.var_font_size.get(),
                align=self.var_align.get(),
                bold=self.var_bold.get(),
                add_divider=self.var_divider.get(),
                invert=self.var_text_invert.get(),
                add_tear_off=True,
            )
        elif current_tab_idx == 1:
            if self.selected_image_path and os.path.exists(self.selected_image_path):
                try:
                    src_img = Image.open(self.selected_image_path)
                    img = process_image(
                        image=src_img,
                        target_width=PRINTER_WIDTH,
                        dither_method=self.var_dither.get(),
                        brightness=self.var_brightness.get(),
                        contrast=self.var_contrast.get(),
                        threshold=self.var_threshold.get(),
                        invert=self.var_img_invert.get(),
                        add_tear_off=True,
                    )
                except Exception as e:
                    img = render_text_to_image(f"Error loading image:\n{e}", PRINTER_WIDTH)
            else:
                img = render_text_to_image("Please select an image file\nusing the 'Choose Image' button.", PRINTER_WIDTH, align="center")
        elif current_tab_idx == 2:
            qr_text = self.qr_entry.get().strip() or "https://github.com"
            caption = self.qr_caption_entry.get().strip()
            try:
                img = generate_qr_image(
                    data=qr_text,
                    target_width=PRINTER_WIDTH,
                    box_size=self.var_qr_size.get(),
                    caption=caption,
                    add_tear_off=True,
                )
            except Exception as e:
                img = render_text_to_image(f"QR Error: {e}", PRINTER_WIDTH)
        else:
            if self.current_preview_pil is not None:
                img = self.current_preview_pil
            else:
                img = render_text_to_image("WalkPrint Control Panel\nESC/POS Ready", PRINTER_WIDTH, align="center")

        self.current_preview_pil = img

        canvas_width = 300
        preview_scale = canvas_width / PRINTER_WIDTH
        disp_h = max(1, int(img.height * preview_scale))
        disp_img = img.resize((canvas_width, disp_h), Image.Resampling.NEAREST)

        self.current_preview_tk = ImageTk.PhotoImage(disp_img.convert("RGB"))

        self.preview_canvas.delete("all")
        self.preview_canvas.create_image(10, 10, anchor="nw", image=self.current_preview_tk)
        self.preview_canvas.config(scrollregion=(0, 0, canvas_width + 20, disp_h + 30))

    # -------------------------------------------------------------
    # Bluetooth & Serial Scanning
    # -------------------------------------------------------------
    def start_ble_scan(self):
        if self.is_scanning:
            return
        self.is_scanning = True
        self.btn_scan.config(state="disabled", text="Scanning...")
        self.lbl_status_msg.config(text="Scanning for Bluetooth Serial ports (COM3)...")
        self.log("Scanning for Bluetooth COM ports & BLE...")

        def _on_scan_done(printers):
            self.after(0, lambda: self._handle_scan_results(printers))

        def _on_scan_err(err):
            self.after(0, lambda: self._handle_scan_error(err))

        self.ble_worker.run_coro(self.driver.scan_devices(timeout=4.0), _on_scan_done, _on_scan_err)

    def _handle_scan_results(self, printers: List[DiscoveredPrinter]):
        self.is_scanning = False
        self.btn_scan.config(state="normal", text="🔍 Scan")
        self.discovered_printers = printers

        names = []
        best_match_idx = -1
        for idx, d in enumerate(printers):
            label = f"{d.name} ({d.address})"
            names.append(label)
            if "com3" in d.address.lower() or "walk" in d.name.lower() or "cat" in d.name.lower():
                best_match_idx = idx

        self.device_combo["values"] = names
        if names:
            if best_match_idx >= 0:
                self.device_combo.current(best_match_idx)
            else:
                self.device_combo.current(0)
            self.lbl_status_msg.config(text=f"Found {len(printers)} device(s)/port(s).")
            self.log(f"Discovered {len(printers)} printers/ports: {', '.join([p.address for p in printers])}")
        else:
            self.device_combo_var.set("No devices found (Retry)")
            self.lbl_status_msg.config(text="No devices found. Turn ON printer.")

    def _handle_scan_error(self, err):
        self.is_scanning = False
        self.btn_scan.config(state="normal", text="🔍 Scan")
        self.lbl_status_msg.config(text=f"Scan error: {err}")
        self.log(f"Scan failed: {err}")

    def toggle_connection(self):
        if self.driver.is_connected:
            self._disconnect_printer()
        else:
            self._connect_printer()

    def _connect_printer(self):
        idx = self.device_combo.current()
        if idx < 0 or idx >= len(self.discovered_printers):
            self._connect_to_address("COM3", "WalkPrint Bluetooth (COM3)")
            return

        target_device = self.discovered_printers[idx]
        self._connect_to_address(target_device, target_device.name)

    def _connect_to_address(self, address_or_device, name=""):
        self.btn_connect.config(state="disabled", text="Connecting...")
        self.lbl_status_indicator.config(text="🟡 Connecting...", fg="#D97706", bg="#FEF3C7")
        addr_str = address_or_device.address if isinstance(address_or_device, DiscoveredPrinter) else str(address_or_device)
        self.lbl_status_msg.config(text=f"Connecting to {name or addr_str}...")
        self.log(f"Connecting to {name or addr_str}...")

        def _on_connected(success):
            self.after(0, lambda: self._handle_connect_result(success))

        def _on_connect_err(err):
            self.after(0, lambda: self._handle_connect_error(err))

        self.ble_worker.run_coro(self.driver.connect(address_or_device), _on_connected, _on_connect_err)

    def _handle_connect_result(self, success):
        self.btn_connect.config(state="normal")
        if success:
            self.btn_connect.config(text="❌ Disconnect")
            self.lbl_status_indicator.config(text="🟢 Connected", fg=ACCENT_GREEN, bg="#D1FAE5")
            self.lbl_status_msg.config(text=f"Connected to {self.driver.connected_device_name}")
            self.log(f"Connected to {self.driver.connected_device_name} ({self.driver.connected_device_address})")
            messagebox.showinfo("Connected", f"Successfully connected to {self.driver.connected_device_name}!\nReady to print in ESC/POS mode.")
        else:
            self.btn_connect.config(text="🔗 Connect")
            self.lbl_status_indicator.config(text="● Disconnected", fg=ACCENT_RED, bg="#FEE2E2")
            self.lbl_status_msg.config(text="Connection failed.")
            self.log("Connection failed.")
            messagebox.showerror("Connection Error", "Could not establish connection. Please make sure the printer power LED is turned ON.")

    def _handle_connect_error(self, err):
        self.btn_connect.config(state="normal", text="🔗 Connect")
        self.lbl_status_indicator.config(text="● Disconnected", fg=ACCENT_RED, bg="#FEE2E2")
        self.lbl_status_msg.config(text="Connection error.")
        self.log(f"Connection error: {err}")
        messagebox.showerror(
            "Connection Failed",
            f"Could not connect to the printer:\n\n{err}\n\nTroubleshooting:\n1. Make sure your WalkPrint printer power button is ON.\n2. Ensure Bluetooth is enabled in Windows."
        )

    def _disconnect_printer(self):
        def _on_disconnected(_):
            self.after(0, self._handle_disconnect_done)

        self.ble_worker.run_coro(self.driver.disconnect(), _on_disconnected)

    def _handle_disconnect_done(self):
        self.btn_connect.config(text="🔗 Connect")
        self.lbl_status_indicator.config(text="● Disconnected", fg=ACCENT_RED, bg="#FEE2E2")
        self.lbl_status_msg.config(text="Disconnected from printer.")
        self.log("Disconnected from printer.")

    # -------------------------------------------------------------
    # Print Operations
    # -------------------------------------------------------------
    def start_print_job(self):
        if not self.driver.is_connected:
            messagebox.showwarning("Printer Not Connected", "Please turn ON your printer and click Connect first.")
            return

        if self.is_printing:
            return

        if self.current_preview_pil is None:
            self.update_preview()

        rows = image_to_raw_bitmap_rows(self.current_preview_pil, PRINTER_WIDTH)
        total_rows = len(rows)

        if total_rows == 0:
            messagebox.showinfo("Empty Print", "Nothing to print!")
            return

        self.is_printing = True
        self.cancel_print_flag = False
        self.btn_print.config(state="disabled", text="⏳ Printing...")
        self.progress_bar["value"] = 0
        self.progress_bar["maximum"] = total_rows
        self.lbl_status_msg.config(text=f"Printing {total_rows} lines (ESC/POS)...")
        self.log(f"Starting print job ({total_rows} rows, ESC/POS)...")

        def progress_cb(current, total):
            def _update():
                self.progress_bar["value"] = current
                pct = int((current / total) * 100)
                self.lbl_status_msg.config(text=f"Printing... {pct}% ({current}/{total})")
            self.after(0, _update)

        def _on_print_done(_):
            self.after(0, self._handle_print_success)

        def _on_print_err(err):
            self.after(0, lambda: self._handle_print_error(err))

        self.ble_worker.run_coro(
            self.driver.print_bitmap_rows(
                rows=rows,
                progress_callback=progress_cb,
                cancel_check=lambda: self.cancel_print_flag,
            ),
            _on_print_done,
            _on_print_err
        )

    def _handle_print_success(self):
        self.is_printing = False
        self.btn_print.config(state="normal", text="🖨️  PRINT TO WALKPRINT")
        self.progress_bar["value"] = self.progress_bar["maximum"]
        self.lbl_status_msg.config(text="Print completed successfully!")
        self.log("Print job completed successfully!")

    def _handle_print_error(self, err):
        self.is_printing = False
        self.btn_print.config(state="normal", text="🖨️  PRINT TO WALKPRINT")
        self.progress_bar["value"] = 0
        self.lbl_status_msg.config(text=f"Print failed: {err}")
        self.log(f"Print error: {err}")
        messagebox.showerror("Print Error", f"An error occurred while printing:\n{err}")

    def feed_paper(self, lines: int = 6):
        if not self.driver.is_connected:
            messagebox.showwarning("Printer Not Connected", "Please connect to your WalkPrint printer first.")
            return

        self.log(f"Feeding paper ({lines} lines)...")
        self.ble_worker.run_coro(self.driver.feed_paper(lines=lines))


if __name__ == "__main__":
    app = WalkPrintApp()
    app.mainloop()
