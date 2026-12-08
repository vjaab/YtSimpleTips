# -*- coding: utf-8 -*-
import os
import sys
import json
import re
import asyncio
import shutil
import subprocess
import warnings
from datetime import datetime

# Filter user-facing warnings for clean output
warnings.filterwarnings("ignore")

from config import (
    GEMINI_API_KEY, ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID,
    ELEVENLABS_MODEL_ID, ELEVENLABS_SIMILARITY_BOOST, ELEVENLABS_STABILITY,
    ELEVENLABS_STYLE, ELEVENLABS_SPEAKER_BOOST, ELEVENLABS_PRESERVE_ORIGINAL_VOICE,
    KAGGLE_USERNAME, KAGGLE_KEY, OUTPUT_DIR, ASSETS_DIR, ENABLE_TTS_FALLBACK, VOICE_SPEED
)
from kaggle_handover import trigger_kaggle_gpu_job

# Global status tracking for voice fallback
VOICE_FALLBACK_USED = False

class ElevenLabsVoiceError(RuntimeError):
    """Raised when ElevenLabs voice generation fails (API key missing, quota exceeded, network error, or synthesis failure)."""
    pass

def _apply_stable_ts(audio_path, text):
    """
    Applies stable-ts locally on CPU/GPU to get word-level timestamps if available.
    """
    try:
        import stable_whisper
        import warnings
        
        warnings.filterwarnings("ignore")
        print("⏳ Running stable-ts locally to extract real word timestamps...")
        model = stable_whisper.load_model('tiny')
        
        # Strip meta instructions and break tags
        clean_text = re.sub(r'\[[^\]]*\]|\([^)]*\)', '', text)
        clean_text = re.sub(r'<[^>]+>', '', clean_text)
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        result = model.align(audio_path, clean_text, language='ta')
        
        word_timestamps = []
        for segment in result.segments:
            for word in segment.words:
                clean_word = word.word.strip()
                if clean_word:
                    word_timestamps.append({
                        "word": clean_word,
                        "start": round(word.start, 3),
                        "end": round(word.end, 3)
                    })
        if word_timestamps:
            print(f"[audio_gen] stable-ts aligned {len(word_timestamps)} word timestamps.")
            return word_timestamps
    except Exception as e:
        print(f"[audio_gen] stable-ts alignment skipped or failed: {e}")
    return None

def trim_audio_silence(path, word_timestamps):
    """
    Trims only excessive silence from start/end, preserves natural breath pauses.
    """
    from pydub import AudioSegment
    from pydub.silence import detect_leading_silence

    audio = AudioSegment.from_file(path)
    
    # Conservative trimming: -40dBFS instead of -60dBFS, keep more head/tail room
    start_trim = detect_leading_silence(audio, silence_threshold=-40.0)
    reversed_audio = audio.reverse()
    end_trim = detect_leading_silence(reversed_audio, silence_threshold=-40.0)

    duration = len(audio)
    # Keep 200ms silence padding at start/end for natural breath room
    start_trim = max(0, start_trim - 200)
    end_trim = max(0, end_trim - 200)
    
    if duration - start_trim - end_trim > 500:
        trimmed_audio = audio[start_trim:duration-end_trim]
    else:
        trimmed_audio = audio[start_trim:duration-end_trim] if end_trim > 0 else audio[start_trim:]
    
    ext = os.path.splitext(path)[1]
    trimmed_audio.export(path, format=ext[1:])
    
    new_dur = len(trimmed_audio) / 1000.0

    # Recalibrate timestamps
    shift_sec = start_trim / 1000.0
    new_ts = []
    for ws in word_timestamps:
        w_start = max(0.0, round(ws["start"] - shift_sec, 3))
        w_end = max(0.0, round(ws["end"] - shift_sec, 3))
        if w_start < new_dur:
            new_ts.append({
                "word": ws["word"],
                "start": w_start,
                "end": min(w_end, new_dur)
            })
    
    print(f"[audio_gen] Audio trimmed conservatively: -{shift_sec:.2f}s from start. New duration: {new_dur:.2f}s")
    return new_dur, new_ts

def optimize_audio_gaps(audio_path, word_timestamps):
    """
    Returns original duration and word_timestamps without slicing/modifying the audio stream.
    This preserves the original continuous voice quality of the clone, avoiding click/pop artifacts.
    """
    duration = get_audio_duration(audio_path)
    return duration, word_timestamps

def _estimate_timestamps(text, duration):
    # Strip break tags from estimate logic so they aren't counted as words
    text = re.sub(r'<[^>]+>', '', text)
    words = text.split()
    if not words:
        return []
    interval = duration / len(words)
    return [
        {"word": w, "start": round(i * interval, 3), "end": round((i + 1) * interval, 3)}
        for i, w in enumerate(words)
    ]

def get_audio_duration(path):
    try:
        from pydub import AudioSegment
        audio = AudioSegment.from_file(path)
        return len(audio) / 1000.0
    except Exception as e:
        print(f"[audio_gen] get_audio_duration fallback from pydub: {e}")
        try:
            import soundfile as sf
            data, sr = sf.read(path)
            return len(data) / sr
        except Exception:
            return 0

def clean_tts_text(text):
    """Strips AI meta directions and bracket symbols from voice script."""
    return preprocess_script_for_tts(text)

