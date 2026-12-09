"""
hyperframes_scene_gen.py — Full-Timeline & Hero HyperFrames Motion-Graphics Engine for Tamil Shorts.

Uses HeyGen's open-source HyperFrames (Apache 2.0, HTML/CSS/SVG @keyframes -> Headless Chrome -> MP4)
to render Remotion/Vox/Kurzgesagt-grade animated motion-graphics scenes for 90%+ of each Short:

  Single-Pass Full-Timeline Engine (`render_hyperframes_full_short`):
    Renders ALL scenes of a Short inside ONE HyperFrames `index.html` composition (1 browser
    launch instead of 20), rotating across 8 animated Tamil/Tanglish motion-graphics templates:
      1. `hook_stat`        — Scene 0 slamming shock number/stat + category pill + Tamil hook
      2. `kinetic_type`     — Giant kinetic Tamil typography with highlighted numbers & English terms
      3. `svg_gauge`        — Animated SVG circular data gauge/ring for numeric/stat beats
      4. `split_compare`    — Animated 2-card Myth vs Reality / Before vs After contrast split
      5. `step_beat`        — Oversized translucent beat counter + animated accent bar + English anchor
      6. `spotlight_card`   — Dark-glass neon-bordered focus card with animated pulse icon
      7. `reveal_verified`  — ~70% Twist scene with slamming "✓ உண்மை இதுதான்!" stamp + source pill
      8. `cta_loop`         — Final scene animated comment-bubble CTA designed to loop cleanly
    Optionally keeps <=10% (1-2 scenes) as subtle stock B-roll cutaways when provided, so 90%+
    of the Short showcases crisp animated motion graphics with Chrome HarfBuzz Tamil shaping.

  Also retains `render_hyperframes_hook_card` and `render_hyperframes_reveal_card` for hybrid mode.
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


def _highlight_tamil_html(text: str) -> str:
    """Escapes text and wraps numbers & punchy English loanwords in <span class='hl'>."""
    esc = html.escape(str(text or "").strip())
    return re.sub(
        r"(\b\d[\d,\.]*%?\b|\b[A-Za-z][A-Za-z0-9\-]{2,}\b)",
        r'<span class="hl">\1</span>',
        esc,
    )


def _pick_scene_template(idx: int, total: int, text: str, reveal_idx: int) -> str:
    """Selects a visually diverse motion-graphics template for each scene index."""
    if idx == 0:
        return "hook_stat"
    if idx == total - 1 and total >= 3:
        return "cta_loop"
    if idx == reveal_idx:
        return "reveal_verified"
    if re.search(r"\d", text) and idx % 2 == 1:
        return "svg_gauge"
    middle_pool = ["kinetic_type", "step_beat", "split_compare", "spotlight_card"]
    return middle_pool[(idx - 1) % len(middle_pool)]


def _build_scene_markup(
    idx: int,
    template: str,
    text: str,
    start: float,
    dur: float,
    english_anchor: str,
    hero_stat: str,
    category_label: str,
    source_label: str,
) -> str:
    """Generates the HTML markup for a single timed `.clip` scene inside the master composition."""
    cid = f"scene-{idx}"
    rich_text = _highlight_tamil_html(text[:115])
    anchor_esc = html.escape((english_anchor or "")[:28])
    n_chars = len(text)
    f_lg = 62 if n_chars <= 38 else (52 if n_chars <= 68 else 42)
    f_md = 54 if n_chars <= 42 else (46 if n_chars <= 74 else 38)

    if template == "hook_stat":
        stat_esc = html.escape(hero_stat)
        cat_esc = html.escape(category_label[:34])
        stat_px = 136 if len(hero_stat) <= 8 else (104 if len(hero_stat) <= 14 else 78)
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage">
        <div class="pill-badge anim-drop">{cat_esc}</div>
        <div class="hero-stat anim-slam" style="font-size:{stat_px}px">{stat_esc}</div>
        <div class="accent-bar anim-bar"></div>
        <div class="glass-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
      </div>
    </div>"""

    if template == "svg_gauge":
        m = re.search(r"(\d[\d,\.]*%?)", text)
        num_str = m.group(1) if m else (anchor_esc or f"#{idx + 1}")
        num_esc = html.escape(num_str[:12])
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage">
        <div class="gauge-wrap anim-pop">
          <svg width="340" height="340" viewBox="0 0 340 340">
            <circle cx="170" cy="170" r="142" fill="none" stroke="rgba(255,255,255,0.10)" stroke-width="18" />
            <circle class="gauge-ring" cx="170" cy="170" r="142" fill="none" stroke="var(--accent)" stroke-width="18"
                    stroke-linecap="round" stroke-dasharray="892" stroke-dashoffset="892"
                    transform="rotate(-90 170 170)" />
          </svg>
          <div class="gauge-num">{num_esc}</div>
        </div>
        <div class="glass-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
      </div>
    </div>"""

    if template == "split_compare":
        tag_top = anchor_esc if anchor_esc else "FACT CHECK"
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:30px">
        <div class="split-tag anim-drop">⚡ {tag_top}</div>
        <div class="compare-box compare-top anim-left">
          <div class="compare-label">INSIGHT #{idx:02d}</div>
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
        <div class="accent-bar anim-bar"></div>
      </div>
    </div>"""

    if template == "step_beat":
        beat_num = f"{idx + 1:02d}"
        sub_badge = anchor_esc if anchor_esc else f"POINT {beat_num}"
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="ghost-num anim-fade">{beat_num}</div>
      <div class="stage">
        <div class="pill-badge anim-drop">{sub_badge}</div>
        <div class="accent-bar anim-bar"></div>
        <div class="main-text kinetic-big anim-rise" style="font-size:{f_lg}px">{rich_text}</div>
      </div>
    </div>"""

    if template == "spotlight_card":
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage">
        <div class="neon-card anim-pop">
          <div class="corner tl"></div><div class="corner tr"></div>
          <div class="corner bl"></div><div class="corner br"></div>
          <div class="main-text" style="font-size:{f_lg}px">{rich_text}</div>
        </div>
      </div>
    </div>"""

    if template == "reveal_verified":
        src_esc = html.escape((source_label or "VERIFIED FACT")[:40])
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage">
        <div class="verified-stamp anim-slam">✓ உண்மை இதுதான்!</div>
        <div class="neon-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
        <div class="source-pill anim-fade">SOURCE: {src_esc}</div>
      </div>
    </div>"""

    if template == "cta_loop":
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage">
        <div class="cta-icon anim-pop">
          <svg width="110" height="110" viewBox="0 0 24 24" fill="none" stroke="var(--accent)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
          </svg>
        </div>
        <div class="glass-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
        <div class="pill-badge anim-fade">COMMENT BELOW 👇</div>
      </div>
    </div>"""

    # Default: kinetic_type
    return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage">
        {f'<div class="split-tag anim-drop">{anchor_esc}</div>' if anchor_esc else ''}
        <div class="main-text kinetic-big anim-slam-soft" style="font-size:{f_lg}px">{rich_text}</div>
        <div class="accent-bar anim-bar"></div>
      </div>
    </div>"""


def _build_full_short_html(
    subtitle_chunks: list,
    total_duration: float,
    accent_rgb: tuple = (0, 212, 255),
    primary_rgb: tuple = (255, 184, 0),
    script_json: dict = None,
    width: int = FRAME_W,
    height: int = FRAME_H,
) -> str:
    """
    Builds a single multi-scene HyperFrames `index.html` covering the full video duration.
    Works for both 9:16 Shorts (1080x1920) and 16:9 Longform (1920x1080).
    100% self-contained CSS @keyframes + inline SVG + local NotoSansTamil/Montserrat fonts.
    """
    r, g, b = accent_rgb
    pr, pg, pb = primary_rgb
    meta = script_json or {}
    num_chunks = len(subtitle_chunks)
    dur_total = max(1.5, float(total_duration))
    is_landscape = width > height
    stage_pad = "90px 140px 130px" if is_landscape else "180px 84px 240px"
    card_max_w = 1380 if is_landscape else 910
    orb_left = 610 if is_landscape else 190
    orb_top = 180 if is_landscape else 420
    ghost_top = 120 if is_landscape else 340

    hook_text = str(subtitle_chunks[0].get("text") or subtitle_chunks[0].get("narration") or meta.get("hook") or "").strip()
    hero_stat = _extract_hero_stat(str(meta.get("number_hook") or subtitle_chunks[0].get("english_caption") or ""), hook_text)
    cat_clean = re.sub(r"[^\w\s\u0B80-\u0BFF&/-]", "", str(meta.get("category") or "")).strip() or "தெரியுமா?"
    src_url = str(meta.get("original_news_url") or meta.get("source_url") or "")
    src_domain = re.sub(r"^https?://(www\.)?", "", src_url).split("/")[0] if src_url else "VERIFIED FACT"
    reveal_idx = max(2, min(num_chunks - 2, int(num_chunks * 0.70))) if num_chunks >= 5 else -1

    scenes_html = []
    for i, chunk in enumerate(subtitle_chunks):
        c_start = max(0.0, float(chunk.get("start", 0.0)))
        if i < num_chunks - 1:
            next_start = float(subtitle_chunks[i + 1].get("start", c_start + float(chunk.get("duration", 2.0))))
            c_dur = max(0.4, next_start - c_start)
        else:
            c_dur = max(0.4, dur_total - c_start)

        text = str(chunk.get("text") or chunk.get("narration") or "").strip() or "…"
        anchor = str(chunk.get("english_caption") or "").strip()
        tpl = _pick_scene_template(i, num_chunks, text, reveal_idx)
        scenes_html.append(
            _build_scene_markup(
                idx=i,
                template=tpl,
                text=text,
                start=c_start,
                dur=c_dur,
                english_anchor=anchor,
                hero_stat=hero_stat,
                category_label=cat_clean,
                source_label=src_domain,
            )
        )

    all_scenes = "\n".join(scenes_html)
    return f"""<!DOCTYPE html>
