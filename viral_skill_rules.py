"""
viral_skill_rules.py — Runtime YouTube Shorts Playbook distilled from:
  - .agents/skills/viral-youtube-shorts/SKILL.md
  - .agents/skills/viral-hooks/SKILL.md
  - .agents/skills/viral-captions-and-ctas/SKILL.md
  - .agents/skills/claude-youtube/SKILL.md (SEO, Metadata, Shorts Playbook)

Injected into automated LLM script, storyboard, and metadata prompts so unattended
GitHub Actions runs apply the same VVSA 3-second hook, Three-Layer Hook, 5-8s
retention escalation, seamless loop, and YouTube SEO/metadata standards as
interactive agent sessions.
"""

VIRAL_SHORTS_SCRIPT_RULES = """
YOUTUBE SHORTS VIRAL PLAYBOOK (VVSA + RETENTION + HOOKS):
1. VVSA FIRST-3-SECOND GATE (Viewed vs Swiped Away):
   - Frame 1 starts mid-tension with a CONCRETE number, noun, or high-stakes claim.
   - Zero throat-clearing, zero greetings, zero meta-intros ("இந்த வீடியோல", "ஒரு விஷயம் தெரியுமா").
   - Specific beats clever: concrete numbers & named stakes beat vague clickbait ("நீங்க நம்பவே மாட்டீங்க").
   - Match promise to payoff: never bait-and-switch; deliver the exact payoff promised in the opening line.
2. RETENTION CURVE STRUCTURE (30-45s sweet spot):
   - 0-3s (Hook): Specific shocking claim or number that earns the next 5 seconds.
   - 3-8s (Stakes Escalation / Open Loop): Raise the stakes or introduce a counter-intuitive turn BEFORE the viewer settles.
   - 8-28s (Payoff + Relatable Tamil Anchor): Explain the mechanism simply with ONE vivid everyday Tamil Nadu comparison.
   - 28-38s (Bonus Twist): Land one extra surprising micro-detail right before the natural drop-off.
   - Last 3-4s (Seamless Loop + Non-Bait CTA): End with ONE crisp curiosity/opinion question or a closing beat that naturally loops back into the opening hook. Never beg for likes/subscribes ("Like பண்ணுங்க, Share பண்ணுங்க, Subscribe பண்ணுங்க" tanks retention).
3. SIX STORYTELLING PSYCHOLOGY LEVERS (from yaxeen/storytelling-skills):
   - Curiosity Gap: Open an unanswered question in beat 1 and hold the full answer until the middle payoff.
   - Emotional Mirror: Speak to the viewer's feeling (surprise, fear of loss, wonder, relief), not just dry trivia.
   - Conflict Engine: Frame the fact as tension (what people assume vs. hidden reality / threat vs. protection).
   - Relatability: Anchor to a universal Tamil everyday moment ("இது நம்ம எல்லாருக்கும் நடந்திருக்கும்...").
   - Pattern + Surprise: Set a familiar expectation first, then flip it sharply at the ~70% twist.
   - Micro Three-Act Arc: Setup (0-6s) -> Escalation/Complication (6-24s) -> Resolution + Bonus Twist (24-40s).
"""

VIRAL_SHORTS_STORYBOARD_RULES = """
THREE-LAYER HOOK & VISUAL RETENTION RULES:
- Scene 1 MUST align all 3 hook layers simultaneously: (1) high-contrast motion visual of the concrete subject, (2) immediate spoken shock claim, (3) 1-3 word uppercase on_screen_text anchoring the key number/noun.
- Pattern interrupts every 2-3s: never repeat the same stock_search_query or framing on consecutive scenes; alternate close-ups, wide shots, and human-action footage.
- Final scene visual should visually echo Scene 1 to reinforce the seamless loop re-watch signal.
"""

YOUTUBE_SEO_METADATA_RULES = """
YOUTUBE SHORTS SEO & METADATA PLAYBOOK (from claude-youtube):
1. TITLE (CTR + Mobile Truncation):
   - Front-load the concrete hook/number in the first 40 characters (mobile Shorts feed truncates after ~45-55 chars).
   - Keep total title <= 60 characters; use at most 1-2 relevant emojis.
   - Pair high-curiosity Tamil/Tanglish phrasing with 1 searchable English keyword (e.g. 'UPI Scam', 'Octopus', 'Battery').
   - Never use clickbait that contradicts the video payoff or generic filler ('Must Watch!', 'Shocking Video').
2. DESCRIPTION (Search Discovery):
   - First 2 lines (above the fold) must summarize the exact fact/tip using primary Tamil + English search keywords naturally.
   - Avoid keyword-stuffing walls; keep hashtags focused to 3-5 niche + format tags (#Shorts #தெரியுமா #TamilFacts + 1-2 topic tags).
3. TAGS:
   - Mix 1 exact-match topic tag, 3-4 Tamil/Tanglish search variants, and 2-3 broad category tags.
4. TITLE + THUMBNAIL PAIRING:
   - Never repeat the same words on the thumbnail that already appear in the title; thumbnail text must be <= 4 words adding a new curiosity contrast or proof angle.
"""

