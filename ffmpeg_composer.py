"""
ffmpeg_composer.py — Pure-FFmpeg Video Rendering Engine for YouTube Shorts.

Replaces MoviePy's slow Python frame-by-frame loop and fragile FFmpegInfosParser
with direct FFmpeg filtergraphs:
  1. Pure FFmpeg rendering (immune to FFmpeg 7/8 Stream group parser bugs, ~5-10x faster on CI CPUs).
  2. A/B 50/50 mid-scene visual splits (swaps between two Pexels clips inside one narration chunk).
  3. Native FFmpeg `xfade` transitions (`fade`, `diagbr`, `diagtl`).
  4. Optional mascot/avatar clip injection into middle scenes (`assets/avatar/avatars.mp4`).
"""

import os
import random
import shutil
import subprocess
import tempfile
from PIL import Image, ImageDraw

from config import (
    ASSETS_DIR,
    OUTPUT_DIR,
    ENABLE_WATERMARK,
    ENABLE_AI_DISCLOSURE_LABEL,
    ENABLE_AB_SPLIT_VISUALS,
    ENABLE_AVATAR_INJECTION,
    AVATAR_VIDEO_PATH,
    AVATAR_CROP_BOTTOM_PX,
)
from infographic_gen import get_font_for_text

FRAME_W, FRAME_H = 1080, 1920
FPS = 30
XFADE_TRANSITIONS = ["fade", "diagbr", "diagtl"]
DEFAULT_XFADE_DURATION = 0.35


def _run_ffmpeg(cmd, desc="ffmpeg"):
    """Runs an FFmpeg command and raises RuntimeError with stderr tail on failure."""
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        err_tail = (res.stderr or "").strip().splitlines()[-12:]
        raise RuntimeError(f"{desc} failed (exit {res.returncode}):\n" + "\n".join(err_tail))
    return res


def probe_duration(filepath: str) -> float:
    """Returns media duration in seconds using ffprobe (immune to MoviePy parser bugs)."""
    try:
        res = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                filepath,
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode == 0 and res.stdout.strip():
            return float(res.stdout.strip())
    except Exception:
        pass
    return 0.0


def _build_static_overlay_png(out_png: str, accent_color=(0, 212, 255)):
    """
    Renders a single transparent 1080x1920 RGBA overlay PNG once (takes ~15ms):
      - Subtle top & bottom readability gradient
      - Channel watermark ('Simple Tips by VJ')
      - AI disclosure pill ('AI HUMAN-IN-THE-LOOP PRODUCTION')
    """
    img = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Subtle bottom gradient for clean visual framing
    grad_h = 340
    for y in range(grad_h):
        alpha = int(110 * (y / grad_h) ** 1.6)
        draw.line([(0, FRAME_H - grad_h + y), (FRAME_W, FRAME_H - grad_h + y)], fill=(0, 0, 0, alpha))

    # Top subtle gradient behind watermark
    top_h = 260
    for y in range(top_h):
        alpha = int(85 * (1.0 - y / top_h) ** 1.4)
        draw.line([(0, y), (FRAME_W, y)], fill=(0, 0, 0, alpha))

    if ENABLE_WATERMARK:
        header_font = get_font_for_text("Simple Tips by VJ", 38, "bold")
        text_x = 50
        draw.text((text_x + 2, 222), "Simple Tips by VJ", fill=(10, 10, 15, 185), font=header_font)
        draw.text((text_x, 220), "Simple Tips by VJ", fill=(255, 255, 255, 150), font=header_font)

    if ENABLE_AI_DISCLOSURE_LABEL:
        ai_text = "AI HUMAN-IN-THE-LOOP PRODUCTION"
        ai_font = get_font_for_text(ai_text, 22, "bold")
        ai_bbox = ai_font.getbbox(ai_text)
        ai_w = ai_bbox[2] - ai_bbox[0]
        ai_h = ai_bbox[3] - ai_bbox[1]
        padding = 20
        ai_x = FRAME_W - ai_w - padding
        ai_y = FRAME_H - ai_h - padding - 10
        pill_padding = 12
        draw.rounded_rectangle(
            [ai_x - pill_padding, ai_y - pill_padding, ai_x + ai_w + pill_padding, ai_y + ai_h + pill_padding],
            radius=8,
            fill=(0, 0, 0, 150),
        )
        draw.text((ai_x + 1, ai_y + 1), ai_text, fill=(0, 0, 0, 180), font=ai_font)
        draw.text((ai_x, ai_y), ai_text, fill=(255, 255, 255, 179), font=ai_font)

    img.save(out_png, "PNG")
    return out_png


