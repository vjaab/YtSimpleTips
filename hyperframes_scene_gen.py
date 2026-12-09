"""
hyperframes_scene_gen.py — Full-Timeline & Hero HyperFrames Motion-Graphics Engine for Tamil Shorts & Longform.

Uses HeyGen's open-source HyperFrames (Apache 2.0, HTML/CSS/SVG @keyframes -> Headless Chrome -> MP4)
enhanced with 7 visual templates distilled from `artemnovitckii/claude-animation-skills` (MIT):

  Core & Animation-Skill Templates (`render_hyperframes_full_short`):
      1. `hook_stat`           — Scene 0 slamming shock number/stat + category pill + Tamil hook
      2. `minimalistic_steps`  — (/minimalistic-graphics) Pure-black hairline rising steps + hopping white dot + orbit
      3. `dan_koe_tree`        — (/dan-koe) Pure-black hairline binary compounding tree growing from a single white dot
      4. `live_graph`          — (/graph) Smooth self-drawing Bezier growth chart + pulsing tip + live metric
      5. `kurzgesagt_space`    — (/kurzgesagt) Deep navy-purple flat-vector planets with night crescents & twinkling stars
      6. `exploded_breakdown`  — (/breakdown) 3D-perspective isometric exploded layers + self-drawing leader lines
      7. `map_route`           — (/map-route) Dark city-grid map + self-drawing glowing route + bouncing drop-pin + ETA
      8. `stick_explainer`     — (/stick-figure + /zach-d-films) Animated cartoon stick-figure + red impact force-ripple
      9. `svg_gauge`           — Animated SVG circular data gauge/ring for numeric/stat beats
     10. `split_compare`       — Animated contrast card for myth vs reality / insight beats
     11. `step_beat`           — Oversized translucent beat counter + animated accent bar + English anchor
     12. `spotlight_card`      — Dark-glass neon-bordered focus card
     13. `kinetic_type`        — Giant kinetic Tamil typography with highlighted numbers & English terms
     14. `reveal_verified`     — ~70% Twist scene with slamming "✓ உண்மை இதுதான்!" stamp + source pill
     15. `cta_loop`            — Final scene animated comment-bubble CTA designed to loop cleanly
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


def _pick_scene_template(
    idx: int,
    total: int,
    text: str,
    reveal_idx: int,
    category: str = "",
    prev_template: str = "",
) -> str:
    """
    Content-aware motion-graphics template router combining core HyperFrames templates
    with 7 styles distilled from `claude-animation-skills`.
    Guarantees adjacent scenes never repeat the same template.
    """
    if idx == 0:
        return "hook_stat"
    if idx == total - 1 and total >= 3:
        return "cta_loop"
    if idx == reveal_idx:
        return "reveal_verified"

    txt = str(text or "").lower()
    candidate = None

    if any(k in txt for k in ("whatsapp", "sms", "otp", "upi", "link", "message", "scam", "fraud", "மோசடி", "மெசேஜ்", "ஓடிபி", "லிங்க்", "வாட்ஸ்அப்")):
        candidate = "whatsapp_scam_chat"
    elif any(k in txt for k in ("space", "planet", "earth", "moon", "sun", "brain", "heart", "science", "விண்வெளி", "பூமி", "நிலா", "மூளை", "இதயம்", "அறிவியல்")):
        candidate = "kurzgesagt_space"
    elif any(k in txt for k in ("km", "mile", "city", "route", "map", "country", "india", "world", "travel", "தூரம்", "நகரம்", "நாடு", "பயணம்", "உலகம்")):
        candidate = "map_route"
    elif any(k in txt for k in ("scam", "hack", "warning", "danger", "secret", "what if", "shock", "மோசடி", "ஆபத்து", "ரகசியம்", "எச்சரிக்கை", "தவறு")):
        candidate = "stick_explainer"
    elif any(k in txt for k in ("habit", "step", "daily", "choice", "compound", "mind", "success", "life", "பழக்கம்", "படி", "தினமும்", "முடிவு", "வெற்றி", "வாழ்க்கை")):
        candidate = "minimalistic_steps" if idx % 2 == 1 else "dan_koe_tree"
    elif any(k in txt for k in ("phone", "mobile", "battery", "chip", "screen", "device", "app", "போன்", "மொபைல்", "பேட்டரி", "சிப்", "உள்ளே", "செட்டிங்")):
        candidate = "exploded_breakdown"
    elif re.search(r"\d[\d,\.]*\s*(%|₹|x|k|m|b|crore|lakh|மடங்கு|கோடி|லட்சம்|ரூபாய்)", txt) or (
        re.search(r"\d", txt) and idx % 2 == 1
    ):
        candidate = "live_graph" if prev_template != "live_graph" else "svg_gauge"

    if candidate and candidate != prev_template:
        return candidate

    middle_pool = [
        "minimalistic_steps",
        "live_graph",
        "exploded_breakdown",
        "kurzgesagt_space",
        "dan_koe_tree",
        "map_route",
        "stick_explainer",
        "kinetic_type",
        "step_beat",
        "split_compare",
        "spotlight_card",
    ]
    pick = middle_pool[(idx - 1) % len(middle_pool)]
    if pick == prev_template:
        pick = middle_pool[idx % len(middle_pool)]
    return pick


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

    if template == "minimalistic_steps":
        sub_label = anchor_esc if anchor_esc else "STEP BY STEP"
        return f"""
    <div id="{cid}" class="clip scene-wrap min-canvas" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:28px">
        <div class="min-kicker anim-fade">{sub_label}</div>
        <svg class="skill-svg" width="560" height="360" viewBox="0 0 560 360">
          <rect class="min-step s1" x="40"  y="270" width="84" height="60"  rx="4" />
          <rect class="min-step s2" x="140" y="220" width="84" height="110" rx="4" />
          <rect class="min-step s3" x="240" y="170" width="84" height="160" rx="4" />
          <rect class="min-step s4" x="340" y="120" width="84" height="210" rx="4" />
          <rect class="min-step s5" x="440" y="70"  width="84" height="260" rx="4" />
          <circle class="min-orbit" cx="482" cy="48" r="34" />
          <circle class="min-dot"   cx="82"  cy="252" r="11" />
        </svg>
        <div class="main-text kinetic-big anim-rise" style="font-size:{f_md}px">{rich_text}</div>
      </div>
    </div>"""

    if template == "dan_koe_tree":
        sub_label = anchor_esc if anchor_esc else "COMPOUNDING EFFECT"
        return f"""
    <div id="{cid}" class="clip scene-wrap min-canvas" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:26px">
        <div class="min-kicker anim-fade">{sub_label}</div>
        <svg class="skill-svg" width="540" height="380" viewBox="0 0 540 380">
          <path class="dk-branch b1" d="M270 330 L270 245" />
          <path class="dk-branch b2" d="M270 245 L185 170 M270 245 L355 170" />
          <path class="dk-branch b3" d="M185 170 L125 100 M185 170 L235 100 M355 170 L305 100 M355 170 L415 100" />
          <path class="dk-branch b4" d="M125 100 L92 50 M125 100 L155 50 M235 100 L205 50 M235 100 L262 50 M305 100 L278 50 M305 100 L335 50 M415 100 L385 50 M415 100 L448 50" />
          <circle class="dk-root" cx="270" cy="336" r="10" />
          <circle class="dk-pulse" cx="270" cy="336" r="24" />
          <circle class="dk-tip" cx="92"  cy="50" r="5" /><circle class="dk-tip" cx="155" cy="50" r="5" />
          <circle class="dk-tip" cx="205" cy="50" r="5" /><circle class="dk-tip" cx="262" cy="50" r="5" />
          <circle class="dk-tip" cx="278" cy="50" r="5" /><circle class="dk-tip" cx="335" cy="50" r="5" />
          <circle class="dk-tip" cx="385" cy="50" r="5" /><circle class="dk-tip" cx="448" cy="50" r="5" />
        </svg>
        <div class="main-text kinetic-big anim-rise" style="font-size:{f_md}px">{rich_text}</div>
      </div>
    </div>"""

    if template == "live_graph":
        m = re.search(r"(\d[\d,\.]*\s*(?:%|₹|x|X|K|M|B)?)", text)
        metric_str = html.escape((m.group(1).strip() if m else hero_stat)[:14])
        metric_lbl = anchor_esc if anchor_esc else "DATA TREND"
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:24px">
        <div class="graph-card anim-pop">
          <div class="graph-head">
            <span class="graph-lbl">{metric_lbl}</span>
            <span class="graph-val">{metric_str}</span>
          </div>
          <svg class="skill-svg" width="760" height="310" viewBox="0 0 760 310">
            <defs>
              <linearGradient id="gArea{idx}" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="var(--accent)" stop-opacity="0.38" />
                <stop offset="100%" stop-color="var(--accent)" stop-opacity="0.0" />
              </linearGradient>
            </defs>
            <line x1="30" y1="55"  x2="730" y2="55"  stroke="rgba(255,255,255,0.10)" stroke-width="1.5" />
            <line x1="30" y1="125" x2="730" y2="125" stroke="rgba(255,255,255,0.10)" stroke-width="1.5" />
            <line x1="30" y1="195" x2="730" y2="195" stroke="rgba(255,255,255,0.10)" stroke-width="1.5" />
            <line x1="30" y1="265" x2="730" y2="265" stroke="rgba(255,255,255,0.18)" stroke-width="2" />
            <path class="graph-area" d="M40 258 C160 252, 260 236, 370 198 C490 156, 595 95, 718 46 L718 265 L40 265 Z" fill="url(#gArea{idx})" />
            <path class="graph-line" d="M40 258 C160 252, 260 236, 370 198 C490 156, 595 95, 718 46" />
            <circle class="graph-tip-ring" cx="718" cy="46" r="18" />
            <circle class="graph-tip"      cx="718" cy="46" r="9" />
          </svg>
        </div>
        <div class="glass-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
      </div>
    </div>"""

    if template == "kurzgesagt_space":
        tag_txt = anchor_esc if anchor_esc else "SCIENCE EXPLAINED"
        return f"""
    <div id="{cid}" class="clip scene-wrap kurz-canvas" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:28px">
        <div class="kurz-pill anim-pop">✦ {tag_txt}</div>
        <svg class="skill-svg" width="660" height="340" viewBox="0 0 660 340">
          <circle class="k-star s1" cx="70"  cy="55"  r="4" /><circle class="k-star s2" cx="590" cy="68"  r="5" />
          <circle class="k-star s3" cx="145" cy="285" r="3" /><circle class="k-star s2" cx="535" cy="275" r="4" />
          <circle class="k-star s1" cx="330" cy="36"  r="3" />
          <g class="k-planet p-left">
            <circle cx="150" cy="175" r="64" fill="#38BDF8" />
            <path d="M150 111 A64 64 0 0 0 150 239 A46 64 0 0 1 150 111 Z" fill="rgba(12,8,48,0.46)" />
            <ellipse cx="150" cy="175" rx="98" ry="22" fill="none" stroke="#FDE047" stroke-width="7" transform="rotate(-14 150 175)" />
          </g>
          <g class="k-planet p-mid">
            <circle cx="340" cy="165" r="90" fill="#FB923C" />
            <rect x="256" y="138" width="168" height="18" rx="9" fill="#F97316" opacity="0.65" />
            <rect x="262" y="176" width="156" height="14" rx="7" fill="#EA580C" opacity="0.55" />
            <path d="M340 75 A90 90 0 0 0 340 255 A64 90 0 0 1 340 75 Z" fill="rgba(12,8,48,0.42)" />
          </g>
          <g class="k-planet p-right">
            <circle cx="528" cy="182" r="52" fill="#A78BFA" />
            <path d="M528 130 A52 52 0 0 0 528 234 A36 52 0 0 1 528 130 Z" fill="rgba(12,8,48,0.46)" />
          </g>
        </svg>
        <div class="glass-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
      </div>
    </div>"""

    if template == "exploded_breakdown":
        hdr = anchor_esc if anchor_esc else "EXPLODED BREAKDOWN"
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:24px">
        <div class="min-kicker anim-fade">◈ {hdr}</div>
        <svg class="skill-svg" width="760" height="360" viewBox="0 0 760 360">
          <g class="bd-layer l4">
            <polygon points="220,275 340,225 460,275 340,325" fill="rgba(255,255,255,0.08)" stroke="rgba(255,255,255,0.45)" stroke-width="2" />
            <line class="bd-leader" x1="460" y1="275" x2="555" y2="275" />
            <text x="568" y="282" class="bd-lbl">04 BASE</text>
          </g>
          <g class="bd-layer l3">
            <polygon points="220,220 340,170 460,220 340,270" fill="rgba(0,212,255,0.16)" stroke="var(--accent)" stroke-width="2.5" />
            <line class="bd-leader" x1="460" y1="220" x2="555" y2="220" />
            <text x="568" y="227" class="bd-lbl">03 CORE</text>
          </g>
          <g class="bd-layer l2">
            <polygon points="220,165 340,115 460,165 340,215" fill="rgba(255,184,0,0.18)" stroke="var(--primary)" stroke-width="2.5" />
            <line class="bd-leader" x1="460" y1="165" x2="555" y2="165" />
            <text x="568" y="172" class="bd-lbl">02 LOGIC</text>
          </g>
          <g class="bd-layer l1">
            <polygon points="220,110 340,60 460,110 340,160" fill="rgba(255,255,255,0.16)" stroke="#FFFFFF" stroke-width="2.5" />
            <line class="bd-leader" x1="460" y1="110" x2="555" y2="110" />
            <text x="568" y="117" class="bd-lbl">01 SURFACE</text>
          </g>
        </svg>
        <div class="glass-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
      </div>
    </div>"""

    if template == "map_route":
        dest_lbl = anchor_esc if anchor_esc else "ROUTE TRACE"
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:24px">
        <div class="map-card anim-pop">
          <div class="map-eta">▲ {dest_lbl}</div>
          <svg class="skill-svg" width="760" height="330" viewBox="0 0 760 330">
            <rect x="40"  y="40"  width="150" height="80"  rx="10" fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.14)" />
            <rect x="230" y="40"  width="170" height="90"  rx="10" fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.14)" />
            <rect x="440" y="55"  width="130" height="75"  rx="10" fill="rgba(56,189,248,0.12)"  stroke="rgba(56,189,248,0.28)" />
            <rect x="70"  y="175" width="190" height="95"  rx="10" fill="rgba(34,197,94,0.10)"   stroke="rgba(34,197,94,0.25)" />
            <rect x="310" y="185" width="160" height="90"  rx="10" fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.14)" />
            <rect x="520" y="175" width="180" height="100" rx="10" fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.14)" />
            <path class="route-path" d="M90 295 L90 150 L415 150 L415 95 L625 95" />
            <circle cx="90" cy="295" r="9" fill="var(--accent)" />
            <g class="map-pin">
              <path d="M625 46 C608 46 595 59 595 76 C595 98 625 124 625 124 C625 124 655 98 655 76 C655 59 642 46 625 46 Z" fill="#EF4444" stroke="#FFFFFF" stroke-width="3" />
              <circle cx="625" cy="75" r="10" fill="#FFFFFF" />
            </g>
          </svg>
        </div>
        <div class="glass-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
      </div>
    </div>"""

    if template == "whatsapp_scam_chat":
        sender_lbl = anchor_esc if anchor_esc else "UNKNOWN SENDER"
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:24px">
        <div class="wa-phone anim-pop">
          <div class="wa-header">
            <div class="wa-avatar">!</div>
            <div class="wa-meta">
              <div class="wa-name">{sender_lbl}</div>
              <div class="wa-sub">typing...</div>
            </div>
            <div class="wa-dot"></div>
          </div>
          <div class="wa-body">
            <div class="wa-bubble wa-in anim-left">
              <div class="wa-msg">{rich_text}</div>
              <div class="wa-time">10:42 AM</div>
            </div>
            <div class="wa-bubble wa-reply anim-rise">
              <div class="wa-msg">Wait... இது உண்மையா? 🤔</div>
              <div class="wa-time">10:42 AM ✓✓</div>
            </div>
          </div>
          <div class="wa-alert-stamp anim-slam">⚠ SCAM ALERT</div>
        </div>
      </div>
    </div>"""

    if template == "stick_explainer":
        badge_txt = anchor_esc if anchor_esc else "WHAT IF?"
        return f"""
    <div id="{cid}" class="clip scene-wrap" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
      <div class="stage" style="gap:24px">
        <div class="split-tag anim-drop">⚡ {badge_txt}</div>
        <svg class="skill-svg" width="540" height="330" viewBox="0 0 540 330">
          <circle class="impact-ring r1" cx="375" cy="145" r="36" />
          <circle class="impact-ring r2" cx="375" cy="145" r="36" />
          <circle cx="375" cy="145" r="16" fill="#EF4444" />
          <g class="stick-hero" stroke="#FFFFFF" stroke-width="9" stroke-linecap="round" stroke-linejoin="round" fill="none">
            <circle cx="175" cy="90" r="38" fill="#FFFFFF" />
            <circle cx="164" cy="84" r="4" fill="#0B1020" stroke="none" />
            <circle cx="188" cy="84" r="4" fill="#0B1020" stroke="none" />
            <path d="M167 104 Q176 112 186 104" stroke="#0B1020" stroke-width="4" />
            <line x1="175" y1="128" x2="175" y2="232" />
            <line x1="175" y1="158" x2="122" y2="202" />
            <line class="stick-arm" x1="175" y1="158" x2="268" y2="145" />
            <line x1="175" y1="232" x2="136" y2="306" />
            <line x1="175" y1="232" x2="218" y2="306" />
          </g>
        </svg>
        <div class="glass-card anim-rise">
          <div class="main-text" style="font-size:{f_md}px">{rich_text}</div>
        </div>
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
    prev_tpl = ""
    for i, chunk in enumerate(subtitle_chunks):
        c_start = max(0.0, float(chunk.get("start", 0.0)))
        if i < num_chunks - 1:
            next_start = float(subtitle_chunks[i + 1].get("start", c_start + float(chunk.get("duration", 2.0))))
            c_dur = max(0.4, next_start - c_start)
        else:
            c_dur = max(0.4, dur_total - c_start)

        text = str(chunk.get("text") or chunk.get("narration") or "").strip() or "…"
        anchor = str(chunk.get("english_caption") or "").strip()
        tpl = _pick_scene_template(i, num_chunks, text, reveal_idx, category=cat_clean, prev_template=prev_tpl)
        prev_tpl = tpl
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

  /* ── CLAUDE-ANIMATION-SKILLS TEMPLATES (MINIMALISTIC, DAN-KOE, GRAPH, KURZGESAGT, BREAKDOWN, MAP, STICK) ── */
  .skill-svg {{ max-width: 92%; height: auto; overflow: visible; }}
  .min-canvas {{ background: #050505; }}
  .min-kicker {{
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-size: 24px;
    letter-spacing: 3px;
    color: rgba(255,255,255,0.62);
    text-transform: uppercase;
  }}
  .min-step {{
    fill: none;
    stroke: rgba(255,255,255,0.88);
    stroke-width: 2.2;
    transform-origin: center bottom;
    animation: kfStepRise 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
  }}
  .min-step.s1 {{ animation-delay: 0.05s; }}
  .min-step.s2 {{ animation-delay: 0.16s; }}
  .min-step.s3 {{ animation-delay: 0.27s; }}
  .min-step.s4 {{ animation-delay: 0.38s; }}
  .min-step.s5 {{ animation-delay: 0.49s; }}
  .min-dot {{
    fill: #FFFFFF;
    filter: drop-shadow(0 0 12px rgba(255,255,255,0.95));
    animation: kfDotClimb 1.15s cubic-bezier(0.22, 1, 0.36, 1) 0.12s both;
  }}
  .min-orbit {{
    fill: none;
    stroke: var(--accent);
    stroke-width: 2.2;
    stroke-dasharray: 220;
    stroke-dashoffset: 220;
    animation: kfStrokeDraw 0.65s ease-out 0.95s forwards;
  }}
  .dk-branch {{
    fill: none;
    stroke: rgba(255,255,255,0.84);
    stroke-width: 2;
    stroke-dasharray: 240;
    stroke-dashoffset: 240;
    animation: kfStrokeDraw 0.55s ease-out forwards;
  }}
  .dk-branch.b1 {{ animation-delay: 0.05s; }}
  .dk-branch.b2 {{ animation-delay: 0.22s; }}
  .dk-branch.b3 {{ animation-delay: 0.40s; }}
  .dk-branch.b4 {{ animation-delay: 0.58s; }}
  .dk-root {{ fill: #FFFFFF; filter: drop-shadow(0 0 14px rgba(255,255,255,0.9)); }}
  .dk-pulse {{
    fill: none;
    stroke: var(--accent);
    stroke-width: 2;
    transform-origin: 270px 336px;
    animation: kfPulseRing 1.4s ease-out 0.15s infinite;
  }}
  .dk-tip {{
    fill: var(--accent);
    filter: drop-shadow(0 0 10px var(--accent-glow));
    opacity: 0;
    animation: kfFade 0.35s ease-out 0.85s forwards;
  }}
  .graph-card, .map-card {{
    width: 100%;
    max-width: {card_max_w}px;
    padding: 30px 34px;
    border-radius: 26px;
    background: rgba(10, 14, 24, 0.92);
    border: 2px solid rgba(255,255,255,0.14);
    box-shadow: 0 22px 54px rgba(0,0,0,0.72);
  }}
  .graph-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: 12px;
  }}
  .graph-lbl {{
    font-family: 'MontserratExtraBold', sans-serif;
    font-size: 24px;
    letter-spacing: 2px;
    color: rgba(255,255,255,0.68);
  }}
  .graph-val {{
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-size: 62px;
    color: var(--accent);
    text-shadow: 0 0 24px var(--accent-glow);
  }}
  .graph-line {{
    fill: none;
    stroke: var(--accent);
    stroke-width: 6;
    stroke-linecap: round;
    stroke-dasharray: 920;
    stroke-dashoffset: 920;
    animation: kfGraphDraw 0.95s cubic-bezier(0.22, 1, 0.36, 1) 0.10s forwards;
  }}
  .graph-area {{ opacity: 0; animation: kfFade 0.65s ease-out 0.45s forwards; }}
  .graph-tip {{ fill: #FFFFFF; opacity: 0; animation: kfFade 0.25s ease-out 0.92s forwards; }}
  .graph-tip-ring {{
    fill: none;
    stroke: var(--accent);
    stroke-width: 3;
    transform-origin: 718px 46px;
    opacity: 0;
    animation: kfPulseRing 1.3s ease-out 0.92s infinite;
  }}
  .kurz-canvas {{
    background: linear-gradient(180deg, #140c3f 0%, #0c0830 100%);
  }}
  .kurz-pill {{
    padding: 12px 30px;
    border-radius: 999px;
    background: #38BDF8;
    color: #090624;
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-size: 26px;
    font-weight: 800;
    box-shadow: 0 10px 28px rgba(56,189,248,0.45);
  }}
  .k-star {{ fill: #FFFFFF; animation: kfTwinkle 1.6s ease-in-out infinite; }}
  .k-star.s2 {{ animation-delay: 0.45s; fill: #C4B5FD; }}
  .k-star.s3 {{ animation-delay: 0.90s; }}
  .k-planet {{ animation: kfPop 0.55s cubic-bezier(0.34, 1.56, 0.64, 1) both; }}
  .k-planet.p-left  {{ animation-delay: 0.08s; transform-origin: 150px 175px; }}
  .k-planet.p-mid   {{ animation-delay: 0.22s; transform-origin: 340px 165px; }}
  .k-planet.p-right {{ animation-delay: 0.36s; transform-origin: 528px 182px; }}
  .bd-layer {{ animation: kfRise 0.52s cubic-bezier(0.22, 1, 0.36, 1) both; }}
  .bd-layer.l4 {{ animation-delay: 0.06s; }}
  .bd-layer.l3 {{ animation-delay: 0.18s; }}
  .bd-layer.l2 {{ animation-delay: 0.30s; }}
  .bd-layer.l1 {{ animation-delay: 0.42s; }}
  .bd-leader {{
    stroke: rgba(255,255,255,0.65);
    stroke-width: 2;
    stroke-dasharray: 120;
    stroke-dashoffset: 120;
    animation: kfStrokeDraw 0.45s ease-out 0.45s forwards;
  }}
  .bd-lbl {{
    font-family: 'MontserratExtraBold', sans-serif;
    font-size: 22px;
    fill: #F8FAFC;
    letter-spacing: 1.5px;
  }}
  .map-eta {{
    display: inline-block;
    padding: 8px 20px;
    border-radius: 10px;
    background: rgba(56,189,248,0.18);
    border: 1.5px solid var(--accent);
    color: var(--accent);
    font-family: 'MontserratExtraBold', sans-serif;
    font-size: 22px;
    margin-bottom: 12px;
  }}
  .route-path {{
    fill: none;
    stroke: var(--accent);
    stroke-width: 7;
    stroke-linecap: round;
    stroke-linejoin: round;
    stroke-dasharray: 900;
    stroke-dashoffset: 900;
    animation: kfGraphDraw 0.95s ease-out 0.12s forwards;
  }}
  .map-pin {{
    transform-origin: 625px 124px;
    animation: kfDrop 0.42s cubic-bezier(0.34, 1.56, 0.64, 1) 0.82s both;
  }}
  .impact-ring {{
    fill: none;
    stroke: #EF4444;
    stroke-width: 5;
    transform-origin: 375px 145px;
    animation: kfRippleOut 1.15s ease-out infinite;
  }}
  .impact-ring.r2 {{ animation-delay: 0.45s; stroke: var(--primary); }}
  .stick-arm {{
    transform-origin: 175px 158px;
    animation: kfArmPoint 0.7s ease-in-out 0.15s infinite alternate;
  }}
  .wa-phone {{
    position: relative;
    width: 100%;
    max-width: {card_max_w}px;
    border-radius: 30px;
    background: #0b141a;
    border: 2.5px solid rgba(255,255,255,0.16);
    box-shadow: 0 26px 64px rgba(0,0,0,0.82);
    overflow: hidden;
    text-align: left;
  }}
  .wa-header {{
    display: flex;
    align-items: center;
    gap: 18px;
    padding: 22px 28px;
    background: #1f2c34;
    border-bottom: 1.5px solid rgba(255,255,255,0.08);
  }}
  .wa-avatar {{
    width: 58px;
    height: 58px;
    border-radius: 50%;
    background: #EF4444;
    color: #FFFFFF;
    font-family: 'MontserratExtraBold', sans-serif;
    font-size: 34px;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  .wa-name {{
    font-family: 'MontserratExtraBold', 'NotoSansTamil', sans-serif;
    font-size: 26px;
    color: #E9EDEF;
  }}
  .wa-sub {{
    font-size: 20px;
    color: #25D366;
    margin-top: 2px;
  }}
  .wa-dot {{
    margin-left: auto;
    width: 16px;
    height: 16px;
    border-radius: 50%;
    background: #EF4444;
    box-shadow: 0 0 16px #EF4444;
  }}
  .wa-body {{
    padding: 32px 28px 44px;
    display: flex;
    flex-direction: column;
    gap: 22px;
  }}
  .wa-bubble {{
    max-width: 86%;
    padding: 22px 26px;
    border-radius: 22px;
    box-shadow: 0 10px 26px rgba(0,0,0,0.45);
  }}
  .wa-in {{
    align-self: flex-start;
    background: #202c33;
    border-top-left-radius: 6px;
    border-left: 5px solid #EF4444;
  }}
  .wa-reply {{
    align-self: flex-end;
    background: #005c4b;
    border-top-right-radius: 6px;
  }}
  .wa-msg {{
    font-size: 38px;
    font-weight: 800;
    line-height: 1.35;
    color: #F8FAFC;
  }}
  .wa-time {{
    font-family: 'MontserratExtraBold', sans-serif;
    font-size: 18px;
    color: rgba(255,255,255,0.55);
    text-align: right;
    margin-top: 8px;
  }}
  .wa-alert-stamp {{
    position: absolute;
    right: 26px;
    bottom: 22px;
    padding: 10px 24px;
    border-radius: 12px;
    background: #DC2626;
    border: 2.5px solid #FCA5A5;
    color: #FFFFFF;
    font-family: 'MontserratExtraBold', sans-serif;
    font-size: 24px;
    letter-spacing: 1.6px;
    transform: rotate(-4deg);
    box-shadow: 0 10px 28px rgba(220,38,38,0.55);
  }}

  @keyframes kfStepRise {{
    0%   {{ transform: scaleY(0.05); opacity: 0; }}
    100% {{ transform: scaleY(1); opacity: 1; }}
  }}
  @keyframes kfDotClimb {{
    0%   {{ transform: translate(0px, 0px); }}
    25%  {{ transform: translate(100px, -50px); }}
    50%  {{ transform: translate(200px, -100px); }}
    75%  {{ transform: translate(300px, -150px); }}
    100% {{ transform: translate(400px, -204px); }}
  }}
  @keyframes kfStrokeDraw {{
    to {{ stroke-dashoffset: 0; }}
  }}
  @keyframes kfGraphDraw {{
    to {{ stroke-dashoffset: 0; }}
  }}
  @keyframes kfPulseRing {{
    0%   {{ transform: scale(0.7); opacity: 0.9; }}
    100% {{ transform: scale(2.1); opacity: 0; }}
  }}
  @keyframes kfTwinkle {{
    0%, 100% {{ opacity: 0.35; }}
    50%      {{ opacity: 1; }}
  }}
  @keyframes kfRippleOut {{
    0%   {{ transform: scale(0.5); opacity: 0.95; }}
    100% {{ transform: scale(2.8); opacity: 0; }}
  }}
  @keyframes kfArmPoint {{
    0%   {{ transform: rotate(-6deg); }}
    100% {{ transform: rotate(8deg); }}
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
