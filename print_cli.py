"""
WalkPrint CLI - Quick command-line utility to print to your Bluetooth Mini Thermal Printer.

Usage Examples:
    python print_cli.py --scan
    python print_cli.py --text "Hello from Terminal!" --device "WalkPrint"
    python print_cli.py --image "photo.jpg" --dither floyd_steinberg --device "WalkPrint"
    python print_cli.py --qr "https://example.com" --caption "Scan me" --device "WalkPrint"
"""

import argparse
import asyncio
import sys
import os
from PIL import Image

from printer_driver import PrinterDriver
from image_processor import (
    process_image,
    render_text_to_image,
    generate_qr_image,
    image_to_raw_bitmap_rows,
    PRINTER_WIDTH
)


async def main():
    parser = argparse.ArgumentParser(description="WalkPrint Bluetooth Mini Thermal Printer CLI")
    parser.add_argument("--scan", action="store_true", help="Scan for nearby Bluetooth printers")
    parser.add_argument("--device", type=str, help="Device name or MAC address to connect to")
    parser.add_argument("--text", type=str, help="Text to print")
    parser.add_argument("--file", type=str, help="Text file to print")
    parser.add_argument("--image", type=str, help="Image file path to print (PNG/JPG)")
    parser.add_argument("--qr", type=str, help="QR code content to generate and print")
    parser.add_argument("--caption", type=str, default="", help="Optional caption under QR code")
    parser.add_argument("--dither", choices=["floyd_steinberg", "atkinson", "bayer", "threshold"], default="floyd_steinberg", help="Dithering algorithm for images")
    parser.add_argument("--protocol", choices=["walkprint", "escpos"], default="walkprint", help="Protocol mode")
    parser.add_argument("--feed", type=int, default=3, help="Lines to feed after printing")

    args = parser.parse_args()
    driver = PrinterDriver()
    driver.protocol_mode = args.protocol

    if args.scan:
        print("[*] Scanning for Bluetooth LE devices (5 seconds)...")
        devices = await driver.scan_devices(timeout=5.0)
        if not devices:
            print("[!] No Bluetooth devices found. Ensure Bluetooth is ON and printer is powered on.")
            return
        print(f"[*] Found {len(devices)} device(s):")
        for idx, d in enumerate(devices):
            print(f"  [{idx+1}] {d.name or 'Unknown'} ({d.address})")
        return

    # Check print content
    to_print_img = None
    if args.text:
        to_print_img = render_text_to_image(args.text, target_width=PRINTER_WIDTH)
    elif args.file:
        if not os.path.exists(args.file):
            print(f"[!] File not found: {args.file}")
            return
        with open(args.file, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        to_print_img = render_text_to_image(content, target_width=PRINTER_WIDTH)
    elif args.image:
        if not os.path.exists(args.image):
            print(f"[!] Image not found: {args.image}")
            return
        src_img = Image.open(args.image)
        to_print_img = process_image(src_img, target_width=PRINTER_WIDTH, dither_method=args.dither)
    elif args.qr:
        to_print_img = generate_qr_image(args.qr, target_width=PRINTER_WIDTH, caption=args.caption)
    else:
        parser.print_help()
        return

    # Connect to device
    print("[*] Searching for printer...")
    devices = await driver.scan_devices(timeout=4.0)
    target = None

    if args.device:
        for d in devices:
            if args.device.lower() in (d.name or "").lower() or args.device.lower() in d.address.lower():
                target = d
                break
    else:
        # Auto-detect WalkPrint or similar
        for d in devices:
            name = (d.name or "").lower()
            if any(k in name for k in ["walk", "print", "cat", "mx", "gb01", "gb02", "yhk", "pos"]):
                target = d
                break

    if not target:
        if devices:
            print("[!] Target printer not automatically matched. Please specify --device. Discovered devices:")
            for d in devices:
                print(f"  - {d.name or 'Unknown'} ({d.address})")
        else:
            print("[!] No Bluetooth devices found.")
        return

    print(f"[*] Connecting to {target.name} ({target.address})...")
    ok = await driver.connect(target)
    if not ok:
        print("[!] Failed to connect or find write characteristic.")
        return

    print(f"[+] Connected! Sending print job...")
    rows = image_to_raw_bitmap_rows(to_print_img, PRINTER_WIDTH)
    
    def progress(cur, tot):
        pct = int((cur / tot) * 100)
        sys.stdout.write(f"\r[*] Printing: {pct}% ({cur}/{tot})")
        sys.stdout.flush()

    await driver.print_bitmap_rows(rows, progress_callback=progress)
    print("\n[+] Done printing!")
    await driver.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
