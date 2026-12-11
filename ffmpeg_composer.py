"""
ffmpeg_composer.py — Pure-FFmpeg Video Rendering Engine for YouTube Shorts.

Replaces MoviePy's slow Python frame-by-frame loop and fragile FFmpegInfosParser
with direct FFmpeg filtergraphs:
  1. Pure FFmpeg rendering (immune to FFmpeg 7/8 Stream group parser bugs, ~5-10x faster on CI CPUs).
  2. A/B 50/50 mid-scene visual splits (swaps between two Pexels clips inside one narration chunk).
  3. Native FFmpeg `xfade` transitions (`fade`, `diagbr`, `diagtl`).
  4. Optional mascot/avatar clip injection into middle scenes (`assets/avatar/avatars.mp4`).
"""

import html
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
from PIL import Image, ImageDraw, ImageFont

from config import (
    ASSETS_DIR,
    FONTS_DIR,
    OUTPUT_DIR,
    ENABLE_WATERMARK,
    ENABLE_AI_DISCLOSURE_LABEL,
    ENABLE_AB_SPLIT_VISUALS,
    ENABLE_AVATAR_INJECTION,
    ENABLE_CIRCULAR_AVATAR_PIP,
    ENABLE_KINETIC_CAPTIONS,
    ENABLE_HYPERFRAMES_FULL_MOTION,
    ENABLE_HYPERFRAMES_HERO_SCENES,
    AVATAR_VIDEO_DIR,
    AVATAR_CURSOR_FILE,
    AVATAR_PIP_SIZE,
    AVATAR_PIP_START_SEC,
    AVATAR_VIDEO_PATH,
    AVATAR_CROP_BOTTOM_PX,
)
from infographic_gen import get_font_for_text

FRAME_W, FRAME_H = 1080, 1920
CAPTION_W, CAPTION_H = 1080, 340
CAPTION_Y = 1100  # Cleanly above the right-bottom Avatar PiP (y=1460..1720) and Shorts UI
FPS = 30
XFADE_TRANSITIONS = ["fade", "diagbr", "diagtl"]
DEFAULT_XFADE_DURATION = 0.35


def _run_ffmpeg(cmd, desc="ffmpeg"):
    """Runs an FFmpeg command and raises RuntimeError with stderr tail on failure."""
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        err_tail = (res.stderr or "").strip().splitlines()[-12:]
        raise RuntimeError(f"{desc} failed (exit {res.returncode}):\n" + "\n".join(err_tail))
    return res


def probe_duration(filepath: str) -> float:
    """Returns media duration in seconds using ffprobe (immune to MoviePy parser bugs)."""
    try:
        res = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                filepath,
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode == 0 and res.stdout.strip():
            return float(res.stdout.strip())
    except Exception:
        pass
    return 0.0


def _build_static_overlay_png(out_png: str, accent_color=(0, 212, 255)):
    """
    Renders a single transparent 1080x1920 RGBA overlay PNG once (takes ~15ms):
      - Subtle top & bottom readability gradient
      - Channel watermark ('Simple Tips by VJ')
      - AI disclosure pill ('AI HUMAN-IN-THE-LOOP PRODUCTION')
    """
    img = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Subtle bottom gradient for clean visual framing
    grad_h = 340
    for y in range(grad_h):
        alpha = int(110 * (y / grad_h) ** 1.6)
        draw.line([(0, FRAME_H - grad_h + y), (FRAME_W, FRAME_H - grad_h + y)], fill=(0, 0, 0, alpha))

    # Top subtle gradient behind watermark
    top_h = 260
    for y in range(top_h):
        alpha = int(85 * (1.0 - y / top_h) ** 1.4)
        draw.line([(0, y), (FRAME_W, y)], fill=(0, 0, 0, alpha))

    if ENABLE_WATERMARK:
        header_font = get_font_for_text("Simple Tips by VJ", 38, "bold")
        text_x = 50
        text_y = 48 if FRAME_W > FRAME_H else 220
        draw.text((text_x + 2, text_y + 2), "Simple Tips by VJ", fill=(10, 10, 15, 185), font=header_font)
        draw.text((text_x, text_y), "Simple Tips by VJ", fill=(255, 255, 255, 150), font=header_font)

    if ENABLE_AI_DISCLOSURE_LABEL:
        ai_text = "AI HUMAN-IN-THE-LOOP PRODUCTION"
        ai_font = get_font_for_text(ai_text, 22, "bold")
        ai_bbox = ai_font.getbbox(ai_text)
        ai_w = ai_bbox[2] - ai_bbox[0]
        ai_h = ai_bbox[3] - ai_bbox[1]
        padding = 20
        ai_x = FRAME_W - ai_w - padding
        ai_y = FRAME_H - ai_h - padding - 10
        pill_padding = 12
        draw.rounded_rectangle(
            [ai_x - pill_padding, ai_y - pill_padding, ai_x + ai_w + pill_padding, ai_y + ai_h + pill_padding],
            radius=8,
            fill=(0, 0, 0, 150),
        )
        draw.text((ai_x + 1, ai_y + 1), ai_text, fill=(0, 0, 0, 180), font=ai_font)
        draw.text((ai_x, ai_y), ai_text, fill=(255, 255, 255, 179), font=ai_font)

    img.save(out_png, "PNG")
    return out_png


def _build_progress_bar_png(out_png: str, color=(0, 212, 255), height=6):
    """Creates a solid 1080xH accent bar PNG that FFmpeg slides smoothly across the bottom."""
    r, g, b = color
    bar = Image.new("RGBA", (FRAME_W, height), (r, g, b, 235))
    bar.save(out_png, "PNG")
    return out_png


