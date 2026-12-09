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


def _extract_presenter_face_data_uri(script_json: dict = None, size: int = 230) -> str | None:
    """
    Extracts frame 0 of the active presenter video (assets/video/*.mp4) with top-aligned
    full face+hair square framing and returns a base64 PNG data URI for HTML thumbnails.
    """
    import base64
    import io
    try:
        import cv2
        meta = script_json or {}
        vpath = meta.get("avatar_video_path") or meta.get("kaggle_lipsync_path")
        if not (vpath and os.path.exists(vpath)):
            vdir = os.path.join(ASSETS_DIR, "video")
            if os.path.isdir(vdir):
                mp4s = sorted(os.path.join(vdir, f) for f in os.listdir(vdir) if f.lower().endswith(".mp4"))
                vpath = mp4s[0] if mp4s else None
        if not (vpath and os.path.exists(vpath)):
            return None

        cap = cv2.VideoCapture(vpath)
        ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            return None

        h, w = frame.shape[:2]
        side = int(min(w, h) * 0.92)
        x1 = max(0, (w - side) // 2)
        y1 = max(0, int(h * 0.01))
        crop = frame[y1:min(h, y1 + side), x1:min(w, x1 + side)]
        rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        pil_face = Image.fromarray(rgb).resize((size, size), Image.LANCZOS)
        buf = io.BytesIO()
        pil_face.save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return None


def render_remotion_still_thumbnail(
    bg_pil: Image.Image,
    thumb_text: str,
    out_path: str,
    accent_color: tuple = (0, 212, 255),
    variant: str = "hero_left",
    width: int = THUMB_W,
    height: int = THUMB_H,
    badge_text: str = "",
    face_data_uri: str = None,
) -> bool:
    """
    Renders a High-CTR YouTube Thumbnail using Remotion's `renderStill` (`remotion still`)
    from `thumbnail_studio/src/HighCtrThumbnail.tsx` with HarfBuzz NotoSansTamil shaping,
    circular presenter face badge, and YouTube safe-zone enforcement.
    Writes temporary bg/face files into `thumbnail_studio/public/` for tiny props & fast staticFile() loads.
    """
    import base64
    import json
    import subprocess
    import tempfile
    from config import BASE_DIR

    studio_dir = os.path.join(BASE_DIR, "thumbnail_studio")
    remotion_bin = os.path.join(studio_dir, "node_modules", ".bin", "remotion")
    if not os.path.exists(remotion_bin):
        return False

    pub_dir = os.path.join(studio_dir, "public")
    os.makedirs(pub_dir, exist_ok=True)
    r, g, b = accent_color
    accent_hex = f"#{int(r):02x}{int(g):02x}{int(b):02x}"

    tag = f"{os.getpid()}_{random.randint(1000, 9999)}"
    bg_rel = f"_tmp_bg_{tag}.jpg"
    bg_abs = os.path.join(pub_dir, bg_rel)
    bg_pil.convert("RGB").resize((width, height), Image.LANCZOS).save(bg_abs, format="JPEG", quality=92)

    face_rel = None
    face_abs = None
    if face_data_uri and "," in face_data_uri:
        try:
            face_rel = f"_tmp_face_{tag}.png"
            face_abs = os.path.join(pub_dir, face_rel)
            with open(face_abs, "wb") as ff:
                ff.write(base64.b64decode(face_data_uri.split(",", 1)[1]))
        except Exception:
            face_rel = None

    props = {
        "bgFile": bg_rel,
        "thumbText": str(thumb_text or "").strip(),
        "badgeText": str(badge_text or "").strip()[:26],
        "accentHex": accent_hex,
        "variant": variant,
        "faceFile": face_rel,
        "width": int(width),
        "height": int(height),
    }

    abs_out = os.path.abspath(out_path)
    props_file = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
            json.dump(props, tf, ensure_ascii=False)
            props_file = tf.name

        cmd = [
            remotion_bin, "still",
            "src/index.ts", "HighCtrThumbnail", abs_out,
            f"--props={props_file}",
            "--image-format=jpeg",
            "--jpeg-quality=94",
            "--chrome-mode=chrome-for-testing",
            "--log=error",
        ]
        res = subprocess.run(cmd, cwd=studio_dir, capture_output=True, text=True, timeout=90)
        if res.returncode == 0 and os.path.exists(abs_out) and os.path.getsize(abs_out) > 5000:
            return True
        err_tail = (res.stderr or res.stdout or "").strip().splitlines()[-6:]
        print("⚠️ [thumbnail_gen] Remotion renderStill failed (falling back):\n" + "\n".join(err_tail))
        return False
    except Exception as e:
        print(f"⚠️ [thumbnail_gen] Remotion renderStill exception (falling back): {e}")
        return False
    finally:
        for p in (props_file, bg_abs, face_abs):
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass


def render_html_thumbnail_variant(
    bg_pil: Image.Image,
    thumb_text: str,
    out_path: str,
    accent_color: tuple = (0, 212, 255),
    variant: str = "hero_left",
    width: int = THUMB_W,
    height: int = THUMB_H,
    badge_text: str = "",
    face_data_uri: str = None,
) -> bool:
    """
    Deterministically renders a high-CTR YouTube thumbnail (1280x720 or 1080x1920)
    via Playwright Chromium HTML/CSS with 100% HarfBuzz NotoSansTamil shaping,
    safe-zone guards (keeps bottom-right duration pill clear), and optional circular
    presenter face badge. Returns True on success, False to fall back to Pillow.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False

    import base64
    import html as _html
    import io
    from config import FONTS_DIR

    r, g, b = accent_color
    buf = io.BytesIO()
    bg_pil.convert("RGB").resize((width, height), Image.LANCZOS).save(buf, format="JPEG", quality=90)
    bg_uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    tamil_font = os.path.abspath(os.path.join(FONTS_DIR, "NotoSansTamil-Bold.ttf"))
    latin_font = os.path.abspath(os.path.join(FONTS_DIR, "Montserrat-ExtraBold.ttf"))
    text_esc = _html.escape(str(thumb_text or "").strip())
    badge_esc = _html.escape(str(badge_text or "").strip()[:26])
    n_chars = len(str(thumb_text or ""))
    font_px = 86 if n_chars <= 16 else (72 if n_chars <= 28 else 58)

    if variant == "dramatic_center":
        align_css = "align-items:center; text-align:center; justify-content:center; padding: 60px 100px 100px;"
        grad_css = "linear-gradient(180deg, rgba(6,8,16,0.45) 0%, rgba(6,8,16,0.78) 55%, rgba(6,8,16,0.92) 100%)"
    elif variant == "split_accent":
        align_css = "align-items:flex-start; text-align:left; justify-content:flex-end; padding: 60px 320px 84px 70px;"
        grad_css = f"linear-gradient(125deg, rgba(6,8,16,0.92) 0%, rgba(6,8,16,0.68) 55%, rgba({r},{g},{b},0.28) 100%)"
    else:  # hero_left
        align_css = "align-items:flex-start; text-align:left; justify-content:center; padding: 60px 340px 90px 72px;"
        grad_css = "linear-gradient(90deg, rgba(6,8,16,0.94) 0%, rgba(6,8,16,0.72) 56%, rgba(6,8,16,0.22) 100%)"

    face_html = ""
    if face_data_uri and variant != "dramatic_center":
        # Positioned upper-right so bottom-right YouTube timestamp badge stays 100% unobstructed
        face_html = f"""
        <div class="face-ring">
          <img src="{face_data_uri}" />
        </div>"""

    html_doc = f"""<!DOCTYPE html>
<html lang="ta">
<head>
<meta charset="utf-8" />
<style>
  @font-face {{
    font-family: 'NotoSansTamil';
    src: url('file://{tamil_font}') format('truetype');
    font-weight: 700;
  }}
  @font-face {{
    font-family: 'MontserratExtraBold';
    src: url('file://{latin_font}') format('truetype');
    font-weight: 800;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: {width}px; height: {height}px; overflow: hidden; background: #060810; }}
  .wrap {{
    position: relative;
    width: {width}px;
    height: {height}px;
    background-image: url('{bg_uri}');
    background-size: cover;
    background-position: center;
    font-family: 'NotoSansTamil', 'MontserratExtraBold', sans-serif;
  }}
  .scrim {{
    position: absolute;
    inset: 0;
    background: {grad_css};
  }}
  .content {{
    position: relative;
    z-index: 2;
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    gap: 22px;
    {align_css}
  }}
  .badge {{
    display: inline-block;
    padding: 10px 24px;
    border-radius: 12px;
    background: rgb({r},{g},{b});
    color: #080b14;
    font-size: 26px;
    font-weight: 800;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    box-shadow: 0 8px 24px rgba({r},{g},{b},0.45);
  }}
  .headline {{
    font-size: {font_px}px;
    font-weight: 800;
    line-height: 1.18;
    color: #FFFFFF;
    text-shadow:
      -3px -3px 0 rgba(0,0,0,0.95),
       3px -3px 0 rgba(0,0,0,0.95),
      -3px  3px 0 rgba(0,0,0,0.95),
       3px  3px 0 rgba(0,0,0,0.95),
       0px 10px 28px rgba(0,0,0,0.9);
  }}
  .accent-strip {{
    position: absolute;
    left: 0; right: 0; bottom: 0;
    height: 8px;
    background: rgb({r},{g},{b});
    z-index: 3;
  }}
  .face-ring {{
    position: absolute;
    right: 54px;
    top: 50%;
    transform: translateY(-56%);
    width: 244px;
    height: 244px;
    border-radius: 50%;
    padding: 7px;
    background: linear-gradient(135deg, rgb({r},{g},{b}), #ffffff);
    box-shadow: 0 0 38px rgba({r},{g},{b},0.65), 0 18px 42px rgba(0,0,0,0.75);
    z-index: 3;
  }}
  .face-ring img {{
    width: 100%;
    height: 100%;
    border-radius: 50%;
    object-fit: cover;
    display: block;
  }}
</style>
</head>
<body>
  <div class="wrap">
    <div class="scrim"></div>
    <div class="content">
      {f'<div class="badge">{badge_esc}</div>' if badge_esc else ''}
      <div class="headline">{text_esc}</div>
    </div>
    {face_html}
    <div class="accent-strip"></div>
  </div>
</body>
</html>"""

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": width, "height": height})
            page.set_content(html_doc, wait_until="load")
            page.evaluate("() => document.fonts.ready")
            page.screenshot(path=out_path, type="jpeg", quality=94)
            browser.close()
        return os.path.exists(out_path) and os.path.getsize(out_path) > 5000
    except Exception as e:
        print(f"⚠️ [thumbnail_gen] Playwright HTML thumbnail failed ({e}); using Pillow fallback.")
        return False


def score_thumbnail_legibility(image_path: str) -> float:
    """
    Automated 320px feed-size contrast & legibility audit (inspired by pm-claude-skills).
    Downscales thumbnail to YouTube mobile/home feed width (320px) and scores 0-100
    from luminance contrast, Laplacian edge sharpness, and color vibrancy.
    """
    try:
        import cv2
        import numpy as np
        img = cv2.imread(image_path)
        if img is None:
            return 0.0
        h, w = img.shape[:2]
        feed_w = 320
        feed_h = max(1, int(round(h * (feed_w / float(w)))))
        small = cv2.resize(img, (feed_w, feed_h), interpolation=cv2.INTER_AREA)

        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
        rms_contrast = float(np.std(gray))  # ideal ~55-85
        sharpness = float(cv2.Laplacian(gray, cv2.CV_32F).var())  # higher = crisper text edges
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        sat_mean = float(np.mean(hsv[:, :, 1]))  # ideal ~70-150

        c_score = min(45.0, (rms_contrast / 75.0) * 45.0)
        s_score = min(35.0, (min(sharpness, 1200.0) / 1200.0) * 35.0)
        v_score = min(20.0, (sat_mean / 120.0) * 20.0)
        return round(c_score + s_score + v_score, 1)
    except Exception:
        return 0.0


def rank_thumbnails_by_legibility(paths: list[str]) -> list[str]:
    """Scores each thumbnail at 320px feed size and returns them ordered best-first."""
    if not paths:
        return paths
    scored = [(score_thumbnail_legibility(p), p) for p in paths]
    scored.sort(key=lambda x: x[0], reverse=True)
    summary = ", ".join(f"{os.path.basename(p)}={sc:.1f}" for sc, p in scored)
    print(f"🔎 [thumbnail_gen] 320px feed-size legibility audit: {summary} → winner: {os.path.basename(scored[0][1])}")
    return [p for _, p in scored]


def generate_thumbnail(script_json):
    """
    Generates three CTR-boosting infotainment thumbnail variants using Playwright HTML/CSS
    (with HarfBuzz Tamil shaping + presenter face badge, falling back to Pillow), then
    ranks them via 320px feed-size legibility audit so index 0 is the sharpest variant.
    Returns [best_path, ...].
    """
    title = script_json.get("title", "சுவாரசியமான தகவல்")
    headline = script_json.get("original_news_headline", title)
    thumb_text = pick_non_duplicating_thumb_text(title, script_json)
    accent_color, secondary_color, cat_emoji = _get_accent_colors(script_json)
    face_uri = _extract_presenter_face_data_uri(script_json)
    badge_text = str(script_json.get("number_hook") or "").strip()
    if badge_text.lower() == thumb_text.lower():
        badge_text = "தெரியுமா?"

    today_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    paths = []

    specs = [
        ("A", headline, "hero_left", random.choice(_LAYOUT_REGISTRY)[1]),
        ("B", f"dramatic high-contrast close-up visual of: {headline}, cinematic 8k documentary lighting", "dramatic_center", random.choice([_layout_mystery_box, _layout_spotlight_focus])),
        ("C", f"split-screen dramatic contrast visual illustrating: {headline}, sharp rim lighting", "split_accent", _layout_split_screen),
    ]
    r, g, b = accent_color
    for label, bg_prompt, html_variant, pil_layout_fn in specs:
        print(f"🎨 Generating Thumbnail Variant {label} ({html_variant})...")
        bg = _generate_imagen_background(bg_prompt)
        out_path = os.path.join(OUTPUT_DIR, f"thumbnail_{today_str}_{label}.jpg")
        ok_rendered = render_remotion_still_thumbnail(
            bg_pil=bg,
            thumb_text=thumb_text,
            out_path=out_path,
            accent_color=accent_color,
            variant=html_variant,
            width=THUMB_W,
            height=THUMB_H,
            badge_text=badge_text,
            face_data_uri=face_uri,
        )
        if not ok_rendered:
            ok_rendered = render_html_thumbnail_variant(
                bg_pil=bg,
                thumb_text=thumb_text,
                out_path=out_path,
                accent_color=accent_color,
                variant=html_variant,
                width=THUMB_W,
                height=THUMB_H,
                badge_text=badge_text,
                face_data_uri=face_uri,
            )
        if not ok_rendered:
            canvas = bg.resize((THUMB_W, THUMB_H), Image.LANCZOS)
            draw = ImageDraw.Draw(canvas)
            canvas = pil_layout_fn(canvas, draw, thumb_text, headline, accent_color, secondary_color, cat_emoji)
            ImageDraw.Draw(canvas).rectangle([0, THUMB_H - 6, THUMB_W, THUMB_H], fill=(r, g, b, 255))
            canvas.save(out_path, "JPEG", quality=95)
        paths.append(out_path)
        print(f"✅ Variant {label} saved to: {out_path}")

    return rank_thumbnails_by_legibility(paths)
