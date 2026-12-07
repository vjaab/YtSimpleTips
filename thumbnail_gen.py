"""
thumbnail_gen.py — Premium Faceless Infotainment Thumbnail Generator V2.
Generates highly click-worthy Tamil thumbnails using Imagen-4 and Noto Sans Tamil.
Features 4 layout variants with category-specific color palettes for A/B testing.
"""

import os
import random
import time
import math
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont
from google import genai
from config import GEMINI_API_KEY, OUTPUT_DIR, ASSETS_DIR, ENABLE_CATEGORY_COLORS, get_gemini_client, rotate_gemini_api_key, GEMINI_API_KEYS
from infographic_gen import get_font_for_text

THUMB_W, THUMB_H = 1280, 720  # Standard YouTube 16:9 Thumbnail size

# ── DEFAULT COLOR PALETTE ──
_DEFAULT_ACCENT = (204, 255, 0)  # Electric Lime (original brand)
_DEFAULT_SECONDARY = (15, 15, 10)

def _get_accent_colors(script_json):
    """Resolves accent colors from category palette or falls back to defaults."""
    if ENABLE_CATEGORY_COLORS:
        try:
            from ecosystem_logic import get_category_color_palette
            category = script_json.get("sub_category", "")
            if category:
                palette = get_category_color_palette(category)
                return palette.get("thumbnail_accent", _DEFAULT_ACCENT), palette.get("secondary", _DEFAULT_SECONDARY), palette.get("emoji", "🤯")
        except Exception:
            pass
    return _DEFAULT_ACCENT, _DEFAULT_SECONDARY, "🤯"


def _generate_pexels_background(prompt_context):
    """Fetches a high-quality landscape stock photo from Pexels as a fallback."""
    import requests
    from config import PEXELS_API_KEY, ENABLE_STOCK_FOOTAGE
    if not ENABLE_STOCK_FOOTAGE:
        return None
    if not PEXELS_API_KEY or not PEXELS_API_KEY.strip() or "XXX" in PEXELS_API_KEY:
        print("⚠️ [thumbnail] Pexels API Key missing or invalid. Skipping stock search fallback.")
        return None
        
    try:
        print(f"🎨 [thumbnail] Attempting Pexels landscape stock photo fallback for: {prompt_context[:50]}...")
        headers = {"Authorization": PEXELS_API_KEY}
        
        # Clean query: extract keywords to make the search generic and highly relevant
        fillers = {"a", "the", "cinematic", "photorealistic", "detailed", "in", "of", "and", "landscape", "aspect", "ratio", "no", "text", "watermarks", "faces"}
        words = [w.strip(",.!?\"'") for w in prompt_context.split() if w.lower() not in fillers]
        query = " ".join(words[:4]) if words else "infotainment"
        
        url = f"https://api.pexels.com/v1/search?query={requests.utils.quote(query)}&per_page=15&orientation=landscape"
        r = requests.get(url, headers=headers, timeout=10)
        if r.status_code == 200:
            data = r.json()
            photos = data.get("photos", [])
            if photos:
                photo = random.choice(photos[:5])
                download_url = photo.get("src", {}).get("large2x") or photo.get("src", {}).get("large")
                if download_url:
                    print(f"📥 [thumbnail] Downloading landscape stock photo: {download_url[:60]}...")
                    resp = requests.get(download_url, timeout=20)
                    if resp.status_code == 200:
                        from io import BytesIO
                        img = Image.open(BytesIO(resp.content))
                        print("✅ [thumbnail] Background retrieved from Pexels")
                        return img
    except Exception as e:
        print(f"⚠️ [thumbnail] Pexels stock fallback failed: {e}")
    return None


def _generate_pollinations_background(prompt_context):
    """Generates an image via Pollinations AI as a fallback."""
    import requests
    try:
        print("🎨 [thumbnail] Attempting Pollinations AI fallback for background...")
        prompt = (
            f"A striking, highly detailed, high-contrast background image related to: {prompt_context}. "
            "Cinematic studio lighting, rich colors, photorealistic, 8k, landscape 16:9 aspect ratio. "
            "No text, no watermarks, no faces."
        )
        encoded_prompt = requests.utils.quote(prompt)
        url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1280&height=720&nologo=true"
        resp = requests.get(url, timeout=30)
        if resp.status_code == 200:
            from io import BytesIO
            img = Image.open(BytesIO(resp.content))
            print("✅ [thumbnail] Background generated with Pollinations AI")
            return img
    except Exception as e:
        print(f"⚠️ [thumbnail] Pollinations AI fallback failed: {e}")
    return None


