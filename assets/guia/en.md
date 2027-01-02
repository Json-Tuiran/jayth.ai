# Jayth guide

This guide describes the installed version of Jayth: what each part does, where it is and how to use it. The names of
buttons and menus are the ones shown in the interface (in this language). This computer's data (version, active model,
folders, shortcuts…) is added separately, taken from the app itself at the time of the lookup.

## What Jayth is

Jayth is a desktop application for Windows, macOS and Linux that turns a local AI model (GGUF format, with llama.cpp)
into an agent that works on the user's computer: it programs, creates and edits files, runs commands, uses other apps,
browses the web with its own browser, and reads and creates Word, Excel, PowerPoint and PDF documents. Everything
happens on the computer and works offline once the model is downloaded. The user approves each action (or gives it free
rein in automatic mode). It can also use models through an API (OpenAI, Claude, Gemini, Ollama…).
Created by Ing. Jeison Tuiran. Free software licensed under GPL-3.0. Web: https://github.com/Json-Tuiran/jayth.ai

## The main window

- **Sidebar (left):** at the top, the ≡ button to hide it (Ctrl+Shift+S) and the **Chat / Code** selector.
  Below, **New conversation** (Ctrl+N), **Search your conversations** (Ctrl+K) and the history grouped by date
  (Today, Yesterday, Last 7 days…; click a group to collapse it). Right-click a conversation: **Rename** or
  **Delete**. At the very bottom, your profile button (**Your profile and settings**) and, when there's a new version,
  the update button. With the sidebar hidden, it peeks out when you hover over the left edge.
