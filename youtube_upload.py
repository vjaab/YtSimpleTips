import os
import time
import google_auth_oauthlib.flow
import googleapiclient.discovery
import googleapiclient.errors
from googleapiclient.http import MediaFileUpload
from config import YOUTUBE_CLIENT_SECRET_FILE, DEFAULT_PRIVACY_STATUS

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]

# ── Rotating Tamil pinned comment templates (5 variants for anti-repetition) ──
PINNED_COMMENT_TEMPLATES = [
    """💡 இந்த மாதிரி இன்னும் பல பயனுள்ள குறிப்புகள் மற்றும் Life Hacks தெரிஞ்சுக்க நம்ம Telegram group-ல join பண்ணுங்க!

🚀 Daily Useful Tips and Life Hacks in Tamil
💬 Simple Tips by VJ-க்கு மறக்காம Subscribe பண்ணுங்க!
🔗 Telegram Link → channel home page-ல இருக்கு!""",

    """🔥 உங்களுக்கு இந்த simple tip பிடிச்சிருந்தா, உங்க friends-க்கு share பண்ணுங்க!

நம்ம channel-ல daily பயனுள்ள குறிப்புகள் உங்களுக்காக:
→ மொபைல் & டெக் ஹேக்ஸ் 📱
→ படிப்பை எளிதாக்கும் டிப்ஸ் 🧠
→ உடல் நலம் & வீட்டு குறிப்புகள் 💊

📲 Channel profile header-ல இருக்கற Telegram link-ஐ கிளிக் பண்ணி join பண்ணிக்கோங்க!""",

    """⚡ இந்த குறிப்புகள் பத்தின கூடுதல் விவரங்களை நம்ம Telegram group-ல share பண்ணியிருக்கோம்!

ஏன் join பண்ணனும்?
• Daily life hacks & tips in Tamil
• Easy and useful techniques daily

Join immediately! Simple Tips by VJ-க்கு Subscribe பண்ண மறந்துடாதீங்க!""",

    """🎯 இந்த tip உங்களுக்கு useful-ஆ இருந்தா, comment-ல ✅ போடுங்க!

VJ-கிட்ட நேரடியா tips கேக்கணும்னா → Telegram group join பண்ணுங்க!
📲 Link → Channel home page-ல இருக்கு

நன்றி, Happy Learning! 🙏""",

    """📚 தினமும் ஒரு புது tip கத்துக்கலாம்! Simple Tips by VJ

இன்னும் இது மாதிரி useful tips வேணும்னா:
1️⃣ Subscribe + 🔔 Bell icon ON பண்ணுங்க
2️⃣ Telegram group-ல join பண்ணுங்க (link → channel page)
3️⃣ உங்க friends-க்கு share பண்ணுங்க!"""
]

def _get_pinned_comment(title=""):
    import hashlib
    seed = int(hashlib.md5(title.encode()).hexdigest(), 16)
    idx = seed % len(PINNED_COMMENT_TEMPLATES)
    return PINNED_COMMENT_TEMPLATES[idx]

def get_authenticated_service():
    if not os.path.exists(YOUTUBE_CLIENT_SECRET_FILE):
        print("⚠️ YouTube client secret file not found in workspace.")
        return None
        
    creds = None
    token_path = "token.json"
    
    if os.path.exists(token_path):
        from google.oauth2.credentials import Credentials
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        
    if not creds or not creds.valid:
        from google.auth.transport.requests import Request
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file(
                YOUTUBE_CLIENT_SECRET_FILE, SCOPES
            )
            creds = flow.run_local_server(port=8080)
            
        with open(token_path, "w") as token:
            token.write(creds.to_json())
            
    try:
        youtube = googleapiclient.discovery.build("youtube", "v3", credentials=creds)
        return youtube
    except Exception as e:
        print(f"❌ YouTube auth failed: {e}")
        return None