def int_to_tamil_words(n: int) -> str:
    """
    Converts a non-negative integer into natural spoken Tamil words
    (Indian numbering system: ஆயிரம், லட்சம், கோடி) so TTS always pronounces
    numbers in Tamil rather than English.
    """
    if n < 0:
        return f"மைனஸ் {int_to_tamil_words(-n)}"
    if n == 0:
        return "பூஜ்ஜியம்"

    ones = [
        "", "ஒன்று", "இரண்டு", "மூன்று", "நான்கு", "ஐந்து",
        "ஆறு", "ஏழு", "எட்டு", "ஒன்பது",
    ]
    teens = {
        10: "பத்து", 11: "பதினொன்று", 12: "பன்னிரண்டு", 13: "பதிமூன்று",
        14: "பதினான்கு", 15: "பதினைந்து", 16: "பதினாறு", 17: "பதினேழு",
        18: "பதினெட்டு", 19: "பத்தொன்பது",
    }
    tens_exact = {
        20: "இருபது", 30: "முப்பது", 40: "நாற்பது", 50: "ஐம்பது",
        60: "அறுபது", 70: "எழுபது", 80: "எண்பது", 90: "தொண்ணூறு",
    }
    tens_prefix = {
        20: "இருபத்தி", 30: "முப்பத்தி", 40: "நாற்பத்தி", 50: "ஐம்பத்தி",
        60: "அறுபத்தி", 70: "எழுபத்தி", 80: "எண்பத்தி", 90: "தொண்ணூற்றி",
    }
    hundreds_exact = {
        1: "நூறு", 2: "இருநூறு", 3: "முன்னூறு", 4: "நானூறு", 5: "ஐநூறு",
        6: "அறுநூறு", 7: "எழுநூறு", 8: "எண்ணூறு", 9: "தொள்ளாயிரம்",
    }
    hundreds_prefix = {
        1: "நூற்று", 2: "இருநூற்று", 3: "முன்னூற்று", 4: "நானூற்று", 5: "ஐநூற்று",
        6: "அறுநூற்று", 7: "எழுநூற்று", 8: "எண்ணூற்று", 9: "தொள்ளாயிரத்து",
    }
    thousands_exact = {
        1: "ஆயிரம்", 2: "இரண்டாயிரம்", 3: "மூவாயிரம்", 4: "நான்காயிரம்",
        5: "ஐந்தாயிரம்", 6: "ஆறாயிரம்", 7: "ஏழாயிரம்", 8: "எட்டாயிரம்", 9: "ஒன்பதாயிரம்",
    }
    thousands_prefix = {
        1: "ஆயிரத்து", 2: "இரண்டாயிரத்து", 3: "மூவாயிரத்து", 4: "நான்காயிரத்து",
        5: "ஐந்தாயிரத்து", 6: "ஆறாயிரத்து", 7: "ஏழாயிரத்து", 8: "எட்டாயிரத்து", 9: "ஒன்பதாயிரத்து",
    }

    if n < 10:
        return ones[n]
    if n < 20:
        return teens[n]
    if n < 100:
        t, r = (n // 10) * 10, n % 10
        return tens_exact[t] if r == 0 else f"{tens_prefix[t]} {ones[r]}"
    if n < 1000:
        h, r = n // 100, n % 100
        return hundreds_exact[h] if r == 0 else f"{hundreds_prefix[h]} {int_to_tamil_words(r)}"
    if n < 100_000:
        th, r = n // 1000, n % 1000
        if th in thousands_exact:
            return thousands_exact[th] if r == 0 else f"{thousands_prefix[th]} {int_to_tamil_words(r)}"
        th_words = int_to_tamil_words(th)
        return f"{th_words} ஆயிரம்" if r == 0 else f"{th_words} ஆயிரத்து {int_to_tamil_words(r)}"
    if n < 10_000_000:
        lk, r = n // 100_000, n % 100_000
        lk_words = "ஒரு" if lk == 1 else int_to_tamil_words(lk)
        return f"{lk_words} லட்சம்" if r == 0 else f"{lk_words} லட்சத்து {int_to_tamil_words(r)}"
    cr, r = n // 10_000_000, n % 10_000_000
    cr_words = "ஒரு" if cr == 1 else int_to_tamil_words(cr)
    return f"{cr_words} கோடி" if r == 0 else f"{cr_words} கோடியே {int_to_tamil_words(r)}"


def _digits_to_tamil_seq(digit_str: str) -> str:
    """Converts each digit individually into Tamil (for decimals and leading-zero codes like '000')."""
    dmap = {
        "0": "பூஜ்ஜியம்", "1": "ஒன்று", "2": "இரண்டு", "3": "மூன்று", "4": "நான்கு",
        "5": "ஐந்து", "6": "ஆறு", "7": "ஏழு", "8": "எட்டு", "9": "ஒன்பது",
    }
    return " ".join(dmap[ch] for ch in digit_str if ch in dmap)


def convert_numbers_to_words(text: str) -> str:
    """
    Converts all numeric expressions (rupees, percentages, decimals, K/M/B shorthands,
    leading-zero codes like '000', comma-formatted numbers, and integers) into spoken
    Tamil words so TTS never pronounces numbers in English.
    """
    if not text:
        return text

    def _num_str_to_tamil(num_str: str) -> str:
        clean = num_str.replace(",", "").strip()
        if "." in clean:
            int_part, dec_part = clean.split(".", 1)
            int_tamil = int_to_tamil_words(int(int_part)) if int_part.isdigit() else "பூஜ்ஜியம்"
            dec_tamil = _digits_to_tamil_seq(dec_part)
            return f"{int_tamil} புள்ளி {dec_tamil}".strip()
        if len(clean) > 1 and clean.startswith("0"):
            return _digits_to_tamil_seq(clean)
        try:
            return int_to_tamil_words(int(clean))
        except ValueError:
            return num_str

    # 1. Indian Rupees: ₹500, ₹1,500, Rs. 200
    text = re.sub(
        r"(?:₹|Rs\.?\s*)(\d[\d,]*(?:\.\d+)?)",
        lambda m: f"{_num_str_to_tamil(m.group(1))} ரூபாய்",
        text,
        flags=re.IGNORECASE,
    )

    # 2. Percentages: 40%, 99.5%
    text = re.sub(
        r"(\d[\d,]*(?:\.\d+)?)\s*%",
        lambda m: f"{_num_str_to_tamil(m.group(1))} சதவீதம்",
        text,
    )

    # 3. K / M / B shorthands: 10K, 5M, 2.5B
    def _kmb_repl(m):
        val_t = _num_str_to_tamil(m.group(1))
        unit = m.group(2).upper()
        unit_ta = {"K": "ஆயிரம்", "M": "மில்லியன்", "B": "பில்லியன்"}[unit]
        return f"{val_t} {unit_ta}"

    text = re.sub(r"\b(\d[\d,]*(?:\.\d+)?)\s*([KMB])\b", _kmb_repl, text)

    # 4. Decimals, comma-formatted numbers, leading-zero codes, and all remaining integers
    text = re.sub(
        r"\b\d[\d,]*(?:\.\d+)?\b",
        lambda m: _num_str_to_tamil(m.group(0)),
        text,
    )
    return text

def preprocess_script_for_tts(text: str) -> str:
    if not text:
        return ""
    # Strip brackets/parentheses
    text = re.sub(r'\[[^\]]*\]|\([^)]*\)', '', text)
    # Spacing Guard: Ensure proper spaces between English/Latin and Tamil runs
    text = re.sub(r'([a-zA-Z0-9])([\u0b80-\u0bff])', r'\1 \2', text)
    text = re.sub(r'([\u0b80-\u0bff])([a-zA-Z0-9])', r'\1 \2', text)
    
    # Preserve ellipses (...) and em-dashes (—) for natural breathing pauses in TTS models!
    # Clean up excessive dots (4+ dots down to standard 3 dots ...)
    text = re.sub(r'\.{4,}', '...', text)
    # Ensure natural breathing room before and after ellipses (0.4-0.6s human breath pause)
    text = re.sub(r'\s*\.{3,}\s*', ' ... ', text)
    # Normalize spaced dashes to clean em-dash pause
    text = re.sub(r'\s*—\s*', ' — ', text)
    text = re.sub(r'\s+-\s+', ' — ', text)
    
    # Replace newlines "\n" with " "
    text = text.replace("\n", " ")
    
    # Deduplicate adjacent duplicate English words only (anti-stutter, e.g. "the the" -> "the")
    # CRITICAL: Preserve intentional Tamil reduplications and expressive repetitions (e.g. "டக்கு டக்குனு", "சின்ன சின்ன", "கொஞ்சம் கொஞ்சமா")
    text = re.sub(r'\b(the|and|or|of|to|in|at|is|it|that|this|a|an)\b\s+\1\b', r'\1', text, flags=re.IGNORECASE)
    
    # Pure Tamil phonetic/lexical replacements for technical acronyms & units (ZERO English in voiceover)
    acronym_hints = [
        (r'\bAI\b', 'செயற்கை நுண்ணறிவு'),
        (r'\bAC\b', 'குளிரூட்டி'),
        (r'\bTV\b', 'தொலைக்காட்சி'),
        (r'\bUPI\b', 'யு பி ஐ'),
        (r'\bOTP\b', 'ஒருமுறை கடவுச்சொல்'),
        (r'\bATM\b', 'ஏ டி எம்'),
        (r'\bPIN\b', 'ரகசிய எண்'),
        (r'\bGPS\b', 'ஜி பி எஸ்'),
        (r'\bSIM\b', 'சிம் அட்டை'),
        (r'\bSMS\b', 'குறுஞ்செய்தி'),
        (r'\bURL\b', 'இணைய முகவரி'),
        (r'\b5G\b', 'ஐந்து ஜி'),
        (r'\b4G\b', 'நான்கு ஜி'),
        (r'\bGB\b', 'ஜி பி'),
        (r'\bMB\b', 'எம் பி'),
        (r'\bRAM\b', 'நினைவகம்'),
        (r'\bWi-?Fi\b', 'வைஃபை'),
        (r'\bkg\b', 'கிலோ'),
        (r'\bkm\b', 'கிலோமீட்டர்'),
        (r'\bcm\b', 'சென்டிமீட்டர்'),
        (r'°C\b', ' டிகிரி செல்சியஸ்'),
        (r'°F\b', ' டிகிரி பாரன்ஹீட்'),
    ]
    for pat, rep in acronym_hints:
        text = re.sub(pat, rep, text, flags=re.IGNORECASE)

    # Pure Tamil TTS safety net: translate common stray English words into natural spoken Tamil
    # so the voiceover stays 100% pure Tamil even if an LLM slips an English noun/verb.
    english_to_tamil_tts = {
        "smartphone": "திறன்பேசி", "phone": "கைபேசி", "mobile": "கைபேசி",
        "battery": "மின்கலம்", "screen": "திரை", "settings": "அமைப்பு", "setting": "அமைப்பு",
        "brain": "மூளை", "heart": "இதயம்", "hearts": "இதயங்கள்", "blood": "ரத்தம்",
        "body": "உடல்", "eye": "கண்", "eyes": "கண்கள்", "sleep": "தூக்கம்",
        "space": "விண்வெளி", "earth": "பூமி", "sun": "சூரியன்", "moon": "நிலா", "water": "தண்ணீர்",
        "science": "அறிவியல்", "scientist": "விஞ்ஞானி", "scientists": "விஞ்ஞானிகள்",
        "secret": "ரகசியம்", "secrets": "ரகசியங்கள்", "trick": "தந்திரம்", "tricks": "தந்திரங்கள்",
        "hack": "தந்திரம்", "hacks": "தந்திரங்கள்", "fact": "உண்மை", "facts": "உண்மைகள்",
        "tips": "குறிப்புகள்", "tip": "குறிப்பு", "scam": "மோசடி", "fraud": "மோசடி",
        "virus": "கிருமி", "security": "பாதுகாப்பு", "safe": "பாதுகாப்பு", "safety": "பாதுகாப்பு",
        "privacy": "தனியுரிமை", "danger": "ஆபத்து", "alert": "எச்சரிக்கை", "warning": "எச்சரிக்கை",
        "password": "கடவுச்சொல்", "account": "கணக்கு", "bank": "வங்கி", "money": "பணம்",
        "wallet": "பணப்பை", "prefix": "முன்னொட்டு", "number": "எண்", "numbers": "எண்கள்",
        "internet": "இணையம்", "online": "இணையம்", "app": "செயலி", "apps": "செயலிகள்",
        "website": "இணையதளம்", "link": "இணைப்பு", "download": "பதிவிறக்கம்",
        "video": "காணொளி", "channel": "சேனல்", "subscribe": "பின்தொடருங்கள்",
        "comment": "கருத்து", "comments": "கருத்துகள்", "share": "பகிருங்கள்", "like": "விருப்பம்",
        "check": "சரிபாருங்கள்", "click": "அழுத்துங்கள்", "stop": "நிறுத்துங்கள்",
        "doctor": "மருத்துவர்", "health": "ஆரோக்கியம்", "food": "உணவு", "kitchen": "சமையலறை",
        "honey": "தேன்", "salt": "உப்பு", "sugar": "சர்க்கரை", "milk": "பால்", "coffee": "காபி",
        "octopus": "கணவாய் மீன்", "shark": "சுறா", "sharks": "சுறாக்கள்", "crow": "காகம்",
        "copper": "தாமிரம்", "gold": "தங்கம்", "iron": "இரும்பு", "silver": "வெள்ளி",
        "flight": "விமானம்", "train": "ரயில்", "car": "கார்", "time": "நேரம்",
        "second": "வினாடி", "seconds": "வினாடிகள்", "sec": "வினாடி",
        "minute": "நிமிடம்", "minutes": "நிமிடங்கள்", "hour": "மணி நேரம்", "hours": "மணி நேரம்",
        "day": "நாள்", "days": "நாட்கள்", "year": "வருடம்", "years": "வருடங்கள்",
        "result": "முடிவு", "reason": "காரணம்", "shock": "அதிர்ச்சி", "twist": "திருப்பம்",
        "fast": "வேகமாக", "free": "இலவசம்", "friends": "நண்பர்கள்", "family": "குடும்பம்",
        "daily": "தினமும்", "interesting": "சுவாரஸ்யமான", "simple": "எளிமையான",
    }
    def _en_to_ta(match):
        w = match.group(0)
        return english_to_tamil_tts.get(w.lower(), w)
    text = re.sub(r"\b[A-Za-z]{2,}\b", _en_to_ta, text)

    # Convert all digits, percentages, rupees, decimals, and large numbers to spoken Tamil words
    # (so TTS always pronounces numbers in Tamil, never English, while captions still show crisp digits)
    text = convert_numbers_to_words(text)
    # Any stray standalone '%' becomes Tamil 'சதவீதம்'
    text = text.replace("%", " சதவீதம்")
    
    # Remove markdown symbols: **, *, #, _, ~
    text = re.sub(r'[*#_~]', '', text)
    
    # ── UNIVERSAL SPOKEN TAMIL TTS NORMALIZATION ──
    # Enforce 100% natural conversational spoken Tamil across all TTS synthesis
    universal_tts_hints = [
        # Conversational verb & pronoun standardizations
        ('பண்ணுங்கோ', 'பண்ணுங்க'),
        ('பாருங்கோ', 'பாருங்க'),
        ('கேளுங்கோ', 'கேளுங்க'),
        ('சொல்லுங்கோ', 'சொல்லுங்க'),
        ('வாங்கோ', 'வாங்க'),
        ('தட்டுங்கோ', 'தட்டுங்க'),
        ('தெர்யுமா', 'தெரியுமா'),
        ('கொஞ்சூம்', 'கொஞ்சம்'),
        ('அப்புடி', 'அப்படி'),
        ('இல்லியா', 'இல்லையா'),
        ('என்னா', 'என்ன'),
        ('என்னாது', 'என்னது'),
        ('தெரிஞ்சுக்கோங்கோ', 'தெரிஞ்சுக்கோங்க'),
        ('மறந்துடாதீங்கோ', 'மறந்துடாதீங்க'),
        ('சொல்றேங்', 'சொல்றேன்'),
        ('அட போங்கோ', 'அட போங்க'),
        ('நெல்லை மக்களே', 'மக்களே'),
        # Ban textbook / formal written Tamil (எழுத்துத் தமிழ்) -> convert to spoken Tamil
        ('செய்கிறது', 'பண்ணுது'),
        ('செய்கின்றன', 'பண்ணுதுங்க'),
        ('செய்யுங்கள்', 'பண்ணுங்க'),
        ('பாருங்கள்', 'பாருங்க'),
        ('சொல்லுங்கள்', 'சொல்லுங்க'),
        ('கேளுங்கள்', 'கேளுங்க'),
        ('வாருங்கள்', 'வாங்க'),
        ('பாதுகாக்கப்படுகிறது', 'காப்பாத்துது'),
        ('பாதுகாக்க உதவுகிறது', 'காப்பாத்த உதவுது'),
        ('என்று அழைக்கப்படுகிறது', 'அப்டின்னு சொல்லுவாங்க'),
        ('இதன் மூலம்', 'இதனால'),
        ('பயன்படுத்தப்படுகிறது', 'யூஸ் பண்றாங்க'),
        ('பயன்படுத்துங்கள்', 'யூஸ் பண்ணுங்க'),
        ('பயன்படுத்தலாம்', 'யூஸ் பண்ணலாம்'),
        ('அறியப்படுகிறது', 'தெரியுது'),
        ('உள்ளது', 'இருக்கு'),
        ('உள்ளன', 'இருக்கு'),
        ('வருகிறது', 'வருது'),
        ('வருகின்றன', 'வருதுங்க'),
        ('ஆகிறது', 'ஆகுது'),
        ('இருக்கிறது', 'இருக்கு'),
        ('தெரிந்து கொள்ளுங்கள்', 'தெரிஞ்சுக்கோங்க'),
        ('தெரிந்து கொள்ள', 'தெரிஞ்சுக்க'),
        ('நினைவில் கொள்ளுங்கள்', 'மறந்துடாதீங்க'),
        ('பதிவிறக்கம்', 'டவுன்லோடு'),
        ('செயலி', 'ஆப்'),
        ('செயல்படுகிறது', 'வேலை செய்யுது'),
        ('செயல்படும்', 'வேலை செய்யும்'),
        ('நடைபெறுகிறது', 'நடக்குது'),
        ('கூறப்படுகிறது', 'சொல்றாங்க'),
        ('இதனை நீங்கள்', 'நீங்க இத'),
        ('இதை நீங்கள்', 'நீங்க இத'),
        ('உடனடியாக', 'டக்குனு'),
        ('மிகவும்', 'ரொம்பவே'),
        ('அதிகமாக', 'நிறைய'),
    ]
    for target, replacement in universal_tts_hints:
        text = re.sub(r'(?<![\u0b80-\u0bff])' + re.escape(target) + r'(?![\u0b80-\u0bff])', replacement, text)
    
    # Ensure exclamation-heavy reactions and questions have proper breathing space
    text = re.sub(r'([,;!?])([^\s0-9])', r'\1 \2', text)
    
    # Replace multiple spaces with single space
    text = re.sub(r'[ \t]+', ' ', text)
    # Strip leading/trailing whitespace
    text = text.strip()
    # Ensure text ends with terminal punctuation
    if text and not text[-1] in ('.', '!', '?'):
        text += "."
        
    return text.strip()

def split_text_into_chunks(text: str) -> list[str]:
    # Split on sentence-ending punctuation: ".", "!", "?"
    sentences = re.split(r'([.!?]+)', text)
    sentence_list = []
    
    # Reassemble sentences with punctuation
    for i in range(0, len(sentences) - 1, 2):
        s = sentences[i].strip()
        punc = sentences[i+1]
        if s:
            sentence_list.append(s + punc)
    if len(sentences) % 2 == 1:
        s = sentences[-1].strip()
        if s:
            sentence_list.append(s)
            
    chunks = []
    current_chunk = []
    current_word_count = 0
    MAX_WORDS_PER_CHUNK = 80  # Larger chunks = fewer cuts
    
    for sent in sentence_list:
        sent_words = len(sent.split())
        if current_word_count + sent_words > MAX_WORDS_PER_CHUNK and current_chunk:
            chunks.append(" ".join(current_chunk))
            current_chunk = [sent]
            current_word_count = sent_words
        else:
            current_chunk.append(sent)
            current_word_count += sent_words
            
    if current_chunk:
        chunks.append(" ".join(current_chunk))
    
    # Ensure no chunk is too small (merge tiny trailing chunks)
    merged_chunks = []
    for chunk in chunks:
        if merged_chunks and len(chunk.split()) < 15:
            merged_chunks[-1] += " " + chunk
        else:
            merged_chunks.append(chunk)
    
    return merged_chunks

def inject_break_tags(text: str) -> str:
    """
    Returns clean natural text without injecting rigid digital SSML break tags.
    Modern ElevenLabs Multilingual v2 models rely on organic punctuation (commas,
    ellipses '...', and dashes) for human prosody and breath control. Artificial
    0.3s/0.15s tags at every comma create a robotic GPS-navigation effect.
    """
    # Clean up double spaces while leaving organic punctuation intact
    text = re.sub(r'\s+', ' ', text).strip()
    return text

_ORIGINAL_VOICE_SETTINGS_CACHE = {}

def _fetch_original_voice_settings(voice_id, headers):
    """
    Fetches the voice's OWN saved settings from ElevenLabs (as configured on the voice page).
    Returns None if unavailable — in that case the voice_settings field is omitted from the
    TTS request and ElevenLabs applies the voice's stored settings server-side.
    """
    if voice_id in _ORIGINAL_VOICE_SETTINGS_CACHE:
        return _ORIGINAL_VOICE_SETTINGS_CACHE[voice_id]
    settings = None
    try:
        import requests
        resp = requests.get(
            f"https://api.elevenlabs.io/v1/voices/{voice_id}/settings",
            headers={"xi-api-key": headers.get("xi-api-key", "")},
            timeout=15,
        )
        if resp.status_code == 200:
            settings = {k: v for k, v in resp.json().items() if v is not None}
            print(f"[audio_gen] 🎙️ Using ORIGINAL ElevenLabs voice settings for '{voice_id}': {settings}")
        else:
            print(f"[audio_gen] Could not fetch voice settings ({resp.status_code}); ElevenLabs will apply the voice's stored settings.")
    except Exception as e:
        print(f"[audio_gen] Could not fetch voice settings ({e}); ElevenLabs will apply the voice's stored settings.")
    _ORIGINAL_VOICE_SETTINGS_CACHE[voice_id] = settings
    return settings

def _synthesize_single_chunk_elevenlabs(text, voice_id, headers, params, voice_settings=None):
    """Synthesizes a single text chunk via ElevenLabs API with humanized voice parameters matching the cloned voice ID 100%."""
    cleaned_text = preprocess_script_for_tts(text)
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    
    if ELEVENLABS_PRESERVE_ORIGINAL_VOICE:
        # Keep the cloned voice exactly as it is in ElevenLabs — no hardcoded/per-call overrides
        if voice_settings:
            print(f"[audio_gen] Preserve-original mode: ignoring voice_settings override {voice_settings}")
        settings = _fetch_original_voice_settings(voice_id, headers)
    else:
        settings = {
            # High similarity boost (0.92) guarantees the output replicates the target cloned voice ID 100%
            "similarity_boost": ELEVENLABS_SIMILARITY_BOOST,
            # Optimal stability (0.50) gives natural human cadence and vocal consistency without cracks or robotic stiffness
            "stability": ELEVENLABS_STABILITY,
            # Subtle style (0.18) adds conversational enthusiasm without distorting the speaker's acoustic timbre
            "style": ELEVENLABS_STYLE,
            "use_speaker_boost": ELEVENLABS_SPEAKER_BOOST,
            "speed": 1.00
        }
        if voice_settings:
            settings.update(voice_settings)
    
    data = {
        "text": cleaned_text,
        "model_id": ELEVENLABS_MODEL_ID,
    }
    if settings:
        data["voice_settings"] = dict(settings)
    
    # Request highest audio generation fidelity
    req_params = dict(params)
    req_params["optimize_streaming_latency"] = 0
    
    try:
        import requests
        response = requests.post(url, json=data, headers=headers, params=req_params, stream=True)
        if response.status_code == 422 and "speed" in response.text.lower() and "voice_settings" in data:
            # If endpoint doesn't support speed parameter in voice_settings, retry without it
            data["voice_settings"].pop("speed", None)
            response = requests.post(url, json=data, headers=headers, params=req_params, stream=True)
            
        if response.status_code == 200:
            audio_data = b""
            for chunk in response.iter_content(chunk_size=4096):
                if chunk:
                    audio_data += chunk
            return audio_data
        else:
            err_msg = f"ElevenLabs API error: {response.status_code} - {response.text}"
            print(f"   ✗ {err_msg}")
            raise ElevenLabsVoiceError(err_msg)
    except ElevenLabsVoiceError:
        raise
    except Exception as e:
        err_msg = f"ElevenLabs chunk synthesis failed: {e}"
        print(f"   ✗ {err_msg}")
        raise ElevenLabsVoiceError(err_msg) from e
def _concat_mp3_chunks(mp3_chunks, crossfade_ms=150):
    """Concatenates MP3 chunks with crossfades (not silence) for seamless flow."""
    from pydub import AudioSegment
    import io
    
    if not mp3_chunks:
        return AudioSegment.empty()
    
    combined = AudioSegment.from_file(io.BytesIO(mp3_chunks[0]), format="mp3")
    
    for mp3_bytes in mp3_chunks[1:]:
        seg = AudioSegment.from_file(io.BytesIO(mp3_bytes), format="mp3")
        # Crossfade instead of silence gap - eliminates hard cuts
        combined = combined.append(seg, crossfade=crossfade_ms)
    
    return combined
def _generate_elevenlabs(text, output_path, voice_id=None, voice_settings=None):
    print("[audio_gen] Synthesizing with ElevenLabs (Cloned Voice)...")
    if not ELEVENLABS_API_KEY:
        err_msg = "ElevenLabs API Key missing or not configured."
        print(f"   ✗ {err_msg}")
        raise ElevenLabsVoiceError(err_msg)
        
    target_voice_id = voice_id or os.environ.get("ELEVENLABS_VOICE_ID") or ELEVENLABS_VOICE_ID or "8Oo4d9mNNwVwK369qOwl"
    headers = {
        "Content-Type": "application/json",
        "xi-api-key": ELEVENLABS_API_KEY
    }
    # Use mp3_44100_128 format — available on all ElevenLabs tiers (Starter, Creator, Pro)
    params = {
        "output_format": "mp3_44100_128"
    }
    
    words = text.split()
    mp3_chunks = []
    
    # YouTube Shorts are typically 80-140 words.
    # Single-pass generation is MANDATORY to preserve 100% identical voice clone fidelity,
    # natural continuous human breathing, and smooth sentence-to-sentence prosody.
    # Only chunk if script is exceptionally long (> 300 words / long-form videos).
    if len(words) > 300:
        print(f"[audio_gen] Long script detected ({len(words)} words). Using chunked synthesis...")
        chunks = split_text_into_chunks(text)
        print(f"👉 Split script into {len(chunks)} chunks.")
        
        for idx, chunk in enumerate(chunks):
            print(f"[audio_gen] Synthesizing chunk {idx+1}/{len(chunks)}...")
            chunk_mp3 = _synthesize_single_chunk_elevenlabs(chunk, target_voice_id, headers, params, voice_settings=voice_settings)
            if not chunk_mp3:
                raise ElevenLabsVoiceError(f"Failed to synthesize ElevenLabs chunk {idx+1}")
            mp3_chunks.append(chunk_mp3)
    else:
        print(f"[audio_gen] Generating Short audio in a single continuous stream ({len(words)} words) with Voice ID: {target_voice_id} (100% Clone Match)...")
        single_mp3 = _synthesize_single_chunk_elevenlabs(text, target_voice_id, headers, params, voice_settings=voice_settings)
        if not single_mp3:
            raise ElevenLabsVoiceError("Failed to synthesize ElevenLabs audio stream.")
        mp3_chunks.append(single_mp3)
            
    try:
        if len(mp3_chunks) == 1:
            # Single chunk — convert directly from MP3 bytes to WAV
            import io
            from pydub import AudioSegment
            audio_seg = AudioSegment.from_file(io.BytesIO(mp3_chunks[0]), format="mp3")
        else:
            # Multiple chunks — concatenate with crossfades
            audio_seg = _concat_mp3_chunks(mp3_chunks, crossfade_ms=150)
        
        # Normalize to 44100Hz mono WAV for downstream processing
        audio_seg = audio_seg.set_frame_rate(44100).set_channels(1).set_sample_width(2)
        audio_seg.export(output_path, format="wav")
        print(f"[audio_gen] ElevenLabs synthesis complete: {output_path}")
        return output_path
    except ElevenLabsVoiceError:
        raise
    except Exception as e:
        err_msg = f"ElevenLabs output conversion failed: {e}"
        print(f"   ✗ {err_msg}")
        raise ElevenLabsVoiceError(err_msg) from e


def _generate_elevenlabs_standard(text, output_path):
    """Generate audio using ElevenLabs with a standard (non-cloned) multilingual voice."""
    print("[audio_gen] Synthesizing with ElevenLabs (Standard Multilingual Voice)...")
    if not ELEVENLABS_API_KEY:
        print("   ✗ ElevenLabs API Key missing.")
        return None
        
    # Use a standard multilingual voice (not cloned)
    # 21m00Tcm4TlvDq8ikWAM = Rachel (multilingual v2)
    # AZnzlk1XvdvUeBnXmlld = Domi (multilingual v2)
    # EXAVITQu4vr4xnSDxMaL = Bella (multilingual v2)
    voice_id = "21m00Tcm4TlvDq8ikWAM"  # Rachel - standard multilingual voice
    headers = {
        "Content-Type": "application/json",
        "xi-api-key": ELEVENLABS_API_KEY
    }
    params = {
        "output_format": "mp3_44100_128"
    }
    
    words = text.split()
    mp3_chunks = []
    
    if len(words) > 50:
        print(f"[audio_gen] Long script detected ({len(words)} words). Using chunked synthesis...")
        chunks = split_text_into_chunks(text)
        print(f"👉 Split script into {len(chunks)} chunks.")
        
        for idx, chunk in enumerate(chunks):
            print(f"[audio_gen] Synthesizing chunk {idx+1}/{len(chunks)}...")
            chunk_mp3 = _synthesize_single_chunk_elevenlabs(chunk, voice_id, headers, params)
            if not chunk_mp3:
                print(f"   ✗ Failed to synthesize chunk {idx+1}")
                return None
            mp3_chunks.append(chunk_mp3)
    else:
        print("[audio_gen] Script is short. Synthesizing as a single ElevenLabs chunk...")
        single_mp3 = _synthesize_single_chunk_elevenlabs(text, voice_id, headers, params)
        if not single_mp3:
            return None
        mp3_chunks.append(single_mp3)
            
    try:
        if len(mp3_chunks) == 1:
            import io
            from pydub import AudioSegment
            audio_seg = AudioSegment.from_file(io.BytesIO(mp3_chunks[0]), format="mp3")
        else:
            audio_seg = _concat_mp3_chunks(mp3_chunks, crossfade_ms=150)
        
        audio_seg = audio_seg.set_frame_rate(44100).set_channels(1).set_sample_width(2)
        audio_seg.export(output_path, format="wav")
        print(f"[audio_gen] ElevenLabs (standard voice) synthesis complete: {output_path}")
        return output_path
    except Exception as e:
        print(f"   ✗ ElevenLabs output conversion failed: {e}")
        return None

async def _async_generate_edge_tts(text, output_path):
    import edge_tts
    # Slower rate (+5% instead of +8%) for more natural pacing
    # Added pitch adjustment for warmer vocal tone
    communicate = edge_tts.Communicate(text, "ta-IN-ValluvarNeural", rate="+5%", pitch="+2Hz")
    await communicate.save(output_path)

def _generate_edge_tts(text, output_path):
    print("[audio_gen] Synthesizing with Edge TTS (ta-IN-ValluvarNeural)...")
    temp_mp3 = output_path + ".temp.mp3"
    try:
        # Edge TTS generates MP3. We save it as temp_mp3, then convert it to a WAV format matching the extension
        asyncio.run(_async_generate_edge_tts(text, temp_mp3))
        if os.path.exists(temp_mp3) and os.path.getsize(temp_mp3) > 0:
            from pydub import AudioSegment
            audio = AudioSegment.from_file(temp_mp3)
            # Normalize to 44100Hz mono WAV
            audio = audio.set_frame_rate(44100).set_channels(1).set_sample_width(2)
            audio.export(output_path, format="wav")
            os.remove(temp_mp3)
            return output_path
    except Exception as e:
        print(f"   ✗ Edge TTS failed: {e}")
        if os.path.exists(temp_mp3):
            try:
                os.remove(temp_mp3)
            except:
                pass
    return None

def detect_audio_breaks(audio_path: str) -> list[tuple]:
    """
    Detects only EXCESSIVE dead silence gaps (>2.2s) that indicate TTS artifacts.
    Natural breath pauses and dramatic pauses (300-1800ms) are preserved.
    """
    try:
        import librosa
        y, sr = librosa.load(audio_path, sr=44100, mono=True)
        frame_length = 441
        hop_length = 441
        
        rms = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=hop_length)
        rms_values = rms[0]
        num_frames = len(rms_values)
        
        breaks = []
        in_break = False
        break_start_frame = None
        
        for i in range(num_frames):
            is_silent = rms_values[i] < 0.003  # Slightly more sensitive
            if is_silent:
                if not in_break:
                    in_break = True
                    break_start_frame = i
            else:
                if in_break:
                    duration_ms = (i - break_start_frame) * 10.0
                    # Only flag abnormal dead breaks > 2.2s - preserves dramatic human pauses
                    if duration_ms > 2200.0:
                        start_time = break_start_frame * 10.0
                        end_time = i * 10.0
                        breaks.append((start_time, end_time))
                    in_break = False
                    
        if in_break:
            duration_ms = (num_frames - break_start_frame) * 10.0
            if duration_ms > 2200.0:
                start_time = break_start_frame * 10.0
                end_time = num_frames * 10.0
                breaks.append((start_time, end_time))
                
        return breaks
    except ImportError:
        # Graceful fallback using pydub silence detection
        try:
            from pydub import AudioSegment
            from pydub.silence import detect_silence
            audio = AudioSegment.from_file(audio_path)
            raw_breaks = detect_silence(audio, min_silence_len=2200, silence_thresh=-45)
            return [(float(start), float(end)) for start, end in raw_breaks]
        except Exception as pe:
            print(f"[audio_gen] Silence detection fallback failed: {pe}")
            return []
    except Exception as e:
        print(f"[audio_gen] Failed to detect breaks: {e}")
        return []

