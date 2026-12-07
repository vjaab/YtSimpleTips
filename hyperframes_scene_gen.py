"""
hyperframes_scene_gen.py — Hybrid HyperFrames Motion-Graphics Generator for Tamil Shorts.

Uses HeyGen's open-source HyperFrames (Apache 2.0, HTML/CSS/GSAP -> Headless Chrome -> MP4)
to render high-impact hero motion-graphics scenes that plug directly into ffmpeg_composer.py:
  1. Scene 0 — Animated Hook / Stat Card (giant shock number + Tamil hook line + category pill)
  2. Twist/Reveal Scene (~70% mark) — Animated Verified Reveal / Fact-Check Card

Falls back cleanly (returns None) if Node 22+ / HyperFrames CLI is unavailable so the
FFmpeg pipeline automatically falls back to Pexels stock footage without ever failing.
"""

import html
import os
import re
import shutil
import subprocess
import tempfile

from config import FONTS_DIR, OUTPUT_DIR

FRAME_W, FRAME_H = 1080, 1920
FPS = 30


def _prepare_project_fonts(project_dir: str):
    """Copies NotoSansTamil-Bold.ttf and Montserrat-ExtraBold.ttf into project_dir/assets/fonts/."""
    dst_fonts = os.path.join(project_dir, "assets", "fonts")
    os.makedirs(dst_fonts, exist_ok=True)
    for fname in ("NotoSansTamil-Bold.ttf", "Montserrat-ExtraBold.ttf"):
        src = os.path.join(FONTS_DIR, fname)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(dst_fonts, fname))


def _extract_hero_stat(number_hook: str, hook_text: str) -> str:
    """Extracts a punchy 1-3 word stat/number for the animated hero centerpiece."""
    if number_hook and str(number_hook).strip():
        return str(number_hook).strip()[:24]
    m = re.search(r"(\d[\d,\.]*\s?(?:%|x|X|K|M|B|SEC|YEARS|HEARTS|DAYS|MIN|₹)?)", str(hook_text or ""))
    if m:
        return m.group(1).strip()
    return "தெரியுமா?"