def pick_next_avatar_video(video_dir: str = None, cursor_file: str = None) -> str | None:
    """
    Sequentially rotates through all `assets/video/*.mp4` presenter clips so every Short
    gets a fresh avatar video at $0 cost (no Kaggle GPU needed).
    Persists cursor state in `logs/avatar_video_cursor.json`.
    """
    vdir = video_dir or AVATAR_VIDEO_DIR
    if not vdir or not os.path.isdir(vdir):
        return None
    mp4s = sorted(
        os.path.join(vdir, f)
        for f in os.listdir(vdir)
        if f.lower().endswith(".mp4") and not f.startswith(".")
    )
    if not mp4s:
        return None

    cfile = cursor_file or AVATAR_CURSOR_FILE
    idx = 0
    try:
        if os.path.exists(cfile):
            with open(cfile, "r", encoding="utf-8") as f:
                state = json.load(f)
            idx = int(state.get("next_index", 0)) % len(mp4s)
    except Exception:
        idx = 0

    chosen = mp4s[idx]
    next_idx = (idx + 1) % len(mp4s)
    try:
        os.makedirs(os.path.dirname(cfile), exist_ok=True)
        with open(cfile, "w", encoding="utf-8") as f:
            json.dump(
                {"next_index": next_idx, "last_file": os.path.basename(chosen), "total": len(mp4s)},
                f,
                indent=2,
            )
    except Exception:
        pass
    print(f"🎭 [Avatar Rotation] Selected {os.path.basename(chosen)} ({idx + 1}/{len(mp4s)})")
    return chosen


def _build_circular_pip_assets(work_dir: str, size: int = 250, accent_color=(0, 212, 255)) -> tuple[str, str, str]:
    """
    Pre-renders crisp anti-aliased PNG assets for the right-center circular audio-reactive PiP:
      - mask_png:  `size x size` circular grayscale mask (for fast FFmpeg alphamerge)
      - ring_png:  `(size+30) x (size+30)` crisp circular accent border + shadow
      - pulse_png: `(size+30) x (size+30)` outer glowing audio-reactive speaking halo
    """
    from PIL import ImageFilter
    r, g, b = accent_color
    ss = 4  # 4x supersampling for silky anti-aliased edges

    # 1. Circular alpha mask (size x size)
    mask_hi = Image.new("L", (size * ss, size * ss), 0)
    md = ImageDraw.Draw(mask_hi)
    pad_m = 4 * ss
    md.ellipse([pad_m, pad_m, size * ss - pad_m, size * ss - pad_m], fill=255)
    mask_img = mask_hi.resize((size, size), Image.LANCZOS)
    mask_png = os.path.join(work_dir, "avatar_mask.png")
    mask_img.save(mask_png, "PNG")

    # 2. Crisp border ring + subtle drop shadow ((size+30) x (size+30))
    pad = 15
    ring_sz = size + pad * 2
    ring_hi = Image.new("RGBA", (ring_sz * ss, ring_sz * ss), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring_hi)
    p1 = (pad + 2) * ss
    p2 = (ring_sz - pad - 2) * ss
    rd.ellipse([p1, p1, p2, p2], outline=(r, g, b, 245), width=5 * ss)
    ring_img = ring_hi.resize((ring_sz, ring_sz), Image.LANCZOS)
    ring_png = os.path.join(work_dir, "avatar_ring_base.png")
    ring_img.save(ring_png, "PNG")

    # 3. Audio-reactive glowing speaking halo ((size+30) x (size+30))
    pulse_img = Image.new("RGBA", (ring_sz, ring_sz), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pulse_img)
    pd.ellipse([6, 6, ring_sz - 6, ring_sz - 6], outline=(r, g, b, 220), width=10)
    pulse_img = pulse_img.filter(ImageFilter.GaussianBlur(radius=5))
    pulse_png = os.path.join(work_dir, "avatar_ring_pulse.png")
    pulse_img.save(pulse_png, "PNG")

    return mask_png, ring_png, pulse_png


def _build_avatar_three_windows(audio_duration: float, start_sec: float = 2.2) -> tuple[list[tuple[float, float]], str]:
    """
    Computes exactly 3 non-overlapping avatar PiP appearance windows across the video:
      1. Start  (just after the initial hook, e.g. 2.2s - 5.7s)
      2. Middle (centered at 50% of audio_duration)
      3. End    (final ~3.8s CTA/closing beat)
    Returns (windows_list, ffmpeg_enable_expr).
    """
    dur = max(1.0, float(audio_duration))
    # For very short test clips (<10s), scale window duration so all 3 windows stay distinct
    win_dur = min(3.5, max(0.8, dur * 0.14))
    s1 = min(start_sec, max(0.0, dur * 0.10)) if dur < 10.0 else float(start_sec)
    e1 = min(dur, s1 + win_dur)

    mid_center = dur * 0.50
    s2 = max(e1 + 0.25, mid_center - win_dur / 2.0)
    e2 = min(dur, s2 + win_dur)

    s3 = max(e2 + 0.25, dur - win_dur - 0.3)
    e3 = dur

    windows = []
    for a, b in ((s1, e1), (s2, e2), (s3, e3)):
        if b - a >= 0.25:
            windows.append((round(a, 2), round(b, 2)))
    if not windows:
        windows = [(0.0, round(dur, 2))]

    expr = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in windows)
    return windows, f"gt({expr},0)"


def _build_speaking_pulse_enable(subtitle_chunks: list, visible_expr: str) -> str:
    """
    Returns an FFmpeg `enable` expression that pulses the outer speaking halo ring
    ONLY while the avatar is visible (during the 3 start/middle/end windows) AND
    the narrator is actively speaking.
    """
    windows = []
    for ch in subtitle_chunks or []:
        words = ch.get("words") or []
        if words:
            for w in words:
                ws = max(0.0, float(w.get("start", 0.0)))
                we = float(w.get("end", ws + 0.15))
                if we > ws:
                    windows.append((ws, we))
        else:
            cs = max(0.0, float(ch.get("start", 0.0)))
            ce = float(ch.get("end", cs + float(ch.get("duration", 1.5))))
            if ce > cs:
                windows.append((cs, ce))

    if not windows:
        return f"({visible_expr})*gt(sin(t*14),0)"

    windows.sort()
    merged = [list(windows[0])]
    for ws, we in windows[1:]:
        if ws <= merged[-1][1] + 0.12:
            merged[-1][1] = max(merged[-1][1], we)
        else:
            merged.append([ws, we])

    clauses = [f"between(t,{a:.2f},{b:.2f})" for a, b in merged[:18]]
    active_expr = "+".join(clauses)
    return f"({visible_expr})*gt({active_expr},0)*gt(sin(t*14),-0.25)"


