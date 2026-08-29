"""
Generate a modern thermal printer icon (app_icon.ico) with multi-resolution layers.
"""

from PIL import Image, ImageDraw

def create_printer_icon():
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    images = []

    for w, h in sizes:
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        scale = w / 256.0

        # Background rounded card / shadow
        bg_margin = int(12 * scale)
        bg_radius = int(48 * scale)
        draw.rounded_rectangle(
            [(bg_margin, bg_margin), (w - bg_margin, h - bg_margin)],
            radius=bg_radius,
            fill=(37, 99, 235, 255)  # Modern Blue #2563EB
        )

        # Printer Body (White / Off-white box)
        p_x0, p_y0 = int(45 * scale), int(75 * scale)
        p_x1, p_y1 = int(211 * scale), int(215 * scale)
        draw.rounded_rectangle(
            [(p_x0, p_y0), (p_x1, p_y1)],
            radius=int(24 * scale),
            fill=(255, 255, 255, 255)
        )

        # Thermal Paper Roll exiting the top
        pap_x0, pap_y0 = int(70 * scale), int(35 * scale)
        pap_x1, pap_y1 = int(186 * scale), int(85 * scale)
        draw.rounded_rectangle(
            [(pap_x0, pap_y0), (pap_x1, pap_y1)],
            radius=int(8 * scale),
            fill=(243, 244, 246, 255),
            outline=(209, 213, 219, 255),
            width=max(1, int(2 * scale))
        )

        # Lines on the paper
        draw.line([(int(85 * scale), int(50 * scale)), (int(171 * scale), int(50 * scale))], fill=(156, 163, 175, 255), width=max(1, int(3 * scale)))
        draw.line([(int(85 * scale), int(62 * scale)), (int(145 * scale), int(62 * scale))], fill=(156, 163, 175, 255), width=max(1, int(3 * scale)))

        # Printer paper exit slot
        slot_x0, slot_y0 = int(60 * scale), int(82 * scale)
        slot_x1, slot_y1 = int(196 * scale), int(92 * scale)
        draw.rounded_rectangle([(slot_x0, slot_y0), (slot_x1, slot_y1)], radius=int(4 * scale), fill=(31, 41, 55, 255))

        # Power LED (Glowing green)
        led_x = int(75 * scale)
        led_y = int(185 * scale)
        led_r = int(10 * scale)
        draw.ellipse([(led_x, led_y), (led_x + led_r, led_y + led_r)], fill=(16, 185, 129, 255))

        # Bluetooth Symbol / Status Line
        bt_line_x0 = int(105 * scale)
        bt_line_x1 = int(195 * scale)
        bt_line_y = int(190 * scale)
        draw.line([(bt_line_x0, bt_line_y), (bt_line_x1, bt_line_y)], fill=(229, 231, 235, 255), width=max(1, int(4 * scale)))

        images.append(img)

    images[0].save("app_icon.ico", format="ICO", sizes=[(s[0], s[1]) for s in sizes], append_images=images[1:])
    print("[+] Generated app_icon.ico successfully!")

if __name__ == "__main__":
    create_printer_icon()
