import os
from dotenv import load_dotenv

load_dotenv()

# API Keys
GEMINI_API_KEYS_RAW = os.getenv("GEMINI_API_KEY", "")
GEMINI_API_KEYS = [k.strip() for k in GEMINI_API_KEYS_RAW.split(",") if k.strip() and "dummy" not in k.lower()]

_key_idx = 1
while True:
    alt_key = os.getenv(f"GEMINI_API_KEY_{_key_idx}", "")
    if alt_key:
        cleaned_key = alt_key.strip()
        if "dummy" not in cleaned_key.lower():
            if cleaned_key not in GEMINI_API_KEYS:
                GEMINI_API_KEYS.append(cleaned_key)
        _key_idx += 1
    else:
        if _key_idx > 10:
            break
        _key_idx += 1

if not GEMINI_API_KEYS and os.getenv("GEMINI_API_KEY"):
    val = os.getenv("GEMINI_API_KEY").strip()
    if "dummy" not in val.lower():
        GEMINI_API_KEYS = [val]

_seen = set()
GEMINI_API_KEYS = [x for x in GEMINI_API_KEYS if not (x in _seen or _seen.add(x))]

GEMINI_API_KEY = GEMINI_API_KEYS[0] if GEMINI_API_KEYS else ""

_current_key_idx = 0

def get_gemini_api_key():
    global _current_key_idx
    if not GEMINI_API_KEYS:
        return ""
    _current_key_idx = _current_key_idx % len(GEMINI_API_KEYS)
    return GEMINI_API_KEYS[_current_key_idx]

def rotate_gemini_api_key():
    global _current_key_idx
    if not GEMINI_API_KEYS or len(GEMINI_API_KEYS) <= 1:
        return False
    _old_idx = _current_key_idx
    _current_key_idx = (_current_key_idx + 1) % len(GEMINI_API_KEYS)
    print(f"🔄 [config] Rotating Gemini API Key: Index {_old_idx+1} -> {_current_key_idx+1} (Total: {len(GEMINI_API_KEYS)} keys)")
    return True

_GEMINI_COOLDOWN = False

def is_gemini_disabled():
    return _GEMINI_COOLDOWN

def disable_gemini():
    global _GEMINI_COOLDOWN
    _GEMINI_COOLDOWN = True
    print("🚨 [config] Gemini API has been globally disabled due to 429/Resource Exhausted. Using fallback models directly.")

def get_gemini_client(refresh=False):
    global _current_key_idx
    if _GEMINI_COOLDOWN:
        print("🚨 [config] Gemini API globally disabled due to cooldown/rate limits.")
        return None
    from google import genai
    key = get_gemini_api_key()
    if not key:
        print("⚠️ [config] No Gemini API key available!")
        return None
    return genai.Client(api_key=key)

# Cloudflare Workers AI
CLOUDFLARE_API_TOKEN = os.getenv("CLOUDFLARE_API_TOKEN", "")
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")

# Other API Keys
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "8Oo4d9mNNwVwK369qOwl")
ELEVENLABS_MODEL_ID = os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")
# Humanized Voice Cloning settings tuned for natural spoken conversational flow (Tech Boss / Madan Gowri style)
ELEVENLABS_SIMILARITY_BOOST = float(os.getenv("ELEVENLABS_SIMILARITY_BOOST", "0.85"))
ELEVENLABS_STABILITY = float(os.getenv("ELEVENLABS_STABILITY", "0.40"))
ELEVENLABS_STYLE = float(os.getenv("ELEVENLABS_STYLE", "0.35"))
ELEVENLABS_SPEAKER_BOOST = os.getenv("ELEVENLABS_SPEAKER_BOOST", "true").lower() in ("true", "1", "yes")
# Preserve Original Voice: keep the cloned voice 100% as it sounds in ElevenLabs.
#  - Voice ID is locked to ELEVENLABS_VOICE_ID (no per-script / per-job overrides)
#  - Uses the voice's OWN saved settings from ElevenLabs (the overrides above are ignored)
#  - No speed change, no EQ / compression coloring (only loudness normalization)
ELEVENLABS_PRESERVE_ORIGINAL_VOICE = os.getenv("ELEVENLABS_PRESERVE_ORIGINAL_VOICE", "true").lower() in ("true", "1", "yes")
KAGGLE_USERNAME = os.getenv("KAGGLE_USERNAME", "")
KAGGLE_KEY = os.getenv("KAGGLE_KEY", "") or os.getenv("KAGGLE_API_TOKEN", "")
YOUTUBE_CLIENT_SECRET_FILE = os.getenv("YOUTUBE_CLIENT_SECRET_FILE", "client_secret.json")
VEO_MODEL_ID = "veo-3.1-generate-preview"

