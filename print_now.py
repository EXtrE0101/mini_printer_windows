import asyncio
from printer_driver import PrinterDriver
from image_processor import render_text_to_image, image_to_raw_bitmap_rows, PRINTER_WIDTH

async def main():
    print("[*] Connecting to Bluetooth Printer on COM4...")
    driver = PrinterDriver()
    driver.protocol_mode = "walkprint"

    ok = await driver.connect("COM4")
    if not ok:
        print("[!] Failed to connect to COM4.")
        return

    print(f"[+] Connected to: {driver.connected_device_name}")
    print("[*] Generating test note...")

    note_text = (
        "WALKPRINT STUDIO\n"
        "--------------------------------\n"
        "Bluetooth Printer Connected!\n"
        "Port: COM4 (Bluetooth Link)\n"
        "Width: 384 dots\n"
        "Status: Online & Ready\n"
        "--------------------------------\n"
        "Happy Printing!\n"
    )

    img = render_text_to_image(note_text, target_width=PRINTER_WIDTH, font_size=22, align="center", bold=True)
    rows = image_to_raw_bitmap_rows(img, PRINTER_WIDTH)

    print(f"[*] Sending {len(rows)} bitmap rows to thermal head...")

    def progress(cur, tot):
        pct = int((cur / tot) * 100)
        print(f"[*] Printing: {pct}% ({cur}/{tot})")

    await driver.print_bitmap_rows(rows, progress_callback=progress)
    print("[+] PRINT JOB COMPLETE!")
    await driver.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