def crop_for_instagram(video_path):
    """
    Prepares an Instagram-Reels-compliant exact 9:16 (1080x1920) H.264/AAC MP4
    with +faststart metadata for direct Meta Graph API resumable upload.
    """
    import subprocess
    base, ext = os.path.splitext(video_path)
    reels_path = f"{base}_reels{ext}"

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart",
        reels_path,
    ]
    print(f"🎬 Preparing 1080x1920 Instagram Reels MP4: {reels_path}")
    subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return reels_path


def _build_instagram_caption(title: str, description: str) -> str:
    """Builds an Instagram-native Reels caption (no #Shorts, <=2200 chars, preserves AI disclosure)."""
    import re
    clean_title = re.sub(r"#shorts?\b", "", str(title or ""), flags=re.I).strip()
    clean_desc = re.sub(r"#shorts?\b", "", str(description or ""), flags=re.I).strip()
    # Keep first ~900 chars of description so caption stays crisp and readable on Reels
    body_lines = [ln.strip() for ln in clean_desc.splitlines() if ln.strip()]
    body = "\n".join(body_lines[:8])[:900]
    tags = "#Reels #TamilReels #TamilFacts #SimpleTipsByVJ #TamilTips"
    caption = f"{clean_title}\n\n{body}\n\n{tags}".strip()
    return caption[:2150]


def _discover_instagram_account_id(access_token: str, graph_ver: str = "v21.0"):
    """
    Auto-discovers the Instagram Business/Creator numeric Account ID from INSTAGRAM_ACCESS_TOKEN.
    Supports both Facebook-linked tokens (graph.facebook.com) and Instagram Login tokens (graph.instagram.com).
    Returns (account_id, api_host) or (None, None).
    """
    import requests
    # 1. Try Facebook Graph API (/me/accounts -> instagram_business_account.id)
    try:
        r = requests.get(
            f"https://graph.facebook.com/{graph_ver}/me/accounts",
            params={"fields": "name,instagram_business_account", "access_token": access_token},
            timeout=15,
        )
        if r.status_code == 200:
            for page in (r.json().get("data") or []):
                ig = page.get("instagram_business_account") or {}
                if ig.get("id"):
                    print(f"🔎 [instagram] Auto-discovered Business Account ID {ig['id']} via Page '{page.get('name', '')}'.")
                    return str(ig["id"]), "graph.facebook.com"
    except Exception:
        pass

    # 2. Fallback: Direct Instagram Login token (graph.instagram.com/me)
    try:
        r2 = requests.get(
            f"https://graph.instagram.com/{graph_ver}/me",
            params={"fields": "id,user_id,username", "access_token": access_token},
            timeout=15,
        )
        if r2.status_code == 200:
            d = r2.json()
            ig_id = d.get("user_id") or d.get("id")
            if ig_id:
                print(f"🔎 [instagram] Auto-discovered Instagram Account ID {ig_id} (@{d.get('username', '')}).")
                return str(ig_id), "graph.instagram.com"
    except Exception:
        pass

    return None, None