# LLM Provider API Keys
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
CEREBRAS_API_KEY = os.getenv("CEREBRAS_API_KEY", "")
SAMBANOVA_API_KEY = os.getenv("SAMBANOVA_API_KEY", "")
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY", "")

# Trending Engine API Keys (Phase 1)
YOUTUBE_DATA_API_KEY = os.getenv("YOUTUBE_DATA_API_KEY", "")
REDDIT_CLIENT_ID = os.getenv("REDDIT_CLIENT_ID", "")
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "")
VIDIQ_API_KEY = os.getenv("VIDIQ_API_KEY", "")

# X.com (Twitter) API Credentials
X_API_KEY = os.getenv("X_API_KEY", "")
X_API_SECRET = os.getenv("X_API_SECRET", "")
X_ACCESS_TOKEN = os.getenv("X_ACCESS_TOKEN", "")
X_ACCESS_TOKEN_SECRET = os.getenv("X_ACCESS_TOKEN_SECRET", "")
X_BEARER_TOKEN = os.getenv("X_BEARER_TOKEN", "")

# Text Generation Models (LLMs)
CLOUDFLARE_TEXT_MODELS = [
    # Latest flagship models
    "@cf/meta/llama-3.3-70b-instruct",
    "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
    "@cf/meta/llama-3.1-70b-instruct",
    "@cf/meta/llama-3.1-8b-instruct",
    "@cf/meta/llama-3.1-8b-instruct-fp8",
    "@cf/meta/llama-3.1-8b-instruct-fast",
    "@cf/meta/llama-3.2-1b-instruct",
    "@cf/meta/llama-3.2-3b-instruct",
    "@cf/meta/llama-3.2-11b-vision-instruct",
    "@cf/meta/llama-4-scout-17b-16e-instruct",
    "@cf/meta/llama-guard-3-8b",
    
    # Qwen models
    "@cf/qwen/qwen2.5-72b-instruct",
    "@cf/qwen/qwen2.5-coder-32b-instruct",
    "@cf/qwen/qwq-32b",
    "@cf/qwen/qwen3-30b-a3b-fp8",
    
    # Mistral models
    "@cf/mistral/mistral-small-3.1-24b-instruct",
    
    # Google Gemma
    "@cf/google/gemma-4-26b-a4b-it",
    
    # Z.ai GLM
    "@cf/zai-org/glm-4.7-flash",
    "@cf/zai-org/glm-5.2",
    
    # Moonshot Kimi
    "@cf/moonshotai/kimi-k2.5",
    "@cf/moonshotai/kimi-k2.6",
    "@cf/moonshotai/kimi-k2.7-code",
    
    # NVIDIA Nemotron
    "@cf/nvidia/nemotron-3-120b-a12b",
    
    # DeepSeek
    "@cf/deepseek-ai/deepseek-r1-distill-qwen-32b",
    
    # OpenAI
    "@cf/openai/gpt-oss-120b",
    "@cf/openai/gpt-oss-20b",
    
    # Others
    "@cf/baai/bge-reranker-base",
    "@cf/ibm-granite/granite-4.0-h-micro",
    "@cf/aisingapore/gemma-sea-lion-v4-27b-it",
    "@cf/nousresearch/hermes-2-pro-mistral-7b",
    "@cf/defog/sqlcoder-7b-2",
    "@cf/microsoft/phi-2",
    "@cf/meta/bart-large-cnn",
    "@cf/meta/m2m100-1.2b",
]