def fix_audio_breaks(audio_path: str, breaks: list) -> str:
    """
    Shortens ONLY excessive silences (>2.2s) to a natural 500ms pause with smooth crossfade.
    Preserves natural breathing room in speech.
    """
    if not breaks:
        return audio_path
        
    from pydub import AudioSegment
    try:
        audio = AudioSegment.from_file(audio_path)
    except Exception as e:
        print(f"[audio_gen] Failed to read audio with pydub: {e}")
        return audio_path
        
    # Process from end to start (reverse order) so timestamps remain valid
    for start_ms, end_ms in reversed(breaks):
        start_ms = int(start_ms)
        end_ms = int(end_ms)
        
        left_part = audio[:start_ms]
        right_part = audio[end_ms:]
        
        # Replace long break with natural 500ms room pause with crossfading
        silence_gap = AudioSegment.silent(duration=500, frame_rate=audio.frame_rate)
        silence_gap = silence_gap.set_frame_rate(audio.frame_rate).set_sample_width(audio.sample_width).set_channels(audio.channels)
        
        if len(left_part) > 50 and len(right_part) > 50:
            audio = left_part.append(silence_gap, crossfade=40).append(right_part, crossfade=40)
        else:
            audio = left_part + silence_gap + right_part
        
    audio.export(audio_path, format="wav")
    return audio_path