<html lang="ta">
<head>
<meta charset="utf-8" />
<style>
  :root {{
    --accent: rgb({r},{g},{b});
    --accent-soft: rgba({r},{g},{b},0.18);
    --accent-glow: rgba({r},{g},{b},0.65);
    --primary: rgb({pr},{pg},{pb});
  }}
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
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: #060810;
  }}
  #root {{
    position: relative;
    width: {width}px;
    height: {height}px;
    background: radial-gradient(circle at 50% 35%, rgba({r},{g},{b},0.22) 0%, #090d1a 56%, #04060c 100%);
    overflow: hidden;
    font-family: 'NotoSansTamil', 'MontserratExtraBold', sans-serif;
  }}
  .grid-bg {{
    position: absolute;
    inset: -80px;
    background-image:
      linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px);
    background-size: 72px 72px;
    animation: gridDrift {dur_total:.2f}s linear 0s 1 both;
  }}
  .glow-orb {{
    position: absolute;
    left: {orb_left}px;
    top: {orb_top}px;
    width: 700px;
    height: 700px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba({r},{g},{b},0.34) 0%, rgba({r},{g},{b},0) 70%);
    animation: orbFloat {dur_total:.2f}s ease-in-out 0s 1 both;
  }}
  .glow-orb-2 {{
    position: absolute;
    right: -120px;
    bottom: 260px;
    width: 560px;
    height: 560px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba({pr},{pg},{pb},0.22) 0%, rgba({pr},{pg},{pb},0) 70%);
    animation: orbFloat2 {dur_total:.2f}s ease-in-out 0s 1 both;
  }}
  .scene-wrap {{
    position: absolute;
    inset: 0;
  }}
  .stage {{
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: {stage_pad};
    text-align: center;
    gap: 32px;
  }}
  .pill-badge {{
    display: inline-block;
    padding: 15px 34px;
    border-radius: 999px;
    background: var(--accent-soft);
    border: 2.5px solid var(--accent);
    color: var(--accent);
    font-size: 28px;
    font-weight: 800;
    letter-spacing: 1.4px;
    text-transform: uppercase;
  }}
  .split-tag {{
    display: inline-block;
    padding: 12px 28px;
    border-radius: 12px;
    background: rgba({pr},{pg},{pb},0.18);
    border: 2px solid var(--primary);
    color: var(--primary);
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-size: 28px;
    font-weight: 800;
    letter-spacing: 1.5px;
    text-transform: uppercase;
  }}
  .hero-stat {{
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-weight: 800;
    line-height: 1.05;
    color: #FFFFFF;
    text-shadow: 0 0 46px var(--accent-glow), 0 8px 24px rgba(0,0,0,0.85);
  }}
  .accent-bar {{
    width: 340px;
    height: 8px;
    border-radius: 999px;
    background: linear-gradient(90deg, transparent, var(--accent), transparent);
  }}
  .glass-card {{
    width: 100%;
    max-width: {card_max_w}px;
    padding: 36px 44px;
    border-radius: 28px;
    background: rgba(14, 19, 34, 0.86);
    border: 2px solid rgba(255,255,255,0.14);
    box-shadow: 0 22px 54px rgba(0,0,0,0.68);
  }}
  .neon-card {{
    position: relative;
    width: 100%;
    max-width: {card_max_w}px;
    padding: 46px 46px;
    border-radius: 30px;
    background: rgba(12, 17, 32, 0.90);
    border: 3px solid rgba({r},{g},{b},0.65);
    box-shadow: 0 0 44px rgba({r},{g},{b},0.22), 0 24px 60px rgba(0,0,0,0.75);
  }}
  .corner {{
    position: absolute;
    width: 28px;
    height: 28px;
    border-color: var(--primary);
    border-style: solid;
    border-width: 0;
  }}
  .corner.tl {{ top: 14px; left: 14px; border-top-width: 5px; border-left-width: 5px; border-radius: 6px 0 0 0; }}
  .corner.tr {{ top: 14px; right: 14px; border-top-width: 5px; border-right-width: 5px; border-radius: 0 6px 0 0; }}
  .corner.bl {{ bottom: 14px; left: 14px; border-bottom-width: 5px; border-left-width: 5px; border-radius: 0 0 0 6px; }}
  .corner.br {{ bottom: 14px; right: 14px; border-bottom-width: 5px; border-right-width: 5px; border-radius: 0 0 6px 0; }}
  .compare-box {{
    width: 100%;
    max-width: 910px;
    padding: 38px 44px;
    border-radius: 26px;
    background: linear-gradient(135deg, rgba(18, 25, 46, 0.92), rgba(10, 14, 28, 0.92));
    border-left: 8px solid var(--accent);
    box-shadow: 0 20px 50px rgba(0,0,0,0.68);
    text-align: left;
  }}
  .compare-label {{
    font-family: 'MontserratExtraBold', sans-serif;
    font-size: 24px;
    letter-spacing: 2px;
    color: var(--accent);
    margin-bottom: 14px;
  }}
  .main-text {{
    font-weight: 800;
    line-height: 1.40;
    color: #F8FAFC;
    text-shadow: 0 4px 14px rgba(0,0,0,0.85);
    word-break: break-word;
  }}
  .kinetic-big {{
    max-width: 910px;
    text-shadow: 0 6px 24px rgba(0,0,0,0.90);
  }}
  .hl {{
    color: var(--accent);
  }}
  .ghost-num {{
    position: absolute;
    top: {ghost_top}px;
    left: 0;
    right: 0;
    text-align: center;
    font-family: 'MontserratExtraBold', sans-serif;
    font-size: 360px;
    font-weight: 800;
    color: rgba({r},{g},{b},0.07);
    line-height: 1;
    pointer-events: none;
  }}
  .gauge-wrap {{
    position: relative;
    width: 340px;
    height: 340px;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .gauge-ring {{
    animation: ringFill 0.85s cubic-bezier(0.22, 1, 0.36, 1) 0.10s 1 both;
  }}
  .gauge-num {{
    position: absolute;
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-size: 74px;
    font-weight: 800;
    color: #FFFFFF;
    text-shadow: 0 0 26px var(--accent-glow);
  }}
  .verified-stamp {{
    padding: 16px 38px;
    border-radius: 14px;
    background: var(--primary);
    color: #080b14;
    font-size: 32px;
    font-weight: 800;
    letter-spacing: 1.5px;
    box-shadow: 0 10px 32px rgba({pr},{pg},{pb},0.48);
  }}
  .source-pill {{
    padding: 12px 26px;
    border-radius: 999px;
    background: rgba(255,255,255,0.08);
    border: 1.5px solid rgba(255,255,255,0.22);
    color: rgba(255,255,255,0.86);
    font-size: 24px;
    font-weight: 700;
  }}
  .cta-icon {{
    width: 170px;
    height: 170px;
    border-radius: 50%;
    background: var(--accent-soft);
    border: 3px solid var(--accent);
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 0 40px rgba({r},{g},{b},0.35);
  }}

  /* ── SELF-CONTAINED CSS KEYFRAMES (DRIVEN DETERMINISTICALLY BY HYPERFRAMES) ── */
  .anim-drop      {{ animation: kfDrop 0.34s cubic-bezier(0.22, 1, 0.36, 1) 0.04s 1 both; }}
  .anim-slam      {{ animation: kfSlam 0.42s cubic-bezier(0.16, 1, 0.3, 1) 0.08s 1 both; }}
  .anim-slam-soft {{ animation: kfSlamSoft 0.38s cubic-bezier(0.22, 1, 0.36, 1) 0.06s 1 both; }}
  .anim-bar       {{ animation: kfBar 0.38s ease-out 0.18s 1 both; }}
  .anim-rise      {{ animation: kfRise 0.40s cubic-bezier(0.22, 1, 0.36, 1) 0.14s 1 both; }}
  .anim-pop       {{ animation: kfPop 0.38s cubic-bezier(0.34, 1.56, 0.64, 1) 0.06s 1 both; }}
  .anim-left      {{ animation: kfLeft 0.40s cubic-bezier(0.22, 1, 0.36, 1) 0.10s 1 both; }}
  .anim-fade      {{ animation: kfFade 0.36s ease-out 0.22s 1 both; }}

  @keyframes gridDrift {{
    0%   {{ transform: translate3d(0, 0, 0); }}
    100% {{ transform: translate3d(-72px, -72px, 0); }}
  }}
  @keyframes orbFloat {{
    0%   {{ transform: translate3d(-40px, 0, 0) scale(0.88); opacity: 0.45; }}
    50%  {{ transform: translate3d(40px, -60px, 0) scale(1.14); opacity: 0.90; }}
    100% {{ transform: translate3d(-20px, 20px, 0) scale(0.96); opacity: 0.65; }}
  }}
  @keyframes orbFloat2 {{
    0%   {{ transform: translate3d(30px, 20px, 0) scale(0.90); opacity: 0.35; }}
    50%  {{ transform: translate3d(-40px, -40px, 0) scale(1.12); opacity: 0.72; }}
    100% {{ transform: translate3d(20px, 10px, 0) scale(0.95); opacity: 0.50; }}
  }}
  @keyframes kfDrop {{
    0%   {{ transform: translateY(-34px); opacity: 0; }}
    100% {{ transform: translateY(0); opacity: 1; }}
  }}
  @keyframes kfSlam {{
    0%   {{ transform: scale(1.52); opacity: 0; }}
    100% {{ transform: scale(1.0); opacity: 1; }}
  }}
  @keyframes kfSlamSoft {{
    0%   {{ transform: scale(1.14) translateY(16px); opacity: 0; }}
    100% {{ transform: scale(1.0) translateY(0); opacity: 1; }}
  }}
  @keyframes kfBar {{
    0%   {{ transform: scaleX(0); opacity: 0; }}
    100% {{ transform: scaleX(1); opacity: 1; }}
  }}
  @keyframes kfRise {{
    0%   {{ transform: translateY(48px); opacity: 0; }}
    100% {{ transform: translateY(0); opacity: 1; }}
  }}
  @keyframes kfPop {{
    0%   {{ transform: scale(0.76); opacity: 0; }}
    100% {{ transform: scale(1.0); opacity: 1; }}
  }}
  @keyframes kfLeft {{
    0%   {{ transform: translateX(-64px); opacity: 0; }}
    100% {{ transform: translateX(0); opacity: 1; }}
  }}
  @keyframes kfFade {{
    0%   {{ opacity: 0; }}
    100% {{ opacity: 1; }}
  }}
  @keyframes ringFill {{
    0%   {{ stroke-dashoffset: 892; }}
    100% {{ stroke-dashoffset: 210; }}
  }}
</style>
</head>
<body>
  <div id="root" data-composition-id="main" data-no-timeline data-start="0" data-duration="{dur_total:.3f}" data-width="{width}" data-height="{height}" data-fps="{FPS}">
    <div id="bg-layer" class="clip" data-start="0" data-duration="{dur_total:.3f}" data-track-index="0">
      <div class="grid-bg"></div>
      <div class="glow-orb"></div>
      <div class="glow-orb-2"></div>
    </div>
{all_scenes}
  </div>
</body>
</html>"""


def _render_hyperframes_html(html_content: str, out_mp4: str, timeout_sec: int = 240) -> str | None:
    """
    Writes a temporary HyperFrames project and renders it to out_mp4 via `npx -y hyperframes render`.
    Returns out_mp4 on success, or None if HyperFrames fails (allowing seamless fallback).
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
        err_tail = (res.stderr or res.stdout or "").strip().splitlines()[-10:]
        print("⚠️ [hyperframes] Render failed:\n" + "\n".join(err_tail))
        return None
    except Exception as e:
        print(f"⚠️ [hyperframes] Render exception: {e}")
        return None
    finally:
        shutil.rmtree(proj_dir, ignore_errors=True)


def render_hyperframes_full_short(
    subtitle_chunks: list,
    total_duration: float,
    out_mp4: str,
    palette: dict = None,
    script_json: dict = None,
    width: int = FRAME_W,
    height: int = FRAME_H,
) -> str | None:
    """
    Renders the motion-graphics base video in a SINGLE HyperFrames pass across 8 animated templates
    (supports both 9:16 Shorts 1080x1920 and 16:9 Longform 1920x1080).
    """
    if not subtitle_chunks:
        return None
    palette = palette or {}
    accent = palette.get("progress_bar") or palette.get("caption_highlight") or (0, 212, 255)
    primary = palette.get("primary") or (255, 184, 0)
    html_str = _build_full_short_html(
        subtitle_chunks=subtitle_chunks,
        total_duration=total_duration,
        accent_rgb=accent,
        primary_rgb=primary,
        script_json=script_json,
        width=width,
        height=height,
    )
    print(f"✨ [hyperframes] Rendering full-timeline motion-graphics ({width}x{height}, {len(subtitle_chunks)} scenes, {total_duration:.2f}s)...")
    return _render_hyperframes_html(html_str, out_mp4, timeout_sec=600)


def render_hyperframes_hook_card(
    hook_text: str,
    duration: float,
    out_mp4: str,
    number_hook: str = "",
    category: str = "",
    accent_color: tuple = (0, 212, 255),
) -> str | None:
    """Renders a standalone animated 9:16 Scene 1 Stat/Hook Card MP4 using HyperFrames."""
    chunks = [{"start": 0.0, "duration": duration, "text": hook_text, "english_caption": number_hook}]
    return render_hyperframes_full_short(
        subtitle_chunks=chunks,
        total_duration=duration,
        out_mp4=out_mp4,
        palette={"progress_bar": accent_color, "primary": (255, 184, 0)},
        script_json={"number_hook": number_hook, "category": category, "hook": hook_text},
    )


def render_hyperframes_reveal_card(
    reveal_text: str,
    duration: float,
    out_mp4: str,
    source_name: str = "",
    accent_color: tuple = (255, 184, 0),
) -> str | None:
    """Renders a standalone animated 9:16 Verified Reveal Card MP4 using HyperFrames."""
    chunks = [
        {"start": 0.0, "duration": duration, "text": reveal_text},
    ]
    meta = {"source_url": source_name}
    html_str = _build_full_short_html(
        subtitle_chunks=chunks,
        total_duration=duration,
        accent_rgb=accent_color,
        primary_rgb=accent_color,
        script_json=meta,
    ).replace('data-track-index="1">\n      <div class="stage">', 'data-track-index="1">\n      <div class="stage">')
    # Use reveal template directly
    single_scene = _build_scene_markup(
        idx=0, template="reveal_verified", text=reveal_text, start=0.0, dur=duration,
        english_anchor="", hero_stat="", category_label="", source_label=source_name,
    )
    html_str = re.sub(
        r'<div id="scene-0".*?</div>\s*</div>\s*</div>\s*</div>',
        single_scene,
        html_str,
        count=1,
        flags=re.S,
    )
    print(f"✨ [hyperframes] Rendering animated Reveal Card ({duration:.2f}s)...")
    return _render_hyperframes_html(html_str, out_mp4, timeout_sec=120)