# Text-to-Image Models
CLOUDFLARE_TEXT_TO_IMAGE_MODELS = [
    "@cf/blackforestlabs/flux-2-dev",
    "@cf/blackforestlabs/flux-2-klein-4b",
    "@cf/blackforestlabs/flux-2-klein-9b",
    "@cf/blackforestlabs/flux-1-schnell",
    "@cf/runwayml/stable-diffusion-v1-5-img2img",
    "@cf/runwayml/stable-diffusion-v1-5-inpainting",
    "@cf/stabilityai/stable-diffusion-xl-base-1.0",
    "@cf/bytedance/stable-diffusion-xl-lightning",
    "@cf/lykon/dreamshaper-8-lcm",
    "@cf/leonardo/lucid-origin",
    "@cf/leonardo/phoenix-1.0",
]

# Text-to-Video Models (if available)
CLOUDFLARE_TEXT_TO_VIDEO_MODELS = [
    # Note: Cloudflare Workers AI currently doesn't have native text-to-video models
    # These would need to be accessed via other providers or APIs
]

# Image-to-Text / Vision Models
CLOUDFLARE_IMAGE_TO_TEXT_MODELS = [
    "@cf/meta/llama-3.2-11b-vision-instruct",
    "@cf/llava-hf/llava-1.5-7b-hf",
    "@cf/unum/uform-gen2-qwen-500m",
]

# Text-to-Speech Models
CLOUDFLARE_TEXT_TO_SPEECH_MODELS = [
    "@cf/deepgram/aura-1",
    "@cf/deepgram/aura-2-en",
    "@cf/deepgram/aura-2-es",
    "@cf/myshell/melotts",
]

# Automatic Speech Recognition (Speech-to-Text)
CLOUDFLARE_SPEECH_TO_TEXT_MODELS = [
    "@cf/openai/whisper",
    "@cf/openai/whisper-large-v3-turbo",
    "@cf/openai/whisper-tiny-en",
    "@cf/deepgram/nova-3",
    "@cf/deepgram/flux",
]

# Embedding Models
CLOUDFLARE_EMBEDDING_MODELS = [
    "@cf/baai/bge-large-en-v1.5",
    "@cf/baai/bge-base-en-v1.5",
    "@cf/baai/bge-small-en-v1.5",
    "@cf/baai/bge-m3",
    "@cf/google/embeddinggemma-300m",
    "@cf/qwen/qwen3-embedding-0.6b",
    "@cf/pfnet/plamo-embedding-1b",
]

# Translation Models
CLOUDFLARE_TRANSLATION_MODELS = [
    "@cf/ai4bharat/indictrans2-en-indic-1b",
    "@cf/meta/m2m100-1.2b",
]

# Classification / Other Models
CLOUDFLARE_CLASSIFICATION_MODELS = [
    "@cf/huggingface/distilbert-sst-2-int8",
    "@cf/meta/detr-resnet-50",
    "@cf/microsoft/resnet-50",
]

# Voice Activity Detection
CLOUDFLARE_VAD_MODELS = [
    "@cf/pipecat/smart-turn-v2",
]

# Legacy/Deprecated models (kept for compatibility)
CLOUDFLARE_LEGACY_MODELS = [
    "@cf/meta/llama-2-7b-chat-fp16",
    "@cf/meta/llama-2-7b-chat-int8",
    "@cf/meta/llama-2-7b-chat-hf-lora",
    "@cf/meta/llama-3-8b-instruct",
    "@cf/meta/llama-3-8b-instruct-awq",
    "@cf/meta/meta-llama-3-8b-instruct",
    "@cf/meta/llama-3.1-8b-instruct-awq",
    "@cf/mistral/mistral-7b-instruct-v0.2-lora",
]