def apply_mastering_chain(audio_path: str, is_elevenlabs: bool = True, preserve_original: bool = False) -> None:
    """
    Applies the exact professional FFmpeg mastering filter chain for vocal clarity.
    Uses t=h (Hz width type) instead of t=o (octave) because widths of 200, 800, 2000
    are Hz values; using octave (t=o) causes coefficient corruption and silence.
    Also appends aresample=44100 to ensure sample rate is exactly 44100 Hz.
    If is_elevenlabs is True, bypasses denoising (afftdn) and harsh EQ to preserve voice clone characteristics.
    """
    temp_path = audio_path + ".mastered.wav"
    if preserve_original:
        # Keep the original ElevenLabs voice timbre untouched: no high-pass, EQ or compression.
        # Only a loudness level match for Shorts (does not color the voice).
        filter_str = (
            "loudnorm=I=-14:TP=-1.5:LRA=11,"
            "aresample=44100"
        )
    elif is_elevenlabs:
        # ElevenLabs generates pristine studio-quality audio.
        # Warm, natural human broadcast profile (warm chest body, smooth presence, no harsh sibilance)
        filter_str = (
            "highpass=f=75,"  # removes sub-audible room rumble below 75Hz
            "equalizer=f=250:t=h:w=120:g=+1.0,"  # warm chest resonance
            "equalizer=f=3500:t=h:w=1500:g=+1.0,"  # gentle vocal presence without sibilance
            "acompressor=threshold=-18dB:ratio=2.5:attack=10:release=80,"  # transparent musical compression
            "loudnorm=I=-14:TP=-1.5:LRA=7,"  # standard Shorts loudness target
            "aresample=44100"  # keep consistent sample rate
        )
    else:
        filter_str = (
            "highpass=f=80,"  # removes low-frequency rumble below 80Hz
            "lowpass=f=11000,"  # removes harsh air/TTS artifacts above 11kHz (was 12kHz)
            "afftdn=nf=-25,"  # noise floor reduction at -25dB (gentler than current)
            "equalizer=f=200:t=h:w=200:g=-3,"  # cut muddy low-mids
            "equalizer=f=3500:t=h:w=1000:g=+3,"  # boost vocal presence (clarity range 3kHz-5kHz)
            "equalizer=f=8000:t=h:w=2000:g=+1,"  # subtle air/brightness
            "acompressor=threshold=-18dB:ratio=3:attack=5:release=50,"  # subtle dynamics compression
            "loudnorm=I=-14:TP=-1.5:LRA=7,"  # normalize to YouTube Shorts standard (-14 LUFS)
            "aresample=44100"  # ensure sample rate is exactly 44100 Hz
        )
    cmd = [
        "ffmpeg", "-y",
        "-i", audio_path,
        "-af", filter_str,
        "-ar", "44100",
        temp_path
    ]
    try:
        print(f"[audio_gen] Applying FFmpeg mastering chain to {audio_path}...")
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        if os.path.exists(temp_path):
            shutil.copy(temp_path, audio_path)
            os.remove(temp_path)
            print("✨ [audio_gen] FFmpeg mastering chain applied successfully.")
    except Exception as e:
        print(f"[audio_gen] FFmpeg mastering chain failed: {e}")
        if os.path.exists(temp_path):
            os.remove(temp_path)