def _build_progress_bar_png(out_png: str, color=(0, 212, 255), height=6):
    """Creates a solid 1080xH accent bar PNG that FFmpeg slides smoothly across the bottom."""
    r, g, b = color
    bar = Image.new("RGBA", (FRAME_W, height), (r, g, b, 235))
    bar.save(out_png, "PNG")
    return out_png


def _render_scene_segment(
    out_path: str,
    seg_dur: float,
    visual_path: str = None,
    visual_path_b: str = None,
    is_avatar: bool = False,
    avatar_path: str = None,
    scene_idx: int = 0,
):
    """
    Renders a single normalized 1080x1920 @ 30fps silent H.264 scene segment using pure FFmpeg.
    Supports:
      - Avatar/mascot injection (with optional bottom watermark crop)
      - A/B 50/50 mid-scene visual split (Video A -> Video B)
      - Single video clip (looped & cropped to 9:16)
      - Still image clip (smooth FFmpeg Ken Burns zoompan)
      - Fallback dark slate color clip
    """
    seg_dur = max(0.5, float(seg_dur))
    norm_vf = (
        f"scale={FRAME_W}:{FRAME_H}:force_original_aspect_ratio=increase,"
        f"crop={FRAME_W}:{FRAME_H},fps={FPS},format=yuv420p,setsar=1"
    )
    enc_flags = [
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", str(FPS), "-an", "-dn",
    ]

    # 1. Avatar / Mascot Mode
    if is_avatar and avatar_path and os.path.exists(avatar_path):
        crop_filter = f"crop=iw:ih-{AVATAR_CROP_BOTTOM_PX}:0:0," if AVATAR_CROP_BOTTOM_PX > 0 else ""
        vf = f"trim=duration={seg_dur:.3f},setpts=PTS-STARTPTS,{crop_filter}{norm_vf}"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-stream_loop", "-1", "-i", avatar_path,
            "-map", "0:v:0", "-vf", vf, "-t", f"{seg_dur:.3f}",
            *enc_flags, out_path,
        ]
        try:
            _run_ffmpeg(cmd, f"scene {scene_idx} (avatar)")
            return out_path
        except Exception as e:
            print(f"⚠️ [ffmpeg_composer] Avatar render failed for scene {scene_idx}: {e}. Falling back to stock visual.")

    has_a = bool(visual_path and os.path.exists(visual_path))
    has_b = bool(
        ENABLE_AB_SPLIT_VISUALS
        and visual_path_b
        and os.path.exists(visual_path_b)
        and visual_path_b != visual_path
        and visual_path_b.lower().endswith(".mp4")
    )

    # 2. A/B 50/50 Split Video Mode
    if has_a and visual_path.lower().endswith(".mp4") and has_b and seg_dur >= 1.2:
        dur_a = seg_dur / 2.0
        dur_b = seg_dur - dur_a
        fc = (
            f"[0:v:0]trim=duration={dur_a:.3f},setpts=PTS-STARTPTS,{norm_vf}[va];"
            f"[1:v:0]trim=duration={dur_b:.3f},setpts=PTS-STARTPTS,{norm_vf}[vb];"
            f"[va][vb]concat=n=2:v=1:a=0[v]"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-stream_loop", "-1", "-i", visual_path,
            "-stream_loop", "-1", "-i", visual_path_b,
            "-filter_complex", fc,
            "-map", "[v]", "-t", f"{seg_dur:.3f}",
            *enc_flags, out_path,
        ]
        try:
            _run_ffmpeg(cmd, f"scene {scene_idx} (A/B split)")
            return out_path
        except Exception as e:
            print(f"⚠️ [ffmpeg_composer] A/B split failed for scene {scene_idx}: {e}. Retrying single clip A.")

    # 3. Single Video Mode
    if has_a and visual_path.lower().endswith(".mp4"):
        vf = f"trim=duration={seg_dur:.3f},setpts=PTS-STARTPTS,{norm_vf}"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-stream_loop", "-1", "-i", visual_path,
            "-map", "0:v:0", "-vf", vf, "-t", f"{seg_dur:.3f}",
            *enc_flags, out_path,
        ]
        try:
            _run_ffmpeg(cmd, f"scene {scene_idx} (video)")
            return out_path
        except Exception as e:
            print(f"⚠️ [ffmpeg_composer] Video render failed for scene {scene_idx} ({os.path.basename(visual_path)}): {e}. Using fallback color.")

    # 4. Image Ken Burns Mode
    if has_a and visual_path.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        total_frames = max(15, int(round(seg_dur * FPS)))
        zoom_in = (scene_idx % 2 == 0)
        if zoom_in:
            z_expr = "min(zoom+0.0012,1.12)"
        else:
            z_expr = "if(eq(on,1),1.12,max(zoom-0.0012,1.0))"
        vf = (
            f"scale=1200:2134:force_original_aspect_ratio=increase,crop=1200:2134,"
            f"zoompan=z='{z_expr}':d={total_frames}:"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={FRAME_W}x{FRAME_H}:fps={FPS},"
            f"format=yuv420p,setsar=1"
        )
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-loop", "1", "-t", f"{seg_dur:.3f}", "-i", visual_path,
            "-vf", vf, "-t", f"{seg_dur:.3f}",
            *enc_flags, out_path,
        ]
        try:
            _run_ffmpeg(cmd, f"scene {scene_idx} (image ken burns)")
            return out_path
        except Exception as e:
            print(f"⚠️ [ffmpeg_composer] Image render failed for scene {scene_idx}: {e}. Using fallback color.")

    # 5. Fallback Solid Color Segment
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"color=c=0x0f121c:s={FRAME_W}x{FRAME_H}:r={FPS}:d={seg_dur:.3f}",
        *enc_flags, out_path,
    ]
    _run_ffmpeg(cmd, f"scene {scene_idx} (fallback color)")
    return out_path