def _generate_imagen_background(prompt_context):
    """Generates an eye-catching background image via Imagen 4.0."""
    print(f"🎨 [thumbnail] Generating background for context: {prompt_context[:50]}...")
    
    prompt = (
        f"A striking, highly detailed, high-contrast background image related to: {prompt_context}. "
        "Cinematic studio lighting, rich colors, photorealistic, 8k, landscape 16:9 aspect ratio. "
        "No text, no watermarks, no faces."
    )
    
    models_to_try = [
        "imagen-4.0-generate-001",
        "imagen-4.0-fast-generate-001",
    ]
    
    attempts = 0
    while attempts < 3:
        client = get_gemini_client()
        if not client:
            print("⚠️ [thumbnail] Client missing! Skipping Imagen background generation.")
            break
        for model_name in models_to_try:
            try:
                result = client.models.generate_images(
                    model=model_name,
                    prompt=prompt,
                    config=genai.types.GenerateImagesConfig(
                        number_of_images=1,
                        aspect_ratio="16:9",
                        output_mime_type="image/jpeg",
                    )
                )
                for gen_img in result.generated_images:
                    img_data = gen_img.image.image_bytes
                    temp_path = os.path.join(OUTPUT_DIR, f"temp_thumb_bg_{int(time.time())}.jpg")
                    with open(temp_path, "wb") as f:
                        f.write(img_data)
                    print(f"✅ [thumbnail] Background generated with {model_name}")
                    return Image.open(temp_path)
            except Exception as e:
                err_str = str(e).lower()
                is_depleted_or_429 = "prepayment credits" in err_str or "429" in err_str or "resource exhausted" in err_str
                
                if is_depleted_or_429 and len(GEMINI_API_KEYS) > 1:
                    rotate_gemini_api_key()
                    print("🔄 [thumbnail] Rotated key for Imagen background. Retrying immediately...")
                    break  # Break out of model loop to retry with fresh client
                    
                if "429" in err_str:
                    sleep_time = 15 + attempts * 10
                    print(f"⏳ [thumbnail] Rate limited (429) on {model_name}. Retrying attempt {attempts+1}/3 in {sleep_time}s...")
                    time.sleep(sleep_time)
                    break  # Break out of model loop to retry after sleeping
                else:
                    print(f"⚠️ [thumbnail] {model_name} failed: {e}. Trying next...")
                    continue
        else:
            # Completed the model loop without breaking (no 429/rotation encountered)
            break
        attempts += 1
        
    print("⚠️ [thumbnail] All Imagen models failed. Trying Pexels stock photo fallback...")
    pexels_bg = _generate_pexels_background(prompt_context)
    if pexels_bg:
        return pexels_bg
        
    print("⚠️ [thumbnail] Pexels fallback failed. Trying Pollinations AI fallback...")
    pollinations_bg = _generate_pollinations_background(prompt_context)
    if pollinations_bg:
        return pollinations_bg
        
    print("⚠️ [thumbnail] All backends failed. Using solid dark fallback.")
    return Image.new("RGB", (THUMB_W, THUMB_H), (15, 15, 22))


