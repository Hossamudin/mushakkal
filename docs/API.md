# API and AI tools

Everything here works only on your own computer, while the app is open. Address: `http://127.0.0.1:8799`. There is no key and no limit. The **Connect to AI** tab in the app shows the same commands with your real paths.

## MCP: Claude, Codex, Cursor and others

A local (stdio) server. Command: the Python inside `.venv`. Argument: `app/mcp_server.py`. Both as full paths.

```bash
claude mcp add --scope user mushakkal -- "<folder>/.venv/Scripts/python.exe" "<folder>/app/mcp_server.py"
```

On Mac and Linux the first path is `<folder>/.venv/bin/python`.

| Tool | What it does |
|---|---|
| `transcribe_arabic(path, mode, save)` | One file to text with tashkeel. Works even when the app is closed, only slower to start |
| `transcribe_folder(folder, mode, subfolders, save_files)` | Starts a whole folder in the background |
| `folder_status()` | Progress of that folder |
| `search_transcripts(query, limit)` | Search the history |
| `get_transcript(id)` | The full text of one transcript |

`mode` is `locked` (dialect and normal talk, the default) or `direct` (formal Arabic read aloud).

## Tools that accept an OpenAI address

`POST /v1/audio/transcriptions` has the same shape as OpenAI's transcription API. Set the base URL to `http://127.0.0.1:8799/v1` and any word as the key. Formats: `json`, `text`, `srt`, `verbose_json`.

```bash
curl http://127.0.0.1:8799/v1/audio/transcriptions -F file=@voice.ogg -F response_format=srt
```

## HTTP

In Windows PowerShell write `curl.exe` instead of `curl`.

```bash
# one file, one JSON answer
curl -X POST --data-binary @voice.ogg "http://127.0.0.1:8799/api/transcribe?name=voice.ogg&stream=false"

# a whole folder, then its progress
curl -X POST -H "Content-Type: application/json" -d '{"folder": "/path/to/recordings"}' http://127.0.0.1:8799/api/batch
curl http://127.0.0.1:8799/api/batch
```

| Request | Details |
|---|---|
| `GET /api/health` | `phase`: starting, downloading, loading, ready, error |
| `POST /api/transcribe?name=&mode=&stream=&save=` | Body: the file. With `stream=true` (default) one JSON object per line: `segment`…, then `done` or `error` |
| `POST /api/batch` | JSON: `folder`, `mode`, `subfolders` (true), `save_files` (false) |
| `GET /api/batch`, `POST /api/batch/stop` | Progress, stop |
| `GET /api/library?q=&folder=` | Search. Returns sessions, folders and totals |
| `GET / PATCH / DELETE /api/sessions/{id}` | One transcript. PATCH: `title`, `folder_id`, `segments` |
| `POST /api/folders`, `PATCH / DELETE /api/folders/{id}` | JSON: `name`. Deleting a folder keeps its transcripts |

An answer contains `text` (with tashkeel), `plain` (without), `segments` with `start` and `end` in seconds, `audio_seconds` and `seconds` (time taken).

## From another program in Docker (n8n, Open WebUI…)

Use `http://host.docker.internal:8799` and start Mushakkal with `MUSHAKKAL_ALLOWED_HOSTS=host.docker.internal`. Other host names get 403 on purpose, because the app has no password.

## Settings (environment variables)

| Name | Meaning |
|---|---|
| `MUSHAKKAL_DEVICE` | `cpu` to not use the graphics card |
| `MUSHAKKAL_PORT` | Port, 8799 by default |
| `MUSHAKKAL_DATA` | Where the history is kept, `data/` by default |
| `MUSHAKKAL_MODELS` | Where the models are kept, `models/` by default |
| `MUSHAKKAL_ALLOWED_HOSTS` | Extra host names, separated by commas |
