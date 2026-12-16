# AGENTS.md: setup guide for AI coding agents

You are helping someone, possibly non-technical, run **Mushakkal**: a local web app that turns Arabic speech into text with full tashkeel. **Check the computer first (step 2), choose the setup from the result, tell the user what you chose and why in one or two sentences, then proceed without waiting**, unless something below says to stop or ask. Explain what you do in plain words, in the user's language. Ask before changing anything outside this folder.

## 1. Get the project

If you are not already inside it:

```bash
git clone https://github.com/Hossamudin/mushakkal
cd mushakkal
```

Without git: download and unzip `https://github.com/Hossamudin/mushakkal/archive/refs/heads/main.zip`. Pick a permanent folder the user can find again, not a temporary one.

## 2. Check the computer and choose the setup

`check_device.py` changes nothing and needs only Python 3.9+ (`python`, `py` or `python3`). If there is none, do step 3 first, then run `uv run --no-project --python 3.12 python check_device.py --json`.

```bash
python check_device.py --json
```

`recommended` holds the decision:

| `setup` | `extra` | Do this |
|---|---|---|
| `native` | `cuda` | Steps 3 to 6. It will use the NVIDIA card: the fastest choice. |
| `native` | `cpu` | Steps 3 to 6. It will run on the processor. Tell the user it is slower: live mode may lag on a weak computer, files and folders always work. |
| `docker` | `cpu` | Go to "Docker instead". |
| `none` | | Stop and explain `problems`. On an Intel Mac, offer to continue after the user installs Docker Desktop. |

The start files make the same cuda/cpu choice by themselves, so never pass it by hand. `why` explains the choice: use it when you tell the user. Then look at the other fields:

| Field | What to do |
|---|---|
| `free_disk_gb` below `needed_disk_gb` | Stop and ask the user to free space. |
| `why` says the NVIDIA driver is too old | Suggest updating it first. It is the user's choice: without it the app still works, on the processor. |
| an `internet` value is `false` | The first install needs these sites. Ask the user to check the connection. |
| `uv: null` | Step 3. |
| `installed` and `models_downloaded` both `true` | Skip to step 5. |

Choose Docker for another reason only if the user asks for it.

## 3. Install uv (only if missing)

Ask the user first. Use the official installer, then open a new shell or call it by its full path (`~/.local/bin/uv`):

- Windows: `powershell -ExecutionPolicy Bypass -c "irm https://astral.sh/uv/install.ps1 | iex"`
- Mac / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`

You do not need to install Python, CUDA or ffmpeg: uv and the packages bring what is needed.

## 4. Install the app

Run in the background or with a long timeout. It downloads about 3 GB with an NVIDIA card, about 0.5 GB without, and retries by itself.

```bash
.\start.bat --install-only        # Windows
bash start.sh --install-only      # Mac / Linux
```

Success is exit code 0 and a file `.venv/installed-cuda.lock` or `.venv/installed-cpu.lock`. If it fails, run it again: finished parts are kept.

## 5. Start and verify

Start the server in the background. It must keep running while the app is used.

```bash
.venv\Scripts\python app\server.py --no-browser      # Windows
.venv/bin/python app/server.py --no-browser          # Mac / Linux
```

The first start downloads the models (1.8 GB). Poll `http://127.0.0.1:8799/api/health` every 10 seconds:

| `phase` | Meaning |
|---|---|
| `starting`, `downloading` (see `percent`), `loading` | Keep waiting. The download can take a long time on a slow connection. |
| `ready` | Working. `device` is `cuda` or `cpu`. |
| `error` | Read `error`, then see Troubleshooting. |

Then check the result with real speech. This downloads a 25-second sample from the model's authors, transcribes it and prints the speed:

```bash
.venv/Scripts/python app/cli.py --test      # Mac / Linux: .venv/bin/python
```

`WORKING` means everything is fine. Below about `1.5x real time`, tell the user that live mode will lag on this computer and that recording or files are the better choice.

## 6. Hand over

Tell the user, in their language:

1. Open **http://localhost:8799**. It must be `localhost` or `127.0.0.1`, or the microphone will not work.
2. Wait for **Ready / جاهز**, press **Start live / ابدأ البث المباشر**, allow the microphone, talk.
3. For a video or an online meeting, choose **Computer sound** or **Both** under "Listen to", then turn on "share audio" in the browser window that opens.
4. Voice notes and videos can be dropped in the second box. A whole folder can run by itself in the third.
5. Everything is kept in the **History** tab: search, folders, rename, time taken.
6. Next time: double-click `start.bat` (Windows), or run `start.sh` / `start.command`. Keep the window open. A server that you started stops when your session ends.

## 7. Optional: connect it to an AI assistant (MCP)

Only if the user wants it. Use absolute paths:

```bash
claude mcp add --scope user mushakkal -- "<folder>/.venv/Scripts/python.exe" "<folder>/app/mcp_server.py"
```

On Mac / Linux the first path is `<folder>/.venv/bin/python`. Other MCP clients: stdio server, same command and argument. The **Connect to AI** tab in the app shows these commands with the real paths. Tools: `transcribe_arabic`, `transcribe_folder`, `folder_status`, `search_transcripts`, `get_transcript`. They appear in new sessions. HTTP and OpenAI-style access: [docs/API.md](docs/API.md).

## Docker instead

Only if the user prefers it: `docker compose up -d`, or with an NVIDIA card `docker compose -f compose.yml -f compose.gpu.yml up -d`. Same address and health check. The MCP tool still needs the normal install (step 4), and it will use the container when that is ready. For a whole folder, put the files in `recordings/` and use the path `/recordings` in the app.

## Rules

- Keep the server on `127.0.0.1`. It has no password. Do not expose it to a network or the internet.
- Never commit `.venv/`, `models/`, `data/` (the user's history), or anybody's recordings and transcripts.
- Do not install system-wide packages. uv is the only tool outside this folder.
- Do not change the model revisions in `app/engine.py` without reading the new `tashkeel3_infer.py`: that file is downloaded and executed.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Install stops while downloading | Run step 4 again. On a very slow connection set `UV_HTTP_TIMEOUT=1200`. |
| Model download fails | Start the server again; it continues. If the Hub limits requests, the user can set their own `HF_TOKEN`. Never ask them to paste it to you. |
| CUDA error, or out of GPU memory | Close other programs that use the card, or set `MUSHAKKAL_DEVICE=cpu` and repeat steps 4 and 5. |
| `device` is `cpu` although there is an NVIDIA card | Run `python check_device.py`: it gives the reason. If the driver is too old, the user can update it, then repeat steps 4 and 5. |
| Address already in use | Add `--port 8800`, and set `MUSHAKKAL_PORT=8800` for the MCP tool. |
| 403 Forbidden | The page was opened with a name other than `localhost` or `127.0.0.1`. |
| "The app was updated" | An old server is still running. Stop it and start again. |

## For changes to the code

- No build step. `app/web/` is plain HTML, CSS and JS. Branding is in `brand.js`, texts in `i18n.js` (both languages need the same keys).
- The version is in three places: `pyproject.toml`, `app/engine.py`, `app/web/app.js`. A test checks that they match.
- After changing dependencies run `uv lock`.
- Tests: `uv run --no-project --python 3.12 --with-requirements tests/requirements.txt pytest -q tests`
- Modes: `locked` (base model writes the letters, Tashkeel adds only diacritics), `direct` (Tashkeel writes everything), `preview` (base model only, used for the grey live text).
