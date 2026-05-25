#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Generate WeChat official account cover image (900x383).
Edit line1/line2/keywords below before running."""

from PIL import Image, ImageDraw, ImageFont
import os, sys

# ========== EDIT THESE ==========
line1 = "雷军：八败两胜不丢人"
line2 = "再砸2000亿"
subtitle = "YU7十个月卖出23万辆  GT版纽北封王  雷军认输再亮剑"
keywords = ["23.35万起", "纽北最速SUV", "8败2胜"]
date_str = "2026.05.25  |  科技观察"
output_path = "C:/Users/Administrator/auto-content-factory/cover.png"
# ================================

W, H = 900, 383
img = Image.new('RGB', (W, H), (10, 10, 20))

# 1. Background gradient
for y in range(H):
    r = 10 + int((15 - 10) * y / H)
    g = 10 + int((60 - 10) * y / H)
    b = 20 + int((120 - 20) * y / H)
    for x in range(W):
        img.putpixel((x, y), (r, g, b))

# 2. Top-right glow
for y in range(H):
    for x in range(W):
        cx, cy = 750, 60
        dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
        if dist < 300:
            alpha = max(0, 1 - dist / 300) * 0.25
            r, g, b = img.getpixel((x, y))
            r = min(255, int(r + 100 * alpha))
            g = min(255, int(g + 80 * alpha))
            b = min(255, int(b + 160 * alpha))
            img.putpixel((x, y), (r, g, b))

# 3. Bottom red energy line
for y in range(H - 4, H):
    for x in range(W):
        r = int(200 + 55 * x / W)
        img.putpixel((x, y), (r, 20, 30))

# 4. Load Chinese font
font_paths = [
    'C:/Windows/Fonts/msyhbd.ttf',
    'C:/Windows/Fonts/simhei.ttf',
    'C:/Windows/Fonts/msyh.ttf',
]
title_font = sub_font = small_font = None
for fp in font_paths:
    if os.path.exists(fp):
        try:
            title_font = ImageFont.truetype(fp, 38)
            sub_font = ImageFont.truetype(fp, 20)
            small_font = ImageFont.truetype(fp, 15)
            break
        except:
            continue
if title_font is None:
    title_font = sub_font = small_font = ImageFont.load_default()

def text_width(text, font):
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0]

draw = ImageDraw.Draw(img)

# 5. Main title line 1
l1_w = text_width(line1, title_font)
l1_x = (W - l1_w) / 2
l1_y = 75
draw.text((l1_x + 2, l1_y + 2), line1, font=title_font, fill=(0, 0, 0))
draw.text((l1_x, l1_y), line1, font=title_font, fill=(255, 255, 255))

# 6. Main title line 2 (red)
l2_w = text_width(line2, title_font)
l2_x = (W - l2_w) / 2
l2_y = l1_y + 48
draw.text((l2_x + 2, l2_y + 2), line2, font=title_font, fill=(0, 0, 0))
draw.text((l2_x, l2_y), line2, font=title_font, fill=(255, 60, 60))

# 7. Subtitle
s_w = text_width(subtitle, sub_font)
s_x = (W - s_w) / 2
s_y = l2_y + 55
draw.text((s_x + 1, s_y + 1), subtitle, font=sub_font, fill=(0, 0, 0))
draw.text((s_x, s_y), subtitle, font=sub_font, fill=(180, 200, 230))

# 8. Footer keyword badges
footer_y = H - 65
kw_widths = [text_width(k, small_font) for k in keywords]
total_kw_w = sum(kw_widths) + (len(keywords) - 1) * 60
kw_start_x = (W - total_kw_w) / 2

for j, kw in enumerate(keywords):
    kw_x = kw_start_x + sum(kw_widths[:j]) + j * 60
    kw_w = kw_widths[j]
    for dy in range(-12, 28):
        for dx in range(-16, kw_w + 16):
            px, py = int(kw_x + dx), int(footer_y + dy)
            if 0 <= px < W and 0 <= py < H:
                r, g, b = img.getpixel((px, py))
                alpha2 = 0.35
                r = int(r + 30 * alpha2)
                g = int(g + 20 * alpha2)
                b = int(b + 60 * alpha2)
                img.putpixel((px, py), (r, g, b))
    draw.text((kw_x, footer_y), kw, font=small_font, fill=(255, 255, 255))

# 9. Date watermark
d_w = text_width(date_str, small_font)
draw.text(((W - d_w) / 2, H - 22), date_str, font=small_font, fill=(120, 140, 170))

img.save(output_path, 'PNG')
print(f"Cover saved: {output_path} ({W}x{H})")
