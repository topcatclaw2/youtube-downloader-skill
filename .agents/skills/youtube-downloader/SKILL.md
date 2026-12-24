---
name: youtube-downloader
description: 下載 YouTube 影片或音訊，支援嚴格解析度／FPS、MP4/WebM/MKV、MP3 與原始音訊串流、片段擷取、續傳、下載後媒體驗證與 JSON manifest 輸出。當使用者要求下載、儲存、擷取片段或抓取 YouTube 內容時使用。
---

# YouTube 影片下載器

使用此技能時，一律呼叫本地 `scripts/download_video.py`，不要使用 MCP 進行下載或片段擷取。

## 基本用法

```bash
python scripts/download_video.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

預設下載最佳可用畫質 MP4，輸出到目前工作目錄的 `outputs/`。預設為單支影片模式，不下載播放清單。

## 畫質與 FPS

使用 `-q` 或 `--quality`：

- `best`、`worst`
- `2160p60`、`2160p`
- `1440p60`、`1440p`
- `1080p60`、`1080p`
- `720p60`、`720p`
- `480p`、`360p`

指定 `p60` 時，下載前會要求來源有相同高度且至少 60 FPS 的格式；若沒有符合格式會停止，不會悄悄降級。指定 `p` 時也要求相同高度。

```bash
python scripts/download_video.py "URL" --quality 1080p60 --format mp4
```

先查詢格式而不下載：

```bash
python scripts/download_video.py "URL" --quality 1080p60 --check-only
```

## 格式、音訊與片段

影片容器使用 `-f` 或 `--format` 指定 `mp4`、`webm` 或 `mkv`。僅下載音訊使用 `-a` 或 `--audio-only`，預設輸出最高品質 MP3：

```bash
python scripts/download_video.py "URL" --audio-only
```

若下載的音訊要再做後續處理（例如人聲分離、旋律辨識），使用 `--audio-format best` 保留原始音訊串流，避免先有損轉成 MP3：

```bash
python scripts/download_video.py "URL" --audio-only --audio-format best
```

`--audio-format` 也支援 `m4a`、`opus`、`aac`、`flac`、`wav`、`vorbis`。

需要讓後續流程準確取得下載檔案與影片資訊時，加上 `--manifest`，下載驗證完成後會寫入 JSON（來源網址、影片 ID、標題、上傳者、時長、輸出檔案路徑與大小）；manifest 已存在時會拒絕覆寫：

```bash
python scripts/download_video.py "URL" --audio-only --audio-format best --manifest download_manifest.json
```

片段使用 `--start-time` 與 `--end-time`，支援秒數、`MM:SS` 與 `HH:MM:SS`：

```bash
python scripts/download_video.py "URL" --start-time 00:01:30 --end-time 00:02:45
```

使用 `-o` 或 `--output` 指定輸出目錄。

## 穩定性與環境

腳本會自動選擇可用的 Deno、Node.js、QuickJS 或 Bun 作為 yt-dlp JavaScript runtime；也可用 `--js-runtime` 明確指定。使用 Python 安裝 yt-dlp 時，缺少套件會嘗試安裝 `yt-dlp[default]`，以取得完整 YouTube 支援。

下載使用可恢復的 `.part` 暫存檔、片段並行、HTTP／片段重試、退避等待、不可用片段中止與暫存目錄；完成後會用 `ffprobe` 驗證影像、音訊、容器與要求的解析度／FPS。

預設保留 HTTPS 憑證驗證。只有使用者明確授權時，才可使用：

```bash
python scripts/download_video.py "URL" --insecure
```

`--concurrent-fragments` 預設為 4，可依網路或伺服器限流情況調整；`--retries` 與 `--fragment-retries` 預設為 10。

## 注意事項

- 高解析度影片可能需要大量磁碟空間；中斷後再次執行會嘗試續傳。
- 合併、MP3 轉換、片段擷取與輸出驗證需要可用的 `ffmpeg`／`ffprobe`。
- `--insecure` 會降低 HTTPS 連線安全性，不應作為預設設定。
- 請確認下載內容符合 YouTube 服務條款、著作權規範及所在地法律。