# ── ROTATING STORY FLOWS (adapted from howznguyen/shorts-kit docs/flows) ──
# Rotating narrative structures prevent viewer fatigue and YPP repetitious-template signals.
STORY_FLOWS = [
    (
        "The Picture Lies",
        "Start with what everyone assumes or sees on the surface, immediately shatter that assumption in beat 2, then reveal the real hidden mechanism with a Tamil everyday comparison.",
    ),
    (
        "Trace Back",
        "Open with a bizarre everyday outcome or habit Tamil viewers recognize, then trace backward step-by-step to its shocking root cause, ending on the unexpected twist.",
    ),
    (
        "Side-by-Side",
        "Contrast two familiar things (what people think vs. what actually happens, or old vs. new) in the first 5 seconds, explain the gap clearly, and close with a sharp debate question.",
    ),
    (
        "Record Changed",
        "Lead with the shocking verified number/record that broke expectations, briefly contrast it with the old assumption, explain why it happens, and drop one extra micro-fact at the end.",
    ),
    (
        "Name the Feeling",
        "Call out a weird everyday experience almost everyone has felt (kitchen, phone, sleep, travel), give it its surprising real explanation, and land the bonus twist before the loop ending.",
    ),
    (
        "Old Story, New Face",
        "Connect an ancient/historical or nature marvel directly to something modern in the viewer's pocket or home today, explaining the link in simple spoken Tamil.",
    ),
    (
        "Three Rapid Reasons",
        "Make one bold verified claim upfront, deliver 2-3 rapid-fire 5-second micro-reasons with tight pacing, and finish with the strongest surprise.",
    ),
    (
        "Change One Detail",
        "Spotlight one tiny detail/setting/ingredient that flips the entire outcome, show the cause-and-effect vividly, and end with a practical takeaway or curiosity loop.",
    ),
]


def pick_story_flow(seed_text: str = "") -> str:
    """Deterministically selects a narrative story flow based on the topic/date for structural diversity."""
    import hashlib
    from datetime import datetime
    key = f"{seed_text or ''}|{datetime.now().strftime('%Y-%m-%d')}"
    idx = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16) % len(STORY_FLOWS)
    name, guidance = STORY_FLOWS[idx]
    return f"\nNARRATIVE STORY FLOW FOR THIS VIDEO — '{name}':\n- {guidance}\n"


# ── PROVEN HOOK FORMULAS (adapted from Jakeschincariol/youtube-agent-skill hooks.json) ──
HOOK_FORMULAS = [
    ("The Statistic", "Open with a surprising verified number stated flat, then immediately state its consequence for the viewer."),
    ("The Mistake", "Name a common everyday mistake the viewer is probably making right now (phone, money, health, kitchen)."),
    ("Contrarian Flip", "State widely accepted common advice in one short clause, then sharply flip it with verified truth."),
    ("The Reveal", "Promise one specific hidden mechanism or proof that will be revealed on screen within seconds."),
    ("The Warning", "Call out a real cost, scam, or risk the viewer could face today if they ignore one specific detail."),
    ("The Question", "Ask the exact sharp curiosity question viewers wonder about in daily life, ending on an open loop."),
    ("Before & After", "Contrast two vivid states (how it looks vs. what actually happens underneath) in the first sentence."),
    ("The Teardown", "Frame the video as taking apart a familiar object, habit, or system to expose its hidden secret."),
    ("The Clock", "Bound the surprising payoff in a crisp time window (seconds, minutes, or one daily habit)."),
    ("The Superlative", "Lead with one verified extreme (fastest, rarest, smallest, oldest) and immediately prove what it beats."),
    ("Hidden Cost", "Spotlight a tiny overlooked detail that quietly drains money, battery, time, or health."),
    ("Instant Proof", "Start right at the jaw-dropping outcome first, then rewind to explain how it actually works."),
]


