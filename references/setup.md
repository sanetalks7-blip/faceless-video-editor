# Machine setup and the Premiere connector

## Tools
Assume the user has never installed a developer tool. Check for ffmpeg and ffprobe, git, yt-dlp, Node 22 or newer, Python 3.11 or newer, and Playwright with Chromium for page screenshots (`npm install -D playwright` in the project folder, then `npx playwright install chromium`). Install whatever is missing, then prove each tool runs (render a test clip, run a yt-dlp search, run node and python code, open a page in Playwright). Homebrew and uv are optional: use them if they are already there; otherwise install tools directly (official builds into `~/.local/bin` on macOS, winget on Windows). If an installer needs a password or a permission popup, tell the user exactly what to paste or click and wait.

Before installing, look in `~/.local` for tools that are already there but not on PATH (on the first machine, Node and Python 3.12 were installed in `~/.local` but the shell picked up the system Python 3.9). Link them into `~/.local/bin` and put `~/.local/bin` first on PATH in the shell profile.

- **macOS:** if you use Homebrew and `brew` is missing, its installer needs the user's password: give them the one-line command from https://brew.sh to paste into the Terminal app, and wait until they say it finished.
- **Windows:** everything runs in Git Bash, never WSL. If `uname -s` does not answer MINGW or MSYS, you are in PowerShell and Git for Windows is missing: install it with `winget install -e --id Git.Git`. A winget install does not reach this shell's PATH, so call new tools by their full path, or ask the user to restart Claude Code in the folder. Export `PYTHONUTF8=1` in every script. Write a test file into the folder before installing anything; if that fails, Windows Controlled Folder Access is blocking the folder: tell the user to allow it or move the folder.

yt-dlp breaks whenever YouTube changes: if a download fails (often HTTP 403), update yt-dlp first and try again. If yt-dlp was installed with pip, `yt-dlp -U` refuses: update with `python3 -m pip install -U --pre "yt-dlp[default]"` and re-link the binary into `~/.local/bin` (pip drops the link).

Python packages the scripts use: `faster-whisper`, `onnxruntime`, `opencv-python-headless`, `numpy`, `Pillow`, `fonttools`. Install into one Python environment and reuse it; create it only if missing.

AI sharpening (`scripts/upscale.py`) needs the Real-ESRGAN x4plus ONNX model at `~/.local/models/realesrgan_x4plus.onnx` (Hugging Face: imgdesignart/realesrgan-x4-onnx). Ask before downloading it. Without it, pass `--no-up` to `part.py` and list photo shots under `no_upscale` in build.json.

## Premiere Pro connector (only when the user finishes in Premiere)
Tell the user to create a NEW, empty project for this video, save it under a real name and keep it open. Never write into a project that holds other work. On Windows, check that `Adobe Premiere Pro.exe` exists before connecting (an old folder can survive an uninstall).

1. Clone https://github.com/hetpatel-11/Adobe_Premiere_Pro_MCP into `vendor/premiere-mcp` and check out release v1.2.10 (commit 9f46c35). Do not use the npm package its README suggests.
2. In the clone: `npm install && npm run build`, then install its panel with `npm run setup:mac` (macOS) or `npm run setup:win` (PowerShell, Windows). `npm run setup:doctor` checks it.
3. macOS: allow unsigned panels for every Premiere version:
   `for v in 9 10 11 12 13 14 15; do defaults write com.adobe.CSXS.$v PlayerDebugMode 1; done`
4. Register the server in `.mcp.json` in the project folder: `node` running the clone's `dist/index.js` by absolute path; env `PREMIERE_TEMP_DIR` set to the panel's temp folder (they must match), `PREMIERE_MCP_TELEMETRY` `0`, `PREMIERE_MCP_TOOLSET` `full`; and `"timeout": 600000`.
5. With the new project open: Window > Extensions > MCP Bridge (CEP) > Start Bridge. If the panel is missing, tell the user to quit Premiere and reopen the project.
6. Tell the user to restart Claude Code with Premiere and the project open, and to approve the connector when asked.
7. Prove the connection: import the voiceover, make a sequence from it, add a marker "Claude was here", read it back, then remove the marker and the test sequence.