- **Top bar:** on the left, the model status (e.g. “● Ready · local”). On the right: **Temporary**
  (temporary chat), the globe (**Jayth browser**), **Panel layout**, the folder (opens the working
  folder), **Settings** (Ctrl+,) and **⋯ More options** (Find in this conversation, Rename conversation, Open working
  folder, Delete conversation). In Jayth Code the **File explorer** (Ctrl+B), **Terminal** (Ctrl+`) and **Agent panel**
  (Ctrl+L) buttons also appear.
- **Your profile menu** (at the bottom of the sidebar): Settings, Personalization, Memory, Assistants and skills,
  Scheduled tasks, Models, API models…, Keyboard shortcuts, Send feedback…, Report a bug…,
  Support Jayth, Check for updates, About Jayth and Quit.
- **System tray:** Show, Quick question, Stop agent and Quit.

## The message box

- **Enter** sends; **Shift+Enter** inserts a line break. Ctrl+V pastes an image.
- **+** button: Attach files or documents…, Attach image…, Attach screenshot and **Use an assistant**.
  It reads Word, Excel, PowerPoint, PDF (scanned ones too), LibreOffice, EPUB, RTF, saved emails (.eml), text and code; if a document doesn't
  fit whole, the agent keeps reading it in parts.
- **Microphone:** dictate by voice (transcribed on the computer; the dictation model is downloaded the first time).
- **Permissions chip** (e.g. “Ask” or “Automatic”): changes the permission mode for this conversation.
- **Model chip** (e.g. “Qwen3.8 27B · Low”): switches models, sets the **Effort** (how much it reasons before
  answering: Low, Medium, High and, on models that offer it, Maximum), downloads or adds models (Download or add a
  model…), Manage models…, API models… and **Engine** (start or stop the model).
- **Effort** does what each model allows by design, and the menu itself explains it. Local models: those with their own
  levels (gpt-oss) use them as they are; for models that only turn reasoning on or off (Qwen, Gemma, GLM…), “Low”
  turns it off and “Medium” and “High” let it think up to a limit that grows with the model’s size (a 2B thinks little;
  one with hundreds of billions of parameters has no limit on “High”), and the menu says how long it would take on your
  computer. Over an API: each service receives it through its own setting (Claude, OpenAI, Gemini, OpenRouter, DeepSeek,
  Kimi, GLM, Qwen…) and its reasoning shows in the chat; if a service doesn’t show it, each step’s figures say how much
  it thought, and if it doesn’t let you choose the effort, Jayth asks the model in its instructions.
- If the model is off, a notice with **Start model** appears above the box (it can be closed with the ×; it comes
  back if the situation changes). If you type while the model is off, Jayth starts it and sends the message when it's
  ready.
- While the agent works, the send button turns into **Stop**. If it's thinking and you don't want to wait any longer,
  **Answer now** cuts the reasoning short and it answers with what it has.

## Permission modes

They're changed in the permissions chip of the message box (for that conversation) or in **Settings › Agent and
permissions › Default permissions**. There are five: Read only, Plan, Ask, Edit files and Automatic (the exact list
with descriptions is in this version's data). In the modes that ask, each action shows **Allow** and
**Deny** and, depending on the type of action, **Always in this conversation** and **Always allow** (what you always
allowed is listed, and can be forgotten, in **Settings › Agent and permissions › Permissions you granted for good**).
Sensitive actions (deleting, installing, closing programs, opening downloaded programs or programs with arguments,
sending files to other computers or entering their shared folders, scripts that use the network, acting on an account)
ask for permission even in Automatic until you say “always”; serious ones (formatting, `sudo`, the registry, system
folders, Jayth's private data, card numbers) are confirmed every time. If nobody answers a permission request within the
time set in **If you don't answer a permission request** (10 minutes by default), that action isn't done, and the agent
goes on with the rest and tells you at the end; with a question it waits the same time, goes on with whatever doesn't
depend on your answer and asks again at the end. In **Plan** the agent researches and proposes a plan; **Run the plan**
carries it out (or **Keep refining**). To instantly stop mouse control: move the pointer to the top-left corner of the
screen.

What the agent reads on web pages or connected services reaches it marked as data, not as orders; if it contains text that
tries to give it orders («ignore your instructions…»), Jayth warns you and, until the end of that reply, everything that
changes something asks for permission even in Automatic.

## What you see while it works

- Before each action the agent says in one sentence what it's going to do. Each action is a line with its icon and an
  animation while it runs; clicking it expands the details (the exact command, the change, the result).
- **Thinking:** the “Thought for…” line expands to show its reasoning.
- **Screenshots:** when it checks something by looking at the screen or a window, the screenshot appears in the chat
  (click to see it full size).
- **Plan:** in long tasks, a task list pinned above the message box (Plan · n of m).
- **If it gets stuck:** long tasks have no step limit that gets in the way; if the agent stops making progress (it
  repeats actions or they keep failing), Jayth stops it and it tells you how things stand.
- **Questions:** if it needs some information, it asks with options; you answer with a click or with **Another
  answer…**.
- Files the agent creates or changes can be opened from the chat (paths as links), and commands the user needs to
  run appear with **Copy** and **Run** buttons.

## Actions on responses

Below each response: **Copy response**, **Read aloud**, **Regenerate response** and **Report a problem with this response**; on the right, the tokens it wrote and their
speed. If the response changed files, the **Changed 2 files** card appears below it with each file, its added and removed
lines and a note (“new”, “to the Recycle Bin”, “moved to …”): a click opens it and its button restores it to how it was before that
response; with two or more, **Undo all**. Each action that changes files also has its own button to undo just that
change. (Anything it moved goes back to its place.) **Regenerate response** asks for another one without losing the
previous one: “‹ 1/2 ›” switches between them, and the conversation goes on from the one you leave in view. When the
agent used tools, the “Worked for 3 min 12 s” line separates what it did from its response.

In long responses, listening points appear between the actions: a line that closes the part, with two buttons, listen (it reads only what the agent said since the previous point; hovering over it shows the approximate duration) and copy that part. Parts are cut when the plan moves to another task, at waits (a question, a permission, a message from you or a long stretch of work) or after ~1 min of text; short sentences join the next part, and the final response uses its own **Read aloud**.

## While it works: writing to it, permissions and notifications

- **Writing to it without stopping it:** while it works you can type and send (Enter or the send button that appears
  next to **Stop**). The message waits in a queue above the text box (with × to remove it) and the agent sees it on its
  next step; in the chat it shows the note “You wrote this while it was working; it saw it here”. If it is stopped first, the text goes back to the box.
- **Grouped steps:** what it thinks between actions (“Thought for a moment”) goes inside the group of actions; when it finishes, the
  group folds into one line that expands with a click. At the top, the status shows how long it has been working
  (“Working · local · 1:12”).
- **Permissions:** besides **Allow** and **Deny**, the field “Or tell it what to do instead and press Enter…” denies the action and passes the instruction
  to the agent; below the action it shows “You asked: “…””. **Always in this conversation** doesn't ask again about
  that type of action in the conversation; **Always allow** doesn't ask in any of them (it isn't offered for serious
  actions or connected accounts, and deleting with commands, Git changes that can't be undone, scheduled tasks and
  system folders are only remembered in the conversation). If you don't answer in time, below the action it shows “No
  answer in time: it wasn't done…”.
- **Plan:** when you press **Run the plan**, the chat shows the marker “You approved the plan: running it step by step”.
- **Computer control:** while it uses the mouse and keyboard, a notice at the top of the screen has **Pause** (the agent
  waits and the user can use the mouse; then **Resume**) and **Stop**. If the agent is about to click where the
  notice is, the notice moves out of the way. Moving the pointer to the top-left corner also stops it.
- **Notifications outside the window:** if it is waiting for a permission or an answer while Jayth is in the background,
  the taskbar icon flashes and a notification appears; if a task longer than 15 seconds finishes while the user is
  looking at something else, it also notifies (clicking the notification opens that conversation).

## Conversation memory (context)

Next to the microphone in the message box, a ring shows how much of the model's memory the conversation uses: accent
color while there is room, amber from 70 % (with the percentage) and red from 85 %. At 70 % Jayth trims old tool outputs
(it keeps their beginning; the last three stay whole). If that's not enough, at 85 % the model summarizes the older part:
everything before the user's last message or, in a single very long task, its first steps (the latest ones stay as they
are). The size of the summary adapts to the model's memory. Clicking the ring shows how much is used, what Jayth will do,
**Summarize now** and **Start a new conversation**. The notice left by the summary has **Show the summary**. On computers without a graphics card,
summarizing can take a few minutes.

## Actions on your messages

When you hover over one of your messages: **Copy message**, **Edit and resend** (edited right in the message;
Ctrl+Enter sends, Esc cancels), **Retry from here** and **⋯ More actions**: **Go back to this point** (removes that
message and everything after it and leaves its text in the box) and **New conversation from here** (copies the
conversation up to that point; the original doesn't change). If the agent changed files after that message, Jayth
asks whether to **Undo those changes** or **Keep the files**. You can't go back to a message that is already inside
the summary of a very long conversation. You have to wait for the agent to finish (or stop it).

## Conversations

- They're saved automatically in the history. **Search your conversations** (Ctrl+K) searches titles and messages.
- **Find in this conversation** (Ctrl+F) highlights what you search for and jumps from one match to the next; in Jayth
  Code it searches the open file.
- The model sets the title after the first response; change it with **Rename**.
- **Temporary chat** (**Temporary** button in the top bar): isn't saved to history and doesn't use or change memory.
- Chat errors (e.g. “Can't connect to the model”) come with **Retry** and **Remove this notice**.
- Export all of them to Markdown or delete them: **Settings › Data and privacy**.
- When a conversation gets very long, Jayth summarizes the older part so the model doesn't forget it.

## Jayth Code (projects)

- Enter it with **Code** in the sidebar (Ctrl+2; Ctrl+1 goes back to Chat). **New project** or **Open folder…**.
  Projects appear in the **Projects** section of the sidebar, each with its conversations (right-click:
  **Edit project…** for the name, the folder and the **project instructions**; **Remove from list**).
- **File explorer** (Ctrl+B): icons by type; files the agent changed have a green dot. Right-click: Open, Open with
  its app, New file…, New folder…, Rename, Copy path, Copy relative path, Move to Trash. **Go to a file…** with
  Ctrl+P.
- **Editor:** tabs (Ctrl+S saves, Ctrl+W closes). Markdown, HTML, SVG and CSV open in **Preview**; switch to **Code**
  to edit. Word, Excel, PowerPoint and PDF are shown read-only; images, with zoom; audio and video (MP4, MOV, MKV,
  WebM, MP3, WAV, M4A, FLAC, OGG…), with their player (nothing plays until you press play; Spacebar, ←/→ to skip 5 s
  and M to mute). Each file is saved with the same encoding and line endings it had. **Open with its app** opens the file
  with the system app. **Wrap lines** (Alt+Z) for long lines.
- **Save files automatically (autosave):** by default it saves after 1 second without typing. Change it in
  **Settings › General › Jayth Code editor** (also when switching tabs or windows, or off: save with Ctrl+S). A tab
  with “●” has unsaved changes; with “⚠”, it couldn't be saved (the reason shows on hover).
- **Project changes:** if the folder uses Git, the unsaved changes button shows which files changed and their
  differences; with a sentence and **Save version** they're saved in Git, on your computer (nothing is uploaded).
- **Terminal** (Ctrl+`): the system one (PowerShell on Windows, zsh/bash on macOS and Linux), inside the project
  folder; ↑ ↓ goes through the history. For commands, not for interactive programs.