def upsample_audio_to_44100(audio_path: str) -> None:
    """
    Ensures the audio file is 44100 Hz.
    Uses librosa if available, otherwise pydub.
    """
    try:
        import librosa
        import soundfile as sf
        print(f"🔄 [audio_gen] Upsampling {audio_path} to 44100 Hz using kaiser_best...")
        y, sr = librosa.load(audio_path, sr=None)
        if sr != 44100:
            y_resampled = librosa.resample(y, orig_sr=sr, target_sr=44100, res_type='kaiser_best')
            sf.write(audio_path, y_resampled, 44100)
            print(f"[audio_gen] Upsampled from {sr} Hz to 44100 Hz.")
        else:
            print(f"ℹ️ [audio_gen] Audio is already 44100 Hz.")
    except ImportError:
        try:
            from pydub import AudioSegment
            audio = AudioSegment.from_file(audio_path)
            if audio.frame_rate != 44100:
                audio = audio.set_frame_rate(44100)
                audio.export(audio_path, format="wav")
                print(f"[audio_gen] Resampled to 44100 Hz via pydub.")
            else:
                print(f"ℹ️ [audio_gen] Audio is already 44100 Hz.")
        except Exception as pe:
            print(f"[audio_gen] Resample fallback failed: {pe}")
    except Exception as e:
        print(f"[audio_gen] Upsampling failed: {e}")

