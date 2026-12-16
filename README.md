<div align="center">

<img src="app/web/logo.svg" width="96" alt="Mushakkal logo">

# Mushakkal · مُشَكَّل

**Speak Arabic, get text with full tashkeel. Free, private, on your own computer.**

By **[Hossamudin Hassan](https://hossamudin.com)** · Free for the community · [العربية](README.ar.md)

</div>

![Mushakkal turning live speech into Arabic text with tashkeel](docs/screenshots/app-en.png)

<!-- YOUTUBE VIDEO: replace VIDEO_ID (2 places) and remove the comment marks around the next line.
[![Watch the video](https://img.youtube.com/vi/VIDEO_ID/maxresdefault.jpg)](https://youtu.be/VIDEO_ID)
-->

Mushakkal (مُشَكَّل, "written with tashkeel") turns Arabic speech into text with the diacritics already in place. Talk into your microphone, or drop in a WhatsApp voice note, a lecture or a video. It runs **on your computer**: no account, no cloud, no cost.

## What it can do

| | Feature | What you get |
|---|---|---|
| 🔴 | **Live** | Words appear as you talk. After each short pause they are replaced by the final text with tashkeel |
| 🎬 | **Videos and meetings** | Press **Captions over a video or meeting**, choose the video's tab and turn on “share audio”. The text stays on top of the video. It can also listen to your microphone at the same time |
| 🌐 | **Translation** | Live, into 8 languages, by Chrome's own translator on your device (Chrome on a computer) |
| 📁 | **Files** | WhatsApp and Telegram voice notes, mp3, m4a, wav, mp4 and more. Long recordings included |
| 🌙 | **A whole folder, by itself** | Choose a folder and walk away. It keeps the computer awake, skips what is done, and continues after an interruption |
| 🗂️ | **History** | Everything is saved on your computer. Search, rename, and organize in folders |
| ⏱️ | **Time and savings** | How long each transcript took, and what the same audio would cost in the cloud |
| ✏️ | **Correct and save** | Click any text to fix it. Copy, `.txt`, or `.srt` subtitles, with or without tashkeel |
| 🤖 | **AI tools** | Ready commands for Claude, Codex, Cursor and others (MCP), a simple API, and an OpenAI-style address |

**Captions over a video or meeting, with live translation** (example)

![Arabic captions with English translation on top of a video](docs/screenshots/captions.png)

**A whole folder, by itself**

![Transcribing a folder of recordings](docs/screenshots/folder-en.png)

**History**

![History with folders, search, time taken and savings](docs/screenshots/history-en.png)

**Connect to AI tools**

![Ready commands for Claude and other AI tools](docs/screenshots/connect-en.png)

## Install

**You need** about 5 GB of free disk space (9 GB with an NVIDIA card) and the internet for the first start only.

1. **Download** this project: green **Code** button → **Download ZIP**, then unzip it.
2. **Start it:**
   - **Windows:** double-click **`start.bat`**
   - **Mac (M1 or newer):** open Terminal, type `bash `, drag **`start.command`** into the window, press Enter
   - **Linux:** run `./start.sh`
3. The first start asks to install one free tool ([uv](https://docs.astral.sh/uv/)), then installs everything inside this folder and downloads the models. Your browser opens by itself, and the page shows the progress.

Wait for **Ready**, then press **Start live** and talk. Keep the black window open while you use the app, and close it to stop. Next time, start it the same way: it opens in seconds to a minute and works offline.

> Windows may show "Windows protected your PC" because the file came from the internet. Choose **More info → Run anyway** if you downloaded it from this page.

### Let an AI agent install it

Paste this into Claude Code, Codex, Cursor or any agent that can run commands:

```
Install Mushakkal on this computer from https://github.com/Hossamudin/mushakkal
Follow its AGENTS.md: check this computer first, choose the best setup for it, install, start the app and test it.
Then tell me what you chose and how to use it.
```

### Docker

```bash
docker compose up                                        # processor
docker compose -f compose.yml -f compose.gpu.yml up      # NVIDIA card
```

Then open http://localhost:8799. On a normal PC, `start.bat` or `start.sh` is the easier choice. On a Mac, Docker is slower.

## Which computers?

| | |
|---|---|
| **System** | Windows 10/11 64-bit, Linux, or a Mac with an M1 chip or newer. *Intel Macs: only with Docker.* |
| **NVIDIA card** | Recommended, not required. GTX 16, RTX 20 or newer with 4 GB. The app uses about 2 GB |
| **No NVIDIA card** | It runs on the processor. Files and folders work well; live mode may lag on a weak computer. Measured: from the same speed as the audio up to 2.3 times faster on small 2 to 5-core test machines, and 2.7 times faster on an Intel i9-13900HX |
| **Browser** | Chrome or Edge recommended |

Measured on an RTX 4080 laptop: 13.6 minutes of audio took 2 minutes 21 seconds, with other programs also using the card.

The start file chooses the best setup for your computer by itself, and uses the graphics card when it can. You can switch between the graphics card and the processor at the top of the app. To see the report: `python check_device.py`

## Use it from Claude and other AI tools

Open the **Connect to AI** tab in the app. It gives you a prompt for your AI agent, and commands for Claude Code, Claude Desktop, Cursor and Codex, with the right paths for your computer. Then ask, in a new session:

- *"Transcribe C:\Users\me\Downloads\voice.ogg and summarize it"*
- *"Transcribe everything in my Lectures folder and tell me when it is done"*
- *"Search my transcripts for the budget, and translate what you find to English"*

API, OpenAI-style address and settings: **[docs/API.md](docs/API.md)**

From the command line:

```bash
.venv/Scripts/python app/cli.py voice.ogg --srt      # Mac / Linux: .venv/bin/python
```

## Which speech type?

| Choice | Use it for |
|---|---|
| **Dialect and normal talk** (default) | Voice notes, meetings, Egyptian, Gulf and other dialects |
| **Formal Arabic, read aloud** | News, lessons and texts read in Modern Standard Arabic |

## Good to know (limits)

- **Arabic only.**
- **It makes mistakes**, in words and in tashkeel. The model's authors report about 6 to 7 wrong diacritics in every 100 on formal read speech, and many more word errors on dialects. Check anything important.
- **Do not use it for Quran or other religious texts** without checking every letter against a trusted source.
- It does not tell speakers apart, and subtitle times are approximate.
- Computer sound and floating captions need Chrome or Edge on a computer. Sharing the sound of the whole screen works on Windows; on a Mac share a browser tab.
- The savings number compares with OpenAI's list price for gpt-4o-transcribe ($0.006 per minute, December 2026). Electricity is not counted.

## Privacy and security

- Your voice and text **never leave your computer**. The internet is used only to download the app and its models.
- The app accepts connections from your own computer only, and other websites can't use it. It has no password, so don't open it to a network.
- The history is one file on your computer (`data/library.db`). It is not encrypted. Recordings themselves are not kept.
- Translation uses Chrome's on-device translator, which Chrome downloads once.
- In meetings and calls, tell people that you are transcribing. In many places the law requires it.

## Problems?

| Problem | Fix |
|---|---|
| The buttons are grey | The model is still loading. The box at the top shows the progress |
| The download stops | Run the start file again. It continues with what is missing |
| The level bar doesn't move | Choose another microphone. For computer sound, turn on "share audio" in the browser window |
| The browser blocks the microphone | Click the icon beside the address and allow it |
| "The app was updated" | Close the black window, start again, refresh the page |
| Port 8799 is used by another program | Windows: `start.bat --port 8800`. Mac / Linux: `./start.sh --port 8800` |
| The graphics card causes errors | Windows: `set MUSHAKKAL_DEVICE=cpu`, then `start.bat`. Mac / Linux: `MUSHAKKAL_DEVICE=cpu ./start.sh` |

To remove it, delete the folder. Your history is inside it, in `data/`. If you registered the Claude tool: `claude mcp remove --scope user mushakkal`.

## For developers

```
start.bat / start.sh / start.command   one-click launchers
check_device.py                        device check for people and AI agents
app/server.py                          local web server
app/engine.py                          loads the models, transcribes
app/audio.py                           decoding, splitting, subtitles
app/library.py                         history and folders (SQLite)
app/batch.py                           whole folders, unattended
app/mcp_server.py, app/cli.py          AI assistant tool, command line
app/web/                               the interface (no build step)
  brand.js                             ← change the name, author and links here
  i18n.js                              ← Arabic and English texts
tests/                                 fast tests, no model needed
```

Run the tests: `uv run --no-project --python 3.12 --with-requirements tests/requirements.txt pytest -q tests`

Ideas and fixes are welcome: open an issue or a pull request.

## Credits and license

- Made by **[Hossamudin Hassan](https://hossamudin.com)**, free for the community. [YouTube](https://www.youtube.com/@ePreneurs) · [LinkedIn](https://www.linkedin.com/in/hossamudin/)
- Tashkeel model: **[Cohere-Speech-Tashkeel-3-Nano](https://huggingface.co/NAMAA-Space/Cohere-Speech-Tashkeel-3-Nano)** by NAMAA (Apache-2.0).
- Speech model: **[Cohere Transcribe 2 Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano)** by Cohere Labs (Apache-2.0).
- Mushakkal is an independent community project, **not affiliated with NAMAA or Cohere**.
- App code: [MIT](LICENSE). Other components: [NOTICE.md](NOTICE.md).