def _build_hook_card_html(
    hero_stat: str,
    hook_line: str,
    category_label: str,
    duration: float,
    accent_rgb: tuple = (0, 212, 255),
) -> str:
    r, g, b = accent_rgb
    stat_esc = html.escape(hero_stat)
    hook_esc = html.escape(hook_line[:110])
    cat_esc = html.escape((category_label or "SIMPLE TIPS BY VJ")[:36])
    dur = max(1.5, float(duration))
    stat_size = 136 if len(hero_stat) <= 8 else (104 if len(hero_stat) <= 14 else 78)
    hook_size = 56 if len(hook_line) <= 48 else (46 if len(hook_line) <= 78 else 40)

    return f"""<!DOCTYPE html>
<html lang="ta">
<head>
<meta charset="utf-8" />
<style>
  @font-face {{
    font-family: 'NotoSansTamil';
    src: url('assets/fonts/NotoSansTamil-Bold.ttf') format('truetype');
    font-weight: 700;
    font-style: normal;
  }}
  @font-face {{
    font-family: 'MontserratExtraBold';
    src: url('assets/fonts/Montserrat-ExtraBold.ttf') format('truetype');
    font-weight: 800;
    font-style: normal;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {FRAME_W}px;
    height: {FRAME_H}px;
    overflow: hidden;
    background: #070911;
  }}
  #root {{
    position: relative;
    width: {FRAME_W}px;
    height: {FRAME_H}px;
    background: radial-gradient(circle at 50% 38%, rgba({r},{g},{b},0.28) 0%, rgba(10,14,26,0.96) 58%, #05070d 100%);
    overflow: hidden;
    font-family: 'NotoSansTamil', 'MontserratExtraBold', sans-serif;
  }}
  .grid-bg {{
    position: absolute;
    inset: 0;
    background-image:
      linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
    background-size: 72px 72px;
  }}
  .glow-orb {{
    position: absolute;
    left: 190px;
    top: 460px;
    width: 700px;
    height: 700px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba({r},{g},{b},0.38) 0%, rgba({r},{g},{b},0) 70%);
    animation: orbPulse {dur:.2f}s ease-in-out 0s 1 both;
  }}
  .stage {{
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 0 90px;
    text-align: center;
    gap: 40px;
  }}
  .badge {{
    display: inline-block;
    padding: 16px 34px;
    border-radius: 999px;
    background: rgba({r},{g},{b},0.16);
    border: 2.5px solid rgba({r},{g},{b},0.85);
    color: rgb({r},{g},{b});
    font-size: 30px;
    font-weight: 800;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    animation: dropIn 0.35s cubic-bezier(0.22, 1, 0.36, 1) 0.05s 1 both;
  }}
  .hero-stat {{
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-size: {stat_size}px;
    font-weight: 800;
    line-height: 1.05;
    color: #FFFFFF;
    text-shadow: 0 0 42px rgba({r},{g},{b},0.75), 0 8px 24px rgba(0,0,0,0.85);
    animation: statSlam 0.45s cubic-bezier(0.16, 1, 0.3, 1) 0.12s 1 both;
  }}
  .accent-bar {{
    width: 320px;
    height: 8px;
    border-radius: 999px;
    background: linear-gradient(90deg, transparent, rgb({r},{g},{b}), transparent);
    animation: barExpand 0.40s ease-out 0.30s 1 both;
  }}
  .hook-card {{
    padding: 30px 42px;
    border-radius: 28px;
    background: rgba(14, 18, 32, 0.84);
    border: 2px solid rgba(255, 255, 255, 0.14);
    box-shadow: 0 20px 50px rgba(0,0,0,0.65);
    max-width: 900px;
    animation: riseIn 0.45s cubic-bezier(0.22, 1, 0.36, 1) 0.38s 1 both;
  }}
  .hook-text {{
    font-size: {hook_size}px;
    font-weight: 800;
    line-height: 1.38;
    color: #F8FAFC;
  }}
  @keyframes orbPulse {{
    0% {{ transform: scale(0.78); opacity: 0.35; }}
    50% {{ transform: scale(1.15); opacity: 0.92; }}
    100% {{ transform: scale(1.02); opacity: 0.72; }}
  }}
  @keyframes dropIn {{
    0% {{ transform: translateY(-36px); opacity: 0; }}
    100% {{ transform: translateY(0); opacity: 1; }}
  }}
  @keyframes statSlam {{
    0% {{ transform: scale(1.55); opacity: 0; }}
    100% {{ transform: scale(1.0); opacity: 1; }}
  }}
  @keyframes barExpand {{
    0% {{ transform: scaleX(0); opacity: 0; }}
    100% {{ transform: scaleX(1); opacity: 1; }}
  }}
  @keyframes riseIn {{
    0% {{ transform: translateY(55px); opacity: 0; }}
    100% {{ transform: translateY(0); opacity: 1; }}
  }}
</style>
</head>
<body>
  <div id="root" data-composition-id="main" data-no-timeline data-start="0" data-duration="{dur:.2f}" data-width="{FRAME_W}" data-height="{FRAME_H}" data-fps="{FPS}">
    <div id="bg-layer" class="clip" data-start="0" data-duration="{dur:.2f}" data-track-index="0">
      <div class="grid-bg"></div>
      <div id="orb" class="glow-orb"></div>
    </div>
    <div id="content-layer" class="clip" data-start="0" data-duration="{dur:.2f}" data-track-index="1">
      <div class="stage">
        <div id="cat-badge" class="badge">{cat_esc}</div>
        <div id="stat-num" class="hero-stat">{stat_esc}</div>
        <div id="bar" class="accent-bar"></div>
        <div id="hook-box" class="hook-card">
          <div class="hook-text">{hook_esc}</div>
        </div>
      </div>
    </div>
  </div>
</body>
</html>"""