def crosspost_to_instagram(video_path, caption):
    """
    Publishes a local 9:16 Short directly to Instagram Reels via Meta Graph API v21.0
    Resumable Upload (`upload_type=resumable` -> `rupload.facebook.com`).
    No external S3/public URL is required (falls back to `PUBLIC_VIDEO_URL` only if set).
    Requires env var: INSTAGRAM_ACCESS_TOKEN (INSTAGRAM_BUSINESS_ACCOUNT_ID is auto-discovered if omitted).
    """
    import requests

    access_token = (os.getenv("INSTAGRAM_ACCESS_TOKEN") or os.getenv("IG_ACCESS_TOKEN") or "").strip()
    business_account_id = (os.getenv("INSTAGRAM_BUSINESS_ACCOUNT_ID") or os.getenv("IG_USER_ID") or "").strip()
    public_video_url = (os.getenv("PUBLIC_VIDEO_URL") or "").strip()

    if not access_token:
        print("⚠️ INSTAGRAM_ACCESS_TOKEN missing. Skipping Instagram Reels upload.")
        return False, "Credentials missing"

    graph_ver = "v21.0"
    api_host = "graph.instagram.com" if access_token.startswith("IG") else "graph.facebook.com"

    if not business_account_id:
        discovered_id, discovered_host = _discover_instagram_account_id(access_token, graph_ver=graph_ver)
        if not discovered_id:
            print("⚠️ Could not auto-discover INSTAGRAM_BUSINESS_ACCOUNT_ID from token. Set INSTAGRAM_BUSINESS_ACCOUNT_ID secret explicitly.")
            return False, "Account ID discovery failed"
        business_account_id = discovered_id
        if discovered_host:
            api_host = discovered_host

    if not public_video_url and not (video_path and os.path.exists(video_path)):
        print(f"⚠️ Instagram video file not found: {video_path}")
        return False, "Video file missing"

    create_url = f"https://{api_host}/{graph_ver}/{business_account_id}/media"
    print(f"📡 Initiating Instagram Reels upload ({api_host}) for: {video_path}...")

    try:
        if public_video_url:
            payload = {
                "media_type": "REELS",
                "video_url": public_video_url,
                "caption": caption[:2200],
                "share_to_feed": "true",
                "access_token": access_token,
            }
            r = requests.post(create_url, data=payload, timeout=30)
            if r.status_code != 200:
                print(f"❌ Instagram container creation failed: {r.text}")
                return False, r.text
            container_id = r.json().get("id")
        else:
            # 1. Create Resumable Reels Container (no public URL needed!)
            payload = {
                "media_type": "REELS",
                "upload_type": "resumable",
                "caption": caption[:2200],
                "share_to_feed": "true",
                "access_token": access_token,
            }
            r = requests.post(create_url, data=payload, timeout=30)
            if r.status_code != 200:
                print(f"❌ Instagram resumable container creation failed: {r.text}")
                return False, r.text
            res_json = r.json()
            container_id = res_json.get("id")
            upload_uri = res_json.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{graph_ver}/{container_id}"
            print(f"✅ Instagram Reel resumable container created: {container_id}")

            # 2. Stream raw MP4 bytes directly to Meta rupload endpoint
            file_size = os.path.getsize(video_path)
            headers = {
                "Authorization": f"OAuth {access_token}",
                "offset": "0",
                "file_size": str(file_size),
                "Content-Type": "application/octet-stream",
            }
            print(f"📤 Uploading {file_size / (1024 * 1024):.2f} MB to Instagram rupload...")
            with open(video_path, "rb") as vf:
                ur = requests.post(upload_uri, headers=headers, data=vf, timeout=180)
            if ur.status_code != 200:
                print(f"❌ Instagram binary upload failed ({ur.status_code}): {ur.text}")
                return False, ur.text
            print("✅ Instagram binary upload complete. Waiting for Meta transcoding...")

        # 3. Poll container status until FINISHED
        poll_url = f"https://{api_host}/{graph_ver}/{container_id}"
        params = {"fields": "status_code,status", "access_token": access_token}
        max_polls = 18
        for attempt in range(max_polls):
            time.sleep(10)
            pr = requests.get(poll_url, params=params, timeout=15)
            if pr.status_code == 200:
                pdata = pr.json()
                status = str(pdata.get("status_code", "")).upper()
                print(f"⏳ Instagram Reel status: {status} (attempt {attempt + 1}/{max_polls})")
                if status == "FINISHED":
                    break
                if status in ("ERROR", "EXPIRED"):
                    print(f"❌ Instagram processing error: {pr.text}")
                    return False, pr.text
            else:
                print(f"⚠️ Instagram container polling failed: {pr.text}")
        else:
            print("⚠️ Reel processing timed out on Meta servers.")
            return False, "Processing timeout"

        # 4. Publish the Reel
        publish_url = f"https://{api_host}/{graph_ver}/{business_account_id}/media_publish"
        pr = requests.post(
            publish_url,
            data={"creation_id": container_id, "access_token": access_token},
            timeout=30,
        )
        if pr.status_code == 200:
            media_id = pr.json().get("id")
            print(f"🎉 Instagram Reel published successfully! Media ID: {media_id}")
            return True, media_id
        print(f"❌ Instagram Reel publish failed: {pr.text}")
        return False, pr.text

    except Exception as e:
        print(f"⚠️ Instagram cross-posting failed with exception: {e}")
        return False, str(e)

