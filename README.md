# All in One for DaVinci Resolve

**Windows · v1.1** — Download a clip, remove a background, caption an interview or reframe a shot from a single companion window. Launch it from **Workspace → Scripts → All in One** or run the Windows launcher directly. Processing runs outside the editor, so Resolve stays available while you export.

![AI subtitles with the seven tools in the sidebar](docs/subtitles.png)

## Install

1. Install [64-bit Python 3.12 with the Windows launcher](https://www.python.org/downloads/windows/) and [Node.js 24 LTS](https://nodejs.org/) for YouTube support. Install DaVinci Resolve first if you want its menu commands.
2. Download the [source ZIP](https://github.com/HickoDev/all-in-one-resolve/archive/refs/heads/main.zip) or clone the repository. Extract everything, close All in One if running and double-click **Install.cmd**. It prepares a per-user Python environment, installs dependencies, downloads the image model and places two Lua scripts in Resolve's Utility folder. The source build compiles the small Windows launcher with the .NET Framework C# compiler. The prebuilt Windows kit includes the unsigned launcher.
3. Save open work and restart Resolve to refresh the Scripts menu. To open the app directly, run `%LOCALAPPDATA%\AllInOneResolve\All in One.exe`. No external scripting setting is required.

Reserve around 2 GB for installation plus space for exports. The image model uses about 179 MB. AI subtitles download another 148 MB on first use. Once installed, local processing works offline. To update the app, rerun Install.cmd from the newer version. Existing preferences are retained.

## Tools

| Tool | How it works | Output |
| --- | --- | --- |
| Video downloader | Paste one supported public YouTube, Facebook or Instagram video link or open a local video. Select the entire video or set a start and end. | H.264 MP4, AAC if audio exists |
| Remove background | Drop in a still image. Hold the comparison button to see the original. | Transparent PNG |
| AI subtitles | Transcribe a video or audio track with Whisper Base on CPU. Detect the language or select English, Arabic, French or Spanish. Choose Standard or Short captions. | Editable UTF-8 SRT |
| Silence remover | Cut pauses above the selected duration. Choose the noise floor and how much room to leave on both sides of speech. | Synchronized MP4 or WAV |
| Voice cleaner | Reduce low rumble and steady noise, compress speech and limit peaks. Use Light, Balanced or Strong. | MP4 or 48 kHz, 24-bit WAV |
| Auto reframe | Crop to 9:16, 4:5, 1:1 or 16:9. Follow faces and motion, follow motion alone or lock to the center. | MP4 with the original audio content when present |
| Color palette | Sample visible image pixels or up to 12 video frames. Choose up to 3, 5 or 7 colors and click a swatch to copy its HEX value. | 1920 × 560 PNG reference card |

![Palette extracted from the sample mug illustration](docs/palette.png)

## A quick interview workflow

1. Choose **Silence remover** and drop in a video. Start with Normal, 0.7 seconds and Natural. The app trims pauses and applies the cuts to both sound and picture.
2. Open **Voice cleaner** and click **Use last export**. Check the source filename, then choose Balanced and Keep video.
3. In **Auto reframe**, click **Use last export**, select an aspect ratio and export. Review the framing when several people appear.
4. In **AI subtitles**, click **Use last export**. Generate captions after all timing edits. Check names, spelling and timing. If language detection is wrong, select it manually.
5. Drag each needed result into the Resolve Media Pool or choose **Show file** to locate it in Explorer. **Workspace → Scripts → All in One - Import latest** requests an import of the last successful export. If your Resolve build does not accept SRT through the script, import the SRT as subtitles and place it at the same start as the video.

The tools operate on files. They leave the source files and timeline unchanged. The export folder defaults to Videos\All in One, or D:\All in One on low-space systems with a large fixed D drive. Click **Change** to choose another folder. Keep exported files in place after importing into a project.

## Settings and limitations

- Enter seconds, MM:SS or HH:MM:SS.sss. For example, 1:15 to 1:45 produces a 30-second clip. Leave End blank to continue to the end. Timing follows video and audio boundaries.
- Only use videos you are authorized to download and edit. Sites can limit or block public links. Sign-in, private media, protected streams, live events and multi-item posts are outside the intended workflow. The app does not read browser cookies. Use **Update downloader.cmd** if a site's extractor changes. Some sites require a temporary full download even for a short selection.
- Local images and speech stay on your PC. The app stores preferences, model files and the most recent output path locally. The downloader contacts the selected website and its media servers. Model downloads contact GitHub or Hugging Face.
- Silence detection uses audio levels, so background sound may prevent a cut. Quiet, Normal and Noisy correspond to −45, −35 and −28 dB. Tight, Natural and Relaxed keep 60, 150 and 220 ms of padding. The voice cleaner works best on steady noise. It does not isolate voices from other speakers.
- Reframing samples four frames per second and smooths crop movement. Auto prefers a prominent frontal face and falls back to motion and contrast. Results depend on the shot. The output uses the largest even crop matching the target ratio, without enlarging the source. Standard square-pixel SDR footage works best.
- Video exports use H.264 at 8-bit 4:2:0. Only the first relevant video and audio streams are processed. Extra tracks, chapters, HDR metadata and embedded subtitles are not preserved. Repeated MP4 processing re-encodes video.
- Still-image tools support PNG, JPG, BMP, WebP and TIFF up to 60 megapixels. Large files may hit decoder or memory limits. Check hair and glass edges after background removal. The color palette may contain fewer swatches when the source contains few colors.

## Maintenance

- The application, isolated Python runtime, FFmpeg, preferences and model live in `%LOCALAPPDATA%\AllInOneResolve`.
- The two menu commands live in `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility`. They are **All in One.lua** and **All in One - Import latest.lua**.
- To uninstall, close the app, remove just these two Lua files and the AllInOneResolve application folder. Preserve any exports you saved inside that folder first. Projects and exports saved elsewhere are independent.
- To extend the tool, edit the unpacked source and rerun Install.cmd. The main window lives in app/main.py with controls in panels.py and widgets.py. The worker routes local edits to edits.py, captions.py and visuals.py. Core validation lives in core.py and Windows task management in process_group.py. The worker receives a single JSON job over standard input and returns newline-delimited progress and completion events. It renders in a temporary folder. The window promotes the final result after a successful exit.
- Rebuild the optional launcher from the extracted kit in a Windows command prompt with the following command.

```bat
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe "/out:All in One.exe" /win32icon:build\icon.ico /reference:System.Windows.Forms.dll build\Launcher.cs
```

## Checks

Run these commands from the kit after setup. Tests use synthetic media, a loopback HTTP server and a simulated Media Pool. They do not need access to a real project. The Lua check expects the standard Resolve installation path.

```bat
"%LOCALAPPDATA%\AllInOneResolve\runtime\Scripts\python.exe" tests\test_video.py
"%LOCALAPPDATA%\AllInOneResolve\runtime\Scripts\python.exe" tests\test_edits.py
"%LOCALAPPDATA%\AllInOneResolve\runtime\Scripts\python.exe" tests\smoke.py
"%LOCALAPPDATA%\AllInOneResolve\runtime\Scripts\python.exe" tests\test_resolve.py
```

To test transcription too, pass the path to a short spoken English WAV as the first argument to tests/test_edits.py. It will fetch Whisper Base if missing. The default checks exercise subtitle formatting without requiring the model.

## Components

Setup obtains the packages named in requirements.txt from PyPI. They include [Qt for Python](https://doc.qt.io/qtforpython-6/), [yt-dlp](https://github.com/yt-dlp/yt-dlp), [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) for [FFmpeg](https://ffmpeg.org/), [Pillow](https://python-pillow.org/), [NumPy](https://numpy.org/) and [ONNX Runtime](https://onnxruntime.ai/). Background removal uses the [IS-Net general model](https://github.com/xuebinqin/DIS) distributed through [rembg](https://github.com/danielgatis/rembg). The installer verifies the model before use. Speech recognition runs through [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with the [multilingual Whisper Base model](https://huggingface.co/Systran/faster-whisper-base). Tracking uses [OpenCV](https://opencv.org/). The source and Windows kit exclude third-party runtimes and model weights. Review the components' terms before redistribution.
