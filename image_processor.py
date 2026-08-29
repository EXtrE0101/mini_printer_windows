"""
Image processing and dithering module for 57mm / 58mm Thermal Printers (384 dots wide).
Includes automatic 6-line (144px) blank tear-off space at the bottom of every print.
"""

from typing import Tuple, List, Optional
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import qrcode
import numpy as np

# Standard thermal printer width in pixels (57mm / 58mm roll at 203 DPI)
PRINTER_WIDTH = 384

# 6 lines of 24 font size whitespace for clean tear-off (6 * 24 = 144 pixels)
TEAR_OFF_PADDING_PX = 144


def _append_tear_off_margin(image: Image.Image, padding_px: int = TEAR_OFF_PADDING_PX) -> Image.Image:
    """Append pure white blank space to the bottom of the image for clean paper cutting."""
    w, h = image.size
    new_h = h + padding_px
    canvas = Image.new("RGB", (w, new_h), color="white")
    canvas.paste(image.convert("RGB"), (0, 0))
    return canvas.convert("1")


def process_image(
    image: Image.Image,
    target_width: int = PRINTER_WIDTH,
    dither_method: str = "floyd_steinberg",
    brightness: float = 1.0,
    contrast: float = 1.0,
    threshold: int = 128,
    invert: bool = False,
    add_tear_off: bool = True,
) -> Image.Image:
    """Scale, adjust, and dither an image to a 1-bit black & white PIL Image with bottom cut space."""
    img = image.convert("RGB")

    orig_w, orig_h = img.size
    new_h = max(1, int(orig_h * (target_width / orig_w)))
    img = img.resize((target_width, new_h), Image.Resampling.LANCZOS)

    if brightness != 1.0:
        enhancer = ImageEnhance.Brightness(img)
        img = enhancer.enhance(brightness)
    if contrast != 1.0:
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(contrast)

    gray = img.convert("L")

    if dither_method == "floyd_steinberg":
        bw = gray.convert("1", dither=Image.Dither.FLOYDSTEINBERG)
    elif dither_method == "atkinson":
        bw = _dither_atkinson(gray)
    elif dither_method == "bayer":
        bw = _dither_bayer(gray)
    elif dither_method == "threshold":
        bw = gray.point(lambda p: 255 if p > threshold else 0, mode="1")
    else:
        bw = gray.convert("1", dither=Image.Dither.FLOYDSTEINBERG)

    if invert:
        bw = bw.point(lambda p: 255 if p == 0 else 0, mode="1")

    if add_tear_off:
        bw = _append_tear_off_margin(bw, TEAR_OFF_PADDING_PX)

    return bw


def _dither_atkinson(gray_img: Image.Image) -> Image.Image:
    arr = np.array(gray_img, dtype=np.float32)
    h, w = arr.shape

    for y in range(h):
        for x in range(w):
            old_val = arr[y, x]
            new_val = 255.0 if old_val > 127.5 else 0.0
            arr[y, x] = new_val
            err = (old_val - new_val) / 8.0

            if x + 1 < w:
                arr[y, x + 1] += err
            if x + 2 < w:
                arr[y, x + 2] += err
            if y + 1 < h:
                if x - 1 >= 0:
                    arr[y + 1, x - 1] += err
                arr[y + 1, x] += err
                if x + 1 < w:
                    arr[y + 1, x + 1] += err
            if y + 2 < h:
                arr[y + 2, x] += err

    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="L").convert("1")


def _dither_bayer(gray_img: Image.Image) -> Image.Image:
    bayer_matrix = np.array([
        [ 0,  8,  2, 10],
        [12,  4, 14,  6],
        [ 3, 11,  1,  9],
        [15,  7, 13,  5]
    ], dtype=np.float32) * (255.0 / 16.0)

    arr = np.array(gray_img, dtype=np.float32)
    h, w = arr.shape
    tile_h = (h + 3) // 4
    tile_w = (w + 3) // 4
    thresholds = np.tile(bayer_matrix, (tile_h, tile_w))[:h, :w]

    bw_arr = np.where(arr > thresholds, 255, 0).astype(np.uint8)
    return Image.fromarray(bw_arr, mode="L").convert("1")