# ══════════════════════════════════════════════════════════════════════════════
# ── LAYOUT A: "MYSTERY BOX" (Original style, refined) ───────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _layout_mystery_box(canvas, draw, title, headline, accent_color, secondary_color, cat_emoji):
    """Giant emoji + short Tamil hook + red badge. High curiosity gap."""
    
    # Apply a semi-translucent dark vignette over the background
    overlay = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    o_draw = ImageDraw.Draw(overlay)
    for x in range(0, THUMB_W):
        alpha = int(240 * (1.0 - (x / THUMB_W)))
        o_draw.line([x, 0, x, THUMB_H], fill=(0, 0, 0, alpha))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(canvas)
    
    # "தெரியுமா?" badge
    badge_text = "தெரியுமா?"
    font_badge = get_font_for_text(badge_text, 45, "extrabold")
    bbox = font_badge.getbbox(badge_text)
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    bx, by = 80, 80
    draw.rounded_rectangle([bx-25, by-15, bx+bw+25, by+bh+15], radius=20, fill=(220, 20, 60, 255))
    draw.rounded_rectangle([bx-25, by-15, bx+bw+25, by+bh+15], radius=20, outline=(255, 215, 0, 255), width=3)
    draw.text((bx, by-2), badge_text, fill=(255, 255, 255, 255), font=font_badge)
    
    # Tamil title text with backing plate
    hook_lines = [title]
    if len(title) > 20:
        words = title.split()
        mid = len(words) // 2
        hook_lines = [" ".join(words[:mid]), " ".join(words[mid:])]
        
    y = 200
    r, g, b = accent_color
    for line in hook_lines[:2]:
        font_title = get_font_for_text(line, 65, "extrabold")
        bbox = font_title.getbbox(line)
        lw, lh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.rounded_rectangle([60, y-10, 80+lw, y+lh+20], radius=15, fill=(10, 10, 15, 200))
        for ox, oy in [(-2,-2), (2,-2), (-2,2), (2,2), (0,3)]:
            draw.text((80+ox, y+oy), line, fill=(0,0,0,255), font=font_title)
        draw.text((80, y), line, fill=(r, g, b, 255), font=font_title)
        y += lh + 50
        
    # Trending fire badge (top-right)
    try:
        badge_fire = "🔥 TRENDING"
        font_fire = get_font_for_text(badge_fire, 32, "extrabold")
        fb = font_fire.getbbox(badge_fire)
        fbw, fbh = fb[2] - fb[0], fb[3] - fb[1]
        fx, fy = THUMB_W - fbw - 100, 80
        draw.rounded_rectangle([fx-20, fy-10, fx+fbw+20, fy+fbh+10], radius=15, fill=(255, 69, 0, 240))
        draw.text((fx, fy-2), badge_fire, fill=(255, 255, 255, 255), font=font_fire)
    except Exception:
        pass
    
    # Shocked emoji overlay (bottom right)
    try:
        font_emoji = get_font_for_text("😱", 130, "bold")
        ex, ey = THUMB_W - 250, THUMB_H - 220
        draw.text((ex+5, ey+5), "😱", fill=(0,0,0,180), font=font_emoji)
        draw.text((ex, ey), "😱", fill=(255,255,255,255), font=font_emoji)
    except Exception:
        pass
    
    return canvas