# Default model list for fallback (prioritized by capability - only active, working models)
CLOUDFLARE_MODELS = [
    # Top tier - best for reasoning/complex tasks
    "@cf/meta/llama-3.3-70b-instruct",
    "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
    "@cf/zai-org/glm-4.7-flash",
    "@cf/openai/gpt-oss-120b",
    "@cf/nvidia/nemotron-3-120b-a12b",
    "@cf/meta/llama-4-scout-17b-16e-instruct",
    "@cf/qwen/qwq-32b",
    "@cf/deepseek-ai/deepseek-r1-distill-qwen-32b",
    
    # High quality - good balance
    "@cf/meta/llama-3.1-70b-instruct",
    "@cf/qwen/qwen2.5-72b-instruct",
    "@cf/qwen/qwen3-30b-a3b-fp8",
    "@cf/qwen/qwen2.5-coder-32b-instruct",
    "@cf/mistral/mistral-small-3.1-24b-instruct",
    "@cf/google/gemma-4-26b-a4b-it",
    "@cf/moonshotai/kimi-k2.7-code",
    "@cf/moonshotai/kimi-k2.6",
    
    # Fast/Efficient
    "@cf/meta/llama-3.1-8b-instruct",
    "@cf/meta/llama-3.1-8b-instruct-fp8",
    "@cf/meta/llama-3.1-8b-instruct-fast",
    "@cf/meta/llama-3.2-3b-instruct",
    "@cf/mistral/mistral-7b-instruct-v0.2",
    "@cf/google/gemma-7b-it",
    "@cf/zai-org/glm-5.2",
    
    # Lightweight
    "@cf/meta/llama-3.2-1b-instruct",
    "@cf/openai/gpt-oss-20b",
    "@cf/ibm-granite/granite-4.0-h-micro",
]

# All models combined for reference
CLOUDFLARE_ALL_MODELS = (
    CLOUDFLARE_TEXT_MODELS + 
    CLOUDFLARE_TEXT_TO_IMAGE_MODELS + 
    CLOUDFLARE_TEXT_TO_VIDEO_MODELS + 
    CLOUDFLARE_IMAGE_TO_TEXT_MODELS + 
    CLOUDFLARE_TEXT_TO_SPEECH_MODELS + 
    CLOUDFLARE_SPEECH_TO_TEXT_MODELS + 
    CLOUDFLARE_EMBEDDING_MODELS + 
    CLOUDFLARE_TRANSLATION_MODELS + 
    CLOUDFLARE_CLASSIFICATION_MODELS + 
    CLOUDFLARE_VAD_MODELS
)

# ── MODEL PRIORITIES ACROSS PIPELINE WORKFLOWS ─────────────────────────────────
# Priority 1: Main content generation / reasoning
MODEL_PRIORITY_1 = os.getenv("MODEL_PRIORITY_1", "nvidia/nemotron-3-ultra-550b-a55b:free")
# Priority 2: Coding + technical topics (poolside/laguna-s-2.1:free was retired on OpenRouter)
MODEL_PRIORITY_2 = os.getenv("MODEL_PRIORITY_2", "qwen/qwen3-coder:free")
# Priority 3: Fast high-volume fallback
MODEL_PRIORITY_3 = os.getenv("MODEL_PRIORITY_3", "nvidia/nemotron-3.5-lightning:free")
# Priority 4: Finance/business topics
MODEL_PRIORITY_4 = os.getenv("MODEL_PRIORITY_4", "inclusionai/ling-3.0-flash-fin:free")
# Priority 5: Google Search / current-topic discovery
MODEL_PRIORITY_5 = os.getenv("MODEL_PRIORITY_5", "Existing Gemini")

