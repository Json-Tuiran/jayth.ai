<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/logotipo-fondo-oscuro.svg">
    <img src="docs/img/logotipo-fondo-claro.svg" width="340" alt="Jayth">
  </picture>
</h1>

**Your free AI agent, on your own computer.** You give it a job and it does it, instead of just explaining how:

- “Go through the sales in these Excel files and write me a Word report with charts.”
- “Make a video ad for my business, with my voice and background music.”
- “Build a program to track our inventory and check that it works.”

It runs on **Windows, macOS and Linux**, with an AI **on your own machine** (offline and free) or one **in the cloud**, also
free. You decide how much freedom it gets, and it always asks before anything sensitive.

Created by **Ing. Jeison Tuiran** · Free software under the [GPL-3.0](LICENSE) license · [Trademark policy](MARCA.md) (in Spanish)

> **Speed depends on your computer.** The AI model reads and writes on your processor or graphics card: on a laptop
> without a GPU it works, with small models and more slowly; with a graphics card or an Apple-chip Mac it's several times
> faster and can run more capable models. Without a GPU, you can also use a **free cloud AI**, fast on any computer.
> Minimum: 4 cores, 8 GB of RAM (16 recommended) and about 10 GB free. Details in
> **[What computer do I need](#what-computer-do-i-need)**.

[Español](README.md) · **English**

> **Languages:** Jayth's interface is available in **English, Spanish, Portuguese (Brazil), French, German, Italian, Japanese and
> Simplified Chinese**. It follows your system language (English if yours isn't one of these) and can be changed in
> *Settings → General → Interface language*.

<p align="center"><img src="docs/img/demo_en.gif" width="860"
  alt="Jayth builds a Python calculator: it thinks, says what it is doing, writes the file, runs it, checks it with a screenshot and answers"></p>

## ⬇️ Download

| System | Direct download (latest version) |
|---|---|
| **Windows 10/11** (64-bit) | **[Installer (.exe)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-Setup-x64.exe)** · [Portable (.zip)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-windows-x64-portable.zip) |
| **macOS** with Apple chip (M1 or later) | **[Jayth for Apple Silicon (.dmg)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-macos-arm64.dmg)** |
| **macOS** with Intel | **[Jayth for Intel (.dmg)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-macos-x64.dmg)** |
| **Linux** (x86_64) | **[AppImage](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-linux-x86_64.AppImage)** · [Archive (.tar.gz)](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-linux-x86_64.tar.gz) |

Each link downloads the latest version for that system. All versions and their notes are on
**[Releases](https://github.com/Json-Tuiran/jayth.ai/releases)**. Instructions in [Download and install](#download-and-install).
[Code signing policy](CODE_SIGNING_POLICY.md#english-summary) · [Privacy](CODE_SIGNING_POLICY.md#english-summary)

## What it does

**It makes finished things, not just text**

- **Documents and websites:** Word, Excel, PowerPoint, PDF and web pages you can view and edit in the canvas, next to the chat.
- **Images:** photos, illustrations, logos or covers, made on your computer with freely licensed models.
- **Voice:** it reads its answers aloud and records voice-overs in 8 languages. It can also use **your own voice**, from a short recording.
- **Music:** songs with lyrics or instrumental backgrounds, generated on your computer.
- **Video:** it puts together an MP4 with its own images, voice, music and subtitles, in landscape, portrait or square.
- **Transcription:** turns meetings, interviews and voice notes into text with timestamps or subtitles.
- **Software:** it writes the code, runs it, reads the errors and fixes them. For projects there is **Jayth Code**: explorer,
  editor, terminal and Git changes.

**It works the way you do, in plain sight**

- **Uses your programs:** it reads the buttons and fields of any program, clicks, types and manages windows.
- **Uses the web:** it has its own browser, always visible; you can step in at any time.
- **Reviews hundreds of documents** (contracts, invoices, orders) and leaves an Excel file with every value and the sentence it came from.
- **Sums from your tables:** it joins and adds up Excel and CSV files; Jayth does the maths from the files, not the model.
- **Reads your documents,** scanned PDFs included, and searches the folders you choose by meaning.
- **Your services, if you want:** Gmail, Google Drive, Calendar, Notion, Canva and more, with your account (you sign in on
  their page; Jayth never sees your password). Sending, publishing or spending credits always asks you first.
- **Dictation and scheduled tasks:** talk instead of typing, or give it something to do every morning.

**With the model you want**

- **On your computer:** download models inside the app (it marks the ones that fit); offline afterwards, at no cost.
- **In the cloud:** free with Gemini or Groq, or with your key for Claude, OpenAI, OpenRouter and others.
- **On your own server:** Ollama, LM Studio, Magnitude, vLLM, SGLang or llama.cpp, on your network or over Tailscale.
- **From laptop to server:** it detects your RAM, processor and graphics card (NVIDIA, AMD, Intel Arc or Apple Silicon) and
  picks the settings. Huge models can be split across several computers.
- **One for the whole office:** a powerful PC can serve other Jayths on your network, protected with a key.

**You're in charge**

- **You choose how much freedom it gets:** read only, plan, ask or automatic. Sensitive actions ask in automatic mode too.
- **Undo:** any file change, per action or for a whole answer.
- **Nothing hidden:** you see every step, its reasoning and the screenshots it uses to check its work, and can stop it any time.
- **In your language:** English, Spanish, Portuguese, French, German, Italian, Japanese and Chinese.

<details><summary><b>Technical details</b></summary>

- **Engines:** llama.cpp (text, voice and music), stable-diffusion.cpp (images) and faster-whisper (dictation and
  transcription), in their official builds for your hardware (Metal, CUDA, Vulkan or CPU). Downloads resume and are verified with SHA-256.
- **Agent harness:** tools chosen for the task, parallel read actions, helpers for subtasks, loop detection, context summaries
  when it fills up and repair of malformed calls. Limits are derived from each model.
- **Projects:** reads `AGENTS.md`, `JAYTH.md` and `CLAUDE.md`, and remembers your preferences. Add `SKILL.md` skills and MCP connectors.
- **Always up to date:** Jayth updates in the background; its engines and models, on their own or when you say so, with a way back if
  something fails.

</details>

## Screenshots

**Jayth Code:** explorer with file-type icons, previews for Markdown, Word, Excel, PowerPoint, PDF and images, and the
agent working on your project (the files it changes are marked in green).

<p align="center"><img src="docs/img/code_en.png" width="860" alt="Jayth Code: explorer, formatted README and the agent on the right"></p>

**Canvas:** the web pages, documents and code it creates, right next to the conversation: phone or desktop sizes, editing, asking the agent for a change, and export to PDF, Word, HTML or PNG.

<p align="center"><img src="docs/img/lienzo_en.png" width="860" alt="The canvas shows a café website the agent just created"></p>

**Built-in browser:** the agent opens websites, searches, clicks and fills in forms in plain sight; you can step in at any time.

<p align="center"><img src="docs/img/navegador_en.png" width="860" alt="The agent types into a shop's search box with its «Jayth» pointer"></p>

## Download and install

Nothing else to install: no Python, no dependencies.

| System | Download | How |
|---|---|---|
| Windows 10/11 (64-bit) | [Jayth-Setup-x64.exe](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-Setup-x64.exe) | Open it and follow the wizard. It installs for your user, no admin rights needed. |
| Windows, no install | [Jayth-windows-x64-portable.zip](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-windows-x64-portable.zip) | Unzip and open `Jayth.exe`. Data is stored next to the program (great for a USB drive). |
| Windows, with winget | `winget install JeisonTuiran.Jayth` | Type it in a terminal. Microsoft reviews every version, so the latest one may take a few days to get there. |
| macOS Apple Silicon (M1 or later) | [Jayth-macos-arm64.dmg](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-macos-arm64.dmg) | Open the `.dmg` and drag Jayth to Applications. |
| macOS Intel | [Jayth-macos-x64.dmg](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-macos-x64.dmg) | Same as above. |
| Linux x86_64 | [Jayth-linux-x86_64.AppImage](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-linux-x86_64.AppImage) | `chmod +x Jayth-*.AppImage` and open it. There is also a [`.tar.gz`](https://github.com/Json-Tuiran/jayth.ai/releases/latest/download/Jayth-linux-x86_64.tar.gz). |

Not sure whether your Mac is Apple Silicon or Intel? Apple menu → *About This Mac*: if it says «Chip Apple M…» it is Apple Silicon.

On first launch, a **setup wizard** detects your hardware, downloads the engine and the model (resumable, verified with
SHA-256) and configures everything.

> The packages are not signed with a code signing certificate yet. **Windows:** if «Windows protected
> your PC» appears, click *More info → Run anyway*. **macOS:** the first time, right-click Jayth → *Open* (or *System
> Settings → Privacy & Security → Open Anyway*).
>
> **Verify your download:** each release publishes `SHA256SUMS.txt` with the fingerprint of every file. On Windows:
> `Get-FileHash .\Jayth-Setup-x64.exe -Algorithm SHA256`; on macOS, `shasum -a 256 file`; on Linux, `sha256sum file`.
> It must match the one in that release's `SHA256SUMS.txt`.

New to this kind of tool? Read **[Getting started](docs/getting-started.md)**: a short guide with no jargon.

## What works on each system

| | Windows 10/11 | macOS 14.4+ | Linux X11 | Linux Wayland |
|---|---|---|---|---|
| Chat, Jayth Code, canvas, browser, documents, images, voice | ✅ | ✅ | ✅ | ✅ |
| Local models on CPU | ✅ | ✅ | ✅ | ✅ |
| Graphics acceleration | NVIDIA (CUDA), AMD/Intel Arc (Vulkan) | Metal (Apple Silicon) | NVIDIA, Vulkan | NVIDIA, Vulkan |
| Screenshots | ✅ | ✅ ("Screen Recording" permission) | ✅ | ✅ with `grim`, `gnome-screenshot` or `spectacle` |
| Reading and pressing other apps' buttons (accessibility) | ✅ UI Automation | ✅ ("Accessibility" permission) | ✅ AT-SPI | ✅ AT-SPI |
| Mouse and keyboard | ✅ | ✅ ("Accessibility" permission) | ✅ | ✅ with `dotool` or `ydotool` |
| Listing and managing windows | ✅ | ✅ | ✅ with `wmctrl` or `xdotool` | Sway, Hyprland and KDE (`kdotool`); not GNOME |
| Automatic updates | ✅ (small patches) | ✅ | ✅ (AppImage) | ✅ (AppImage) |

On Linux, Jayth tells you what to install if one of those tools is missing.

## Measured speed

Measured on an ordinary laptop: **Intel Core i5-8250U (4 cores, 2018), 20 GB RAM, no graphics card**. "Reads" is how fast
it processes what you give it (your message, files); "writes", how fast it answers.

| Model | Size | Reads | Writes |
|---|---|---|---|
| Gemma 4 E4B (Q4) | 3.9 GB | 22 tokens/s | 4.9 tokens/s (≈ 3–4 words per second) |
| Qwen3.8 27B (IQ4_XS) | 14.3 GB | — | 0.7 tokens/s on text; ≈ 1 token/s rewriting code with n-gram acceleration |
| FLUX.2 [klein] 4B (512 px image) | — | — | about 11 minutes per image |

Jayth runs **llama.cpp** inside, so with the same model and threads it is **as fast as llama.cpp** (the Gemma figures come
from `llama-bench`, llama.cpp's benchmark). Ollama also uses llama.cpp, so it should be similar; we haven't measured it.
With a graphics card or an Apple Silicon Mac everything is several times faster. **Optimize for this computer**
(Settings › Performance) measures your computer and picks the fastest threads and acceleration.

### From source (for development)

With Python 3.10+:

```bash
git clone https://github.com/Json-Tuiran/jayth.ai.git
cd jayth.ai
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

On Windows you can also use the installer from source (PowerShell, no admin rights):

```powershell
irm https://raw.githubusercontent.com/Json-Tuiran/jayth.ai/main/install.ps1 | iex
```

## Usage

| Part | What for |
|---|---|
| Conversations (left panel) | Saved history; right-click to rename or delete |
| Model | Start/stop the engine; **Manage models…** to add, switch or delete models |
| Permissions | Read only · Plan · Ask · Edit files · Automatic (out of the box) |
| Chat | The agent says what it is doing; each action is a line with its icon that unfolds to show the exact command or change and its result |
| Jayth browser (globe button) | Websites the agent uses in plain sight: search, click, fill in forms (you type passwords yourself) |

**Permission modes:** sensitive actions (deleting, installing, closing programs, scripts that use the network, acting on
your accounts) ask for confirmation, even in Automatic mode, until you answer “Always in this conversation” or “Always
allow” (you can forget them in Settings › Agent and permissions). Serious ones — formatting, `sudo`, the registry, system folders, Jayth's
private data, card numbers — are confirmed every time. If you leave Jayth working alone and nobody answers a permission
request within 10 minutes (configurable), that action is skipped, the agent carries on and tells you at the end. To stop
mouse control instantly, move the pointer to the top-left corner of the screen.

## Agent tools

Files (read, write, edit, move, trash, search) · system terminal (PowerShell on Windows, zsh/bash on macOS and Linux)
and background processes · open programs/files/URLs · documents and images · web (search, read pages, download) and the
built-in browser · computer control (screenshots of the screen or a window, reading any program's buttons and fields
through accessibility, click, drag, keyboard, windows, clipboard) · creating and editing images on the computer itself ·
voice, music and video · transcribing audio · scheduled tasks · helpers for subtasks · MCP connectors.

Web search works with nothing to set up: it uses DuckDuckGo and, if that asks for a captcha (the app does not bypass it),
Bing. If you prefer, add a Brave Search key or your own SearXNG instance in Settings.

**Computer control outside Windows:**
- **macOS:** give Jayth *Screen Recording* and *Accessibility* in *System Settings → Privacy & Security*.
- **Linux:** on X11 you only need `wmctrl` or `xdotool` to list and focus windows. On Wayland, the mouse and keyboard need
  `dotool` or `ydotool`; on GNOME, windows can't be managed (choose “Ubuntu on Xorg” at login).

## Where everything is stored

| What | Windows | macOS | Linux |
|---|---|---|---|
| Settings, conversations, engine and models | `%LOCALAPPDATA%\Jayth` | `~/Library/Application Support/Jayth` | `~/.local/share/jayth` |
| Agent working folder | `Documents\Jayth` | `~/Documents/Jayth` | `~/Documentos/Jayth` (or `~/Documents`) |

The models folder and the working folder can be changed in Settings. **Portable mode:** a `portable.txt` file next to
the program stores everything in `userdata/` beside it.

## Uninstall

- **Windows:** *Settings → Apps → Jayth → Uninstall* (or `uninstall.ps1` if you installed from source).
- **macOS:** drag Jayth to the Trash.
- **Linux:** delete the `.AppImage`.

Your data and models are not deleted when uninstalling; they are in the folders listed above.

## Requirements

Windows 10/11 (64-bit), macOS 14.4 or later, or a 64-bit Linux distribution with glibc 2.35+ (Ubuntu 22.04, Debian 12,
Fedora 36 or later). The memory you need depends on the model: the wizard shows which quantizations fit. With an NVIDIA
GPU the model is split automatically between VRAM and RAM; on Apple Silicon Macs it uses unified memory with Metal.

### What computer do I need

Jayth runs on almost any computer, but **how fast and how smoothly the agent works depends on the hardware**: the model
reads what you give it (your message, its instructions, your files) and writes its answer on your processor or graphics
card. More power means faster answers and more capable models, which are the ones that work best as agents.

| Computer | What to expect |
|---|---|
| **Minimum:** 4-core processor (2018 or newer), 8 GB of RAM (16 recommended), no graphics card, about 10 GB free | Small models, like Gemma 4 E4B (about 4 GB). It reads about 22 tokens/s and writes about 5 (measured, see [Measured speed](#measured-speed)). Fine for short, focused tasks; the first answer in each conversation can take a few minutes, and long tasks quite a bit more. |
| **Recommended:** 16 GB of RAM or more and a graphics card with 8 GB (NVIDIA, AMD or Intel Arc), or an Apple-chip Mac with 16 GB | Medium models (around 8 to 14 billion parameters), more capable and several times faster. Integrated graphics usually don't help. |
| **Ideal:** a graphics card with 16–24 GB, or an Apple-chip Mac with 32 GB or more | Big models (27–32 billion, like Qwen3.8 27B) with smooth answers. They also run without a GPU, but very slowly (under 1 token/s on the test laptop). |
| **No limits:** workstations or servers with lots of RAM (256 GB to over 1 TB) and several GPUs, a Mac Studio with 192–512 GB, or several computers together | Huge models like Qwen3.5 397B, GLM-5, DeepSeek V4 or Kimi K3 (2.8 trillion parameters; from 466 GB at 1-bit). Jayth splits the model across your GPUs and RAM, can split it across several computers on your network (llama.cpp RPC) and takes advanced engine options: Settings › Performance › Big machines and multiple computers. |
| **No powerful computer** | A free cloud AI (Gemini or Groq, with daily limits) or a paid service (Claude, OpenRouter): fast on any computer; your messages go through the service. |

On first launch, the setup assistant shows which models fit your computer and their approximate speed, and **Optimize
for this computer** (Settings › Performance) measures yours and picks the fastest settings.

Already running your own model server (llama.cpp, vLLM, SGLang, Ollama, LM Studio or Magnitude) on your network or over Tailscale?
Connect it under **API models › Other OpenAI-compatible server**: Jayth treats it as your own server (no key required,
and with whatever reasoning effort it supports).

## Security

What always asks for permission (even in Automatic mode), how hidden instructions in web pages are handled, where keys are
stored and how to report a problem: **[SECURITY.md](SECURITY.md)**. Those protections have automated tests
([`tests/`](tests)) that run on every change and every build.

What leaves your computer and when (nothing you didn't ask for; no accounts or usage analytics): **[PRIVACY.md](PRIVACY.md)**.

## Support Jayth

Jayth is free, with no ads and no accounts, and it is maintained by one person. If you find it useful:

- give this repository a ⭐ and tell someone who could use it;
- send your ideas and bug reports from the app (profile menu › **Send feedback…**);
- or chip in, once or monthly, on **[GitHub Sponsors](https://github.com/sponsors/Json-Tuiran)**
  (more ways in [Support Jayth](https://json-tuiran.github.io/jayth.ai/en/support.html)).

<!-- patrocinadores:inicio -->
Want to be listed here? Sponsor Jayth with 25 USD a month on [GitHub Sponsors](https://github.com/sponsors/Json-Tuiran).
<!-- patrocinadores:fin -->

## License and authorship

**Jayth** was created by **Ing. Jeison Tuiran**, who holds the copyright (Copyright (C) 2026 Ing. Jeison Tuiran).

It is free software under the **[GNU GPL-3.0](LICENSE)** license:
- **You can** use it for free for anything, study the code, modify it and share it.
- **If you share a modified version**, it must remain free: with its source code, under the same GPL-3.0 license and
  keeping the copyright notice. Jayth, or any part of it, cannot be turned into closed-source software.
- **The name «Jayth», its logo and icons** are the project's trademark: a modified version must use a different name and
  logo and cannot be presented as official. Details in the [trademark policy](MARCA.md) (in Spanish).

Contributions to the repository are accepted under the same GPL-3.0 license and the
[Contributor License Agreement](CLA.md#jayth-contributor-license-agreement-cla). How to contribute:
[CONTRIBUTING.md](CONTRIBUTING.md#contributing-to-jayth).

**[Code signing policy](CODE_SIGNING_POLICY.md#english-summary):** packages are still published unsigned; every release
ships `SHA256SUMS.txt` to verify downloads. Once signing is enabled, only what GitHub Actions builds will be signed,
and the author will approve each release manually.
