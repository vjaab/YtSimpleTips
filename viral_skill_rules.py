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