def pick_hook_formula(seed_text: str = "") -> str:
    """Deterministically selects a proven opening hook formula (from youtube-agent-skill) for variety."""
    import hashlib
    from datetime import datetime
    key = f"hook|{seed_text or ''}|{datetime.now().strftime('%Y-%m-%d')}"
    idx = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16) % len(HOOK_FORMULAS)
    name, shape = HOOK_FORMULAS[idx]
    return f"\nOPENING HOOK FORMULA FOR THIS VIDEO — '{name}':\n- {shape}\n- Rule: Confirm the title promise in sentence 1, keep ONE concrete idea, and address the viewer directly.\n"


_VOICE_CACHE = None


def get_channel_voice_rules(voice_path: str = None) -> str:
    """Loads the channel voice profile from voice.md (youtube-agent-skill pattern) for prompt injection."""
    global _VOICE_CACHE
    import os
    if voice_path is None and _VOICE_CACHE is not None:
        return _VOICE_CACHE
    base_dir = os.path.dirname(os.path.abspath(__file__))
    vpath = voice_path or os.path.join(base_dir, "voice.md")
    if not os.path.exists(vpath):
        return ""
    try:
        with open(vpath, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        block = f"\nCHANNEL VOICE PROFILE (strictly follow voice.md):\n{raw}\n"
        if voice_path is None:
            _VOICE_CACHE = block
        return block
    except Exception:
        return ""


def score_tamil_hook(hook_text: str) -> dict:
    """
    Deterministic Tamil + English hook quality scorer adapted from youtube-agent-skill's hookscore.py.
    Uses weakest-link weighting (0.6 * mean + 0.4 * min) across 5 properties:
    SPECIFICITY, ADDRESS, STAKES, CURIOSITY, BREVITY.
    """
    import re
    t = str(hook_text or "").strip()
    if not t:
        return {"verdict": 0, "band": "WEAK", "weakest": "BREVITY", "parts": {}}
    words = [w for w in re.split(r"\s+", t) if w]
    n_words = len(words)
    low = t.lower()

    # 1. Specificity (numbers, Tamil number words, concrete anchors; penalize generic filler)
    concrete_hits = len(re.findall(r"\d[\d,\.]*\s*(%|₹|x|k|m|b)?", low))
    tamil_nums = ("ஒன்று", "ஒரு", "ரெண்டு", "இரண்டு", "மூன்று", "மூணு", "நான்கு", "ஐந்து", "பத்து", "நூறு", "ஆயிரம்", "லட்சம்", "கோடி", "சதவீதம்")
    concrete_hits += sum(1 for w in tamil_nums if w in t)
    filler_hits = sum(1 for p in ("வணக்கம்", "நண்பர்களே", "இந்த வீடியோல", "இன்னைக்கு நாம", "subscribe", "welcome", "guys") if p in low)
    specificity = max(0, min(100, 42 + concrete_hits * 22 - filler_hits * 20))

    # 2. Direct Address ("உங்க", "நீங்க", "நம்ம", "you", "your")
    addr_terms = ("உங்க", "நீங்க", "நம்ம", "உங்களுக்கு", "நீங்கள்", "you", "your")
    addr_hits = sum(1 for a in addr_terms if a in low)
    early_addr = 25 if any(a in " ".join(words[:5]).lower() for a in addr_terms) else 0
    address = max(0, min(100, 32 + addr_hits * 22 + early_addr))

    # 3. Stakes (loss, danger, money, time, shock, stop/never)
    stake_terms = ("ஆபத்து", "மோசடி", "பணம்", "இழப்பு", "தவறு", "நிறுத்து", "வேஸ்ட்", "குறை", "அதிகம்", "ரகசியம்", "உண்மை", "scam", "lose", "stop", "cost", "risk", "danger", "secret")
    stake_hits = sum(1 for s in stake_terms if s in low)
    stakes = max(0, min(100, 30 + stake_hits * 24 + (14 if concrete_hits else 0)))

    # 4. Curiosity Gap (questions, contrast turns, mystery)
    cur_terms = ("ஏன்", "எப்படி", "என்ன", "தெரியுமா", "ஆனா", "ஆனால்", "மட்டும்", "உண்மையிலேயே", "why", "how", "what", "but", "nobody")
    cur_hits = sum(1 for c in cur_terms if c in low)
    q_bonus = 20 if ("?" in t or "ஆ?" in t or "தா?" in t) else 0
    curiosity = max(0, min(100, 30 + cur_hits * 18 + q_bonus))

    # 5. Brevity (6-18 words is ideal for a 0-3s spoken Tamil hook)
    if 6 <= n_words <= 18:
        brevity = 100
    elif n_words < 6:
        brevity = max(35, 100 - (6 - n_words) * 14)
    else:
        brevity = max(20, 100 - (n_words - 18) * 6)

    parts = {
        "SPECIFICITY": specificity,
        "ADDRESS": address,
        "STAKES": stakes,
        "CURIOSITY": curiosity,
        "BREVITY": brevity,
    }
    vals = list(parts.values())
    verdict = round(0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals))
    band = "STRONG" if verdict >= 72 else ("WORKABLE" if verdict >= 55 else "WEAK")
    weakest = min(parts, key=parts.get)
    return {"verdict": verdict, "band": band, "weakest": weakest, "parts": parts}


