<div align="center">

# 🖨️ WalkPrint Studio for Windows

### Modern Desktop Application & Driver Suite for Bluetooth Thermal Pocket Printers

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Platform Windows](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6.svg?style=for-the-badge&logo=windows&logoColor=white)](https://microsoft.com)
[![Protocol ESC/POS](https://img.shields.io/badge/Protocol-ESC%2FPOS%20%26%20GB01-green.svg?style=for-the-badge)](https://github.com/EXtrE0101/mini_printer_windows)
[![License MIT](https://img.shields.io/badge/license-MIT-purple.svg?style=for-the-badge)](LICENSE)

<br/>

**A native Windows desktop app and CLI suite designed to connect, design, live-preview, and print notes, checklists, receipts, high-definition dithered photos, and QR codes to 57mm / 58mm Bluetooth mini thermal printers.**

[Download Standalone EXE](#-standalone-executable) • [Features](#-features) • [Installation](#-quick-start) • [Command-Line CLI](#-command-line-interface) • [Hardware Compatibility](#-hardware-compatibility)

</div>

---

## 🌟 Highlights

- ⚡ **Zero-Configuration Standalone EXE**: Precompiled standalone `.exe` bundled with high-DPI awareness, custom icon, and zero python installation required.
- 📜 **Live 384-Dot Thermal Roll Preview**: Real-time virtual paper roll simulation showing the exact dot-matrix output before sending bytes to the thermal head.
- ✂️ **Smart Tear-Off Paper Margins**: Automatically bakes 6 blank lines (144px) of clean feed space at the bottom of every print so output clears the serrated cutting blade.
- 🔌 **Dual Connection Modes**:
  - **Bluetooth Serial (SPP)**: Direct COM port communication (`COM3`, `COM4`, etc.) via PySerial.
  - **Bluetooth Low Energy (BLE)**: GATT characteristic auto-discovery via Bleak.
- 🔄 **Universal Protocol Support**:
  - **ESC/POS (Default)**: Standard 58mm POS raster graphics (`GS v 0`) and plain text mode.
  - **WalkPrint / GB01 / MX**: Proprietary framed packet protocol (`0x51 0x78`) with CRC8 checksum.
- 🖼️ **Advanced Photo Dithering Studio**: Real-time **Floyd-Steinberg**, **Atkinson**, **Bayer (Ordered)**, and **Threshold** algorithms with live brightness and contrast adjustment.
- 🎛️ **Integrated Control Panel**: Manage saved device profiles, manual MAC entry, heat density tuning, and direct shortcuts to Windows Bluetooth & Printer settings.

---

## 📸 Application Interface & Tabs

### 1. 📝 Text & Notes Studio
- Multi-line text formatting with custom font size (12pt – 48pt), bolding, alignment (Left, Center, Right), inversion (white on black), and divider lines.
- **Built-in Quick Templates**:
  - 📋 *Daily To-Do List*
  - 🛒 *Shopping List*
  - ☕ *Mini Receipt*
  - 📌 *Meeting Summary*
- One-click timestamp and divider line inserter.

### 2. 🖼️ Photo & Graphic Studio
- Drag-and-drop or select any PNG, JPG, BMP, or WebP image.
- **Dithering Algorithms**:
  - **Floyd-Steinberg**: Smooth gradients, ideal for portraits and photos.
  - **Atkinson**: Classic high-contrast retro Macintosh look.
  - **Bayer (Ordered 4x4)**: Comic book / newspaper halftone dot matrix style.
  - **Threshold**: Pure crisp black and white for logos, line art, and signatures.
- Real-time **Brightness**, **Contrast**, and **B&W Cutoff** sliders.

### 3. 📱 QR Code & Barcode Generator
- Instantly convert URLs, plain text, Wi-Fi credentials, or vCard contacts into sharp scannable codes.
- Custom bottom label caption support.

### 4. 🎛️ Control Panel & Device Manager
- **➕ Manual Device Registration**: Add devices by COM port (e.g. `COM3`) or Bluetooth MAC address.
- **🖥️ Windows System Shortcuts**: 1-click access to *Windows Bluetooth Settings*, *Devices & Printers Control Panel*, and *Device Manager*.
- **🧪 Hardware Tuning**: Adjust thermal head heat density (50–255), packet pacing delay (2ms–30ms), and tear-off margin.
- **🏁 Calibration Strip**: Print diagnostic test strips with resolution grids, grayscale density steps (20% to 100%), and font readability tests.

---

## 🚀 Quick Start

### Option A: Standalone Executable (No Python Required)
1. Download **`WalkPrint_Studio.exe`**.
2. Turn on your Bluetooth thermal printer.
3. Launch `WalkPrint_Studio.exe`, select your printer port (e.g. **`Bluetooth Printer (COM3)`**), click **"🔗 Connect"**, and start printing!

---

### Option B: Run from Python Source
1. **Clone the repository**:
   ```bash
   git clone git@github.com:EXtrE0101/mini_printer_windows.git
   cd mini_printer_windows
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the app**:
   ```bash
   python app.py
   ```
   *(Or double-click `run.bat` for automatic environment setup and launch).*

---

## 💻 Command-Line Interface (`print_cli.py`)

For headless printing, automation, scripts, and server notifications:

```bash
# 1. Scan for nearby Bluetooth printers and COM ports
python print_cli.py --scan

# 2. Print plain text
python print_cli.py --device COM3 --text "Hello from Windows Terminal!"

# 3. Print a text file
python print_cli.py --device COM3 --file "notes.txt"

# 4. Print an image with Atkinson dithering
python print_cli.py --device COM3 --image "photo.jpg" --dither atkinson

# 5. Print a QR Code with caption
python print_cli.py --device COM3 --qr "https://github.com/EXtrE0101/mini_printer_windows" --caption "GitHub Repository"
```

---

## 🖨️ Hardware Compatibility

Tested and compatible with most 57mm / 58mm Bluetooth thermal pocket printers:

| Printer Model / Family | Connection Type | Protocol Mode | Width |
| :--- | :--- | :--- | :--- |
| **WalkPrint (MX05, MX06, C19, C20)** | Bluetooth Serial / BLE | ESC/POS & GB01 | 384 dots (48mm) |
| **Cat / Bear Sticker Printers (GB01, GB02)** | Bluetooth Serial / BLE | WalkPrint (GB01) | 384 dots (48mm) |
| **FunPrint / iBleem Printers** | Bluetooth Serial / BLE | ESC/POS & GB01 | 384 dots (48mm) |
| **Generic POS-58 / 58mm Receipt Printers** | Bluetooth Serial / USB | ESC/POS | 384 dots (48mm) |
| **PeriPage / Paperang (Standard variants)** | Bluetooth Serial | ESC/POS | 384 dots (48mm) |

---

## 📂 Project Architecture

```
mini_printer_windows/
├── app.py                 # Main Tkinter desktop application with high-DPI UI
├── printer_driver.py      # Dual-protocol BLE & Bluetooth Serial communication engine
├── image_processor.py     # 1-bit bitmap converter, dithering filters, QR generator
├── print_cli.py           # CLI tool for automated and headless printing
├── generate_icon.py       # High-res multi-layer app icon generator
├── app_icon.ico           # Windows application icon
├── requirements.txt       # Python dependencies (bleak, Pillow, qrcode, numpy, pyserial)
├── run.bat                # 1-click launcher and virtualenv manager
├── install_python.bat     # Automated Python downloader & silent installer
├── printers_config.json   # Local user configuration and saved printer profiles
└── README.md              # Documentation
```

---

## 🔧 Troubleshooting

<details>
<summary><b>1. Printer connects to COM3 but doesn't print?</b></summary>

- Ensure the printer power button is turned ON (green/blue LED illuminated).
- In the top right mode switcher above the paper preview, ensure **`escpos`** is selected.
- If using BLE mode instead of serial, ensure Bluetooth is turned on in Windows Settings.
</details>

<details>
<summary><b>2. Paper cuts into text / image when torn off?</b></summary>

- Go to the **Control Panel** tab and increase the **"Tear-off Margin"** slider from `6 lines` to `8–10 lines`.
</details>

<details>
<summary><b>3. Printed photos appear too dark or too light?</b></summary>

- In the **Photo & Image** tab, switch the dithering algorithm to **Floyd-Steinberg** for realistic gradients or **Atkinson** for sharp contrast.
- Adjust the **Brightness** and **Contrast** sliders and observe the live paper roll preview on the right.
</details>

---

## 📄 License

This project is licensed under the [MIT License](LICENSE). Contributions, bug reports, and feature requests are welcome!