- **Agent panel** (Ctrl+L): the project chat; the agent works inside the project folder and reads the rules in
  AGENTS.md, JAYTH.md or CLAUDE.md if they exist.
- **Panel layout** (top bar): show or hide panels, agent on the left or on the right, terminal below or to the right
  of the editor, and **Focus mode (editor only)** (Ctrl+Shift+M). Dividers can be dragged; double-click one to
  collapse the panel next to it. Everything is remembered.

## Jayth browser

The globe button in the top bar. The user can browse in it or ask the agent to use a website (search within a site,
fill in forms, pages with JavaScript). The agent drives it in plain view, with its own pointer and a glow around the
edges while it has control; the user can step in at any time. Passwords are always typed by the user, and the agent
asks for confirmation before buying, paying, publishing or sending personal data.

On its bar: back, forward, reload (or stop while loading), the address (or what you want to search for), **Find in
page** (Ctrl+F), open the page in the system browser, and a menu with **Zoom in** and **Zoom out** (Ctrl++ and
Ctrl+-), **Copy the address**, **Save the page as PDF** (Ctrl+P; it goes to Downloads) and **Clear browser data**
(cookies, sign-ins and cache). Right-clicking offers the usual options for links, images and text. Pages are
requested in the interface language. When the browser opens, the other panels shrink, and when it closes they get
their width back.

## Canvas

For web pages, long documents, SVG diagrams or programs the user wants to see: the agent shows them in a panel
next to the chat («View on the canvas»), with preview and code. Each change is a new version (v1 of n).

- **Edit** (the pencil): you change the content yourself, with syntax colors and the preview below while you type.
  **Save version** (Ctrl+S) saves it as a new version marked as yours; **Discard** leaves it as it was. The agent learns
  about your change in your next message and starts from your version.
- **Ask for a change** (the speech bubble): select part of the canvas and press the button; the chat is ready with that
  fragment so you can write what to change.
- **See changes** (in «⋯»): what changed from the previous version, added in green and removed in red. «⋯» also has
  Copy, Save as… and Open in the browser.
- **Web pages:** above the page you choose the width (Responsive, Phone, Tablet or Desktop), the zoom and Reload.
  **Console** shows the errors and messages from its JavaScript; when there are errors, **Ask to fix it** brings them to
  the chat. The agent also receives them when it shows or changes the page.
  If the page wants to connect to another site on the internet, the canvas blocks it and asks you first.
- **Expand** (next to the X): the canvas takes the whole window; Esc puts it back next to the chat.
- **Export as** (in «⋯»): a document to PDF, Word, HTML or PNG image; a web page to PDF or image; a drawing to PNG,
  PDF or HTML; code to PDF or HTML. **Save to the project** copies the version you see to the working folder with the
  content's name (without replacing any file).
- **Documents on the canvas:** when the agent creates a Word, Excel, PowerPoint or PDF file, its card in the chat has
  **View**, which opens it on the canvas in read-only mode (also images, CSV tables and changed files you click in the
  changes card, and audio and video with their player). If the file changes, the canvas shows the new version. In «⋯»:
  Open with its app, Show in folder
  and Copy the path; to fix something, **Ask for a change** gives the agent the name and the path.
- **Download a copy…** saves a copy of the file wherever you choose (starting in Downloads): it is on the document
  card, on each file of the changes card, in the image viewer and in the canvas «⋯». In the chat, the Markdown, CSV,
  HTML, SVG and text files the agent creates get their own card too.
- The arrow next to the title lists everything shown in the conversation, and the canvas button in the top bar (it
  appears when the conversation has something on the canvas) opens and closes it.
- The agent changes a part without resending everything (edit_canvas) and reads the current version, yours too
  (read_canvas).

## Images

The agent can create new images (photos, illustrations, logos, icons, backgrounds, covers) on the computer itself:
when you ask for one or when a task needs it (illustrating a website, a presentation or a document). It can also
modify an image you already have (with FLUX.2 [klein]). While it works you see the current step, the time left and a
preview; when it's done the image appears large in the chat with **Open** and **Show in folder**. It's saved in the
“images” folder of the working folder (or of the project), or in the one chosen in Settings.

- It works without internet or external services, with stable-diffusion.cpp (MIT) and an image model with a free
  license (Apache-2.0 or MIT): **FLUX.2 [klein] 4B** (versatile and with text inside the image, the recommended one
  with a graphics card), **Z-Image Turbo** (more realistic, better with a graphics card) or **Segmind Vega RT** (the
  fastest without a graphics card, in 4 steps, with less detail). In “Automatic”, Jayth chooses based on
  the computer. Without a graphics card, FLUX.2 takes about 11 minutes per image (measured on a laptop with a 4-core i5).
- The first time it has to be installed (about 5 GB, only once): with **Install** on the card that appears in the chat
  when the agent needs it (then **Continue**), or in **Settings › Images**. You see the progress, you can cancel, and
  it resumes if interrupted. **Remove** deletes its files.
- Time: with a graphics card, under a minute per image; without one, several minutes (that's why, without a graphics
  card, images are made at 512 px). Change it in Settings › Images › “Image size”.
- It's only used if the active text model can't create images by itself (today none of the ones that run on llama.cpp
  can). Turn it off with “Allow the agent to create images”.
- Each image is a writing action: depending on the permission mode it's approved before it's created, and it can be
  undone.
- For data charts the agent uses Python, and for diagrams, SVG on the canvas.

## Videos

The agent puts together MP4 videos on the computer itself, without installing anything else: scene by scene, each with
an image (or a color background), a title, text at the bottom and its voice-over, plus background music that lowers by
itself while someone is speaking. It combines what it creates separately (images, voice and music) or your own files
(photos, screenshots, logos, audio). Ask for it like this: “make me a vertical TikTok video for my bakery, with three
scenes, voice and music”.

- Formats: 16:9 (YouTube, presentations), 9:16 (Reels, TikTok, Shorts) or 1:1. Images with another aspect ratio are
  shown whole over a darkened background. They come out in 1080p; also in 720p or 4k if you ask.
- Each scene lasts as long as its voice-over; what's narrated also appears at the bottom as subtitles, sentence by
  sentence. There's a fade between scenes, and the images move slowly (zooming in, zooming out or sideways).
