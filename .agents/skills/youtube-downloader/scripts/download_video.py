#!/usr/bin/env python3
"""
YouTube 影片下載器。
支援自訂畫質、格式與時間區段的 YouTube 下載腳本。
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path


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


def check_yt_dlp():
    """確認 yt-dlp 是否已安裝，若未安裝則嘗試安裝。"""
    try:
        subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("找不到 yt-dlp，正在安裝...")
        subprocess.run([sys.executable, "-m", "pip", "install", "yt-dlp"], check=True)


def get_video_info(url):
    """在不下載影片的情況下取得影片資訊。"""
    result = subprocess.run(
        ["yt-dlp", "--dump-json", "--no-playlist", url],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout)


def download_video(
    url,
    output_path=None,
    quality="best",
    format_type="mp4",
    audio_only=False,
    start_time=None,
    end_time=None,
):
    """下載 YouTube 影片或指定時間區段。"""
    if output_path is None:
        output_path = Path.cwd() / "outputs"
    else:
        output_path = Path(output_path)
    output_path.mkdir(parents=True, exist_ok=True)

    check_yt_dlp()

    try:
        info = get_video_info(url)
        print(f"標題：{info.get('title', '未知')}")
        duration = info.get("duration") or 0
        print(f"長度：{int(duration) // 60}:{int(duration) % 60:02d}")
        print(f"上傳者：{info.get('uploader', '未知')}\n")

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

        clip_range = None
        if start_seconds is not None or end_seconds is not None:
            resolved_start = start_seconds if start_seconds is not None else 0
            resolved_end = end_seconds if end_seconds is not None else duration_seconds
            clip_range = (format_timestamp(resolved_start), format_timestamp(resolved_end))

        cmd = ["yt-dlp"]

        if audio_only:
            cmd.extend(["-x", "--audio-format", "mp3", "--audio-quality", "0"])
        else:
            if quality == "best":
                format_string = "bestvideo+bestaudio/best"
            elif quality == "worst":
                format_string = "worstvideo+worstaudio/worst"
            else:
                height = quality.replace("p", "")
                format_string = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]"

            cmd.extend(["-f", format_string, "--merge-output-format", format_type])

        if clip_range is not None:
            cmd.extend([
                "--download-sections",
                f"*{clip_range[0]}-{clip_range[1]}",
                "--force-keyframes-at-cuts",
            ])

        cmd.extend([
            "-o",
            str(output_path / "%(title)s.%(ext)s"),
            "--no-playlist",
            url,
        ])

        print(f"下載來源：{url}")
        print(f"畫質：{quality}")
        print(f"格式：{'mp3（僅音訊）' if audio_only else format_type}")
        print(f"輸出目錄：{output_path}")
        if clip_range is not None:
            print(f"擷取區段：{clip_range[0]} -> {clip_range[1]}")
        print()

        subprocess.run(cmd, check=True)
        print("\n✅ 下載完成！")
        return True
    except subprocess.CalledProcessError as exc:
        print(f"\n❌ 下載影片時發生錯誤：{exc}")
        return False
    except ValueError as exc:
        print(f"\n❌ 錯誤：{exc}")
        return False
    except Exception as exc:
        print(f"\n❌ 錯誤：{exc}")
        return False


def main():
    parser = argparse.ArgumentParser(description="下載 YouTube 影片，支援自訂畫質、格式與片段時間")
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
        choices=["best", "1080p", "720p", "480p", "360p", "worst"],
        help="影片畫質（預設：best）",
    )
    parser.add_argument(
        "-f",
        "--format",
        default="mp4",
        choices=["mp4", "webm", "mkv"],
        help="影片格式（預設：mp4）",
    )
    parser.add_argument("-a", "--audio-only", action="store_true", help="只下載音訊並輸出為 MP3")
    parser.add_argument("--start-time", help="片段開始時間，可用秒數、MM:SS 或 HH:MM:SS")
    parser.add_argument("--end-time", help="片段結束時間，可用秒數、MM:SS 或 HH:MM:SS")

    args = parser.parse_args()
    success = download_video(
        url=args.url,
        output_path=args.output,
        quality=args.quality,
        format_type=args.format,
        audio_only=args.audio_only,
        start_time=args.start_time,
        end_time=args.end_time,
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

