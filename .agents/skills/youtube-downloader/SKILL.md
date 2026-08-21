---
name: youtube-downloader
description: 下載 YouTube 影片，支援自訂畫質、格式與片段起訖時間。當使用者要求下載、儲存、擷取片段或抓取 YouTube 影片時，請使用此技能。支援 best、1080p、720p、480p、360p 等畫質、mp4/webm/mkv 格式、MP3 音訊，以及可選的影片片段起訖時間。
---

# YouTube 影片下載器

下載 YouTube 影片，並控制畫質、格式與時間區段。

執行此技能時，一律直接呼叫本地 Python 腳本，不要使用 MCP 進行下載或片段擷取。

## 使用方式

最簡單的影片下載方式：

```bash
python scripts/download_video.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

預設會以最佳可用畫質下載 MP4。輸出目錄預設為目前工作目錄下的 `outputs/`；執行前會自動建立該目錄。

### 畫質

使用 `-q` 或 `--quality` 指定：

- `best`（預設）
- `1080p`
- `720p`
- `480p`
- `360p`
- `worst`

範例：

```bash
python scripts/download_video.py "URL" -q 720p
```

### 格式

使用 `-f` 或 `--format` 指定影片容器格式：

- `mp4`（預設）
- `webm`
- `mkv`

範例：

```bash
python scripts/download_video.py "URL" -f webm
```

### 僅下載音訊

使用 `-a` 或 `--audio-only` 輸出 MP3：

```bash
python scripts/download_video.py "URL" -a
```

### 擷取時間區段

使用 `--start-time` 與 `--end-time`。支援秒數、`MM:SS` 與 `HH:MM:SS`，例如：

```bash
python scripts/download_video.py "URL" --start-time 00:01:30 --end-time 00:02:45
```

兩個參數可以單獨使用：只有開始時間會下載到結尾，只有結束時間會從開頭下載。

### 自訂輸出目錄

使用 `-o` 或 `--output` 指定目錄：

```bash
python scripts/download_video.py "URL" -o "D:\Videos"
```

## 運作方式

腳本使用 `yt-dlp` 取得影片資訊並執行下載，必要時合併影音串流；時間區段擷取由本地 `yt-dlp`／`ffmpeg` 流程處理。若系統尚未安裝 `yt-dlp`，腳本會嘗試使用目前 Python 執行環境安裝。

## 注意事項

- 預設只下載單支影片，不下載播放清單。
- 輸出檔名依影片標題產生。
- 擷取片段需要可用的 `ffmpeg`。
- 較高畫質可能需要更久下載時間並占用更多磁碟空間。
- 請確認下載內容符合 YouTube 服務條款、著作權與使用者所在地法律。