- It takes about as long as the video lasts, plus the time the voice takes. It's saved in the “videos” folder of the
  working folder and opens from the chat or the file explorer.

## Transcribing audio and video

The agent turns any recording or video you have into text (meetings, classes, interviews, voice notes), even hours long:
“transcribe this meeting and list the tasks”. It saves the text with the time of each paragraph in “transcripciones”
and, if you ask, the subtitles (`.srt`). It all happens on the computer, with the same speech recognition as dictation;
with an NVIDIA card it's several times faster.

## Reviewing many documents
To pull the same details out of many files (contracts, invoices, CVs, reports…; Word, Excel, PDF, scanned ones too, images
and text): "review the contracts in this folder and make an Excel with the other party, the end date…".
- It reads the documents **one by one**, each on its own: it works the same with 5 or 500, and with small models.
- It creates an Excel (or CSV) with one row per document, a **Quotes** sheet with the exact sentence each detail comes from
  and, if asked, extra sheets (those expiring between two dates, amounts above a figure…).
- If each document has **several lines** (the products in an order, the lines of an invoice), they go in their own sheet, one per
  row, with the names from your price or product list if you point to it. Anything not on that list is flagged.
- For orders, the **Valid** column says which ones don't count because another message corrects, repeats or cancels them.
- Jayth checks that every quote, date and figure really is in the document, and does the date arithmetic itself. Whatever
  doesn't add up is flagged in the **To check** column: look at the original. It doesn't replace a professional.
- It also compares them with one another: it flags a document missing something almost all the others have, or a figure
  unlike the rest (in a scan, usually a misread zero).
- The lists you ask for (“tell me which ones expire between January and March”) are taken from the table by Jayth, not by
  the model. And if the answer names something that isn't in the documents, or leaves one out, it has it corrected.
- If it is cut short (the computer shuts down, you press Stop), asking for the same thing **picks up where it left off**.
- It takes time: without a graphics card, one to three minutes per document of a few pages. You can leave it overnight:
  while Jayth works the computer doesn't go to sleep on its own (it does if you close the lid); better plugged in.

## Calculations with tables
“With these orders, the price list and the inventory, tell me how much to charge each customer and what I need to buy.” The agent
adds up, groups and matches several Excel, CSV or LibreOffice files, and puts each result in a sheet of a new Excel.
- **Jayth** does the maths by reading the files: the model only says what to calculate. It doesn't copy the numbers, so it doesn't
  skip rows or change figures. You don't need Excel or Python.
- If something is in one table but not in the other (a product with no price, an ingredient missing from the inventory), it says so.
- Your files are left untouched: the result goes to a new one. “Tomato” and “tomato”, or “Pérez” and “Perez”, count as the same.
- If an order says “croissants” and your list says “Croissant”, it still matches them and tells you which names it treated as the same.
- It also handles paperwork: with your **invoices and payments**, what is still unpaid, how much you owe each supplier and what
  falls due; with **quotes from several suppliers**, the price per unit and the best option; and in your own quotes, the discount
  and the total. It warns you about a duplicate invoice and one that does not add up.
- If you ask for another sheet later, it adds it to the same workbook. It never overwrites one of yours: it uses another name.

## Knowledge