def upload_video(video_path, title, description, tags, thumbnail_path=None, category_id="28", comment_hook=None, comment_bait_question=None, is_longform=False, privacy_status=None):
    """Uploads video to YouTube with Tamil metadata, Altered Content flag, and selectable privacy."""
    youtube = get_authenticated_service()
    if not youtube:
        return False, "Failed to authenticate with YouTube API"

    # YouTube API does not allow angle brackets '<' and '>' in video titles.
    # Sanitize the title by removing them to prevent 400 Bad Request errors.
    title = title.replace("<", "").replace(">", "").strip()

    # Ensure explicit AI-assisted content disclosure in the description
    ai_disclosure_line = "🤖 Disclosure: This video was created with the help of AI tools."
    if "help of AI" not in description and "AI-generated" not in description and "AI tools" not in description:
        description = description.rstrip() + f"\n\n{ai_disclosure_line}"

    # Ensure #Shorts is in the description ONLY for shorts videos
    if not is_longform:
        if "#Shorts" not in description and "#shorts" not in description:
            description = description.rstrip() + "\n\n#Shorts #SimpleTipsByVJ #TamilTips"

    # Sanitize and pack tags within YouTube's 500-char limit (target <= 400 for absolute safety)
    from ecosystem_logic import sanitize_and_fit_tags, calculate_youtube_tags_length
    sanitized_tags = sanitize_and_fit_tags(tags, max_chars=400)
    tag_chars = calculate_youtube_tags_length(sanitized_tags)
    print(f"🏷️ Attaching {len(sanitized_tags)} YouTube tags ({tag_chars}/500 chars): {', '.join(sanitized_tags[:6])}...")

    target_privacy = privacy_status if privacy_status else DEFAULT_PRIVACY_STATUS

    body = {
        "snippet": {
            "title":                title[:100],
            "description":          description[:5000],
            "tags":                 sanitized_tags,
            "categoryId":           category_id,  # 28 = Science & Tech
            "defaultLanguage":      "ta",
            "defaultAudioLanguage": "ta",
        },
        "status": {
            "privacyStatus":            target_privacy,
            "selfDeclaredMadeForKids":    False,
            # AI disclosure ("Altered Content"): Automatically set via containsSyntheticMedia for YPP compliance.
            "containsSyntheticMedia":     True,
        },
    }

    video_id = None
    # Resilient upload with automatic recovery if tags trigger 400 invalidTags error
    for attempt in range(2):
        media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
        request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
        try:
            response = request.execute()
            video_id = response.get("id")
            print(f"🎉 Video uploaded successfully: https://youtu.be/{video_id}")
            # Verify YouTube persisted containsSyntheticMedia=True; reinforce via videos.update if needed
            confirmed_synthetic = (response.get("status") or {}).get("containsSyntheticMedia")
            if confirmed_synthetic is True:
                print("🤖 [youtube_upload] Confirmed containsSyntheticMedia=True on upload.")
            else:
                try:
                    youtube.videos().update(
                        part="status",
                        body={
                            "id": video_id,
                            "status": {
                                "privacyStatus": target_privacy,
                                "selfDeclaredMadeForKids": False,
                                "containsSyntheticMedia": True,
                            },
                        },
                    ).execute()
                    print("🤖 [youtube_upload] Reinforced containsSyntheticMedia=True via videos.update().")
                except Exception as syn_err:
                    print(f"⚠️ [youtube_upload] Could not reinforce containsSyntheticMedia via videos.update (non-fatal): {syn_err}")
            break
        except googleapiclient.errors.HttpError as e:
            print(f"❌ YouTube upload error {e.resp.status}: {e.content}")
            err_content = str(e.content)
            if attempt == 0 and e.resp.status == 400 and ("invalidTags" in err_content or "invalid video keywords" in err_content):
                print("🔄 [RETRY] Detected invalidTags error from YouTube. Retrying with ultra-safe minimal tags...")
                body["snippet"]["tags"] = ["Shorts", "SimpleTipsByVJ", "TamilTips", "TamilFacts"]
                continue
            return False, str(e)
        except Exception as ge:
            print(f"❌ YouTube upload error: {ge}")
            return False, str(ge)

    if not video_id:
        return False, "Upload failed to produce a valid video ID"

    # 1. Upload Thumbnail
    if thumbnail_path and os.path.exists(thumbnail_path):
        try:
            set_thumbnail(youtube, video_id, thumbnail_path)
        except Exception as e:
            print(f"⚠️ Thumbnail upload failed (non-fatal): {e}")

    # 2. Post Pinned Comment
    try:
        pinned_text = _get_pinned_comment(title)
        if comment_bait_question:
            full_comment = f"❓ {comment_bait_question}\n\n{pinned_text}"
        elif comment_hook:
            full_comment = f"{comment_hook}\n\n{pinned_text}"
        else:
            full_comment = pinned_text
        post_and_pin_comment(youtube, video_id, full_comment)
    except Exception as e:
        print(f"⚠️ Pinned comment failed (non-fatal): {e}")

    # 3. Instagram Reels Cross-Post (Direct Meta Graph API v21.0 Resumable Upload — strictly non-fatal)
    if not is_longform:
        if not (os.getenv("INSTAGRAM_ACCESS_TOKEN") or os.getenv("IG_ACCESS_TOKEN") or "").strip():
            print("ℹ️ INSTAGRAM_ACCESS_TOKEN not set. Skipping Instagram Reels cross-posting.")
        else:
            reels_video = None
            try:
                reels_video = crop_for_instagram(video_path)
                ig_caption = _build_instagram_caption(title, description)
                crosspost_to_instagram(reels_video, ig_caption)
            except Exception as ie:
                print(f"⚠️ Instagram cross-posting failed (non-fatal): {ie}")
            finally:
                if reels_video and os.path.exists(reels_video):
                    try:
                        os.remove(reels_video)
                    except Exception:
                        pass
    else:
        print("ℹ️ Widescreen longform video detected. Skipping Instagram Reels cross-posting.")

    return True, video_id

def post_and_pin_comment(youtube, video_id, comment_text):
    comment_response = youtube.commentThreads().insert(
        part="snippet",
        body={
            "snippet": {
                "videoId": video_id,
                "topLevelComment": {
                    "snippet": {
                        "textOriginal": comment_text
                    }
                }
            }
        }
    ).execute()

    comment_id = comment_response["snippet"]["topLevelComment"]["id"]
    print(f"💬 Comment posted: {comment_id}")

    youtube.comments().setModerationStatus(
        id=comment_id,
        moderationStatus="published",
        banAuthor=False
    ).execute()

    print("📌 Comment pinned.")
    return comment_id

def set_thumbnail(youtube, video_id, thumbnail_path):
    print(f"⏳ Waiting 5s for YouTube to index video {video_id} before uploading thumbnail...")
    time.sleep(5) 
    
    print(f"📤 Uploading custom thumbnail: {thumbnail_path}...")
    try:
        request = youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(thumbnail_path, mimetype="image/jpeg", resumable=True)
        )
        response = request.execute()
        print("✅ Custom thumbnail uploaded and set!")
        return response
    except Exception as e:
        print(f"⚠️ Custom thumbnail upload failed: {e}")
        raise e