# ── F5-TTS Config ─────────────────────────────────────────────────────────────
VJ_REF_WAV = os.path.join(ASSETS_DIR, "vj.wav")
VJ_REF_TEXT = (
    "Welcome you are listening to your channel, we bring you the best insights, ideas and stories. Drafted just for you Stay tuned and let's get started."
)

_f5_instance = None

def _get_f5_model():
    global _f5_instance
    if _f5_instance is None:
        import torch
        from f5_tts.api import F5TTS

        device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
        print(f"Initialising F5-TTS (Local Voice Cloning) on {device}...")
        _f5_instance = F5TTS(device=device)
    return _f5_instance

def unload_f5_model():
    """Explicitly unload F5-TTS model from GPU to free up memory."""
    global _f5_instance
    if _f5_instance is not None:
        import torch
        import gc
        print("🧹 Unloading F5-TTS model and clearing CUDA cache...")
        _f5_instance = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()

def _smart_split_sentences(text, max_chars=120):
    """
    Split text into natural sentence-boundary chunks for F5-TTS.
    Keeps chunks under max_chars to prevent the 12s clipping issue.
    Splits at sentence boundaries (.?!) then at clause boundaries (,;:—) as fallback.
    """
    import re
    # First split into sentences
    parts = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    current = ""
    for part in parts:
        if len(current + " " + part) < max_chars:
            current = (current + " " + part).strip()
        else:
            if current:
                chunks.append(current.strip())
            # If a single sentence is still too long, split at clause boundaries
            if len(part) > max_chars:
                clause_parts = re.split(r'(?<=[,;:\—])\s+', part)
                sub_current = ""
                for cp in clause_parts:
                    if len(sub_current + " " + cp) < max_chars:
                        sub_current = (sub_current + " " + cp).strip()
                    else:
                        if sub_current:
                            chunks.append(sub_current.strip())
                        sub_current = cp
                current = sub_current
            else:
                current = part
    if current:
        chunks.append(current.strip())
    return [c for c in chunks if c]