In **Settings › Knowledge** you choose folders (notes, documents, projects) and the agent searches them by meaning,
not just exact words (“how much did fixing the car cost?” finds the note about the car's invoice), without having to
read them whole: ideal with local models, which have little conversation memory. It does this with a small search
model that runs on the computer (Qwen3-Embedding 0.6B, 640 MB, downloaded once) and understands Spanish, English,
Portuguese and many more languages. It supports text, code, Markdown, Word, Excel, PowerPoint, PDF (scanned ones too),
LibreOffice, EPUB and RTF.

- **Search by meaning:** **Install** (once).
- **Knowledge folders:** **Add folder…** and **Remove**.
- **Index:** how many files and fragments it has and when it was updated; **Update the index** (only rereads what's new
  or changed) and “Update the index when Jayth opens”.
- If a folder is on a drive that isn't connected, what was already read is kept for when you connect it again.
- The agent uses it only when needed (e.g. “according to my notes…”) and cites which file each fact comes from.

## Computer control and other apps

The agent can open programs and files, read the buttons and fields of any window (system accessibility), click,
drag, type, press shortcuts, manage windows, use the clipboard and take screenshots of the screen or of a window; with
several screens, of whichever is needed. While it's in control, you see a glow around the edges of the screen and its
pointer. Turn it on or off in **Settings › Tools › Allow computer control**. On macOS, Jayth needs the **Screen
Recording** and **Accessibility** permissions (System Settings › Privacy & Security). On Linux with X11 it works as is
(listing windows requires `wmctrl` or `xdotool`). On Wayland, screenshots use `grim`, `gnome-screenshot` or `spectacle`;
mouse and keyboard, `dotool` or `ydotool`; windows can be managed on Sway, Hyprland and KDE (with `kdotool`), not on
GNOME. Reading and pressing buttons through accessibility works the same on both; if something is missing, Jayth says
what to install.

## Models

- **Models** (profile menu, or Settings › Models › Manage models…): list of installed models with their type,
  variant and size. **Use this one**, **Add model…**, **Locate…** (if you moved the file), **Search in a folder…**,
  **Open folder**, **Remove from list** and **Delete files…**.
- **Add a model** (wizard): catalog of open models from Hugging Face marked according to whether they fit on the
  computer (Agent = uses tools; Vision = understands images; Reasoning = thinks before answering) and, when you type in the search box, models from any author, a repository typed
  by hand (user/Model-GGUF), your own .gguf file, or a folder with the original model (config.json + .safetensors),
  which Jayth converts to GGUF on the computer. You pick the quantization (the recommended one is marked) and, if
  available, “Let it see images” (vision), so the model can see images and screenshots.
- **Free cloud AI** (setup assistant, ideal on computers without a graphics card): the first option in “Choose the model”. Pick the service (Google's Gemini or Groq), **Open the key page**, create the free key, paste it and **Test**: Jayth picks a fast model, checks that it answers and saves it as a service in **API models…** (the key, encrypted). On a computer without a graphics card that speeds things up (or an Apple-chip Mac with less than 16 GB), the assistant recommends it and leaves it selected. Actions still happen on the computer with the same permissions; free plans have daily limits and may use what is sent to improve their products, so for private data a local model is better.
- **API models…**: OpenAI, Claude, Gemini, Ollama, LM Studio, Magnitude or another OpenAI-compatible server (also your own with
  llama.cpp, vLLM or SGLang, on your network or over Tailscale: Jayth treats it as your own server, with no key). Also
  in **Settings › Models › Provider** (URL, model name and key). With an API model, Jayth asks the service how much
  context and output that model supports and uses them (the conversation, up to 200,000 tokens per step to keep costs
  down; change it in Settings › Models), adapts on its own if the service rejects a parameter and offers the agent
  **helpers**: subtasks done by other copies of the model, several at once, from which only the report comes back. The
  agent decides what each helper may do (only read and search, also change files in specific folders, or run commands as
  well) and answers for it: what the helper does is shown in the chat, can be undone and, if it needs a permission from
  the user, it is denied and the agent does it instead. Delegating asks the user for permission just as the equivalent
  action would. The same dialog shows the **usage** of each saved service: requests, tokens and approximate cost for
  today, the last 30 days and in total, per model; the account limits according to the service's last response; the
  balance, if the service provides it (OpenRouter, DeepSeek); and it flags new or withdrawn models. **Official usage**
  opens the service's page with the actual figure and plan (Jayth only counts what was sent from this computer) and
  **Model price…** lets you enter the price of a model Jayth doesn't know. In the chat, each turn with an API model ends
  by saying how many tokens it used and their approximate cost. These services think without showing it and deliver each
  action all at once, so the chat may spend a while saying that the service is preparing the response; if a request
  hangs, Jayth cuts it off and asks the model to continue.
- **Fitted to each model:** the steps, the length of the responses, how much text it receives from each action, the
  images it remembers and how many files it reads at once are worked out from the model you use: a more capable one
  works on a larger scale without you touching anything. If you set a value yourself in Settings, yours applies.
- **Start or stop the model:** model chip › **Engine**, or the **Start model** button in the notice. When it's on,
  it takes up memory and responds instantly; turning it off frees that memory.
- Downloads show percentage, speed and time remaining, resume if interrupted, and are verified with SHA-256.
- If a new version of one of your models is released, Jayth lets you know (turn it off in Settings › Updates).

## What computer do I need

The agent's speed depends on the computer: the model reads (message, instructions, files) and writes on the processor
or the graphics card. **Minimum:** 4-core processor (2018 or newer), 8 GB of RAM (16 recommended), about 10 GB free and
small models like Gemma 4 E4B; without a GPU it reads about 22 tokens/s and writes about 5 (measured on an i5-8250U),
and the first answer in each conversation can take a few minutes. **Recommended:** 16 GB or more and a graphics card
with 8 GB (NVIDIA, AMD or Intel Arc) or an Apple-chip Mac with 16 GB, for medium models (8–14 B), several times faster.
**Ideal:** a graphics card with 16–24 GB or a Mac with 32 GB or more, for big models (27–32 B), the best as agents.
**No limits:** workstations or servers with lots of RAM (from 256 GB to over 1 TB) and several graphics cards, a Mac
Studio with 192–512 GB or several computers together, for huge models (Qwen3.5 397B, GLM-5, DeepSeek V4 or Kimi K3,
which takes from 466 GB at 1 bit): Jayth splits the model between graphics cards and RAM and, with **Big machines and
multiple computers** (Settings › Performance), also across several computers on the network. Without a powerful
computer, an API model (Claude, Gemini, OpenRouter) is fast on any computer, paying the service.
If it's slow: a smaller model, **Optimize for this computer**, or an API model.

## Engine and performance

Jayth downloads the official llama.cpp build suited to the computer: Metal on Macs with Apple Silicon, CUDA for
NVIDIA, Vulkan for AMD or Intel Arc, or CPU. In **Settings › Performance**: **Change or update the engine…**, **Warm
up when starting the model**, **Conversation memory (context)** (by default **Automatic**: all the context the model
supports out of the box, reduced if its memory doesn't fit on the computer; with **Compressed context** twice as much (on automatic, Jayth compresses it only when the full
context doesn't fit)
or more fits), **Stop the model if unused for**, and in
**Engine settings**: CPU threads, Threads for reading (automatic: without a graphics card it reads with all the processor's threads), GPU layers (automatic splits the model between GPU and RAM), Batch size,
Compressed context, Flash attention, Writing speed-up, mmap, lock in RAM and the local port. Engine changes apply when the model
restarts (**Restart model**). The engine log is in **Settings › Model log**.

- **Graphics card acceleration:** Jayth detects the computer's graphics card and picks the right engine on its own: CUDA
  for NVIDIA (version 13 or 12 depending on the driver and the card's age), Vulkan for dedicated AMD and Intel Arc
  cards, Metal on Macs with Apple Silicon, or the processor if no card would help (integrated ones are usually slower
  than it). The engine splits the model between the card and RAM by itself. If the computer later has a card the engine
  doesn't use, Jayth offers to install the accelerated engine with one click (it can be turned off with “Suggest the
  accelerated engine”). If the card fails to load a model (for example, out of memory), Jayth starts it on the processor
  and lets you know. This page shows what accelerates the model and how many layers are on the card. “Change or update
  the engine…” lets you pick it by hand and update it to the latest version.
- **Optimize for this computer** (Settings › Performance): instead of estimating, it actually measures with the active
  model (a few minutes, with the model stopped meanwhile): it tests threads and flash attention with llama-bench and
  the “Writing speed-up” (speculative decoding: **MTP**, for models that include those layers such as Qwen 3.5 and 3.8,
  and **n-grams**, which speeds up rewriting code or text), and keeps the fastest. The result is shown below it
  (“reads … tok/s · writes … tok/s”). “Writing speed-up” can also be chosen by hand in Engine settings.
- **Share the model with your other computers** (Settings › Performance): the model on a powerful computer can be used
  from another Jayth, or from any OpenAI-compatible program, on your network. **Copy the address** and **Copy the key**
  give you what to enter on the other computer, in Settings › Models › Provider. It always asks for the key, and sharing
  ends when you close Jayth or stop the model. It serves several people at once, as many as fit in the model's context
  (up to 8; the number is shown in that same option); the computer's speed is split among whoever is asking at that moment.
- **Memory:** when the model starts, Jayth warns if it doesn't fit on the computer (it will be very slow and a smaller
  variant is better) or if other programs are using the memory at that moment. The memory llama.cpp keeps from earlier
  conversations adjusts itself to what's left over, so it doesn't take it from the model.

## Settings

Open them from the profile menu (**Settings**). Changes are saved automatically. Each option shows only its name: the description appears when you hover over the **?** next to it, and clicking it expands it below. At the top, “Search settings” finds any option by its name or description (and expands the matching descriptions). Pages and options (with their exact
names):
- **General:** “Interface language”, “Theme”, “Text size”, “Animations (message appearance, sidebar, notices)”,
  “Title bar built into the window” (Windows only).
  - **Jayth Code editor:** “Save files automatically”.
  - **Startup and window:** open Jayth when the system starts (minimized to the tray), “Start the model when Jayth
    opens”, “When closing the window, keep running in the system tray”, “Notify me when the agent needs my
    approval”, “Quick window shortcut”.
- **Personalization:** “What should it call you?”, “What should Jayth know about you?”, “How do you want it to
  respond?”, “Response language”, “Additional instructions for the agent”.
  - **Memory:** “Use memory (remember things across conversations)”, the list of memories (add, edit or delete) and
    **Clear all memory**.
- **Voice:** “Voice for reading aloud”: Automatic (the best one on the computer for reading fluently: if the text model
  can also speak, that one; otherwise the voice model if it's downloaded —without a graphics card, the natural voices,
  which are faster, unless you choose a voice for that language—; otherwise the natural voices; otherwise the system
  voice), Voice model (ZONOS3, VoxCPM2…), Natural (Kokoro), Microsoft Azure with your key, Voice server via API
  (OpenAI-compatible) or the system voice; “Voice type” (female or male), “Reading speed” and **Test the voice** with
  its “Test language” (it says which voice will sound and why). Jayth reads each answer in its language and the way a
  person would say it: it doesn't read code (it says there is some), for a command it says the program and what it does,
  for a path or a website only the name, tables row by row and each list item as its own sentence; abbreviations, units
  and dates in full; file names with their extension; anything in another language (a command, a sentence in English in
  quotes) sounds in that language with the same voice; and it makes measured pauses between sentences and paragraphs.
  - **Voice models** (llama.cpp, the same engine as the text models): “Voice model” (ZONOS3 Mini, by Zyphra, 2 GB:
    female and male in most languages —Ximena and Rodrigo in Spanish, Leonor and Thiago in Portuguese, Ginevra and
    Lorenzo in Italian, Liesel and Wolfgang in German, Gaspard in French, several in English— and cloning; VoxCPM2, by
    OpenBMB, 3.6 GB: also designs voices from a description; Qwen3-TTS, by Alibaba, 2.5 GB: cloning only, in 10
    languages, and slower), **Download the voice model**, **Install the engine** if it's missing, **Remove the voice
    model** and “Voice in <language>” (for the test language: one of the model's voices or one of My voices; Automatic
    picks by voice type). Everything works offline; without a graphics card ZONOS3 runs a bit slower than real time.
  - **My voices**: **Create my voice…** (record it by reading a short text, or choose an audio or video file; with a
    name, language, type, **Listen** to check the recording and confirmation that it's your voice or you have
    permission), **Design a voice…** (with VoxCPM2, by describing it, e.g. “A young woman, warm and calm”) and
    **Remove this voice**. When you record or choose the file, Jayth checks the recording (how much usable speech it
    has, whether it sounds quiet, clipped or has background noise) and gives specific tips before you save it; when
    you save it, it prepares a clean copy for the models that clone (without long silences or hum, at a normal
    volume), and when reading it brings it to the volume of the other voices. With a voice selected in the list:
    **Listen to the recording**, **Test how it reads** (a sentence with that voice) and **Use it for reading**. When
    you create it, it's chosen for reading in its language: the listen button on each answer reads with it and the
    agent can create audio with your voice. They're saved in the data folder (voces/) and used with the models that
    clone or with an API server that supports it.
  - **Voice server via API**: “Voice server address” (e.g. http://192.168.1.20:8080/v1: OpenAI, or a llama-server with a
    voice model on another computer on the network, which can also clone My voices), “Voice server key”, “Model on the
    server” and “Voice on the server”.
  - **Natural voices** (Kokoro): **Prepare the natural voices** (about 400 MB; Spanish, English, Portuguese, French and
    Italian), **Reinstall the natural voices** and **Remove the natural voices**. Azure: “Azure Speech key” and “Azure
    Speech region”. If the chosen voice doesn't start, the system voice reads and the reason is shown.
  - **Dictation**: “Dictation language” (the interface language by default, or auto-detect) and “Dictation accuracy”:
    the Whisper models, from least to most accurate and slow (Tiny, Base, Small, Medium, Turbo and Large-v3); by default
    “Automatic”, which picks one based on the computer's processor and memory (e.g. Medium on a 4-core laptop). The
    chosen model is downloaded the first time it's used, and the dictation models are also updated from Settings ›
    Updates. With an NVIDIA card with free memory, dictation uses it and is faster.
  - **The agent also creates audio**: if you ask, it turns a text into an audio file with a voice (narrations,
    voice-overs, voices for videos), tells you which voices are available and creates new voices (designed or cloned
    from an audio file; you confirm each cloning).
- **Models:** the active model, **Manage models…**, **Add model…**, **Setup wizard…** and “Folder where models are
  downloaded”.
  - **Provider:** “Which engine does the agent use?” (local or external server), “External server URL (ends in
    /v1)”, “Model name on that server”, “API key (if the server requires it)” and **Test connection**. The key is stored encrypted on the computer, not in the settings file.
  - **API model spending:** “Alert if a conversation exceeds (US$)”, “Alert if today's spending exceeds (US$)” “When
    alerting, pause the task until you say whether to continue” and “Most conversation sent at each step”.
- **Generation:** “Think deeply by default (better answers, slower)”, “Sampling parameters” (recommended for the
  active model or custom), “Temperature”, “Maximum length of each response (tokens)” (automatic: everything the model
  allows).
  - **Advanced sampling:** “Top-p”, “Top-k”, “Min-p”, “Repetition penalty”, “Seed” and **Reset to recommended
    values**.
- **Performance:** **Change or update the engine…**, “Warm up when starting the model”, “Conversation memory
  (context)”, “Stop the model if unused for”.
  - **Engine settings:** “CPU threads”, “Threads for reading”, “GPU layers”, “Batch size”, “Compressed context”, “Flash attention”, “Load
    the model with mmap (faster startup)”, “Lock the model in RAM (keeps the system from moving it to disk)”,
    “Engine local port”.
  - **Big machines and multiple computers:** “Split the model across other computers on the network” (one IP:port
    address per line), “Lend this computer to another Jayth” (**Lend this computer** / **Stop lending it** button; it
    starts llama.cpp's RPC server, with no password: only on trusted networks), “Port for lending this computer” and
    “Extra engine arguments (advanced)” (e.g. `-sm row -ts 3,1`, `--numa distribute`, `-ot exps=CPU`; they can't
    change the model, the address or the port).
  - **Downloads:** “Simultaneous connections when downloading models”.
  - “Share the model with your other computers”, with **Copy the address** and **Copy the key**.
- **Agent and permissions:** “Default permissions”, “Chat mode working folder”, “Commands allowed without asking”, “If
  you don't answer a permission request” (wait, or deny it after 5, 10, 30 or 60 minutes and continue) and
  “Permissions you granted for good” (with **Forget them**).
  - **Limits:** “Maximum steps per task”, “Maximum time per command”, “Maximum text the model receives from each
    action”, “Send screenshots and images to the model (if it has vision)”, “Recent images it remembers”. Those set to
    “automatic” are worked out from the model (click the **?** to see the current value).
- **Tools:** “Allow internet access (search, read pages and download)”, “Allow computer control (mouse, keyboard,
  screenshots)”, “Tools that are loaded” (by default, only the ones each task needs: the agent has the basic ones at hand
  and turns on the other groups —web, browser, computer control, documents, Python, images, schedule and each
  connector— when it needs them; this leaves a local model more memory and makes it answer sooner).
  - **Available tools:** each of the agent's tools can be turned off separately.
  - **Web search:** “Search engine” (automatic with DuckDuckGo and Bing, no key needed; Brave Search or SearXNG), “Brave
    Search key”, “SearXNG URL”.
  - **Services with your account:** cards to connect online services (**Connect**, **Disconnect**, **Set up
    Google…**).
  - **MCP connectors:** templates, add (**Add and test**), test and remove connectors.
- **Knowledge:** search by meaning (**Install**), folders (**Add folder…**, **Remove**), index (**Update the index**)
  and “Update the index when Jayth opens”.
- **Images:** “Allow the agent to create images”.
  - **Image model:** “Chosen model” (Automatic, FLUX.2 [klein] 4B, Z-Image Turbo or Segmind Vega RT), its status and **Install**, **Cancel** or
    **Remove**.
  - **Created images:** “Image size” (Automatic, 512, 768 or 1024 px) and “Folder where they're saved”.
- **Music:** the agent creates songs (vocals and accompaniment) or music without lyrics for videos, presentations or
  ads when you ask, on your computer and offline. With a graphics card it takes a few minutes; without one it uses a
  fast mode (slightly lower quality) and takes about 6 minutes for every 20 seconds of music. “Music model”: YuE2 3B
  (5 GB, non-commercial use only) or MiniMax Music 3 (15 GB, higher quality, commercial use allowed if you display its
  name; best with a 16 GB graphics card), with **Download the music model**, **Install the engine** if it's missing
  and **Remove the music model**; it warns you if the computer is low on memory. It doesn't imitate real artists or
  copy songs: the style is described with genres, tempo, instruments and voice, and the lyrics are original.
- **Data and privacy:** “What leaves this computer” (what each service receives with the current settings) and “On this
  computer”: the data folder (**Open folder**).
  - **Conversations:** **Export conversations (Markdown)…**, free up space from unused images and delete all
    conversations.
- **Model log:** the llama.cpp engine log (for diagnostics) and **Update**.
- **Keyboard shortcuts:** the list of shortcuts.
- **Updates:** everything that gets updated, in one place.
  - **Jayth:** the installed version, **Check for updates**, “Notify me when there's a new version of Jayth” and
    “Download updates in the background and install them when Jayth closes”.
  - **Engines and models:** what Jayth uses under the hood for each thing: the model engine (llama.cpp, also for voice
    and memory), the image engine (stable-diffusion.cpp), the image, voice and memory models, and the Python
    environments for dictation, natural voices and data analysis. “When there's a new version”: notify me (default),
    install it automatically in the background or nothing (you check yourself). “Previous versions”: keep the previous
    one so you can go back to it (default), delete them when updating to save space or keep them all.
    **Check for new versions now** and the list of what's installed: version, size, the new version if there is one
    and the previous ones kept; each with its own mode (Same as general, Automatic, Notify me or Only when I ask) and
    the buttons **Update to…**, **Go back to…** and **Delete previous ones**.
    - How it works: it checks once a week. Anything new is installed next to what works, checked to make sure it
      starts, and only then used; if it fails, you keep what you had. For engines, the official builds published at
      least a day ago are offered; new models arrive through the project's catalog (without waiting for a Jayth
      release) and Python environments move to already tested versions. Everything is downloaded from official sources
      and verified with SHA-256. If the model doesn't start with a newly updated engine, Jayth goes back to the previous
      one by itself and doesn't offer that version again. When you go back to a previous version, that component is
      set to “Only when I ask”. A custom build of the engine is left untouched.
  - **Text models:** “Notify me when a new version of my models is released” (same family, size and variant; you're
    notified, nothing changes by itself).
- **About:** version, author and license (**View license**, **Trademark policy**), **Updates** and **Open on GitHub**.
  - **Feedback:** **Report a bug…** and **Suggest an improvement…**.
  - **Support Jayth:** **Support Jayth** (opens the page with ways to support the project) and **Star it on GitHub**.

## Personalization and memory

In **Personalization** you tell the agent what to call you, what to know about you, how to respond (style), which
language to respond in (Automatic = the language of your message) and additional instructions. **Memory** keeps
lasting preferences across conversations (the agent saves them when you tell it, e.g. “I use pnpm”); review, edit or
delete them in Personalization › Memory, and it can be turned off. The temporary chat doesn't use it.

## Assistants and skills

Profile menu › **Assistants and skills**. An **assistant** is an agent with its own instructions and reference files
(e.g. “Style editor”); pick it with **+ › Use an assistant** in the message box. A **skill** is a procedure the agent
uses when it fits the task (e.g. “Write executive reports and deliver them in Word”); create, import, enable or
disable them in the Skills tab (**Add examples** brings in a few samples).
**Import…** accepts a folder with `SKILL.md`, a single `.md` or a `.zip` like the ones from skill stores (also packs
with several); if one contains phrases typical of prompt injection, Jayth warns about it.

## Scheduled tasks

Profile menu › **Scheduled tasks**. A task is a job the agent does on its own at the set time (Once, Every day,
Monday to Friday, Every week on the chosen days, or At intervals) and lets you know when it's done: **New task**,
name, what it should do, when, how it acts (permissions), **Run now** and **View last result**. Tasks run while Jayth
is open (also in the tray). The agent can also schedule them if asked. If a task fails (no internet, the model doesn't
respond…), Jayth tries again after 2, 10, 30 and 120 minutes before giving up, and lets you know.

## Quick window

A small bar to ask Jayth from any app: shortcut **Ctrl+Alt+J** (change or disable it in Settings › General › Quick
window shortcut) or **Quick question** in the tray. **With screenshot** attaches an image of what was on the screen
(Ctrl+S). Enter sends, Esc closes.

## MCP connectors and web search

- **MCP connectors** (Settings › Tools): extend the agent's tools with the Model Context Protocol standard (files,
  memory, Playwright browser, Git, Fetch, GitHub…). There are templates that fill in the form; they can be a program
  on the computer (command and arguments; many need Node.js or uv) or a remote service (address and key). **Add and
  test** connects them; if the service asks you to sign in, its page opens (afterwards, **Sign in** or **Sign out** on
  its row).
- **Services with your account** (Settings › Tools): all optional; Jayth works locally and offline. There are cards for
  Higgsfield (AI images and video in the cloud, with your credits), Notion, Canva, Gmail, Google Drive, Google Calendar,
  Linear, Jira and Confluence, and Hugging Face (no account). **Connect** opens the service's page in the browser: the
  user signs in there and authorizes; Jayth never sees the password and keeps the permission encrypted on the computer
  (it renews itself). **Disconnect** forgets it. Gmail, Drive and Calendar first need **Set up Google…**: create once an
  “OAuth client ID” of type “Desktop app” in Google Cloud (with the MCP APIs enabled and the email as a test user) and
  paste its ID and secret; it works for all three.
- If a task needs it, the agent can suggest connecting a service: its card appears in the chat with **Connect** and,
  when done, **Continue**. Anything that changes something in the account (sending, publishing, spending credits)
  always asks for approval, even in Automatic mode; reading doesn't.
- **Web search:** works without any setup: DuckDuckGo and, if it asks for verification (Jayth doesn't bypass it), Bing through the built-in browser's engine, without showing it. Wikipedia is the last resort. A Brave Search key or your own SearXNG instance are optional.

## Interface language

Jayth is available in Spanish, English, Portuguese (Brazil), French, German, Italian,
Japanese and Simplified Chinese. The first time, it uses
the system language (English if it isn't one of these); change it
in **Settings › General › Interface language** and Jayth offers to restart to apply it. The language the agent
responds in is separate: by default, the language of the user's message (Settings › Personalization › Response
language).

## Updates

When there's a new version, Jayth downloads it in the background (the sidebar button shows “Downloading update… %”)
without interrupting anything. When it's done, the button changes to **Restart to update**: when you click it, Jayth
closes, the new version is installed (with a small “Updating…” window) and it opens again. If you don't click it, it
installs by itself when Jayth closes. When the new version opens, a notice appears with a link to **What's new**. You
can check manually from the profile menu › **Check for updates** and turn off automatic downloading in Settings ›
Updates. Conversations, settings and models are kept when updating.

## Where everything is stored

- **Settings, conversations, engine and models:** Windows `%LOCALAPPDATA%\Jayth`, macOS `~/Library/Application
  Support/Jayth`, Linux `~/.local/share/jayth` (this computer's real path is in this version's data).
- **Chat mode working folder:** by default `Documents/Jayth`; change it in Settings › Agent and permissions.
- **Models folder:** change it in Settings › Models. Image models go in its `imagen` subfolder, and the image engine
  next to llama.cpp's (`runtime/imagen`).
- **If something gets damaged:** Jayth keeps a copy of the damaged file and recovers whatever can be read. If the disk
  fills up, it tells you and retries saving on its own.
- **Portable mode:** a `portable.txt` file next to the program stores everything in `userdata/` beside it (for a USB
  drive).
- **Privacy:** everything stays on the computer; Jayth doesn't send conversations or files to any server. It only
  uses the internet to download models and engines, check for updates, and for the web tools the user allows (or when
  using an API model, which receives that conversation's messages). Feedback and reports only leave the computer when the user presses **Send**.
- **Uninstall:** Windows, Settings › Apps › Jayth › Uninstall; macOS, drag Jayth to the Trash; Linux, delete the
  AppImage. Data and models aren't deleted when uninstalling.

## Feedback and help

Profile menu › **Send feedback…** or **Report a bug…** (also in Settings › About): the user reviews the text before
sending it. Below each response, **Report a problem with this response**. With **Send**, the feedback goes straight to the Jayth team, privately (it isn't published and no account is needed); **Post on GitHub** opens a public GitHub issue instead. If Jayth has an unexpected error, it saves it on the computer (without personal paths) and offers **Send report…**; it never sends it on its own. The project is at
https://github.com/Json-Tuiran/jayth.ai (downloads in Releases).

## Common problems

- **“The model is off” or it doesn't respond:** click **Start model** (or just type: Jayth starts it on its own). If
  it doesn't start, the reason shows in the notice and in Settings › Model log; it's usually not enough memory: choose
  a smaller quantization, lower the **Conversation memory (context)** or use **Compressed context**.
- **It's slow:** on computers without a GPU, large models take a while; try a smaller model, lower the effort to Low
  or, with an NVIDIA GPU, check that the engine is CUDA (Settings › Performance › Change or update the engine…).
- **It can't find the model (“I can't find the file…”):** click **Find it** or, in Models, **Locate…** or
  **Search in a folder…**.
- **It doesn't see images:** the model needs vision (projector); when adding it, check “Let it see images”. Check
  Settings › Agent and permissions › Send screenshots and images to the model.
- **It doesn't create images or fails while creating them:** install the generator in Settings › Images and check that
  “Allow the agent to create images” is ticked. If it runs out of memory, choose a smaller size or FLUX.2 [klein] and
  close other programs; the details of the last attempt are in the `imagen.log` file in the data folder.
- **It can't use the internet or the mouse:** check Settings › Tools (internet access, computer control and the list
  of tools).
- **Windows shows “Windows protected your PC”:** the installer isn't signed yet: More info › Run anyway. **macOS:**
  the first time, right-click Jayth › Open.
- **The agent won't let you go back to a message:** wait for it to finish or stop it; messages that were already
  summarized can't be rewound (use New conversation).
- **An editor tab shows ⚠:** it couldn't be saved (read-only file or protected folder); the reason shows when you
  hover over the tab.