def get_ordered_models_for_category(category="", task_type="reasoning"):
    """
    Returns ordered model identifiers according to workflow priorities:
    1. nvidia/nemotron-3-ultra-550b-a55b:free -> Main content generation / reasoning
    2. poolside/laguna-s-2.1:free -> Coding + technical topics
    3. nvidia/nemotron-3.5-lightning:free -> Fast high-volume fallback
    4. inclusionai/ling-3.0-flash-fin:free -> Finance/business topics
    5. Existing Gemini -> Google Search / current-topic discovery
    """
    cat_lower = str(category or "").lower()
    is_coding_tech = any(k in cat_lower for k in [
        "code", "coding", "tech", "github", "developer", "phone", "hidden_phone_tech",
        "software", "terminal", "algorithm", "innovation", "api", "hack", "script"
    ])
    is_finance_biz = any(k in cat_lower for k in [
        "money", "finance", "business", "smart_living", "money_smart_living", "budget",
        "scheme", "saving", "investment", "tax", "bank", "cost", "bill", "earn"
    ])

    if is_coding_tech:
        # Coding & technical topics: Priority 2 first, then Priority 1, then Priority 3, then Priority 4
        return [MODEL_PRIORITY_2, MODEL_PRIORITY_1, MODEL_PRIORITY_3, MODEL_PRIORITY_4]
    elif is_finance_biz:
        # Finance & business topics: Priority 4 first, then Priority 1, then Priority 3, then Priority 2
        return [MODEL_PRIORITY_4, MODEL_PRIORITY_1, MODEL_PRIORITY_3, MODEL_PRIORITY_2]
    else:
        # Main content generation / reasoning: Priority 1 first, then Priority 3, then Priority 2, then Priority 4
        return [MODEL_PRIORITY_1, MODEL_PRIORITY_3, MODEL_PRIORITY_2, MODEL_PRIORITY_4]

# Gemini Model Configurations (Gemini 3 Family & Specialized Endpoints)
# 1. General & High-Performance Workhorses
GEMINI_FLASH_MODEL = os.getenv("GEMINI_FLASH_MODEL", "gemini-3.8-flash")          # Default workhorse (1M/64k tokens)
GEMINI_FLASH_LITE_MODEL = os.getenv("GEMINI_FLASH_LITE_MODEL", "gemini-3.5-flash-lite") # Fast, low-latency, microtasks
GEMINI_PRO_MODEL = os.getenv("GEMINI_PRO_MODEL", "gemini-3.1-pro-preview")        # Deep multi-step reasoning

# 2. Audio & Live Real-Time Models
GEMINI_LIVE_MODEL = os.getenv("GEMINI_LIVE_MODEL", "gemini-3.8-live")
GEMINI_LIVE_EXTENDED_THINKING_MODEL = os.getenv("GEMINI_LIVE_EXTENDED_THINKING_MODEL", "gemini-3.8-live-extended-thinking")
GEMINI_TRANSCRIBE_MODEL = os.getenv("GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe")
GEMINI_TTS_MODEL = os.getenv("GEMINI_TTS_MODEL", "gemini-3.1-flash-tts-preview")

# 3. Model Registries & Legacy Fallbacks
GEMINI_ACTIVE_MODELS = [
    GEMINI_FLASH_MODEL,
    GEMINI_FLASH_LITE_MODEL,
    GEMINI_PRO_MODEL,
]
GEMINI_AUDIO_MODELS = [
    GEMINI_LIVE_MODEL,
    GEMINI_LIVE_EXTENDED_THINKING_MODEL,
    GEMINI_TRANSCRIBE_MODEL,
    GEMINI_TTS_MODEL,
]
GEMINI_LEGACY_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-2.5-flash-lite",
]

# API Call Spacing Delay to prevent rate-limiting on Free Tier keys
GEMINI_RPM_SLEEP = float(os.getenv("GEMINI_RPM_SLEEP", "2.0"))

# Directory Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
MUSIC_DIR = os.path.join(ASSETS_DIR, "music")
SFX_DIR = os.path.join(ASSETS_DIR, "sfx")
TRACKER_FILE = os.path.join(BASE_DIR, "facts_log.json")

for d in [OUTPUT_DIR, LOGS_DIR, FONTS_DIR, MUSIC_DIR, SFX_DIR]:
    os.makedirs(d, exist_ok=True)

# Application Settings
TIMEZONE = "Asia/Kolkata"
# Target triggers for India peak viewing hours: Morning (08:15 IST), Lunch (12:45 IST), Evening Prime (18:00 IST)
UPLOAD_TIMES = ["08:15", "12:45", "18:00"]
MAX_RETRY_ATTEMPTS = 10
SIMILARITY_THRESHOLD = 75
CATEGORY_COOLDOWN_DAYS = 3
BGM_VOLUME = 0.08
VOICE_SPEED = 1.0  # Native neural speed (1.03x) is handled directly inside ElevenLabs; avoids robotic atempo phase distortion
TARGET_AUDIO_DURATION = (38, 48)  # Optimized to 38-48s for maximum retention (>100% APVD)