def _postprocess_voice_audio(wav_path):
    """
    Professional post-processing chain to enhance clarity and presence:
    1. High-pass filter at 120Hz to remove low-end rumble and mud.
    2. Three-Band Presence EQ Crossover Network:
       - Lows (100Hz - 200Hz): warm chest boost (+1.5dB).
       - Mids (200Hz - 3kHz): vocal core.
       - Highs (3kHz - 15kHz): crisp sparkle presence boost (+3.5dB) and high-end air.
    3. Dynamic Range Compression to level out the voice and make it "pop".
    4. Final normalization to -1dB for consistent loudness.
    5. Subtle fade-in/out to prevent clicks.
    """
    try:
        from pydub import AudioSegment
        from pydub.effects import normalize, compress_dynamic_range
        
        audio = AudioSegment.from_wav(wav_path)
        
        # 1. High-pass filter (120Hz) - Removes low-frequency room rumble
        audio = audio.high_pass_filter(120)
        
        # 2. Three-Band Presence EQ Crossover
        lows = audio.low_pass_filter(200).high_pass_filter(100)
        mids = audio.high_pass_filter(200).low_pass_filter(3000)
        highs = audio.high_pass_filter(3000)
        
        # Apply premium boosting gains
        lows = lows + 1.5   # Warmth chest boost
        highs = highs + 3.5 # Sparkle & presence air boost
        
        # Recombine frequency crossover bands
        audio = lows.overlay(mids).overlay(highs)
        
        # 3. Dynamic Compression - Makes the voice sound authoritative and professional
        audio = compress_dynamic_range(audio, threshold=-15.0, ratio=3.0, attack=5.0, release=50.0)
        
        # 4. Final Normalization
        audio = normalize(audio, headroom=1.0)
        
        # 5. Prevent click artifacts
        audio = audio.fade_in(5).fade_out(5)
        
        audio.export(wav_path, format="wav")
        print(f"   [audio_gen] Audio enhanced: 120Hz HPF, 3-band presence EQ, dynamic compression, normalized to -1dB")
    except Exception as e:
        print(f"   ⚠ Audio post-processing skipped: {e}")

def _generate_f5_clone(text, output_path):
    print("F5-TTS → Cloning VJ's Voice (High-Quality Pipeline)...")
    
    wav_path = output_path.replace(".mp3", ".wav")
    
    # Smart sentence-boundary splitting (120 chars max per chunk)
    chunks = _smart_split_sentences(text, max_chars=120)
    print(f"   Split into {len(chunks)} voice segments")
    
    # Generate each segment with F5-TTS
    f5 = _get_f5_model()
    segment_paths = []
    for i, chunk in enumerate(chunks):
        seg_path = wav_path.replace(".wav", f"_seg_{i}.wav")
        f5.infer(
            ref_file=VJ_REF_WAV,
            ref_text=VJ_REF_TEXT,
            gen_text=chunk,
            file_wave=seg_path,
            nfe_step=64,      # Increased from 32 for higher audio fidelity and clarity
            remove_silence=True, # Cleanup of chunk edges
            speed=1.0
        )
        segment_paths.append(seg_path)
        
    # Combine segments with 60ms cross-fade for smooth, natural speech flow
    CROSSFADE_MS = 60
    from pydub import AudioSegment
    combined = AudioSegment.from_wav(segment_paths[0]) if segment_paths else AudioSegment.empty()
    for sp in segment_paths[1:]:
        seg = AudioSegment.from_wav(sp)
        combined = combined.append(seg, crossfade=CROSSFADE_MS)
    
    # Clean up segment files
    for sp in segment_paths:
        try: os.remove(sp)
        except: pass
        
    combined.export(wav_path, format="wav")
    
    # Post-process for professional voice quality
    _postprocess_voice_audio(wav_path)
    
    duration = get_audio_duration(wav_path)
    
    # Word timestamps via stable-ts
    word_timestamps = _apply_stable_ts(wav_path, text)
    if not word_timestamps:
        word_timestamps = _estimate_timestamps(text, duration)
        
    print(f"F5-TTS done: {duration:.2f}s | {len(word_timestamps)} word timestamps")
    return wav_path, duration, word_timestamps

def speed_up_audio(audio_path, factor):
    if factor == 1.0:
        return audio_path
    temp_path = audio_path + ".sped.wav"
    cmd = [
        "ffmpeg", "-y",
        "-i", audio_path,
        "-filter:a", f"atempo={factor}",
        temp_path
    ]
    try:
        print(f"[audio_gen] Speeding up audio by {factor}x...")
        import subprocess
        import shutil
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        if os.path.exists(temp_path):
            shutil.copy(temp_path, audio_path)
            os.remove(temp_path)
            print("[audio_gen] Audio speedup applied successfully.")
    except Exception as e:
        print(f"[audio_gen] Audio speedup failed: {e}")
        if os.path.exists(temp_path):
            os.remove(temp_path)
    return audio_path

def generate_voiceover(text, voice_id=None, custom_phonetic_map=None, api_key=None, voice_settings=None):
    """
    Generates Tamil/Tanglish voiceover using ElevenLabs (cloned voice) as primary.
    Produces real humanized voice cloning matching the given voice ID 100%.
    FAILS if ElevenLabs voice cloning is not working - no fallback.
    """
    global VOICE_FALLBACK_USED
    configured_voice_id = os.environ.get("ELEVENLABS_VOICE_ID") or ELEVENLABS_VOICE_ID
    if ELEVENLABS_PRESERVE_ORIGINAL_VOICE and configured_voice_id:
        # Lock to the original cloned voice — ignore per-script / per-job voice overrides
        if voice_id and voice_id != configured_voice_id:
            print(f"[audio_gen] Preserve-original mode: ignoring voice_id override '{voice_id}', using original '{configured_voice_id}'")
        target_voice_id = configured_voice_id
    else:
        target_voice_id = voice_id or configured_voice_id
    if custom_phonetic_map:
        for word, phonetic in custom_phonetic_map.items():
            pattern = re.compile(r'\b' + re.escape(word) + r'\b', re.IGNORECASE)
            text = pattern.sub(phonetic, text)
            
    clean_text = preprocess_script_for_tts(text)
    today = datetime.now().strftime("%Y%m%d_%H%M%S")
    wav_path = os.path.join(OUTPUT_DIR, f"audio_{today}.wav")
    
    # Primary: ElevenLabs with cloned voice - REQUIRED, no fallback
    if not ELEVENLABS_API_KEY or not target_voice_id:
        raise ElevenLabsVoiceError(f"[audio_gen] ElevenLabs credentials not configured. Key present: {bool(ELEVENLABS_API_KEY)}, Voice ID: {target_voice_id}")
    
    print(f"[audio_gen] Synthesizing humanized voiceover matching Voice ID '{target_voice_id}' 100%...")
    path = _generate_elevenlabs(clean_text, wav_path, voice_id=target_voice_id, voice_settings=voice_settings)
    if not path or not os.path.exists(path):
        raise ElevenLabsVoiceError(f"[audio_gen] ElevenLabs (cloned voice) synthesis failed for voice ID '{target_voice_id}'. Pipeline requires working ElevenLabs voice cloning - no fallback allowed.")
    
    VOICE_FALLBACK_USED = False
        
    # Speed up audio to match the energetic pacing of reference short
    # (skipped in preserve-original mode: atempo alters the natural voice character)
    if VOICE_SPEED != 1.0 and not ELEVENLABS_PRESERVE_ORIGINAL_VOICE:
        path = speed_up_audio(path, VOICE_SPEED)
        
    # ── UNIFIED POST-PROCESSING PIPELINE ──
    
    # Step 1: Upsample if F5 was used
    upsample_audio_to_44100(path)
        
    # Step 2: Run break detection and fixing before mastering
    breaks = detect_audio_breaks(path)
    print(f"[audio_gen] Detected {len(breaks)} audio breaks.")
    if breaks:
        path = fix_audio_breaks(path, breaks)
        print(f"[audio_gen] Fixed {len(breaks)} audio breaks.")

    # Step 2.5: Language-agnostic FFmpeg silencedetect dead-air trim BEFORE timestamp alignment
    # Eliminates sluggish >=0.45s pauses while preserving natural ~0.14s breaths and keeping subtitles synced.
    path = trim_dead_air_ffmpeg(path, noise_db=-38, min_silence_sec=0.45)
        
    # Step 3: Run stable-ts to get real word timestamps (or estimate)
    dur = get_audio_duration(path)
    word_timestamps = _apply_stable_ts(path, clean_text)
    if not word_timestamps:
        word_timestamps = _estimate_timestamps(clean_text, dur)
        
    # Step 4: Apply professional FFmpeg mastering chain
    apply_mastering_chain(path, is_elevenlabs=True, preserve_original=ELEVENLABS_PRESERVE_ORIGINAL_VOICE)
    
    # Step 5: Trim audio silence and optimize gaps
    dur, word_timestamps = trim_audio_silence(path, word_timestamps)
    dur, word_timestamps = optimize_audio_gaps(path, word_timestamps)
    
    print(f"[audio_gen] Audio generation and processing complete. Path: {path}, Duration: {dur:.2f}s")
    return path, dur, word_timestamps