def _append_circular_avatar_pip(
    cmd: list,
    filter_parts: list,
    cur_v: str,
    next_in_idx: int,
    work_dir: str,
    subtitle_chunks: list,
    audio_duration: float,
    accent_color: tuple,
    script_json: dict = None,
) -> tuple[str, int]:
    """
    Appends the right-center circular 250x250 audio-reactive avatar PiP (delayed to 2.2s
    to preserve Frame 0) to an FFmpeg filtergraph. Returns (updated_video_label, next_input_idx).
    """
    if not ENABLE_CIRCULAR_AVATAR_PIP:
        return cur_v, next_in_idx

    meta = script_json or {}
    avatar_path = None
    for cand in (meta.get("kaggle_lipsync_path"), meta.get("avatar_video_path")):
        if cand and os.path.exists(cand):
            avatar_path = cand
            break
    if not avatar_path:
        avatar_path = pick_next_avatar_video()
    if not avatar_path or not os.path.exists(avatar_path):
        return cur_v, next_in_idx

    size = int(AVATAR_PIP_SIZE)
    start_sec = float(AVATAR_PIP_START_SEC)
    if audio_duration <= start_sec + 0.4:
        return cur_v, next_in_idx

    # Right-bottom position (adapts cleanly to both 9:16 Shorts 1080x1920 and 16:9 Longform 1920x1080)
    is_landscape = FRAME_W > FRAME_H
    pip_x = FRAME_W - size - (48 if is_landscape else 36)
    pip_y = FRAME_H - size - (60 if is_landscape else 200)
    ring_pad = 15
    ring_x = pip_x - ring_pad
    ring_y = pip_y - ring_pad

    mask_png, ring_png, pulse_png = _build_circular_pip_assets(work_dir, size=size, accent_color=accent_color)
    pip_windows, visible_enable = _build_avatar_three_windows(audio_duration, start_sec=start_sec)
    pulse_enable = _build_speaking_pulse_enable(subtitle_chunks, visible_enable)

    av_idx = next_in_idx
    mask_idx = next_in_idx + 1
    ring_idx = next_in_idx + 2
    pulse_idx = next_in_idx + 3

    cmd.extend(["-stream_loop", "-1", "-i", avatar_path])
    cmd.extend(["-loop", "1", "-i", mask_png])
    cmd.extend(["-loop", "1", "-i", ring_png])
    cmd.extend(["-loop", "1", "-i", pulse_png])

    # Top-aligned portrait square crop (y=1% from top, side=92% of min(iw,ih)):
    # Keeps full hair on head (y=4%) + entire face (y=17%..40%) dead-centered inside the circle!
    filter_parts.append(
        f"[{av_idx}:v:0]crop='min(iw,ih)*0.92':'min(iw,ih)*0.92':'(iw-min(iw,ih)*0.92)/2':'ih*0.01',"
        f"scale={size}:{size}:flags=lanczos,fps={FPS},format=rgba,setsar=1[av_sq]"
    )
    filter_parts.append(f"[{mask_idx}:v]format=gray[av_m]")
    filter_parts.append("[av_sq][av_m]alphamerge[av_circ]")
    filter_parts.append(
        f"{cur_v}[{pulse_idx}:v]overlay={ring_x}:{ring_y}:shortest=1:enable='{pulse_enable}'[v_pip_p]"
    )
    filter_parts.append(
        f"[v_pip_p][av_circ]overlay={pip_x}:{pip_y}:shortest=1:enable='{visible_enable}'[v_pip_a]"
    )
    filter_parts.append(
        f"[v_pip_a][{ring_idx}:v]overlay={ring_x}:{ring_y}:shortest=1:enable='{visible_enable}'[v_pip_out]"
    )
    win_str = ", ".join(f"{a:.1f}-{b:.1f}s" for a, b in pip_windows)
    print(f"🎭 [ffmpeg_composer] Right-bottom circular PiP (3x: {win_str}): {os.path.basename(avatar_path)} @ ({pip_x},{pip_y})")
    return "[v_pip_out]", next_in_idx + 4


def _format_caption_html(text: str) -> str:
    """
    Escapes caption text for HTML and highlights numbers / punchy English tokens
    inside conversational Tamil/Tanglish lines.
    """
    escaped = html.escape(str(text or "").strip())
    # Highlight numbers (e.g. 0.2, 1,600, 50%, 3) and Latin emphasis words (3+ chars)
    highlighted = re.sub(
        r"(\b\d[\d,\.]*%?\b|\b[A-Za-z][A-Za-z0-9\-]{2,}\b)",
        r'<span class="hl">\1</span>',
        escaped,
    )
    return highlighted


def _render_captions_playwright_python(caption_items: list, accent_color: tuple) -> bool:
    """
    Renders all Tamil caption PNGs in a single Chromium page via Python Playwright.
    Produces 100% browser-grade HarfBuzz Tamil uyirmei ligature shaping.
    Returns True if all items were rendered, False if Python Playwright is unavailable.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False

    r, g, b = accent_color
    tamil_font = os.path.abspath(os.path.join(FONTS_DIR, "NotoSansTamil-Bold.ttf"))
    latin_font = os.path.abspath(os.path.join(FONTS_DIR, "Montserrat-ExtraBold.ttf"))
    tamil_font_url = f"file://{tamil_font}"
    latin_font_url = f"file://{latin_font}"

    base_html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @font-face {{
    font-family: 'NotoSansTamil';
    src: url('{tamil_font_url}') format('truetype');
    font-weight: 700;
    font-style: normal;
  }}
  @font-face {{
    font-family: 'MontserratExtraBold';
    src: url('{latin_font_url}') format('truetype');
    font-weight: 800;
    font-style: normal;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {CAPTION_W}px;
    height: {CAPTION_H}px;
    background: transparent;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .pill {{
    max-width: {int(CAPTION_W * 0.86)}px;
    padding: 20px 36px;
    border-radius: 24px;
    background: rgba(10, 12, 20, 0.76);
    border: 2.5px solid rgba({r}, {g}, {b}, 0.65);
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.65);
    text-align: center;
  }}
  .caption {{
    font-family: 'NotoSansTamil', 'MontserratExtraBold', sans-serif;
    font-weight: 800;
    color: #FFFFFF;
    line-height: 1.38;
    letter-spacing: 0.2px;
    text-shadow:
      -2px -2px 0 rgba(0, 0, 0, 0.92),
       2px -2px 0 rgba(0, 0, 0, 0.92),
      -2px  2px 0 rgba(0, 0, 0, 0.92),
       2px  2px 0 rgba(0, 0, 0, 0.92),
       0px  4px 10px rgba(0, 0, 0, 0.85);
    word-break: break-word;
  }}
  .hl {{
    color: rgb({r}, {g}, {b});
  }}
</style>
</head>
<body>
  <div class="pill"><div id="cap" class="caption"></div></div>
</body>
</html>"""

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": CAPTION_W, "height": CAPTION_H})
            page.set_content(base_html, wait_until="load")
            page.evaluate("() => document.fonts.ready")
            for item in caption_items:
                raw_text = item["text"]
                n_chars = len(raw_text)
                font_px = 52 if n_chars <= 48 else (44 if n_chars <= 80 else 38)
                inner = _format_caption_html(raw_text)
                page.evaluate(
                    "([htmlStr, px]) => { const el = document.getElementById('cap'); el.style.fontSize = px + 'px'; el.innerHTML = htmlStr; }",
                    [inner, font_px],
                )
                page.screenshot(path=item["png_path"], omit_background=True)
            browser.close()
        return True
    except Exception as e:
        print(f"⚠️ [ffmpeg_composer] Playwright Tamil caption render failed: {e}")
        return False