# Global Feature Flags
ENABLE_LONGFORM = False
ENABLE_TRENDING_ENGINE = True    # Phase 1: YouTube/Reddit/GitHub trending aggregation

# Engagement & Retention Pillars (Production Spec 2026)
ENABLE_KINETIC_CAPTIONS = True
ENABLE_AUDIO_DUCKING = True
ENABLE_PERIODIC_CUTS = True
ENABLE_EVIDENCE_SCREENSHOTS = True

ENABLE_HORMOZI_STYLING = True

# Visual Upgrade V2 Feature Flags (2026)
ENABLE_VEO_VIDEO = True              
ENABLE_DUAL_CAPTIONS = True           
ENABLE_ADVANCED_TRANSITIONS = True   
ENABLE_CATEGORY_COLORS = True         
ENABLE_FACT_COUNTER = False          
ENABLE_COUNTDOWN_TIMER = True        
ENABLE_SOUND_ON_INDICATOR = False    
ENABLE_SEAMLESS_LOOP = True           # Enabled for viral infinite-loop re-watch retention
ENABLE_WATERMARK = True               # Channel watermark overlay on video
ENABLE_AI_DISCLOSURE_LABEL = True     # AI Human-in-the-loop production label (YPP compliance)
ENABLE_FLASH_TRANSITIONS = True       # Flash transition effects between scenes
ENABLE_EMOJI_OVERLAYS = False         # Emoji overlays on video (DISABLED - caused clutter)
ENABLE_STOCK_FOOTAGE = True          # Control whether to include stock footage (Pexels)

# Retention Engine Settings
VISUAL_CUT_TARGET_SECONDS = 1.8
ENABLE_CINEMATIC_TRANSITIONS = True
ENABLE_STRATEGIC_SFX = True
ENABLE_DYNAMIC_BGM_CURVE = True
TRENDING_NICHE_BIAS = 0.15

# Pure FFmpeg + HyperFrames Motion-Graphics Composer Settings
ENABLE_FFMPEG_COMPOSER = True          # Pure FFmpeg rendering (faster + immune to MoviePy FFmpegInfosParser bugs)
ENABLE_HYPERFRAMES_FULL_MOTION = True  # 30% animated HyperFrames motion-graphics + 70% Pollinations AI & Pexels stock footage
HYPERFRAMES_IMAGE_RATIO = 0.70         # Target 70% Pollinations AI + Pexels stock footage alongside 30% HyperFrames motion graphics
ENABLE_HYPERFRAMES_HERO_SCENES = True  # Fallback hybrid mode: HyperFrames Hook (Scene 0) & Reveal (~70%) cards if full-motion is off
ENABLE_AB_SPLIT_VISUALS = True         # 50/50 mid-scene visual swap between two Pexels clips (used when full-motion is off)
ENABLE_AVATAR_INJECTION = True         # Inject optional mascot/avatar video into 1-2 middle scenes when file exists
ENABLE_CIRCULAR_AVATAR_PIP = True      # Right-bottom circular 260x260 audio-reactive PiP rotating sequentially through assets/video/*.mp4
AVATAR_VIDEO_DIR = os.path.join(ASSETS_DIR, "video")
AVATAR_CURSOR_FILE = os.path.join(LOGS_DIR, "avatar_video_cursor.json")
AVATAR_PIP_SIZE = 260
AVATAR_PIP_START_SEC = 2.2             # Delayed to 2.2s to preserve clean Frame 0 hook
AVATAR_VIDEO_PATH = os.path.join(ASSETS_DIR, "avatar", "avatars.mp4")
AVATAR_CROP_BOTTOM_PX = 150            # Bottom watermark crop (px) applied to avatar clip if > 0

# YouTube Partner Program (YPP) compliance settings
DEFAULT_PRIVACY_STATUS = "private"
ENABLE_TTS_FALLBACK = False
ENABLE_OFFLINE_TOPIC_FALLBACK = False  # Completely disable fallback to offline topics/scripts