# ══════════════════════════════════════════════════════════════════════════════
# ── LAYOUT B: "NUMBER SHOCK" ─────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _layout_number_shock(canvas, draw, title, headline, accent_color, secondary_color, cat_emoji):
    """Split background with huge stat/number in center. High impact."""
    
    # Dark overlay on left half, accent tint on right half
    overlay = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    o_draw = ImageDraw.Draw(overlay)
    # Left side: dark overlay
    o_draw.rectangle([0, 0, THUMB_W // 2, THUMB_H], fill=(0, 0, 0, 180))
    # Right side: accent-tinted overlay
    r, g, b = accent_color
    o_draw.rectangle([THUMB_W // 2, 0, THUMB_W, THUMB_H], fill=(r, g, b, 40))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(canvas)
    
    # Extract a number or key stat from the title (if any digits exist)
    import re
    numbers = re.findall(r'\d[\d,\.]*', title)
    stat_text = numbers[0] if numbers else cat_emoji
    
    # Giant stat number in center
    font_stat = get_font_for_text(stat_text, 180, "extrabold")
    bbox = font_stat.getbbox(stat_text)
    sw, sh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    sx = (THUMB_W - sw) // 2
    sy = (THUMB_H - sh) // 2 - 40
    
    # Shadow
    draw.text((sx+4, sy+4), stat_text, fill=(0, 0, 0, 200), font=font_stat)
    draw.text((sx, sy), stat_text, fill=(r, g, b, 255), font=font_stat)
    
    # Title below the stat
    hook_lines = [title]
    if len(title) > 25:
        words = title.split()
        mid = len(words) // 2
        hook_lines = [" ".join(words[:mid]), " ".join(words[mid:])]
    
    y = sy + sh + 30
    for line in hook_lines[:2]:
        font_title = get_font_for_text(line, 48, "extrabold")
        bbox = font_title.getbbox(line)
        lw, lh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        lx = (THUMB_W - lw) // 2
        # Dark backing plate
        draw.rounded_rectangle([lx - 20, y - 5, lx + lw + 20, y + lh + 10], radius=10, fill=(10, 10, 15, 220))
        draw.text((lx+2, y+2), line, fill=(0, 0, 0, 200), font=font_title)
        draw.text((lx, y), line, fill=(255, 255, 255, 255), font=font_title)
        y += lh + 25
    
    # "தெரியுமா?" badge (top-left)
    badge_text = "தெரியுமா?"
    font_badge = get_font_for_text(badge_text, 38, "extrabold")
    bbox = font_badge.getbbox(badge_text)
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.rounded_rectangle([50, 50, 50+bw+40, 50+bh+20], radius=15, fill=(r, g, b, 255))
    draw.text((70, 60), badge_text, fill=(10, 10, 10, 255), font=font_badge)
    
    return canvas


# ══════════════════════════════════════════════════════════════════════════════
# ── LAYOUT C: "SPOTLIGHT FOCUS" ──────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _layout_spotlight_focus(canvas, draw, title, headline, accent_color, secondary_color, cat_emoji):
    """Single cinematic subject with circular spotlight vignette + glow text."""
    
    # Radial vignette: dark edges, bright center
    overlay = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    o_draw = ImageDraw.Draw(overlay)
    max_r = int(math.sqrt((THUMB_W/2)**2 + (THUMB_H/2)**2))
    for radius in range(max_r, 0, -5):
        alpha = int(200 * (radius / max_r) ** 1.5)
        alpha = min(255, alpha)
        cx, cy = THUMB_W // 2, THUMB_H // 2
        o_draw.ellipse([cx-radius, cy-radius, cx+radius, cy+radius], fill=(0, 0, 0, alpha))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(canvas)
    
    r, g, b = accent_color
    
    # Category emoji (large, center-top)
    try:
        font_emoji = get_font_for_text(cat_emoji, 100, "bold")
        bbox = font_emoji.getbbox(cat_emoji)
        ew = bbox[2] - bbox[0]
        ex = (THUMB_W - ew) // 2
        draw.text((ex+3, 63), cat_emoji, fill=(0,0,0,150), font=font_emoji)
        draw.text((ex, 60), cat_emoji, fill=(255,255,255,255), font=font_emoji)
    except Exception:
        pass
    
    # 2-line title with glow effect
    hook_lines = [title]
    if len(title) > 18:
        words = title.split()
        mid = len(words) // 2
        hook_lines = [" ".join(words[:mid]), " ".join(words[mid:])]
    
    y = THUMB_H // 2 - 20
    for line in hook_lines[:2]:
        font_title = get_font_for_text(line, 62, "extrabold")
        bbox = font_title.getbbox(line)
        lw, lh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        lx = (THUMB_W - lw) // 2
        
        # Glow effect: draw text multiple times with slight offsets in accent color
        for ox, oy in [(-3,-3), (3,-3), (-3,3), (3,3), (-2,0), (2,0), (0,-2), (0,2)]:
            draw.text((lx+ox, y+oy), line, fill=(r, g, b, 100), font=font_title)
        # Main text
        draw.text((lx+2, y+2), line, fill=(0, 0, 0, 255), font=font_title)
        draw.text((lx, y), line, fill=(255, 255, 255, 255), font=font_title)
        y += lh + 35
    
    # Bottom accent bar
    draw.rectangle([0, THUMB_H - 18, THUMB_W, THUMB_H], fill=(r, g, b, 255))
    
    # "Simple Tips by VJ" branding (bottom-left)
    try:
        brand_font = get_font_for_text("Simple Tips by VJ", 26, "bold")
        draw.text((42, THUMB_H - 55), "Simple Tips by VJ", fill=(255, 255, 255, 180), font=brand_font)
    except Exception:
        pass
    
    return canvas


# ══════════════════════════════════════════════════════════════════════════════
# ── LAYOUT D: "CLEAN MODERN" ─────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _layout_clean_modern(canvas, draw, title, headline, accent_color, secondary_color, cat_emoji):
    """Gradient background, large Tamil text, category-colored accent bar. Minimal and premium."""
    
    r, g, b = accent_color
    
    # Smooth gradient overlay from dark-left to accent-tinted-right
    overlay = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    o_draw = ImageDraw.Draw(overlay)
    for x in range(THUMB_W):
        ratio = x / THUMB_W
        # Blend from dark (0,0,0) to slightly accent-tinted
        cr = int(r * ratio * 0.15)
        cg = int(g * ratio * 0.15)
        cb = int(b * ratio * 0.15)
        alpha = int(230 - 80 * ratio)
        o_draw.line([x, 0, x, THUMB_H], fill=(cr, cg, cb, alpha))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(canvas)
    
    # Left accent bar (vertical)
    draw.rectangle([0, 0, 12, THUMB_H], fill=(r, g, b, 255))
    
    # Category pill badge (top-left)
    badge_text = f"{cat_emoji} தெரியுமா?"
    font_badge = get_font_for_text(badge_text, 36, "bold")
    bbox = font_badge.getbbox(badge_text)
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.rounded_rectangle([40, 50, 40+bw+40, 50+bh+20], radius=18, fill=(r, g, b, 255))
    draw.text((60, 60), badge_text, fill=(10, 10, 10, 255), font=font_badge)
    
    # Large title text (left-aligned)
    hook_lines = [title]
    if len(title) > 16:
        words = title.split()
        if len(words) > 2:
            # Try to split into 2-3 lines
            third = max(1, len(words) // 3)
            hook_lines = []
            for i in range(0, len(words), third):
                hook_lines.append(" ".join(words[i:i+third]))
    
    y = 180
    for line in hook_lines[:3]:
        font_title = get_font_for_text(line, 70, "extrabold")
        bbox = font_title.getbbox(line)
        lw, lh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        
        # Drop shadow
        for ox, oy in [(-2,-2), (2,2), (0,3)]:
            draw.text((50+ox, y+oy), line, fill=(0, 0, 0, 255), font=font_title)
        draw.text((50, y), line, fill=(255, 255, 255, 255), font=font_title)
        y += lh + 20
    
    # Bottom accent strip
    draw.rectangle([0, THUMB_H - 10, THUMB_W, THUMB_H], fill=(r, g, b, 255))
    
    # Right-side large emoji (decorative)
    try:
        font_emoji = get_font_for_text(cat_emoji, 200, "bold")
        bbox = font_emoji.getbbox(cat_emoji)
        ew = bbox[2] - bbox[0]
        draw.text((THUMB_W - ew - 40 + 5, THUMB_H // 2 - 120 + 5), cat_emoji, fill=(0,0,0,80), font=font_emoji)
        draw.text((THUMB_W - ew - 40, THUMB_H // 2 - 120), cat_emoji, fill=(255,255,255,120), font=font_emoji)
    except Exception:
        pass
    
    return canvas


# ══════════════════════════════════════════════════════════════════════════════
# ── LAYOUT E: "SPLIT SCREEN" (Variant C comparison) ──────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

def _layout_split_screen(canvas, draw, title, headline, accent_color, secondary_color, cat_emoji):
    """Draws a vertical separation line with BEFORE and AFTER text badges, and title."""
    r, g, b = accent_color
    
    # Draw vertical divider line
    draw.line([THUMB_W // 2, 0, THUMB_W // 2, THUMB_H], fill=(r, g, b, 255), width=6)
    
    # BEFORE label on left side
    font_badge = get_font_for_text("BEFORE", 32, "extrabold")
    draw.rounded_rectangle([40, 40, 200, 90], radius=10, fill=(220, 20, 60, 255))
    draw.text((60, 45), "BEFORE", fill=(255, 255, 255, 255), font=font_badge)
    
    # AFTER label on right side
    draw.rounded_rectangle([THUMB_W - 200, 40, THUMB_W - 40, 90], radius=10, fill=(50, 205, 50, 255))
    draw.text((THUMB_W - 175, 45), "AFTER", fill=(255, 255, 255, 255), font=font_badge)
    
    # Standard title overlay in the bottom portion
    hook_lines = [title]
    if len(title) > 22:
        words = title.split()
        mid = len(words) // 2
        hook_lines = [" ".join(words[:mid]), " ".join(words[mid:])]
        
    y = THUMB_H - 180
    for line in hook_lines[:2]:
        font_title = get_font_for_text(line, 50, "extrabold")
        bbox = font_title.getbbox(line)
        lw, lh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        lx = (THUMB_W - lw) // 2
        # Dark translucent backing plate
        draw.rounded_rectangle([lx - 20, y - 5, lx + lw + 20, y + lh + 10], radius=12, fill=(10, 10, 15, 220))
        draw.text((lx+2, y+2), line, fill=(0, 0, 0, 200), font=font_title)
        draw.text((lx, y), line, fill=(255, 255, 255, 255), font=font_title)
        y += lh + 20
        
    return canvas


# ══════════════════════════════════════════════════════════════════════════════
# ── MAIN THUMBNAIL GENERATOR ─────────────────────────────────────────────────
# ══════════════════════════════════════════════════════════════════════════════

# Layout registry
_LAYOUT_REGISTRY = [
    ("Mystery Box", _layout_mystery_box),
    ("Number Shock", _layout_number_shock),
    ("Spotlight Focus", _layout_spotlight_focus),
    ("Clean Modern", _layout_clean_modern),
]


def _tokenize_tamil_english(text: str) -> set:
    """Extracts meaningful Tamil (\u0B80-\u0BFF) and English words, ignoring stopwords."""
    import re
    if not text:
        return set()
    try:
        from topic_tracker import STOPWORDS
    except Exception:
        STOPWORDS = {"the", "a", "an", "is", "are", "in", "on", "to", "for", "of", "and", "your", "you"}
    cleaned = re.sub(r"[^\w\s\u0B80-\u0BFF]", " ", str(text).lower())
    return {w for w in cleaned.split() if len(w) >= 2 and w not in STOPWORDS}


def lint_title_thumbnail_pair(title: str, thumb_text: str) -> dict:
    """
    Tamil + English title-vs-thumbnail pairing linter (inspired by title.py).
    Checks that thumbnail text adds new curiosity instead of repeating title words
    and stays <= 4 words for instant mobile readability.
    """
    title_tokens = _tokenize_tamil_english(title)
    thumb_tokens = _tokenize_tamil_english(thumb_text)
    shared = sorted(title_tokens & thumb_tokens)
    word_count = len((thumb_text or "").split())
    issues = []
    if shared:
        issues.append(f"thumbnail repeats title words: {', '.join(shared[:4])}")
    if word_count > 4:
        issues.append(f"thumbnail text has {word_count} words (max 4 for feed readability)")
    return {"ok": len(issues) == 0, "shared_words": shared, "word_count": word_count, "issues": issues}


def pick_non_duplicating_thumb_text(title: str, script_json: dict) -> str:
    """
    Selects punchy 1-4 word thumbnail text that complements (rather than repeats)
    the YouTube title, maximizing total click surface across title + thumbnail.
    """
    candidates = []
    for key in ("thumbnail_text", "number_hook"):
        val = str(script_json.get(key) or "").strip()
        if val:
            candidates.append(val)

    # Check first storyboard scene's short on_screen_text / english_caption
    for list_key in ("storyboard", "subtitle_chunks"):
        items = script_json.get(list_key) or []
        if items and isinstance(items[0], dict):
            for field in ("on_screen_text", "english_caption"):
                val = str(items[0].get(field) or "").strip()
                if val:
                    candidates.append(val)

    # Pick the first candidate that passes the non-duplication & <=4-word lint
    for cand in candidates:
        report = lint_title_thumbnail_pair(title, cand)
        if report["ok"]:
            print(f"✅ [thumbnail_gen] Title/thumbnail lint passed: thumb='{cand}' (0 overlap with title)")
            return cand

    # Fallback: crisp non-overlapping Tamil/English curiosity cue
    fallback_cues = ["உண்மை இதுதான்!", "இதை பாருங்க!", "100% PROOF", "WAIT FOR IT!"]
    for cue in fallback_cues:
        if lint_title_thumbnail_pair(title, cue)["ok"]:
            print(f"🎯 [thumbnail_gen] Replaced title-duplicating thumb text with complementary cue: '{cue}'")
            return cue
    return "உண்மை இதுதான்!"


def generate_thumbnail(script_json):
    """
    Generates three CTR-boosting infotainment thumbnail variants:
    - Variant A: Current style (3D cartoon background visual + text layout).
    - Variant B: Close-up 3D cartoon character face with high-contrast text overlay.
    - Variant C: Split-screen comparison layout (before/after).
    Returns [pathA, pathB, pathC].
    """
    title = script_json.get("title", "சுவாரசியமான தகவல்")
    headline = script_json.get("original_news_headline", title)
    thumb_text = pick_non_duplicating_thumb_text(title, script_json)
    accent_color, secondary_color, cat_emoji = _get_accent_colors(script_json)
    
    today_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    paths = []
    
    # ── VARIANT A: CURRENT STYLE ──
    print("🎨 Generating Thumbnail Variant A (Standard)...")
    bg_a = _generate_imagen_background(headline)
    canvas_a = bg_a.resize((THUMB_W, THUMB_H), Image.LANCZOS)
    draw_a = ImageDraw.Draw(canvas_a)
    layout_name_a, layout_fn_a = random.choice(_LAYOUT_REGISTRY)
    canvas_a = layout_fn_a(canvas_a, draw_a, thumb_text, headline, accent_color, secondary_color, cat_emoji)
    
    # Add bottom accent branding bar
    r, g, b = accent_color
    draw_a = ImageDraw.Draw(canvas_a)
    draw_a.rectangle([0, THUMB_H-6, THUMB_W, THUMB_H], fill=(r, g, b, 255))
    
    out_path_a = os.path.join(OUTPUT_DIR, f"thumbnail_{today_str}_A.jpg")
    canvas_a.save(out_path_a, "JPEG", quality=95)
    paths.append(out_path_a)
    print(f"✅ Variant A saved to: {out_path_a}")
    
    # ── VARIANT B: CLOSE-UP PORTRAIT ──
    print("🎨 Generating Thumbnail Variant B (Close-up Face)...")
    bg_prompt_b = f"Close-up of a shocked South Indian Tamil character looking at the screen, Pixar 3D cartoon style, expressive eyes, clay textures, cinematic lighting, depth of field, {headline}"
    bg_b = _generate_imagen_background(bg_prompt_b)
    canvas_b = bg_b.resize((THUMB_W, THUMB_H), Image.LANCZOS)
    draw_b = ImageDraw.Draw(canvas_b)
    # For Variant B, use either Spotlight Focus or Mystery Box to highlight the face
    layout_fn_b = random.choice([_layout_mystery_box, _layout_spotlight_focus])
    canvas_b = layout_fn_b(canvas_b, draw_b, thumb_text, headline, accent_color, secondary_color, cat_emoji)
    
    draw_b = ImageDraw.Draw(canvas_b)
    draw_b.rectangle([0, THUMB_H-6, THUMB_W, THUMB_H], fill=(r, g, b, 255))
    
    out_path_b = os.path.join(OUTPUT_DIR, f"thumbnail_{today_str}_B.jpg")
    canvas_b.save(out_path_b, "JPEG", quality=95)
    paths.append(out_path_b)
    print(f"✅ Variant B saved to: {out_path_b}")
    
    # ── VARIANT C: SPLIT-SCREEN COMPARISON ──
    print("🎨 Generating Thumbnail Variant C (Split-Screen)...")
    bg_prompt_c = f"A split screen comparison showing a bad state on the left and a perfect good state on the right, Pixar 3D cartoon style, clay textures, high contrast, {headline}"
    bg_c = _generate_imagen_background(bg_prompt_c)
    canvas_c = bg_c.resize((THUMB_W, THUMB_H), Image.LANCZOS)
    draw_c = ImageDraw.Draw(canvas_c)
    canvas_c = _layout_split_screen(canvas_c, draw_c, thumb_text, headline, accent_color, secondary_color, cat_emoji)
    
    draw_c = ImageDraw.Draw(canvas_c)
    draw_c.rectangle([0, THUMB_H-6, THUMB_W, THUMB_H], fill=(r, g, b, 255))
    
    out_path_c = os.path.join(OUTPUT_DIR, f"thumbnail_{today_str}_C.jpg")
    canvas_c.save(out_path_c, "JPEG", quality=95)
    paths.append(out_path_c)
    print(f"✅ Variant C saved to: {out_path_c}")
    
    return paths