def render_text_to_image(
    text: str,
    target_width: int = PRINTER_WIDTH,
    font_size: int = 24,
    align: str = "left",
    bold: bool = False,
    is_title: bool = False,
    add_divider: bool = False,
    invert: bool = False,
    line_spacing: int = 6,
    add_tear_off: bool = True,
) -> Image.Image:
    """Render formatted text into a 1-bit thermal print image with 6 lines of blank tear-off space."""
    try:
        font_name = "arialbd.ttf" if bold else "arial.ttf"
        font = ImageFont.truetype(font_name, font_size)
    except IOError:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", font_size)
        except IOError:
            font = ImageFont.load_default()

    lines = text.split("\n")
    wrapped_lines: List[str] = []
    dummy_img = Image.new("L", (target_width, 100), color=255)
    draw_test = ImageDraw.Draw(dummy_img)

    margin = 10
    max_text_width = target_width - (margin * 2)

    for line in lines:
        if not line:
            wrapped_lines.append("")
            continue

        words = line.split(" ")
        curr_line = ""
        for word in words:
            test_line = f"{curr_line} {word}".strip()
            bbox = draw_test.textbbox((0, 0), test_line, font=font)
            line_w = bbox[2] - bbox[0]
            if line_w <= max_text_width:
                curr_line = test_line
            else:
                if curr_line:
                    wrapped_lines.append(curr_line)
                curr_line = word
        if curr_line:
            wrapped_lines.append(curr_line)

    sample_bbox = draw_test.textbbox((0, 0), "Aj", font=font)
    line_h = (sample_bbox[3] - sample_bbox[1]) + line_spacing

    top_padding = 15
    # Extra 6 lines of 24 font size whitespace for clean paper cutting
    bottom_padding = TEAR_OFF_PADDING_PX if add_tear_off else 20
    divider_space = 20 if add_divider else 0
    total_height = top_padding + (len(wrapped_lines) * line_h) + divider_space + bottom_padding

    canvas = Image.new("L", (target_width, max(total_height, 60)), color=255)
    draw = ImageDraw.Draw(canvas)

    y = top_padding
    for w_line in wrapped_lines:
        if w_line:
            bbox = draw.textbbox((0, 0), w_line, font=font)
            tw = bbox[2] - bbox[0]
            if align == "center":
                x = (target_width - tw) // 2
            elif align == "right":
                x = target_width - margin - tw
            else:
                x = margin
            draw.text((x, y), w_line, fill=0, font=font)
        y += line_h

    if add_divider:
        y += 5
        draw.line([(margin, y), (target_width - margin, y)], fill=0, width=2)

    bw_image = canvas.convert("1")
    if invert:
        # Invert text only (keep the bottom tear-off whitespace white)
        text_zone = bw_image.crop((0, 0, target_width, total_height - bottom_padding))
        inv_zone = text_zone.point(lambda p: 255 if p == 0 else 0, mode="1")
        bw_image.paste(inv_zone, (0, 0))

    return bw_image


