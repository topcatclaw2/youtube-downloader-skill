#!/usr/bin/env python3
"""
YouTube 影片下載器。

支援嚴格解析度／幀率、可恢復下載、片段重試與下載後媒體驗證。
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path


QUALITY_OPTIONS = [
    "best",
    "2160p60",
    "2160p",
    "1440p60",
    "1440p",
    "1080p60",
    "1080p",
    "720p60",
    "720p",
    "480p",
    "360p",
    "worst",
]
JS_RUNTIME_OPTIONS = ["auto", "none", "deno", "node", "quickjs", "bun"]
# mp3 stays the default for backward compatibility. "best" keeps the source
# audio stream as-is (no lossy re-encode), which is what downstream analysis
# such as vocal separation should use.
AUDIO_FORMAT_OPTIONS = ["mp3", "best", "m4a", "opus", "aac", "flac", "wav", "vorbis"]
AUDIO_FORMAT_EXTENSIONS = {
    "mp3": "mp3",
    "m4a": "m4a",
    "opus": "opus",
    "aac": "aac",
    "flac": "flac",
    "wav": "wav",
    "vorbis": "ogg",
}
AUDIO_FILE_EXTENSIONS = {"mp3", "m4a", "opus", "aac", "flac", "wav", "ogg", "webm"}
FPS_TOLERANCE = 0.1  # 60p 常以 60000/1001（約 59.94 FPS）封裝


def parse_time_value(value):
    """解析時間字串，支援秒數、MM:SS 與 HH:MM:SS 格式。"""
    if value is None:
        return None

    raw_value = value.strip()
    if not raw_value:
        raise ValueError("時間值不能為空。")

    if ":" not in raw_value:
        seconds = float(raw_value)
        if seconds < 0:
            raise ValueError("時間值不能為負數。")
        return seconds

    parts = raw_value.split(":")
    if len(parts) not in (2, 3):
        raise ValueError("時間值必須是秒數、MM:SS 或 HH:MM:SS 格式。")

    try:
        parts = [float(part) for part in parts]
    except ValueError as exc:
        raise ValueError("時間值必須是秒數、MM:SS 或 HH:MM:SS 格式。") from exc

    if any(part < 0 for part in parts):
        raise ValueError("時間值不能為負數。")

    if len(parts) == 2:
        minutes, seconds = parts
        if not minutes.is_integer():
            raise ValueError("MM:SS 格式中的分鐘必須是整數。")
        if seconds >= 60:
            raise ValueError("MM:SS 格式中的秒數必須小於 60。")
        return minutes * 60 + seconds

    hours, minutes, seconds = parts
    if not hours.is_integer() or not minutes.is_integer():
        raise ValueError("HH:MM:SS 格式中的小時與分鐘必須是整數。")
    if minutes >= 60:
        raise ValueError("HH:MM:SS 格式中的分鐘必須小於 60。")
    if seconds >= 60:
        raise ValueError("HH:MM:SS 格式中的秒數必須小於 60。")
    return hours * 3600 + minutes * 60 + seconds


def format_timestamp(total_seconds):
    """將秒數格式化為相容 yt-dlp 區段下載的時間字串。"""
    total_seconds = float(total_seconds)
    hours = int(total_seconds // 3600)
    minutes = int((total_seconds % 3600) // 60)
    seconds = total_seconds - (hours * 3600) - (minutes * 60)

    if seconds.is_integer():
        return f"{hours:02d}:{minutes:02d}:{int(seconds):02d}"

    return f"{hours:02d}:{minutes:02d}:{seconds:06.3f}"


def parse_quality(quality):
    """回傳 (目標高度, 最低 FPS)，best/worst 回傳 None。"""
    if quality in ("best", "worst"):
        return None

    match = re.fullmatch(r"(\d+)p(60)?", quality)
    if not match:
        raise ValueError(f"不支援的畫質設定：{quality}")

    return int(match.group(1)), 60 if match.group(2) else None


def numeric(value):
    """將 yt-dlp/ffprobe 的數值欄位安全轉成 float。"""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def frame_rate(value):
    """解析 ffprobe 的分數幀率，例如 60000/1001。"""
    if not value or value == "0/0":
        return None
    if "/" in value:
        numerator, denominator = value.split("/", 1)
        denominator_value = numeric(denominator)
        if denominator_value:
            return numeric(numerator) / denominator_value
    return numeric(value)


def check_yt_dlp():
    """確認 yt-dlp 是否已安裝，若未安裝則安裝含 EJS 的預設依賴。"""
    try:
        subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("找不到 yt-dlp，正在安裝 yt-dlp[default]...")
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-U", "yt-dlp[default]"],
            check=True,
        )


def resolve_js_runtime(requested):
    """解析 JS runtime；auto 依序選擇 yt-dlp 支援的可用 runtime。"""
    if requested == "none":
        return None
    if requested != "auto":
        if not shutil.which(requested):
            raise ValueError(f"找不到指定的 JavaScript runtime：{requested}")
        return requested

    for runtime in ("deno", "node", "quickjs", "bun"):
        if shutil.which(runtime):
            return runtime
    return None


def yt_dlp_info_command(url, insecure=False, js_runtime=None):
    cmd = ["yt-dlp", "--dump-single-json", "--no-playlist", "--no-warnings"]
    if insecure:
        cmd.append("--no-check-certificates")
    if js_runtime:
        cmd.extend(["--js-runtimes", js_runtime])
    cmd.append(url)
    return cmd


def get_video_info(url, insecure=False, js_runtime=None):
    """在不下載影片的情況下取得影片資訊。"""
    result = subprocess.run(
        yt_dlp_info_command(url, insecure=insecure, js_runtime=js_runtime),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return json.loads(result.stdout)


def build_format_selector(quality):
    """建立不會從嚴格畫質退回較低畫質的 yt-dlp selector。"""
    if quality == "best":
        return "bestvideo+bestaudio/best"
    if quality == "worst":
        return "worstvideo+worstaudio/worst"

    height, minimum_fps = parse_quality(quality)
    filters = f"height={height}"
    if minimum_fps is not None:
        filters += f"][fps>={minimum_fps}"
    return f"bestvideo[{filters}]+bestaudio/best[{filters}]"


def matching_video_formats(info, quality):
    constraints = parse_quality(quality)
    if constraints is None:
        return []

    height, minimum_fps = constraints
    matches = []
    for fmt in info.get("formats", []):
        if fmt.get("vcodec") in (None, "none"):
            continue
        if fmt.get("height") != height:
            continue
        fps = numeric(fmt.get("fps"))
        if minimum_fps is not None and (fps is None or fps < minimum_fps):
            continue
        matches.append(fmt)
    return matches


def validate_requested_quality(info, quality):
    """在下載前阻止明確畫質需求悄悄退回較低規格。"""
    if quality in ("best", "worst"):
        return

    matches = matching_video_formats(info, quality)
    if not matches:
        height, minimum_fps = parse_quality(quality)
        fps_text = f"、至少 {minimum_fps} FPS" if minimum_fps else ""
        raise ValueError(
            f"來源沒有可用的 {height}p{fps_text} 影片格式；已停止，不會退回較低畫質。"
        )

    has_audio = any(fmt.get("acodec") not in (None, "none") for fmt in info.get("formats", []))
    if not has_audio:
        raise ValueError("來源沒有可用的音訊格式；已停止，避免產生無聲影片。")


def format_summary(info, quality):
    if quality in ("best", "worst"):
        return f"使用 yt-dlp 的 {quality} 選擇器。"

    matches = matching_video_formats(info, quality)
    if not matches:
        return "沒有符合條件的影片格式。"

    matches = sorted(
        matches,
        key=lambda fmt: (
            numeric(fmt.get("fps")) or 0,
            numeric(fmt.get("tbr")) or 0,
            numeric(fmt.get("filesize")) or 0,
        ),
        reverse=True,
    )
    ids = ", ".join(str(fmt.get("format_id")) for fmt in matches[:8])
    best = matches[0]
    return (
        f"符合格式 ID：{ids}\n"
        f"最高候選：{best.get('format_id')}，{best.get('height')}p，"
        f"{numeric(best.get('fps')) or 0:g} FPS，{best.get('ext', '未知')}"
    )


def validate_time_range(info, start_time, end_time):
    duration_seconds = info.get("duration")
    start_seconds = parse_time_value(start_time)
    end_seconds = parse_time_value(end_time)

    if start_seconds is not None and end_seconds is not None and end_seconds <= start_seconds:
        raise ValueError("結束時間必須大於開始時間。")

    if duration_seconds is not None:
        if start_seconds is not None and start_seconds >= duration_seconds:
            raise ValueError("開始時間必須落在影片長度範圍內。")
        if end_seconds is not None and end_seconds > duration_seconds:
            raise ValueError("結束時間不能超過影片長度。")
    elif start_seconds is not None or end_seconds is not None:
        raise ValueError("無法取得影片長度，因此不能下載指定片段。")

    if start_seconds is None and end_seconds is None:
        return None

    resolved_start = start_seconds if start_seconds is not None else 0
    resolved_end = end_seconds if end_seconds is not None else duration_seconds
    return format_timestamp(resolved_start), format_timestamp(resolved_end)


def build_download_command(
    url,
    output_path,
    quality,
    format_type,
    audio_only,
    audio_format,
    clip_range,
    insecure,
    js_runtime,
    concurrent_fragments,
    retries,
    fragment_retries,
):
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--no-overwrites",
        "--continue",
        "--part",
        "--abort-on-unavailable-fragment",
        "--check-formats",
        "--retries",
        str(retries),
        "--fragment-retries",
        str(fragment_retries),
        "--retry-sleep",
        "http:linear=1::2",
        "--retry-sleep",
        "fragment:exp=1:20",
        "--concurrent-fragments",
        str(concurrent_fragments),
        "--windows-filenames",
    ]

    if insecure:
        cmd.append("--no-check-certificates")
    if js_runtime:
        cmd.extend(["--js-runtimes", js_runtime])

    if audio_only:
        cmd.extend(["-x", "--audio-format", audio_format, "--audio-quality", "0"])
    else:
        cmd.extend([
            "-f",
            build_format_selector(quality),
            "--merge-output-format",
            format_type,
        ])

    if clip_range is not None:
        cmd.extend([
            "--download-sections",
            f"*{clip_range[0]}-{clip_range[1]}",
            "--force-keyframes-at-cuts",
        ])

    # 使用相對 output template，才能讓 --paths temp: 將中間檔放在暫存目錄。
    cmd.extend([
        "-P",
        f"home:{output_path}",
        "-P",
        f"temp:{output_path / '.tmp'}",
        "-o",
        "%(title)s [%(id)s].%(ext)s",
        url,
    ])
    return cmd


def find_output_file(output_path, video_id, extension):
    # extension=None means "any audio file" (used for --audio-format best,
    # where yt-dlp keeps the source container and the extension is not known
    # in advance).
    candidates = [
        path
        for path in output_path.iterdir()
        if path.is_file()
        and f"[{video_id}]" in path.name
        and (
            path.suffix.lower().lstrip(".") in AUDIO_FILE_EXTENSIONS
            if extension is None
            else path.suffix.lower() == f".{extension.lower()}"
        )
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime)


def verify_output(path, quality, audio_only):
    """用 ffprobe 驗證輸出可讀取，並檢查嚴格畫質需求。"""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("找不到 ffprobe，無法驗證下載檔案。")

    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "stream=index,codec_type,width,height,avg_frame_rate:format=duration,size,format_name",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]

    if path.stat().st_size <= 0:
        raise ValueError("輸出檔案大小為 0。")

    if audio_only:
        if not audio_streams:
            raise ValueError("輸出檔案沒有音訊串流。")
        return data

    if not video_streams:
        raise ValueError("輸出檔案沒有影像串流。")
    if not audio_streams:
        raise ValueError("輸出檔案沒有音訊串流。")

    constraints = parse_quality(quality)
    if constraints is not None and quality not in ("best", "worst"):
        expected_height, minimum_fps = constraints
        stream = video_streams[0]
        actual_fps = frame_rate(stream.get("avg_frame_rate"))
        if stream.get("height") != expected_height:
            raise ValueError(
                f"輸出解析度驗證失敗：實際為 {stream.get('height')}p，預期 {expected_height}p。"
            )
        if minimum_fps is not None and (
            actual_fps is None or actual_fps + FPS_TOLERANCE < minimum_fps
        ):
            raise ValueError(
                f"輸出 FPS 驗證失敗：實際為 {actual_fps or 0:.3f}，預期至少 {minimum_fps}。"
            )

    return data


def download_video(
    url,
    output_path=None,
    quality="best",
    format_type="mp4",
    audio_only=False,
    audio_format="mp3",
    manifest_path=None,
    start_time=None,
    end_time=None,
    insecure=False,
    check_only=False,
    concurrent_fragments=4,
    retries=10,
    fragment_retries=10,
    js_runtime="auto",
):
    """下載 YouTube 影片或指定時間區段。"""
    try:
        if concurrent_fragments < 1:
            raise ValueError("並行片段數必須至少為 1。")
        if retries < 0 or fragment_retries < 0:
            raise ValueError("重試次數不能為負數。")
        if audio_format not in AUDIO_FORMAT_OPTIONS:
            raise ValueError(f"不支援的音訊格式：{audio_format}")
        if audio_format != "mp3" and not audio_only:
            raise ValueError("--audio-format 只能與 --audio-only 一起使用。")
        if manifest_path is not None and check_only:
            raise ValueError("--manifest 不能與 --check-only 一起使用（未下載就沒有 manifest）。")
        manifest_file = Path(manifest_path).resolve() if manifest_path else None
        if manifest_file is not None and manifest_file.exists():
            raise ValueError(f"拒絕覆寫已存在的 manifest：{manifest_file}")

        check_yt_dlp()
        resolved_runtime = resolve_js_runtime(js_runtime)
        if resolved_runtime is None:
            print("警告：找不到 JavaScript runtime，yt-dlp 可能取得較少格式。")

        info = get_video_info(url, insecure=insecure, js_runtime=resolved_runtime)
        title = info.get("title", "未知")
        duration = info.get("duration") or 0
        print(f"標題：{title}")
        print(f"長度：{int(duration) // 60}:{int(duration) % 60:02d}")
        print(f"上傳者：{info.get('uploader', '未知')}\n")

        if not audio_only:
            validate_requested_quality(info, quality)
            print(format_summary(info, quality))
        clip_range = validate_time_range(info, start_time, end_time)

        if check_only:
            print("\n只檢查格式，未下載檔案。")
            return True

        if output_path is None:
            output_path = Path.cwd() / "outputs"
        else:
            output_path = Path(output_path)
        output_path = output_path.resolve()
        output_path.mkdir(parents=True, exist_ok=True)

        print(f"下載來源：{url}")
        print(f"畫質：{'僅音訊' if audio_only else quality}")
        print(f"格式：{f'{audio_format}（僅音訊）' if audio_only else format_type}")
        print(f"輸出目錄：{output_path}")
        print(f"並行片段：{concurrent_fragments}；一般重試：{retries}；片段重試：{fragment_retries}")
        if insecure:
            print("安全性：已依使用者授權略過 HTTPS 憑證驗證")
        if clip_range is not None:
            print(f"擷取區段：{clip_range[0]} -> {clip_range[1]}")
        print()

        cmd = build_download_command(
            url=url,
            output_path=output_path,
            quality=quality,
            format_type=format_type,
            audio_only=audio_only,
            audio_format=audio_format,
            clip_range=clip_range,
            insecure=insecure,
            js_runtime=resolved_runtime,
            concurrent_fragments=concurrent_fragments,
            retries=retries,
            fragment_retries=fragment_retries,
        )
        subprocess.run(cmd, check=True)

        if audio_only:
            extension = AUDIO_FORMAT_EXTENSIONS.get(audio_format)  # None for "best"
        else:
            extension = format_type
        output_file = find_output_file(output_path, info.get("id"), extension)
        if output_file is None:
            raise RuntimeError("下載完成但找不到預期的輸出檔案。")

        media_info = verify_output(output_file, quality, audio_only)
        duration_text = media_info.get("format", {}).get("duration", "未知")
        print(f"\n✅ 下載完成並驗證：{output_file}")
        print(f"檔案大小：{output_file.stat().st_size} bytes；媒體長度：{duration_text} 秒")
        if manifest_file is not None:
            manifest = {
                "source_url": url,
                "video_id": info.get("id"),
                "title": title,
                "uploader": info.get("uploader"),
                "duration_seconds": info.get("duration"),
                "clip_start": start_time,
                "clip_end": end_time,
                "audio_only": audio_only,
                "audio_format": audio_format if audio_only else None,
                "quality": None if audio_only else quality,
                "format": None if audio_only else format_type,
                "output_file": str(output_file),
                "file_size_bytes": output_file.stat().st_size,
                "media_duration_seconds": numeric(duration_text),
            }
            manifest_file.parent.mkdir(parents=True, exist_ok=True)
            manifest_file.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            print(f"Manifest：{manifest_file}")
        return output_file
    except subprocess.CalledProcessError as exc:
        print(f"\n❌ 下載影片時發生錯誤：{exc}")
        return False
    except (ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"\n❌ 錯誤：{exc}")
        return False
    except Exception as exc:
        print(f"\n❌ 未預期錯誤：{exc}")
        return False


def main():
    parser = argparse.ArgumentParser(description="下載 YouTube 影片，支援嚴格畫質、重試與媒體驗證")
    parser.add_argument("url", help="YouTube 影片網址")
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="輸出目錄（預設：目前工作目錄下的 outputs）",
    )
    parser.add_argument(
        "-q",
        "--quality",
        default="best",
        choices=QUALITY_OPTIONS,
        help="影片畫質；p60 預設要求至少 60 FPS（預設：best）",
    )
    parser.add_argument(
        "-f",
        "--format",
        default="mp4",
        choices=["mp4", "webm", "mkv"],
        help="影片格式（預設：mp4）",
    )
    parser.add_argument("-a", "--audio-only", action="store_true", help="只下載音訊（預設輸出 MP3，可用 --audio-format 更改）")
    parser.add_argument(
        "--audio-format",
        default="mp3",
        choices=AUDIO_FORMAT_OPTIONS,
        help="僅音訊輸出格式；best 保留原始音訊串流不重新編碼，適合後續分離／分析（預設：mp3）",
    )
    parser.add_argument(
        "--manifest",
        default=None,
        help="下載完成後寫入 JSON manifest 的路徑，供後續流程讀取輸出檔案與影片資訊",
    )
    parser.add_argument("--start-time", help="片段開始時間，可用秒數、MM:SS 或 HH:MM:SS")
    parser.add_argument("--end-time", help="片段結束時間，可用秒數、MM:SS 或 HH:MM:SS")
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="略過 HTTPS 憑證驗證；只有在使用者明確授權時使用",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="只查詢並驗證指定格式，不下載檔案",
    )
    parser.add_argument(
        "--concurrent-fragments",
        type=int,
        default=4,
        help="同時下載的 DASH/HLS 片段數（預設：4）",
    )
    parser.add_argument("--retries", type=int, default=10, help="一般網路重試次數（預設：10）")
    parser.add_argument("--fragment-retries", type=int, default=10, help="片段重試次數（預設：10）")
    parser.add_argument(
        "--js-runtime",
        choices=JS_RUNTIME_OPTIONS,
        default="auto",
        help="JavaScript runtime；auto 會自動選擇 deno/node/quickjs/bun（預設：auto）",
    )

    args = parser.parse_args()
    success = download_video(
        url=args.url,
        output_path=args.output,
        quality=args.quality,
        format_type=args.format,
        audio_only=args.audio_only,
        audio_format=args.audio_format,
        manifest_path=args.manifest,
        start_time=args.start_time,
        end_time=args.end_time,
        insecure=args.insecure,
        check_only=args.check_only,
        concurrent_fragments=args.concurrent_fragments,
        retries=args.retries,
        fragment_retries=args.fragment_retries,
        js_runtime=args.js_runtime,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

