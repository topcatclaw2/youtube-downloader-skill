# YouTube Downloader Skill

一個可供 Codex 使用的 YouTube 影片下載 Skill，透過本地 Python 腳本與 yt-dlp 下載單支影片或音訊。

## 功能

- 下載最佳畫質或嚴格指定解析度／FPS
- 支援 `2160p60`、`1440p60`、`1080p60`、`720p60` 等高幀率預設
- 支援 MP4、WebM、MKV、最高品質 MP3 與保留原始串流的音訊下載（`--audio-format best`，適合後續人聲分離／分析）
- 可輸出 JSON manifest，記錄影片資訊與下載檔案路徑，供後續流程串接
- 擷取指定時間區段
- 中斷續傳、片段並行、重試與退避等待
- 下載前格式檢查與下載後 `ffprobe` 媒體驗證
- 自動偵測 Deno、Node.js、QuickJS 或 Bun
- 預設單支影片模式，不下載播放清單

## 使用需求

- Python 3.10 或更新版本
- `yt-dlp`；若未安裝，腳本會嘗試安裝 `yt-dlp[default]`
- `ffmpeg` 與 `ffprobe`
- 建議使用支援的 JavaScript runtime，以取得完整 YouTube 格式

## 快速開始

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \
  "https://www.youtube.com/watch?v=VIDEO_ID"
```

預設輸出最佳可用畫質 MP4 至目前工作目錄的 `outputs/`。

## 嚴格高解析度下載

`p` 預設要求相同高度；`p60` 預設要求相同高度且至少 60 FPS。若來源沒有符合格式，腳本會停止，不會靜默退回較低畫質。

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \
  "https://www.youtube.com/watch?v=VIDEO_ID" \
  --quality 1080p60 --format mp4
```

只查詢格式、不下載：

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \
  "https://www.youtube.com/watch?v=VIDEO_ID" \
  --quality 1080p60 --check-only
```

支援的畫質：`best`、`worst`、`2160p60`、`2160p`、`1440p60`、`1440p`、`1080p60`、`1080p`、`720p60`、`720p`、`480p`、`360p`。

## 音訊與片段

僅下載最高品質 MP3：

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \
  "https://www.youtube.com/watch?v=VIDEO_ID" --audio-only
```

保留原始音訊串流（不有損轉檔，適合後續人聲分離或旋律辨識），並輸出 JSON manifest 供後續流程讀取：

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \
  "https://www.youtube.com/watch?v=VIDEO_ID" \
  --audio-only --audio-format best --manifest download_manifest.json
```

`--audio-format` 支援 `mp3`（預設）、`best`、`m4a`、`opus`、`aac`、`flac`、`wav`、`vorbis`。manifest 包含來源網址、影片 ID、標題、上傳者、時長、片段範圍、輸出檔案路徑與大小；manifest 已存在時會拒絕覆寫。

下載片段：

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \
  "https://www.youtube.com/watch?v=VIDEO_ID" \
  --start-time 00:01:30 --end-time 00:02:45
```

時間格式支援秒數、`MM:SS` 與 `HH:MM:SS`。使用 `--output` 可指定輸出目錄。

## 穩定性參數

預設使用 4 個並行片段、一般重試 10 次、片段重試 10 次、`.part` 續傳檔、暫存目錄，以及不可用片段中止。可依網路狀況調整：

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \
  "https://www.youtube.com/watch?v=VIDEO_ID" \
  --quality 2160p60 --concurrent-fragments 2 \
  --retries 15 --fragment-retries 15
```

只有在使用者明確授權且本機憑證鏈無法修復時，才使用 `--insecure` 略過 HTTPS 憑證驗證：

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \
  "https://www.youtube.com/watch?v=VIDEO_ID" --insecure
```

## 專案結構

```text
.
├── README.md
└── .agents/
    └── skills/
        └── youtube-downloader/
            ├── SKILL.md
            └── scripts/
                └── download_video.py
```

請確認下載內容符合 YouTube 服務條款、著作權規範及所在地法律。

