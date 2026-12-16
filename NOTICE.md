# Third-party components

The app code is MIT licensed (see LICENSE). Nothing below is stored in this repository: it is downloaded when the app is installed or first started, under its own license.

| Component | By | License |
|---|---|---|
| [Cohere-Speech-Tashkeel-3-Nano](https://huggingface.co/NAMAA-Space/Cohere-Speech-Tashkeel-3-Nano), model and inference script | NAMAA | Apache-2.0 |
| [Cohere Transcribe 2 Nano](https://huggingface.co/CohereLabs/cohere-transcribe-2.0-nano), base model | Cohere Labs | Apache-2.0 |
| [PyTorch](https://pytorch.org) | PyTorch contributors | BSD-3-Clause |
| [Transformers](https://github.com/huggingface/transformers) | Hugging Face | Apache-2.0 |
| [librosa](https://librosa.org) | librosa contributors | ISC |
| [python-soundfile](https://github.com/bastibe/python-soundfile) | Bastian Bechtold | BSD-3-Clause |
| [SoXR for Python](https://github.com/dofuuz/python-soxr) | dofuuz | LGPL-2.1-or-later |
| [FastAPI](https://fastapi.tiangolo.com) | Sebastián Ramírez | MIT |
| [Uvicorn](https://www.uvicorn.org) | Encode | BSD-3-Clause |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | MCP contributors | MIT |
| [FFmpeg](https://ffmpeg.org), through [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg), run as a separate program | FFmpeg and imageio contributors | GPL / LGPL (FFmpeg), BSD-2-Clause (wrapper) |

Their own dependencies are listed with exact versions in `uv.lock`.