def generate_qr_image(
    data: str,
    target_width: int = PRINTER_WIDTH,
    box_size: int = 7,
    caption: str = "",
    add_tear_off: bool = True,
) -> Image.Image:
    """Generate centered QR code with 6 lines of tear-off whitespace at the bottom."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)

    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    qr_w, qr_h = qr_img.size
    max_qr_w = min(target_width - 20, qr_w)
    if qr_w != max_qr_w:
        qr_img = qr_img.resize((max_qr_w, max_qr_w), Image.Resampling.NEAREST)
        qr_w, qr_h = qr_img.size

    caption_height = 40 if caption else 0
    bottom_cut = TEAR_OFF_PADDING_PX if add_tear_off else 20
    total_h = qr_h + caption_height + bottom_cut + 20

    canvas = Image.new("RGB", (target_width, total_h), color="white")
    x_offset = (target_width - qr_w) // 2
    canvas.paste(qr_img, (x_offset, 10))

    if caption:
        draw = ImageDraw.Draw(canvas)
        try:
            font = ImageFont.truetype("arial.ttf", 18)
        except IOError:
            font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), caption, font=font)
        tw = bbox[2] - bbox[0]
        tx = (target_width - tw) // 2
        draw.text((tx, qr_h + 15), caption, fill="black", font=font)

    return canvas.convert("1")


def generate_calibration_strip(target_width: int = PRINTER_WIDTH, add_tear_off: bool = True) -> Image.Image:
    """Generate diagnostic strip with 6 lines of blank tear-off space at bottom."""
    height = 480
    bottom_cut = TEAR_OFF_PADDING_PX if add_tear_off else 0
    total_h = height + bottom_cut

    canvas = Image.new("L", (target_width, total_h), color=255)
    draw = ImageDraw.Draw(canvas)

    try:
        font_lg = ImageFont.truetype("arialbd.ttf", 22)
        font_md = ImageFont.truetype("arial.ttf", 16)
        font_sm = ImageFont.truetype("arial.ttf", 12)
    except IOError:
        font_lg = font_md = font_sm = ImageFont.load_default()

    draw.rectangle([(2, 2), (target_width - 3, height - 3)], outline=0, width=2)
    draw.rectangle([(6, 6), (target_width - 7, 42)], fill=0)
    draw.text((target_width // 2, 24), "WALKPRINT CALIBRATION", fill=255, font=font_lg, anchor="mm")

    draw.text((12, 52), f"Print Width: {target_width} dots (48 bytes/row)", fill=0, font=font_sm)
    draw.text((12, 70), "Density Calibration Patches:", fill=0, font=font_md)

    patch_w = (target_width - 30) // 5
    patch_h = 45
    densities = [0.2, 0.4, 0.6, 0.8, 1.0]

    for i, dens in enumerate(densities):
        px = 15 + (i * patch_w)
        py = 95
        draw.rectangle([(px, py), (px + patch_w - 4, py + patch_h)], outline=0, width=1)
        gray_val = int(255 * (1.0 - dens))
        draw.rectangle([(px + 2, py + 2), (px + patch_w - 6, py + patch_h - 2)], fill=gray_val)
        draw.text((px + (patch_w // 2) - 2, py + patch_h + 12), f"{int(dens*100)}%", fill=0, font=font_sm, anchor="mm")

    draw.line([(10, 175), (target_width - 10, 175)], fill=0, width=2)
    draw.text((12, 185), "Sharpness & Fine Detail Grid:", fill=0, font=font_md)
    grid_y = 210
    for offset in range(0, 120, 8):
        draw.line([(15 + offset, grid_y), (15 + offset, grid_y + 40)], fill=0, width=1 if offset % 16 == 0 else 2)
        draw.line([(150, grid_y + (offset // 3)), (target_width - 20, grid_y + (offset // 3))], fill=0, width=1)

    draw.line([(10, 275), (target_width - 10, 275)], fill=0, width=1)
    draw.text((12, 285), "Font Readability Test:", fill=0, font=font_md)
    draw.text((15, 310), "The quick brown fox jumps over 10pt", fill=0, font=font_sm)
    draw.text((15, 330), "The quick brown fox jumps 14pt", fill=0, font=font_md)
    draw.text((15, 355), "The quick brown fox 18pt", fill=0, font=font_lg)

    draw.rectangle([(15, 395), (target_width - 15, 415)], fill=0)
    draw.text((target_width // 2, 405), "FULL HEAD 100% BURN", fill=255, font=font_sm, anchor="mm")

    draw.text((target_width // 2, 445), "--- END OF DIAGNOSTIC TEST ---", fill=0, font=font_sm, anchor="mm")

    return canvas.convert("1", dither=Image.Dither.FLOYDSTEINBERG)


def image_to_raw_bitmap_rows(image: Image.Image, target_width: int = PRINTER_WIDTH) -> List[bytes]:
    """Convert a 1-bit PIL Image into a list of row bytearrays (each row is 48 bytes for 384 dots)."""
    img = image.convert("1")
    w, h = img.size
    if w != target_width:
        img = img.resize((target_width, int(h * (target_width / w))), Image.Resampling.NEAREST)
        w, h = img.size

    bytes_per_row = target_width // 8  # 48 bytes
    rows: List[bytes] = []
    pixels = img.load()

    for y in range(h):
        row_bytes = bytearray(bytes_per_row)
        for byte_idx in range(bytes_per_row):
            b = 0
            for bit in range(8):
                x = byte_idx * 8 + bit
                if pixels[x, y] == 0:  # Black pixel
                    b |= (1 << (7 - bit))
            row_bytes[byte_idx] = b
        rows.append(bytes(row_bytes))

    return rows