def _render_captions_pillow(caption_items: list, accent_color: tuple) -> bool:
    """
    Fallback Tamil caption renderer using Pillow + NotoSansTamil-Bold.ttf
    (automatically uses libraqm complex-script shaping when installed).
    """
    from PIL import features as pil_features

    has_raqm = pil_features.check("raqm")
    if not has_raqm:
        print("⚠️ [ffmpeg_composer] Pillow libraqm not available — Tamil vowel ligatures may render imperfectly in fallback mode.")

    tamil_font_path = os.path.join(FONTS_DIR, "NotoSansTamil-Bold.ttf")
    r, g, b = accent_color

    def _wrap_text(draw, text, font, max_w):
        words = text.split()
        lines, cur = [], ""
        for w in words:
            test = f"{cur} {w}".strip()
            bb = draw.textbbox((0, 0), test, font=font)
            if (bb[2] - bb[0]) <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines[:3]

    for item in caption_items:
        text = item["text"]
        font_px = 50 if len(text) <= 48 else (42 if len(text) <= 80 else 36)
        try:
            font = ImageFont.truetype(tamil_font_path, font_px) if os.path.exists(tamil_font_path) else get_font_for_text(text, font_px, "bold")
        except Exception:
            font = ImageFont.load_default()

        img = Image.new("RGBA", (CAPTION_W, CAPTION_H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        lines = _wrap_text(draw, text, font, max_w=880)

        line_metrics = []
        total_h = 0
        max_line_w = 0
        line_gap = 14
        for ln in lines:
            bb = draw.textbbox((0, 0), ln, font=font)
            lw, lh = bb[2] - bb[0], bb[3] - bb[1]
            line_metrics.append((ln, lw, lh, bb[1]))
            max_line_w = max(max_line_w, lw)
            total_h += lh
        total_h += line_gap * max(0, len(lines) - 1)

        pad_x, pad_y = 36, 22
        pill_w = min(CAPTION_W - 60, max_line_w + pad_x * 2)
        pill_h = min(CAPTION_H - 20, total_h + pad_y * 2)
        px1 = (CAPTION_W - pill_w) // 2
        py1 = (CAPTION_H - pill_h) // 2
        draw.rounded_rectangle(
            [px1, py1, px1 + pill_w, py1 + pill_h],
            radius=24,
            fill=(10, 12, 20, 195),
            outline=(r, g, b, 170),
            width=3,
        )

        cur_y = py1 + (pill_h - total_h) // 2
        for ln, lw, lh, top_off in line_metrics:
            tx = (CAPTION_W - lw) // 2
            ty = cur_y - top_off
            draw.text(
                (tx, ty),
                ln,
                font=font,
                fill=(255, 255, 255, 255),
                stroke_width=3,
                stroke_fill=(0, 0, 0, 235),
            )
            cur_y += lh + line_gap

        img.save(item["png_path"], "PNG")
    return True


def _render_tamil_caption_overlays(subtitle_chunks: list, work_dir: str, audio_duration: float, accent_color: tuple, skip_indices: set = None) -> list:
    """
    Renders one transparent 1080x380 PNG per chunk with text, using Playwright HTML/CSS
    for perfect Tamil uyirmei ligature shaping (falling back to Pillow + libraqm).
    Returns list of dicts: {png_path, start, end}.
    """
    if not ENABLE_KINETIC_CAPTIONS:
        return []
    skip_indices = skip_indices or set()

    caption_items = []
    num_chunks = len(subtitle_chunks)
    for i, chunk in enumerate(subtitle_chunks):
        if i in skip_indices:
            continue
        text = str(chunk.get("text") or chunk.get("narration") or "").strip()
        if not text:
            continue
        c_start = max(0.0, float(chunk.get("start", 0.0)))
        if "end" in chunk and chunk.get("end") is not None:
            c_end = float(chunk["end"])
        elif i < num_chunks - 1:
            c_end = float(subtitle_chunks[i + 1].get("start", c_start + float(chunk.get("duration", 2.0))))
        else:
            c_end = float(audio_duration)
        c_end = min(float(audio_duration), max(c_start + 0.25, c_end))
        caption_items.append({
            "text": text,
            "start": c_start,
            "end": c_end,
            "png_path": os.path.join(work_dir, f"cap_{i:03d}.png"),
        })

    if not caption_items:
        return []

    if _render_captions_playwright_python(caption_items, accent_color):
        print(f"🔤 [ffmpeg_composer] Rendered {len(caption_items)} Tamil captions via Playwright HTML/CSS (HarfBuzz shaping).")
        return caption_items

    _render_captions_pillow(caption_items, accent_color)
    print(f"🔤 [ffmpeg_composer] Rendered {len(caption_items)} Tamil captions via Pillow fallback.")
    return caption_items


def _render_scene_segment(
    out_path: str,
    seg_dur: float,
    visual_path: str = None,
    visual_path_b: str = None,
    is_avatar: bool = False,
    avatar_path: str = None,
    scene_idx: int = 0,
):
    """
    Renders a single normalized 1080x1920 @ 30fps silent H.264 scene segment using pure FFmpeg.
    Supports:
      - Avatar/mascot injection (with optional bottom watermark crop)
      - A/B 50/50 mid-scene visual split (Video A -> Video B)
      - Single video clip (looped & cropped to 9:16)
      - Still image clip (smooth FFmpeg Ken Burns zoompan)
      - Fallback dark slate color clip
    """
    seg_dur = max(0.5, float(seg_dur))
    norm_vf = (
        f"scale={FRAME_W}:{FRAME_H}:force_original_aspect_ratio=increase,"
        f"crop={FRAME_W}:{FRAME_H},fps={FPS},format=yuv420p,setsar=1"
    )
    enc_flags = [
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", str(FPS), "-an", "-dn",
    ]

    # 1. Avatar / Mascot Mode
    if is_avatar and avatar_path and os.path.exists(avatar_path):
        crop_filter = f"crop=iw:ih-{AVATAR_CROP_BOTTOM_PX}:0:0," if AVATAR_CROP_BOTTOM_PX > 0 else ""
        vf = f"trim=duration={seg_dur:.3f},setpts=PTS-STARTPTS,{crop_filter}{norm_vf}"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-stream_loop", "-1", "-i", avatar_path,
            "-map", "0:v:0", "-vf", vf, "-t", f"{seg_dur:.3f}",
            *enc_flags, out_path,
        ]
        try:
            _run_ffmpeg(cmd, f"scene {scene_idx} (avatar)")
            return out_path
        except Exception as e:
            print(f"⚠️ [ffmpeg_composer] Avatar render failed for scene {scene_idx}: {e}. Falling back to stock visual.")

    has_a = bool(visual_path and os.path.exists(visual_path))
    has_b = bool(
        ENABLE_AB_SPLIT_VISUALS
        and visual_path_b
        and os.path.exists(visual_path_b)
        and visual_path_b != visual_path
        and visual_path_b.lower().endswith(".mp4")
    )

    # 2. A/B 50/50 Split Video Mode
    if has_a and visual_path.lower().endswith(".mp4") and has_b and seg_dur >= 1.2:
        dur_a = seg_dur / 2.0
        dur_b = seg_dur - dur_a
        fc = (
            f"[0:v:0]trim=duration={dur_a:.3f},setpts=PTS-STARTPTS,{norm_vf}[va];"
            f"[1:v:0]trim=duration={dur_b:.3f},setpts=PTS-STARTPTS,{norm_vf}[vb];"
            f"[va][vb]concat=n=2:v=1:a=0[v]"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-stream_loop", "-1", "-i", visual_path,
            "-stream_loop", "-1", "-i", visual_path_b,
            "-filter_complex", fc,
            "-map", "[v]", "-t", f"{seg_dur:.3f}",
            *enc_flags, out_path,
        ]
        try:
            _run_ffmpeg(cmd, f"scene {scene_idx} (A/B split)")
            return out_path
        except Exception as e:
            print(f"⚠️ [ffmpeg_composer] A/B split failed for scene {scene_idx}: {e}. Retrying single clip A.")

    # 3. Single Video Mode
    if has_a and visual_path.lower().endswith(".mp4"):
        vf = f"trim=duration={seg_dur:.3f},setpts=PTS-STARTPTS,{norm_vf}"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-stream_loop", "-1", "-i", visual_path,
            "-map", "0:v:0", "-vf", vf, "-t", f"{seg_dur:.3f}",
            *enc_flags, out_path,
        ]
        try:
            _run_ffmpeg(cmd, f"scene {scene_idx} (video)")
            return out_path
        except Exception as e:
            print(f"⚠️ [ffmpeg_composer] Video render failed for scene {scene_idx} ({os.path.basename(visual_path)}): {e}. Using fallback color.")

    # 4. Image Ken Burns Mode
    if has_a and visual_path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        total_frames = max(15, int(round(seg_dur * FPS)))
        zoom_in = (scene_idx % 2 == 0)
        if zoom_in:
            z_expr = "min(zoom+0.0012,1.12)"
        else:
            z_expr = "if(eq(on,1),1.12,max(zoom-0.0012,1.0))"
        kb_w = int(round(FRAME_W * 1.12))
        kb_h = int(round(FRAME_H * 1.12))
        vf = (
            f"scale={kb_w}:{kb_h}:force_original_aspect_ratio=increase,crop={kb_w}:{kb_h},"
            f"zoompan=z='{z_expr}':d={total_frames}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={FRAME_W}x{FRAME_H}:fps={FPS},"
            f"format=yuv420p,setsar=1"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-loop", "1", "-t", f"{seg_dur:.3f}", "-i", visual_path,
            "-vf", vf, "-t", f"{seg_dur:.3f}",
            *enc_flags, out_path,
        ]
        try:
            _run_ffmpeg(cmd, f"scene {scene_idx} (image ken burns)")
            return out_path
        except Exception as e:
            print(f"⚠️ [ffmpeg_composer] Image render failed for scene {scene_idx}: {e}. Using fallback color.")

    # 5. Fallback Solid Color Segment
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"color=c=0x0f121c:s={FRAME_W}x{FRAME_H}:r={FPS}:d={seg_dur:.3f}",
        *enc_flags, out_path,
    ]
    _run_ffmpeg(cmd, f"scene {scene_idx} (fallback color)")
    return out_path