TOPIC_SELECTION_RUBRIC = """
VIRAL TOPIC SELECTION GATE (from viral-short-form-ideas + outlier analysis):
1. ONE-LINE HOOK TEST: If the idea cannot be stated as a single concrete 8-word shock/utility claim with a number or named object, REJECT it.
2. COUNTER-INTUITIVE FLIP: Prefer facts/tips that invert a common belief ("what everyone does wrong" or "sounds fake but is 100% verified").
3. UNIVERSAL TAMIL SHAREABILITY: Prioritize topics a viewer immediately sends to family/friends on WhatsApp (phone safety, hidden savings, kitchen/food science, body quirks, Tamil/Indian heritage, astonishing nature).
4. EVERGREEN + UTILITY MIX: Avoid ephemeral celebrity gossip or dry textbook trivia; pick ideas that stay clickable for months.
5. SPECIFIC OVER BROAD: Never pick broad topics ("AI is growing", "Drink water"); pick one sharp micro-angle ("Why pineapples digest your tongue with bromelain").
"""


def get_topic_selection_rules(insights_path: str = None) -> str:
    """
    Returns the Viral Topic Selection Gate enriched with live channel outlier signals
    from performance_insights.json (videos beating the channel's average retention).
    """
    import json
    import os
    base_dir = os.path.dirname(os.path.abspath(__file__))
    ipath = insights_path or os.path.join(base_dir, "performance_insights.json")
    outlier_block = ""
    try:
        if os.path.exists(ipath):
            with open(ipath, "r", encoding="utf-8") as f:
                data = json.load(f)
            avg_vp = float(data.get("average_view_percentage") or 0.0)
            top_vids = [v for v in (data.get("top_videos") or []) if isinstance(v, dict) and v.get("title")]
            # Rank by how strongly each video beats the channel's average retention (outlier signal)
            top_vids.sort(key=lambda v: float(v.get("averageViewPercentage") or 0.0), reverse=True)
            winners = [
                f"'{v['title']}' ({v.get('averageViewPercentage', '?')}% avg view)"
                for v in top_vids[:3]
            ]
            top_cats = [str(c) for c in (data.get("top_categories") or [])[:3]]
            if winners or top_cats:
                outlier_block = (
                    "\nCHANNEL OUTLIER SIGNALS (emulate the angle/energy of these winners WITHOUT repeating them):\n"
                    + (f"- High-performing niches: {', '.join(top_cats)}\n" if top_cats else "")
                    + (f"- Channel avg retention: {avg_vp:.1f}% | Top outliers: {'; '.join(winners)}\n" if winners else "")
                )
    except Exception:
        pass
    return TOPIC_SELECTION_RUBRIC + outlier_block


LONGFORM_RETENTION_RULES = """
LONG-FORM YOUTUBE RETENTION PLAYBOOK (from long-form-youtube + retention-scripting-guide):
1. CONFIRM THE CLICK (First 15-20s):
   - Cold open with ZERO greetings or throat-clearing. Immediately validate the title/thumbnail promise and state the stakes in plain spoken Tamil.
   - Plant ONE master bookend mystery loop in Chapter 1 that only pays off in the final chapter.
2. UNBROKEN OPEN-LOOP CHAIN ACROSS CHAPTERS:
   - Never close a chapter's question without opening the next chapter's curiosity loop (micro-cliffhanger at the end of every chapter: "ஆனா இதவிட பெரிய ஆச்சரியம் அடுத்த பகுதியில இருக்கு...").
3. MID-VIDEO SAG-POINT RE-HOOK (~45-60% mark, Chapter 3):
   - Intentionally drop a counter-intuitive twist, myth-flip, or surprising everyday Tamil Nadu comparison right at the midpoint where viewers normally drop off.
4. BOOKEND PAYOFF + CRISP OUTRO (Last 10-15s):
   - Resolve the opening bookend mystery cleanly in the final chapter, then end with ONE short discussion question (no long rambling outro).
"""