def _build_reveal_card_html(
    reveal_line: str,
    source_label: str,
    duration: float,
    accent_rgb: tuple = (255, 184, 0),
) -> str:
    r, g, b = accent_rgb
    reveal_esc = html.escape(reveal_line[:120])
    src_esc = html.escape((source_label or "VERIFIED FACT")[:42])
    dur = max(1.5, float(duration))
    font_size = 54 if len(reveal_line) <= 52 else (44 if len(reveal_line) <= 85 else 38)

    return f"""<!DOCTYPE html>
<html lang="ta">
<head>
<meta charset="utf-8" />
<style>
  @font-face {{
    font-family: 'NotoSansTamil';
    src: url('assets/fonts/NotoSansTamil-Bold.ttf') format('truetype');
    font-weight: 700;
    font-style: normal;
  }}
  @font-face {{
    font-family: 'MontserratExtraBold';
    src: url('assets/fonts/Montserrat-ExtraBold.ttf') format('truetype');
    font-weight: 800;
    font-style: normal;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {FRAME_W}px;
    height: {FRAME_H}px;
    overflow: hidden;
    background: #080b14;
  }}
  #root {{
    position: relative;
    width: {FRAME_W}px;
    height: {FRAME_H}px;
    background: radial-gradient(circle at 50% 45%, rgba({r},{g},{b},0.22) 0%, #090d1a 60%, #05070e 100%);
    overflow: hidden;
    font-family: 'NotoSansTamil', 'MontserratExtraBold', sans-serif;
  }}
  .stage {{
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 0 84px;
    text-align: center;
    gap: 34px;
  }}
  .stamp {{
    padding: 14px 34px;
    border-radius: 14px;
    background: rgb({r},{g},{b});
    color: #090d1a;
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-size: 30px;
    font-weight: 800;
    letter-spacing: 2px;
    box-shadow: 0 10px 30px rgba({r},{g},{b},0.45);
    animation: stampPop 0.36s cubic-bezier(0.34, 1.56, 0.64, 1) 0.05s 1 both;
  }}
  .card {{
    width: 100%;
    max-width: 900px;
    padding: 44px 44px;
    border-radius: 30px;
    background: rgba(15, 20, 36, 0.90);
    border: 3px solid rgba({r},{g},{b},0.70);
    box-shadow: 0 24px 60px rgba(0,0,0,0.72);
    animation: cardUp 0.42s cubic-bezier(0.22, 1, 0.36, 1) 0.22s 1 both;
  }}
  .reveal-text {{
    font-size: {font_size}px;
    font-weight: 800;
    line-height: 1.42;
    color: #FFFFFF;
  }}
  .source-pill {{
    padding: 12px 26px;
    border-radius: 999px;
    background: rgba(255,255,255,0.08);
    border: 1.5px solid rgba(255,255,255,0.22);
    color: rgba(255,255,255,0.85);
    font-size: 24px;
    font-weight: 700;
    animation: fadeUp 0.34s ease-out 0.48s 1 both;
  }}
  @keyframes stampPop {{
    0% {{ transform: scale(1.4); opacity: 0; }}
    100% {{ transform: scale(1.0); opacity: 1; }}
  }}
  @keyframes cardUp {{
    0% {{ transform: translateY(50px) scale(0.94); opacity: 0; }}
    100% {{ transform: translateY(0) scale(1.0); opacity: 1; }}
  }}
  @keyframes fadeUp {{
    0% {{ transform: translateY(24px); opacity: 0; }}
    100% {{ transform: translateY(0); opacity: 1; }}
  }}
</style>
</head>
<body>
  <div id="root" data-composition-id="main" data-no-timeline data-start="0" data-duration="{dur:.2f}" data-width="{FRAME_W}" data-height="{FRAME_H}" data-fps="{FPS}">
    <div id="reveal-layer" class="clip" data-start="0" data-duration="{dur:.2f}" data-track-index="0">
      <div class="stage">
        <div id="stamp" class="stamp">✓ உண்மை இதுதான்!</div>
        <div id="card" class="card">
          <div class="reveal-text">{reveal_esc}</div>
        </div>
        <div id="src" class="source-pill">SOURCE: {src_esc}</div>
      </div>
    </div>
  </div>
</body>
</html>"""


def _render_hyperframes_html(html_content: str, out_mp4: str, timeout_sec: int = 90) -> str | None:
    """
    Writes a temporary HyperFrames project and renders it to out_mp4 via `npx -y hyperframes render`.
    Returns out_mp4 on success, or None if HyperFrames fails (allowing seamless stock fallback).
    """
    proj_dir = tempfile.mkdtemp(prefix="hf_scene_", dir=OUTPUT_DIR)
    try:
        _prepare_project_fonts(proj_dir)
        with open(os.path.join(proj_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(html_content)

        cmd = [
            "npx", "-y", "hyperframes", "render",
            "--quality", "looks",
            "-o", out_mp4,
        ]
        res = subprocess.run(cmd, cwd=proj_dir, capture_output=True, text=True, timeout=timeout_sec)
        if res.returncode == 0 and os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 10_000:
            return out_mp4
        err_tail = (res.stderr or res.stdout or "").strip().splitlines()[-8:]
        print("⚠️ [hyperframes] Render failed (will fall back to stock footage):\n" + "\n".join(err_tail))
        return None
    except Exception as e:
        print(f"⚠️ [hyperframes] Render exception (will fall back to stock footage): {e}")
        return None
    finally:
        shutil.rmtree(proj_dir, ignore_errors=True)


def render_hyperframes_hook_card(
    hook_text: str,
    duration: float,
    out_mp4: str,
    number_hook: str = "",
    category: str = "",
    accent_color: tuple = (0, 212, 255),
) -> str | None:
    """Renders an animated 9:16 Scene 1 Stat/Hook Card MP4 using HyperFrames."""
    hero_stat = _extract_hero_stat(number_hook, hook_text)
    cat_clean = re.sub(r"[^\w\s\u0B80-\u0BFF&/-]", "", str(category or "")).strip() or "தெரியுமா?"
    html_str = _build_hook_card_html(hero_stat, hook_text, cat_clean, duration, accent_color)
    print(f"✨ [hyperframes] Rendering animated Scene 1 Hook Card ('{hero_stat}', {duration:.2f}s)...")
    return _render_hyperframes_html(html_str, out_mp4)


def render_hyperframes_reveal_card(
    reveal_text: str,
    duration: float,
    out_mp4: str,
    source_name: str = "",
    accent_color: tuple = (255, 184, 0),
) -> str | None:
    """Renders an animated 9:16 Verified Reveal / Twist Card MP4 using HyperFrames."""
    html_str = _build_reveal_card_html(reveal_text, source_name, duration, accent_color)
    print(f"✨ [hyperframes] Rendering animated Reveal Card ({duration:.2f}s)...")
    return _render_hyperframes_html(html_str, out_mp4)