def _pick_avatar_scene_indices(num_scenes: int, avatar_path: str) -> set:
    """
    Selects 1-2 middle scene indices for optional mascot/avatar clip injection.
    Never replaces scene 0 (the hook) or the final scene (the CTA).
    """
    if not ENABLE_AVATAR_INJECTION or not avatar_path or not os.path.exists(avatar_path):
        return set()
    if num_scenes < 4:
        return set()
    middle_candidates = list(range(2, num_scenes - 1))
    if not middle_candidates:
        return set()
    count = 2 if num_scenes >= 10 else 1
    chosen = set()
    for _ in range(count):
        if not middle_candidates:
            break
        pick = random.choice(middle_candidates)
        chosen.add(pick)
        # Keep avatar injections spaced apart by at least 3 scenes
        middle_candidates = [idx for idx in middle_candidates if abs(idx - pick) >= 3]
    return chosen


def compose_short_with_ffmpeg(
    subtitle_chunks: list,
    mastered_audio_path: str,
    audio_duration: float,
    output_path: str,
    palette: dict = None,
    xfade_duration: float = DEFAULT_XFADE_DURATION,
    script_json: dict = None,
) -> str:
    """
    Full pure-FFmpeg compositor for 9:16 YouTube Shorts:
      - Renders each chunk segment with A/B 50/50 split visuals or avatar injection
      - Chains segments with native FFmpeg `xfade` transitions (`fade`, `diagbr`, `diagtl`)
      - Applies subtle cinematic color grade, watermark, AI disclosure pill, and animated progress bar
      - Muxes with the mastered soundtrack into the final H.264/AAC MP4
    """
    if not subtitle_chunks:
        raise ValueError("compose_short_with_ffmpeg requires at least one subtitle chunk.")

    palette = palette or {}
    accent_color = palette.get("progress_bar") or palette.get("caption_highlight") or (0, 212, 255)

    work_dir = tempfile.mkdtemp(prefix="ffmpeg_short_", dir=OUTPUT_DIR)
    try:
        num_chunks = len(subtitle_chunks)

        # ── 90%+ HYPERFRAMES FULL MOTION-GRAPHICS PATH (1-Pass Multi-Scene Timeline) ──
        if ENABLE_HYPERFRAMES_FULL_MOTION:
            try:
                from hyperframes_scene_gen import render_hyperframes_full_short
                hf_base_mp4 = os.path.join(work_dir, "hf_full_short.mp4")
                rendered_base = render_hyperframes_full_short(
                    subtitle_chunks=subtitle_chunks,
                    total_duration=audio_duration,
                    out_mp4=hf_base_mp4,
                    palette=palette,
                    script_json=script_json,
                    width=FRAME_W,
                    height=FRAME_H,
                )
                if rendered_base and os.path.exists(rendered_base):
                    overlay_png = _build_static_overlay_png(os.path.join(work_dir, "overlay.png"), accent_color=accent_color)
                    bar_png = _build_progress_bar_png(os.path.join(work_dir, "progress_bar.png"), color=accent_color, height=6)
                    dur_safe = max(1.0, float(audio_duration))

                    # Overlay Pollinations AI / Pexels stock footage starting immediately at the 4th second (t=4.0s),
                    # keeping 0.0s–4.0s as the HyperFrames animated hook and ~70% Pollinations/Stock thereafter.
                    STOCK_START_SEC = 4.0 if dur_safe > 5.0 else 0.0
                    raw_overlays = []
                    for c_i, ch in enumerate(subtitle_chunks):
                        cand_v = ch.get("visual_path")
                        if not (cand_v and os.path.exists(cand_v)):
                            continue
                        if not str(cand_v).lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".mp4")):
                            continue
                        c_start = max(0.0, float(ch.get("start", 0.0)))
                        if c_i < num_chunks - 1:
                            c_end = float(subtitle_chunks[c_i + 1].get("start", c_start + float(ch.get("duration", 2.0))))
                        else:
                            c_end = dur_safe
                        c_end = min(dur_safe, max(c_start + 0.4, c_end))
                        if c_end <= STOCK_START_SEC:
                            continue
                        eff_start = max(STOCK_START_SEC, c_start)
                        if c_end - eff_start < 0.25:
                            continue
                        raw_overlays.append({"cand_v": cand_v, "start": eff_start, "end": c_end, "idx": c_i, "ch": ch})

                    # Ensure the very first Pollinations/stock scene begins immediately at t=4.0s (no gap after 4s)
                    if raw_overlays and STOCK_START_SEC > 0.0 and raw_overlays[0]["start"] > STOCK_START_SEC:
                        raw_overlays[0]["start"] = STOCK_START_SEC

                    image_overlays = []
                    image_chunks_for_caps = []
                    for ov in raw_overlays:
                        c_i = ov["idx"]
                        seg_path = os.path.join(work_dir, f"mix_img_{c_i:03d}.mp4")
                        _render_scene_segment(seg_path, ov["end"] - ov["start"] + 0.15, visual_path=ov["cand_v"], scene_idx=c_i)
                        image_overlays.append({"seg": seg_path, "start": ov["start"], "end": ov["end"], "idx": c_i})
                        cap_ch = dict(ov["ch"])
                        cap_ch["start"] = ov["start"]
                        cap_ch["duration"] = max(0.3, ov["end"] - ov["start"])
                        image_chunks_for_caps.append(cap_ch)

                    cap_items = (
                        _render_tamil_caption_overlays(image_chunks_for_caps, work_dir, dur_safe, accent_color)
                        if image_chunks_for_caps else []
                    )

                    cmd = ["ffmpeg", "-y", "-v", "error", "-i", rendered_base, "-loop", "1", "-i", overlay_png, "-loop", "1", "-i", bar_png, "-i", mastered_audio_path]
                    filter_parts = []
                    cur_v = "[0:v]"
                    next_in = 4

                    for o_i, ov in enumerate(image_overlays):
                        cmd.extend(["-itsoffset", f"{ov['start']:.3f}", "-i", ov["seg"]])
                        next_label = f"[v_mix{o_i}]"
                        filter_parts.append(
                            f"{cur_v}[{next_in}:v]overlay=0:0:enable='between(t,{ov['start']:.3f},{ov['end']:.3f})':eof_action=pass{next_label}"
                        )
                        cur_v = next_label
                        next_in += 1

                    for cap_i, cap in enumerate(cap_items):
                        cmd.extend(["-i", cap["png_path"]])
                        next_label = f"[v_mcap{cap_i}]"
                        filter_parts.append(
                            f"{cur_v}[{next_in}:v]overlay=0:{CAPTION_Y}:enable='between(t,{cap['start']:.3f},{cap['end']:.3f})'{next_label}"
                        )
                        cur_v = next_label
                        next_in += 1

                    filter_parts.append(f"{cur_v}[1:v]overlay=0:0:shortest=1[v_ov]")
                    cur_v, next_in = _append_circular_avatar_pip(
                        cmd=cmd,
                        filter_parts=filter_parts,
                        cur_v="[v_ov]",
                        next_in_idx=next_in,
                        work_dir=work_dir,
                        subtitle_chunks=subtitle_chunks,
                        audio_duration=dur_safe,
                        accent_color=accent_color,
                        script_json=script_json,
                    )
                    filter_parts.append(f"{cur_v}[2:v]overlay=x='-W+(W*t/{dur_safe:.3f})':y=H-6:shortest=1[v_final]")

                    cmd.extend([
                        "-filter_complex", ";".join(filter_parts),
                        "-map", "[v_final]",
                        "-map", "3:a:0",
                        "-t", f"{dur_safe:.3f}",
                        "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p", "-b:v", "8M",
                        "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart",
                        output_path,
                    ])
                    img_pct = int(round((len(image_overlays) / max(1, num_chunks)) * 100))
                    hf_pct = 100 - img_pct
                    print(f"🚀 [ffmpeg_composer] Muxing {hf_pct}% HyperFrames + {img_pct}% Pollinations/Stock Footage with right-bottom circular PiP: {output_path}...")
                    _run_ffmpeg(cmd, "HyperFrames + Stock/Pollinations mix mux")
                    print(f"🎉 [ffmpeg_composer] {hf_pct}/{img_pct} HyperFrames + Pollinations/Stock Short complete: {output_path}")
                    return output_path
            except Exception as full_hf_err:
                print(f"⚠️ [ffmpeg_composer] HyperFrames full-motion render failed ({full_hf_err}); falling back to stock+hybrid FFmpeg path.")

        avatar_indices = set() if ENABLE_CIRCULAR_AVATAR_PIP else _pick_avatar_scene_indices(num_chunks, AVATAR_VIDEO_PATH)
        if avatar_indices:
            print(f"🤖 [ffmpeg_composer] Avatar injection enabled on scene(s): {sorted(avatar_indices)}")

        # Compute exact duration for each chunk so total timeline covers audio_duration
        chunk_durations = []
        for i, chunk in enumerate(subtitle_chunks):
            c_start = float(chunk.get("start", 0.0))
            if i < num_chunks - 1:
                next_start = float(subtitle_chunks[i + 1].get("start", c_start + float(chunk.get("duration", 2.0))))
                dur = max(0.8, next_start - c_start)
            else:
                dur = max(0.8, float(audio_duration) - c_start)
            chunk_durations.append(dur)

        # Ensure xfade duration is always safely shorter than the shortest chunk
        min_chunk_dur = min(chunk_durations)
        eff_xfade = min(float(xfade_duration), max(0.15, min_chunk_dur * 0.35))

        # ── HYBRID HYPERFRAMES HERO MOTION-GRAPHICS SCENES (Scene 0 Hook Card + ~70% Reveal Card) ──
        hero_scene_indices = set()
        if ENABLE_HYPERFRAMES_HERO_SCENES and num_chunks >= 1:
            try:
                from hyperframes_scene_gen import render_hyperframes_hook_card, render_hyperframes_reveal_card
                meta = script_json or {}
                # 1. Animated Scene 0 Hook / Stat Card
                hook_text = str(subtitle_chunks[0].get("text") or subtitle_chunks[0].get("narration") or meta.get("hook") or "").strip()
                if hook_text:
                    hook_dur = chunk_durations[0] + (eff_xfade if num_chunks > 1 else 0.15)
                    hook_mp4 = os.path.join(work_dir, "hf_hook_card.mp4")
                    rendered_hook = render_hyperframes_hook_card(
                        hook_text=hook_text,
                        duration=hook_dur,
                        out_mp4=hook_mp4,
                        number_hook=str(meta.get("number_hook") or subtitle_chunks[0].get("english_caption") or ""),
                        category=str(meta.get("category") or ""),
                        accent_color=accent_color,
                    )
                    if rendered_hook:
                        subtitle_chunks[0] = {**subtitle_chunks[0], "visual_path": rendered_hook, "visual_path_b": None}
                        hero_scene_indices.add(0)
                        print("✅ [ffmpeg_composer] Scene 0 upgraded to HyperFrames Animated Hook Card.")

                # 2. Animated Reveal / Verified Twist Card (~70% mark)
                if num_chunks >= 5:
                    rev_idx = max(2, min(num_chunks - 2, int(num_chunks * 0.70)))
                    if rev_idx not in avatar_indices:
                        rev_text = str(subtitle_chunks[rev_idx].get("text") or subtitle_chunks[rev_idx].get("narration") or "").strip()
                        if rev_text:
                            rev_dur = chunk_durations[rev_idx] + eff_xfade
                            rev_mp4 = os.path.join(work_dir, "hf_reveal_card.mp4")
                            src_url = str(meta.get("original_news_url") or meta.get("source_url") or "")
                            src_domain = re.sub(r"^https?://(www\.)?", "", src_url).split("/")[0] if src_url else "VERIFIED FACT"
                            rendered_rev = render_hyperframes_reveal_card(
                                reveal_text=rev_text,
                                duration=rev_dur,
                                out_mp4=rev_mp4,
                                source_name=src_domain,
                                accent_color=palette.get("primary") or accent_color,
                            )
                            if rendered_rev:
                                subtitle_chunks[rev_idx] = {**subtitle_chunks[rev_idx], "visual_path": rendered_rev, "visual_path_b": None}
                                hero_scene_indices.add(rev_idx)
                                print(f"✅ [ffmpeg_composer] Scene {rev_idx} upgraded to HyperFrames Animated Reveal Card.")
            except Exception as hf_err:
                print(f"⚠️ [ffmpeg_composer] HyperFrames hero scenes skipped ({hf_err}); using stock footage.")

        segment_paths = []
        segment_durations = []
        ab_count = 0

        print(f"🎬 [ffmpeg_composer] Rendering {num_chunks} normalized 1080x1920 segments (xfade={eff_xfade:.2f}s)...")
        for i, chunk in enumerate(subtitle_chunks):
            # Pad every scene except the last by eff_xfade so xfade overlaps cleanly without shrinking total length
            pad = eff_xfade if i < num_chunks - 1 else 0.15
            seg_dur = chunk_durations[i] + pad
            vpath = chunk.get("visual_path")
            vpath_b = chunk.get("visual_path_b")
            is_avatar = i in avatar_indices

            if (
                not is_avatar
                and ENABLE_AB_SPLIT_VISUALS
                and vpath
                and vpath_b
                and vpath != vpath_b
                and os.path.exists(vpath)
                and os.path.exists(vpath_b)
            ):
                ab_count += 1

            seg_out = os.path.join(work_dir, f"seg_{i:03d}.mp4")
            _render_scene_segment(
                out_path=seg_out,
                seg_dur=seg_dur,
                visual_path=vpath,
                visual_path_b=vpath_b,
                is_avatar=is_avatar,
                avatar_path=AVATAR_VIDEO_PATH,
                scene_idx=i,
            )
            actual_dur = probe_duration(seg_out) or seg_dur
            segment_paths.append(seg_out)
            segment_durations.append(actual_dur)

        print(
            f"✅ [ffmpeg_composer] Rendered {len(segment_paths)} segments "
            f"(A/B 50/50 splits: {ab_count}, avatar scenes: {len(avatar_indices)})."
        )

        # Build static overlay PNG, animated progress bar PNG, and timed Tamil caption PNGs
        overlay_png = _build_static_overlay_png(os.path.join(work_dir, "overlay.png"), accent_color=accent_color)
        bar_png = _build_progress_bar_png(os.path.join(work_dir, "progress_bar.png"), color=accent_color, height=6)
        caption_items = _render_tamil_caption_overlays(subtitle_chunks, work_dir, audio_duration, accent_color, skip_indices=hero_scene_indices)

        # Build FFmpeg filter_complex: xfade chain -> color grade -> static overlay -> Tamil captions -> animated progress bar
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for sp in segment_paths:
            cmd.extend(["-i", sp])
        ov_idx = len(segment_paths)
        bar_idx = ov_idx + 1
        aud_idx = bar_idx + 1
        cmd.extend(["-loop", "1", "-i", overlay_png])
        cmd.extend(["-loop", "1", "-i", bar_png])
        cmd.extend(["-i", mastered_audio_path])

        cap_start_idx = aud_idx + 1
        for cap in caption_items:
            cmd.extend(["-i", cap["png_path"]])

        filter_parts = []
        if len(segment_paths) == 1:
            last_label = "[0:v]"
        else:
            prev_label = "[0:v]"
            running_dur = segment_durations[0]
            for i in range(1, len(segment_paths)):
                trans = random.choice(XFADE_TRANSITIONS)
                offset = max(0.0, running_dur - eff_xfade)
                out_label = f"[vx{i}]"
                filter_parts.append(
                    f"{prev_label}[{i}:v]xfade=transition={trans}:duration={eff_xfade:.3f}:offset={offset:.3f}{out_label}"
                )
                running_dur = offset + segment_durations[i]
                prev_label = out_label
            last_label = prev_label

        # Color grade + vignette + watermark/AI-disclosure overlay
        dur_safe = max(1.0, float(audio_duration))
        filter_parts.append(
            f"{last_label}eq=contrast=1.05:saturation=1.10:brightness=0.01,vignette=PI/6[v_graded]"
        )
        filter_parts.append(
            f"[v_graded][{ov_idx}:v]overlay=0:0:shortest=1[v_ov]"
        )

        # Overlay timed Tamil captions (each PNG enabled only during its exact [start, end] window)
        cur_v = "[v_ov]"
        for c_i, cap in enumerate(caption_items):
            in_idx = cap_start_idx + c_i
            next_v = f"[v_cap{c_i}]"
            filter_parts.append(
                f"{cur_v}[{in_idx}:v]overlay=0:{CAPTION_Y}:enable='between(t,{cap['start']:.3f},{cap['end']:.3f})'{next_v}"
            )
            cur_v = next_v

        # Right-center circular audio-reactive PiP on fallback stock path too
        next_in_fallback = cap_start_idx + len(caption_items)
        cur_v, _ = _append_circular_avatar_pip(
            cmd=cmd,
            filter_parts=filter_parts,
            cur_v=cur_v,
            next_in_idx=next_in_fallback,
            work_dir=work_dir,
            subtitle_chunks=subtitle_chunks,
            audio_duration=dur_safe,
            accent_color=accent_color,
            script_json=script_json,
        )

        # Sliding bottom progress bar on top
        filter_parts.append(
            f"{cur_v}[{bar_idx}:v]overlay=x='-W+(W*t/{dur_safe:.3f})':y=H-6:shortest=1[v_final]"
        )

        filter_complex = ";".join(filter_parts)
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[v_final]",
            "-map", f"{aud_idx}:a:0",
            "-t", f"{dur_safe:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p", "-b:v", "8M",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            output_path,
        ])

        print(f"🚀 [ffmpeg_composer] Exporting final video via native FFmpeg xfade graph: {output_path}...")
        _run_ffmpeg(cmd, "final xfade export")
        print(f"🎉 [ffmpeg_composer] Pure-FFmpeg render complete: {output_path}")
        return output_path
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def compose_longform_with_ffmpeg(
    subtitle_chunks: list,
    mastered_audio_path: str,
    audio_duration: float,
    output_path: str,
    palette: dict = None,
    xfade_duration: float = DEFAULT_XFADE_DURATION,
    script_json: dict = None,
) -> str:
    """
    Renders a 16:9 widescreen (1920x1080) Longform video using the EXACT SAME
    Pure-FFmpeg + HyperFrames + Playwright HTML/CSS Tamil Captions + 3x Right-Bottom
    Circular Avatar PiP engine as Shorts.
    """
    global FRAME_W, FRAME_H, CAPTION_W, CAPTION_H, CAPTION_Y
    prev = (FRAME_W, FRAME_H, CAPTION_W, CAPTION_H, CAPTION_Y)
    try:
        FRAME_W, FRAME_H = 1920, 1080
        CAPTION_W, CAPTION_H, CAPTION_Y = 1920, 240, 800
        return compose_short_with_ffmpeg(
            subtitle_chunks=subtitle_chunks,
            mastered_audio_path=mastered_audio_path,
            audio_duration=audio_duration,
            output_path=output_path,
            palette=palette,
            xfade_duration=xfade_duration,
            script_json=script_json,
        )
    finally:
        FRAME_W, FRAME_H, CAPTION_W, CAPTION_H, CAPTION_Y = prev