def trim_dead_air_ffmpeg(audio_path: str, noise_db: int = -38, min_silence_sec: float = 0.45) -> str:
    """
    Language-agnostic dead-air detector & trimmer using FFmpeg silencedetect + silenceremove.
    Detects internal/edge pauses >= min_silence_sec (below noise_db) and tightens them
    for punchy YouTube Shorts pacing. Includes a safety guard so it never over-trims.
    """
    import subprocess
    if not audio_path or not os.path.exists(audio_path):
        return audio_path
    try:
        orig_dur = get_audio_duration(audio_path)
        if orig_dur <= 1.0:
            return audio_path

        # 1. Detect dead-air spans with FFmpeg silencedetect
        detect_cmd = [
            "ffmpeg", "-hide_banner", "-nostats", "-i", audio_path,
            "-af", f"silencedetect=noise={noise_db}dB:d={min_silence_sec}",
            "-f", "null", "-",
        ]
        det = subprocess.run(detect_cmd, capture_output=True, text=True, timeout=30)
        silences = re.findall(r"silence_duration:\s*([\d\.]+)", det.stderr or "")
        if not silences:
            return audio_path

        total_dead = sum(float(s) for s in silences)
        if total_dead < 0.25:
            return audio_path

        # 2. Trim dead-air spans while keeping short natural breath pauses (~0.14s)
        base, ext = os.path.splitext(audio_path)
        trimmed_path = f"{base}_deadair{ext or '.wav'}"
        af = (
            f"silenceremove="
            f"start_periods=1:start_duration=0.05:start_silence=0.08:start_threshold={noise_db}dB:"
            f"stop_periods=-1:stop_duration={min_silence_sec}:stop_silence=0.14:stop_threshold={noise_db}dB:"
            f"detection=peak"
        )
        trim_cmd = [
            "ffmpeg", "-y", "-v", "error", "-i", audio_path,
            "-af", af, trimmed_path,
        ]
        res = subprocess.run(trim_cmd, capture_output=True, text=True, timeout=30)
        if res.returncode == 0 and os.path.exists(trimmed_path) and os.path.getsize(trimmed_path) > 1024:
            new_dur = get_audio_duration(trimmed_path)
            # Safety guard: reject if silenceremove accidentally ate >40% of the track
            if new_dur >= orig_dur * 0.60 and new_dur < orig_dur:
                os.replace(trimmed_path, audio_path)
                print(
                    f"✂️ [audio_gen] FFmpeg dead-air trim: removed {orig_dur - new_dur:.2f}s across "
                    f"{len(silences)} silent span(s) ({orig_dur:.2f}s → {new_dur:.2f}s)."
                )
            else:
                if os.path.exists(trimmed_path):
                    os.remove(trimmed_path)
    except Exception as e:
        print(f"⚠️ [audio_gen] FFmpeg dead-air trim skipped: {e}")
    return audio_path


def measure_loudness_and_peaks(audio_path: str) -> tuple[float, float, int]:
    """
    Measures the Integrated Loudness (LUFS), True Peak (TP), and Sample Rate of the audio.
    Returns (lufs, true_peak, sample_rate).
    """
    import soundfile as sf
    sample_rate = 0
    try:
        info = sf.info(audio_path)
        sample_rate = info.samplerate
    except Exception:
        pass
        
    cmd = [
        "ffmpeg", "-i", audio_path,
        "-filter_complex", "ebur128=peak=true",
        "-f", "null", "-"
    ]
    
    lufs = -99.9
    true_peak = -99.9
    
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        stderr = res.stderr
        
        # Split by Summary to get final summary block and avoid matching frame-by-frame stats (e.g. matching initial frame's -70 LUFS)
        if "Summary:" in stderr:
            summary_part = stderr.split("Summary:")[-1]
        else:
            summary_part = stderr
            
        # Parse Integrated loudness (I:)
        i_match = re.search(r'I:\s+([-\d.]+)\s+LUFS', summary_part)
        if i_match:
            lufs = float(i_match.group(1))
            
        # Parse True peak (Peak:)
        tp_match = re.search(r'Peak:\s+([-\d.]+)\s+dBFS', summary_part)
        if tp_match:
            true_peak = float(tp_match.group(1))
            
    except Exception as e:
        print(f"⚠️ Failed to measure audio metrics with FFmpeg: {e}")
        
    return lufs, true_peak, sample_rate

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Audio Generation Module")
    parser.add_argument("--test-audio", action="store_true", help="Run audio mastering dry-run test")
    args = parser.parse_args()
    
    if args.test_audio:
        print("Starting Dry-Run Audio Quality & Mastering Test...")
        test_text = "Vanakkam, ithellam theriyuma? Simple Tips by VJ."
        test_wav = os.path.join(OUTPUT_DIR, "test_output.wav")
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        
        clean_text = preprocess_script_for_tts(test_text)
        path = _generate_elevenlabs(clean_text, test_wav)
        if not path or not os.path.exists(path):
            print("Test failed: ElevenLabs voice cloning failed to produce audio.")
            sys.exit(1)
            
        # 2. Run break detection
        breaks = detect_audio_breaks(path)
        print(f"[Test] Detected breaks count: {len(breaks)}")
        for idx, (start, end) in enumerate(breaks, 1):
            print(f"   Break {idx}: {start:.1f}ms to {end:.1f}ms (duration: {end - start:.1f}ms)")
            
        # Fix breaks if any
        if breaks:
            path = fix_audio_breaks(path, breaks)
            
        # 3. Run mastering chain
        apply_mastering_chain(path, preserve_original=ELEVENLABS_PRESERVE_ORIGINAL_VOICE)
        
        # 4. Measure and print results
        lufs, tp, sr = measure_loudness_and_peaks(path)
        duration = get_audio_duration(path)
        
        print("--- DRY-RUN AUDIO METRICS ---")
        print(f"Output File: {path}")
        print(f"Duration: {duration:.3f}s")
        print(f"LUFS Level: {lufs} LUFS (Target: -14 LUFS)")
        print(f"True Peak: {tp} dBFS (Target: < -1.0 dBFS)")
        print(f"Sample Rate: {sr} Hz (Target: 44100 Hz)")
        print("---------------------------------\n")
        
        if lufs == -99.9 or tp == -99.9:
            print("Metrics extraction incomplete. Make sure FFmpeg is installed and accessible.")
        else:
            print("Dry-run test completed.")

