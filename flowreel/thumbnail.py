"""Cover generator: one 16:9 landscape and one 3:4 portrait (Douyin) cover from a keyframe."""
import argparse
import math
import os
from PIL import Image, ImageDraw, ImageFont


def draw_star(draw, cx, cy, r_outer, r_inner, fill):
    pts = []
    for i in range(10):
        ang = math.radians(i * 36 - 90)
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=fill)


def has_cjk(text):
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def load_font(size, prefer_cjk=False):
    cjk_fonts = [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf"]
    latin_fonts = [r"C:\Windows\Fonts\ARLRDBD.TTF", r"C:\Windows\Fonts\comicbd.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
    candidates = (cjk_fonts + latin_fonts) if prefer_cjk else (latin_fonts + cjk_fonts)
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_outlined_text(draw, xy, text, font, fill, outline="#FFFFFF", stroke_w=12):
    x, y = xy
    draw.text((x + 5, y + 7), text, font=font, fill=(28, 18, 58, 160), stroke_width=stroke_w, stroke_fill=(28, 18, 58, 160))
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_w, stroke_fill=outline)


def build_16x9(src_path, out_path, brand, title_top, title_main, tag):
    im = Image.open(src_path).convert("RGBA").resize((1920, 1080), Image.Resampling.LANCZOS)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # Top-left brand pill with vector stars
    draw.rounded_rectangle((54, 48, 595, 136), radius=44, fill=(255, 89, 94, 245), outline=(255, 255, 255, 255), width=7)
    draw_star(draw, 98, 92, 20, 9, (255, 224, 102, 255))
    draw_star(draw, 551, 92, 20, 9, (255, 224, 102, 255))
    f_b = load_font(42, has_cjk(brand))
    bb = draw.textbbox((0, 0), brand, font=f_b)
    draw.text((324 - (bb[2] - bb[0]) // 2, 68), brand, font=f_b, fill=(255, 255, 255, 255))

    # Big vibrant titles on left safe zone
    draw_outlined_text(draw, (64, 185), title_top, load_font(136, has_cjk(title_top)), "#FF595E", stroke_w=14)
    draw_outlined_text(draw, (64, 365), title_main, load_font(102, has_cjk(title_main)), "#1982C4", stroke_w=12)

    # Bottom-left pill (only when a tag line is given)
    if tag:
        f_t = load_font(44, has_cjk(tag))
        bbt = draw.textbbox((0, 0), tag, font=f_t)
        pill_w = max(580, (bbt[2] - bbt[0]) + 90)
        draw.rounded_rectangle((58, 540, 58 + pill_w, 628), radius=44, fill=(255, 253, 247, 242), outline=(255, 209, 102, 255), width=7)
        draw.text((100, 560), tag, font=f_t, fill=(65, 45, 115, 255))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    Image.alpha_composite(im, ov).convert("RGB").save(out_path, "PNG", optimize=True)
    print(f"Saved 16:9 cover: {out_path}")


def build_3x4(src_path, out_path, brand, title_top, title_main, tag, focus_x=0.67):
    im = Image.open(src_path).convert("RGBA")
    w, h = im.size
    crop_w = int(h * 3 / 4)
    cx = int(w * focus_x)
    left = max(0, min(w - crop_w, cx - crop_w // 2))
    cropped = im.crop((left, 0, left + crop_w, h)).resize((1080, 1440), Image.Resampling.LANCZOS)

    ov = Image.new("RGBA", (1080, 1440), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)

    # Top centered brand pill
    draw.rounded_rectangle((170, 54, 910, 148), radius=47, fill=(255, 89, 94, 245), outline=(255, 255, 255, 255), width=8)
    draw_star(draw, 224, 101, 24, 11, (255, 224, 102, 255))
    draw_star(draw, 856, 101, 24, 11, (255, 224, 102, 255))
    f_b = load_font(48, has_cjk(brand))
    bb = draw.textbbox((0, 0), brand, font=f_b)
    draw.text((540 - (bb[2] - bb[0]) // 2, 74), brand, font=f_b, fill=(255, 255, 255, 255))

    # Centered big title lines in upper sky area
    f1 = load_font(126, has_cjk(title_top))
    bb1 = draw.textbbox((0, 0), title_top, font=f1)
    draw_outlined_text(draw, (540 - (bb1[2] - bb1[0]) // 2, 180), title_top, f1, "#FF595E", stroke_w=14)

    f2 = load_font(92, has_cjk(title_main))
    bb2 = draw.textbbox((0, 0), title_main, font=f2)
    draw_outlined_text(draw, (540 - (bb2[2] - bb2[0]) // 2, 336), title_main, f2, "#1982C4", stroke_w=12)

    # Bottom pill
    if tag:
        draw.rounded_rectangle((100, 1275, 980, 1375), radius=50, fill=(255, 253, 247, 245), outline=(255, 209, 102, 255), width=8)
        f_t = load_font(46, has_cjk(tag))
        bb3 = draw.textbbox((0, 0), tag, font=f_t)
        draw.text((540 - (bb3[2] - bb3[0]) // 2, 1296), tag, font=f_t, fill=(58, 40, 110, 255))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    Image.alpha_composite(cropped, ov).convert("RGB").save(out_path, "PNG", optimize=True)
    print(f"Saved 3:4 Douyin cover: {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Build 16:9 + 3:4 covers in one step")
    parser.add_argument("--src", required=True, help="Background scene keyframe image")
    parser.add_argument("--out", help="Legacy alias for --out-16x9")
    parser.add_argument("--out-16x9", help="Output 1920x1080 landscape PNG path")
    parser.add_argument("--out-3x4", help="Output 1080x1440 vertical Douyin PNG path")
    parser.add_argument("--focus-x", type=float, default=0.67, help="Horizontal focus ratio (0..1) for 3:4 crop")
    parser.add_argument("--brand", default="YOUR BRAND")
    parser.add_argument("--title-top", required=True)
    parser.add_argument("--title-main", required=True)
    parser.add_argument("--tag", default="")
    args = parser.parse_args()

    out_16 = args.out_16x9 or args.out
    if out_16:
        build_16x9(args.src, out_16, args.brand, args.title_top, args.title_main, args.tag)
    if args.out_3x4:
        build_3x4(args.src, args.out_3x4, args.brand, args.title_top, args.title_main, args.tag, focus_x=args.focus_x)
    if not out_16 and not args.out_3x4:
        raise SystemExit("Provide --out-16x9 and/or --out-3x4")


if __name__ == "__main__":
    main()