def _pick_avatar_scene_indices(num_scenes: int, avatar_path: str) -> set:
    """
    Selects 1-2 middle scene indices for optional mascot/avatar clip injection.
    Never replaces scene 0 (the hook) or the final scene (the CTA).
    """
    if not ENABLE_AVATAR_INJECTION or not avatar_path or not os.path.exists(avatar_path):
        return set()
    if num_scenes < 4:
        return set()
    middle_candidates = list(range(2, num_scenes - 1))
    if not middle_candidates:
        return set()
    count = 2 if num_scenes >= 10 else 1
    chosen = set()
    for _ in range(count):
        if not middle_candidates:
            break
        pick = random.choice(middle_candidates)
        chosen.add(pick)
        # Keep avatar injections spaced apart by at least 3 scenes
        middle_candidates = [idx for idx in middle_candidates if abs(idx - pick) >= 3]
    return chosen


def compose_short_with_ffmpeg(
    subtitle_chunks: list,
    mastered_audio_path: str,
    audio_duration: float,
    output_path: str,
    palette: dict = None,
    xfade_duration: float = DEFAULT_XFADE_DURATION,
) -> str:
    """
    Full pure-FFmpeg compositor for 9:16 YouTube Shorts:
      - Renders each chunk segment with A/B 50/50 split visuals or avatar injection
      - Chains segments with native FFmpeg `xfade` transitions (`fade`, `diagbr`, `diagtl`)
      - Applies subtle cinematic color grade, watermark, AI disclosure pill, and animated progress bar
      - Muxes with the mastered soundtrack into the final H.264/AAC MP4
    """
    if not subtitle_chunks:
        raise ValueError("compose_short_with_ffmpeg requires at least one subtitle chunk.")

    palette = palette or {}
    accent_color = palette.get("progress_bar") or palette.get("caption_highlight") or (0, 212, 255)

    work_dir = tempfile.mkdtemp(prefix="ffmpeg_short_", dir=OUTPUT_DIR)
    try:
        num_chunks = len(subtitle_chunks)
        avatar_indices = _pick_avatar_scene_indices(num_chunks, AVATAR_VIDEO_PATH)
        if avatar_indices:
            print(f"🤖 [ffmpeg_composer] Avatar injection enabled on scene(s): {sorted(avatar_indices)}")

        # Compute exact duration for each chunk so total timeline covers audio_duration
        chunk_durations = []
        for i, chunk in enumerate(subtitle_chunks):
            c_start = float(chunk.get("start", 0.0))
            if i < num_chunks - 1:
                next_start = float(subtitle_chunks[i + 1].get("start", c_start + float(chunk.get("duration", 2.0))))
                dur = max(0.8, next_start - c_start)
            else:
                dur = max(0.8, float(audio_duration) - c_start)
            chunk_durations.append(dur)

        # Ensure xfade duration is always safely shorter than the shortest chunk
        min_chunk_dur = min(chunk_durations)
        eff_xfade = min(float(xfade_duration), max(0.15, min_chunk_dur * 0.35))

        segment_paths = []
        segment_durations = []
        ab_count = 0

        print(f"🎬 [ffmpeg_composer] Rendering {num_chunks} normalized 1080x1920 segments (xfade={eff_xfade:.2f}s)...")
        for i, chunk in enumerate(subtitle_chunks):
            # Pad every scene except the last by eff_xfade so xfade overlaps cleanly without shrinking total length
            pad = eff_xfade if i < num_chunks - 1 else 0.15
            seg_dur = chunk_durations[i] + pad
            vpath = chunk.get("visual_path")
            vpath_b = chunk.get("visual_path_b")
            is_avatar = i in avatar_indices

            if (
                not is_avatar
                and ENABLE_AB_SPLIT_VISUALS
                and vpath
                and vpath_b
                and vpath != vpath_b
                and os.path.exists(vpath)
                and os.path.exists(vpath_b)
            ):
                ab_count += 1

            seg_out = os.path.join(work_dir, f"seg_{i:03d}.mp4")
            _render_scene_segment(
                out_path=seg_out,
                seg_dur=seg_dur,
                visual_path=vpath,
                visual_path_b=vpath_b,
                is_avatar=is_avatar,
                avatar_path=AVATAR_VIDEO_PATH,
                scene_idx=i,
            )
            actual_dur = probe_duration(seg_out) or seg_dur
            segment_paths.append(seg_out)
            segment_durations.append(actual_dur)

        print(
            f"✅ [ffmpeg_composer] Rendered {len(segment_paths)} segments "
            f"(A/B 50/50 splits: {ab_count}, avatar scenes: {len(avatar_indices)})."
        )

        # Build static overlay PNG & animated progress bar PNG
        overlay_png = _build_static_overlay_png(os.path.join(work_dir, "overlay.png"), accent_color=accent_color)
        bar_png = _build_progress_bar_png(os.path.join(work_dir, "progress_bar.png"), color=accent_color, height=6)

        # Build FFmpeg filter_complex: xfade chain -> color grade -> static overlay -> animated progress bar
        cmd = ["ffmpeg", "-y", "-v", "error"]
        for sp in segment_paths:
            cmd.extend(["-i", sp])
        ov_idx = len(segment_paths)
        bar_idx = ov_idx + 1
        aud_idx = bar_idx + 1
        cmd.extend(["-loop", "1", "-i", overlay_png])
        cmd.extend(["-loop", "1", "-i", bar_png])
        cmd.extend(["-i", mastered_audio_path])

        filter_parts = []
        if len(segment_paths) == 1:
            last_label = "[0:v]"
        else:
            prev_label = "[0:v]"
            running_dur = segment_durations[0]
            for i in range(1, len(segment_paths)):
                trans = random.choice(XFADE_TRANSITIONS)
                offset = max(0.0, running_dur - eff_xfade)
                out_label = f"[vx{i}]"
                filter_parts.append(
                    f"{prev_label}[{i}:v]xfade=transition={trans}:duration={eff_xfade:.3f}:offset={offset:.3f}{out_label}"
                )
                running_dur = offset + segment_durations[i]
                prev_label = out_label
            last_label = prev_label

        # Color grade + vignette + watermark/AI-disclosure overlay + sliding progress bar
        dur_safe = max(1.0, float(audio_duration))
        filter_parts.append(
            f"{last_label}eq=contrast=1.05:saturation=1.10:brightness=0.01,vignette=PI/6[v_graded]"
        )
        filter_parts.append(
            f"[v_graded][{ov_idx}:v]overlay=0:0:shortest=1[v_ov]"
        )
        filter_parts.append(
            f"[v_ov][{bar_idx}:v]overlay=x='-W+(W*t/{dur_safe:.3f})':y=H-6:shortest=1[v_final]"
        )

        filter_complex = ";".join(filter_parts)
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "[v_final]",
            "-map", f"{aud_idx}:a:0",
            "-t", f"{dur_safe:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p", "-b:v", "8M",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            output_path,
        ])

        print(f"🚀 [ffmpeg_composer] Exporting final video via native FFmpeg xfade graph: {output_path}...")
        _run_ffmpeg(cmd, "final xfade export")
        print(f"🎉 [ffmpeg_composer] Pure-FFmpeg render complete: {output_path}")
        return output_path
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
