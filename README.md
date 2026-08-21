# YouTube Downloader Skill

一個可供 Codex 使用的 YouTube 影片下載 Skill。

透過本地 Python 腳本與 `yt-dlp`，支援下載單支 YouTube 影片、指定畫質與格式、僅下載 MP3 音訊，以及擷取影片指定時間區段。

## 功能

- 下載最佳可用畫質或指定畫質
- 支援 MP4、WebM、MKV
- 僅下載音訊並輸出 MP3
- 擷取指定時間區段
- 支援秒數、`MM:SS`、`HH:MM:SS` 時間格式
- 自訂輸出目錄
- 預設不下載播放清單，避免意外大量下載
- 若尚未安裝 `yt-dlp`，腳本會嘗試自動安裝

## 使用需求

- Python 3
- `yt-dlp`
- `ffmpeg`

`yt-dlp` 未安裝時，腳本會嘗試透過目前的 Python 環境自動安裝。影片合併、MP3 音訊轉換與片段擷取需要可用的 `ffmpeg`。

## 快速開始

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \\
  "https://www.youtube.com/watch?v=VIDEO_ID"
```

預設會下載最佳可用畫質，輸出為 MP4，檔案會儲存在目前工作目錄的 `outputs/` 資料夾。

## 使用範例

### 指定畫質

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \\
  "https://www.youtube.com/watch?v=VIDEO_ID" \\
  --quality 720p
```

支援的畫質：

- `best`
- `1080p`
- `720p`
- `480p`
- `360p`
- `worst`

### 指定影片格式

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \\
  "https://www.youtube.com/watch?v=VIDEO_ID" \\
  --format webm
```

支援的格式：

- `mp4`
- `webm`
- `mkv`

### 僅下載 MP3 音訊

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \\
  "https://www.youtube.com/watch?v=VIDEO_ID" \\
  --audio-only
```

### 擷取影片片段

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \\
  "https://www.youtube.com/watch?v=VIDEO_ID" \\
  --start-time 00:01:30 \\
  --end-time 00:02:45
```

時間參數支援：

- 秒數：`90`
- 分鐘與秒數：`01:30`
- 小時、分鐘與秒數：`00:01:30`

只指定開始時間：

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \\
  "https://www.youtube.com/watch?v=VIDEO_ID" \\
  --start-time 90
```

只指定結束時間：

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \\
  "https://www.youtube.com/watch?v=VIDEO_ID" \\
  --end-time 180
```

### 自訂輸出目錄

```bash
python .agents/skills/youtube-downloader/scripts/download_video.py \\
  "https://www.youtube.com/watch?v=VIDEO_ID" \\
  --output "D:\\\\Videos"
```

## 參數說明

| 參數 | 說明 | 預設值 |
|---|---|---|
| `url` | YouTube 影片網址 | 必填 |
| `-o`, `--output` | 輸出目錄 | `outputs/` |
| `-q`, `--quality` | 影片畫質 | `best` |
| `-f`, `--format` | 影片格式 | `mp4` |
| `-a`, `--audio-only` | 僅下載音訊並輸出 MP3 | 關閉 |
| `--start-time` | 片段開始時間 | 無 |
| `--end-time` | 片段結束時間 | 無 |

## 輸出規則

- 輸出目錄不存在時會自動建立。
- 輸出檔名會依 YouTube 影片標題產生。
- 預設使用單支影片模式，不下載播放清單。
- MP3 檔案會使用影片標題作為檔名。
- 指定片段時，開始時間必須早於結束時間，且時間不可超過影片長度。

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

## 注意事項

- 請確認下載內容符合 YouTube 服務條款、著作權規範及所在地法律。
- 高畫質下載可能需要較長時間及較多磁碟空間。
- 影片片段擷取與音訊轉換需要安裝並設定 `ffmpeg`。
- 本工具目前以單支 YouTube 影片為主要使用情境，不處理播放清單批次下載。
