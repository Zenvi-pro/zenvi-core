# Zenvi UI redesign: "Cursor, for video" — phased plan

Branch: `ui/cursor-style-redesign`, cut from `64f2b5598` (the 1.3.0 release commit).
Worktree: `C:\Users\User4324\zenvi-core-wt-ui-redesign` (all redesign work happens only here).
Status: PLAN ONLY. No UI code has been changed.
Baseline app: installed Zenvi **1.3.0** (`AppData\Local\Programs\Zenvi\zenvi.exe`), same
commit as PR #343 (`64f2b5598`). This is the build all "before" screenshots come from.

---

## 0. What I actually observed (evidence, not guesses)

Sources: one live screenshot of Cursor (Agents layout + Cursor Settings + terminal),
one live screenshot of Zenvi 1.3.0 (project "Marina_Nemat_EXPORT"), the Preview menu opened
in Zenvi, and the Zenvi source. Pixel values were sampled from the screenshots.

### 0.1 Cursor (reference)

| Aspect | Observed value / behavior |
|---|---|
| Surfaces | Charcoal, **not black**. Sidebar and title bar `#141414`; editor/chat canvas `#181818`; user-message bubble `#1f1f1f`; selected sidebar row `#252525`; panel divider `#242424`. Three close steps (141414 → 181818 → 1f1f1f → 252525) do all the depth work. |
| Structure | One continuous title bar that is the same colour as the sidebar and carries the menus, nav arrows and window title. No separate light OS title bar. 1px dividers only; no boxes-in-boxes. |
| Sidebar | Text rows, ~36px tall, 13px, icon + label, small right-aligned age ("7d"). Section labels ("Pinned", "Today", "Last 30 Days") are small, muted, no caps. Selected row = soft rounded fill (~6px radius), no accent bar. |
| Tabs | Flat. Active tab takes the canvas colour (`#181818`), inactive tabs take the bar colour (`#141414`); close button only on the active/hovered tab. No borders around tabs. |
| Chat | User message in a rounded (~12px) bubble, assistant text on the bare canvas (no bubble), generous line height (~1.6), "Worked for 19s" as a quiet muted line, inline code as a small tinted chip, headings semibold not huge. Fixed ~720px reading column, centred. |
| Type | UI is a neutral system sans at ~13px; chat body ~15–16px; code in a mono face. Weight contrast (400/500/600) and muted colour carry hierarchy, not size. (Exact Cursor face is **not verified**, see Phase 0.3.) |
| Settings | Left nav list + right content as stacked **cards** (rounded, one step lighter than canvas), small muted group label above each card, search field top-left. Each row = title + muted description + control on the right. |
| Motion | Almost none. Hover is an instant fill change. |
| Collapse | Every region collapses and returns with one click/shortcut. |

Not yet captured (done in Phase 0.3, because one screenshot cannot show them): the model/agent
dropdown, command palette, tool-call rows, plan card, approval/permission popups, context menus,
tooltips, empty states, dark scrollbars, focus rings.

### 0.2 Zenvi 1.3.0 (current)

| Aspect | Observed |
|---|---|
| Window frame | **Light native Windows title bar (`#f1f3f9`) on top of a black app.** Single biggest "not Cursor" tell. |
| Menus | Classic text menu bar (File Edit Title View Preview AI Tools) on its own row, under it a second row of four toolbar icons. Two rows of chrome before any content. |
| Surfaces | True black `#000000` everywhere; panels `#0a0a0a`; inputs `#121212`. Panels read as holes in a black void instead of layered charcoal. `tokens.py` comment calls this "true-black base". |
| Activity rail | Left 4-icon rail (files, transitions, effects, emoji), selected = thin white left bar. Closest thing to Cursor already; icon set is mixed. |
| Project Files | Large 3-column **thumbnail card grid**, 128px tiles, many black tiles (video thumbs not yet drawn), two-line truncated names. Reads Premiere/OpenShot, not Cursor explorer. |
| Panel chrome | Tiny float/close glyphs top-right of each dock, no title text on the files dock. |
| Preview | Black stage, centred 5-button transport. Fine, but it is the only quiet region. |
| Timeline | Toolbar row (undo/redo/snap/etc., one button highlighted `#343434`), zoom scrubber, ruler, tracks with chevron + "Track 5" labels at ~13px, markers as white pins. Clip body `#191919`. Dense but not unattractive. |
| Popups | Preview > Optimize submenu shows icon + label + arrow; styled (dark, rounded) but 1px light border and wide padding unlike Cursor. 126 `QMessageBox.*` call sites in 53 files render with whatever the QSS gives them. |
| Agent picker | `AgentSelectorButton` in the **main toolbar**, far from the chat. It is a custom-painted pill with an 800 ms "ink" hover animation (`QVariantAnimation`, easing curves, press scale). Opens `AgentPanel` (frameless `Qt.Popup`) listing Zenvi Assistant + the CLI runners (`BACKENDS` = Zenvi Assistant + `CLI_RUNNERS`, e.g. Claude Code, Codex) with connect/detect states. |
| Chat | `src/chat_ui/` (index.html, chat.css 1394 lines, chat.js 3404 lines, Tailwind), already labelled "Cursor-IDE dark" but uses the same true-black tokens (`--surface:#0a0a0a`). Not captured live yet. |
| Settings | `preferences.py` + `preferences.ui` (129 lines) = classic tabbed Qt dialog. Not captured live yet. |
| Fonts | Inter registered app-wide (`FONT_POINT_SIZE = 9.75` ≈ 13px). Qt menus/tooltips and the chat webview each resolve it separately, so mismatches are possible. |

### 0.3 Environment blockers found while capturing (must fix first)

1. **Running from source fails on this machine.** `./run.sh` shows "Wrong Version of libopenshot
   Detected": the MSYS2 libopenshot (`C:\msys64\ucrt64\python`) is older than the required
   `MINIMUM_LIBOPENSHOT_VERSION = "1.0.1"`. The installed 1.3.0 build bundles 1.0.1
   (`...\Zenvi\lib\_openshot.pyd`, `libopenshot.dll`, `openshot.py`, built for Python 3.14 UCRT,
   the same ABI as the MSYS `python3.14`). Fix = put that `lib` dir ahead of MSYS on `PYTHONPATH`
   for source launches. Without it I cannot see my own changes. Verify in Phase 0.2.
2. Installed Zenvi is a frozen build and cannot show source changes; it is the **baseline only**.
3. `fix/bts-agent-timeouts` has uncommitted work by another agent in `chat.js`, `ai_chat_ui.py`,
   `files_model.py`, `plan.js`, which this redesign also touches. Handled by Phase 0.1 (separate worktree).

---

## 1. Principles (apply to every phase)

**Look principles**
- Charcoal layers, not black: 3 surface steps + 1 hover + 1 selected. One text, one muted, one faint.
- One accent, used only for focus ring, selection tint, progress, the primary action stays light-on-dark.
- 13px UI / 12px secondary / 11px captions; chat body 14–15px. One ladder, nothing else.
- Radius: 6px controls, 8px menus/cards, 12px bubbles/composer. Hairline 1px borders; **no shadows, no gradients, no glow, no blur**.
- Icons: one stroke-weight set, muted until hover. Fix mixed styles in the rail/toolbars.
- "Not AI slop": no decorative gradients, no sparkles, no emoji in chrome, no oversized rounded cards, no purple/blue glows, no gratuitous animation, no marketing copy in the UI. Copy is short and literal.

**Performance principles (hard rules)**
- Look changes are **static**: tokens, QSS, CSS. QSS is resolved once at theme apply (`tokens.resolve`), never per paint.
- Nothing touches the preview frame path, the timeline `paintEvent`/hit-testing logic, libopenshot, `UpdateManager`, or tool handlers. Painted widgets only change colours by reading `qcolor(token)`.
- No `QGraphicsEffect` (drop shadow/blur), no translucent top-levels except existing popups, no per-frame `QTimer` for decoration. Remove the existing 800 ms ink animation instead of adding more.
- Chat webview: no `backdrop-filter`, no animated `box-shadow`/filters, animate only `opacity`/`transform` ≤120 ms, `contain: content` on messages, `content-visibility: auto` on long histories, no layout-thrashing JS.
- Anything that does I/O or heavy work stays off the GUI thread (AGENTS.md). Redesign adds none.
- Every phase has a **perf gate** (below). A regression above budget blocks the phase.

**Process principles**
- One component group per phase; one PR-sized commit set per phase; each phase independently revertable (`git revert` of its commits restores the previous look).
- Each phase: implement → automated checks → launch from source → before/after screenshots → manual checklist → perf gate → fix → repeat until all green. Only then the next phase.
- Per AGENTS.md: ruff on `src/classes/`, `pytest tests/` (headless stub), real-Qt tests with `ZENVI_REAL_QT=1` where a widget is touched, regression test for every bug found, **no claiming UI verification without a human checklist** (each phase ends with a checklist for the user).
- No new settings or compat shims. Keep `tokens.py` the single source of truth; `chat.css` mirrors it and `tests/test_chat_design_tokens.py` enforces that.

**Perf budgets** (measured in Phase 0.4 on this machine, release = baseline + tolerance)
| Metric | Budget |
|---|---|
| Cold start to interactive main window | ≤ baseline + 3% |
| Idle CPU with project open, 60 s | ≤ baseline (no new timers/repaints) |
| Idle RAM, project open | ≤ baseline + 10 MB |
| Timeline scrub / zoom / playhead drag | frame time ≤ baseline + 3% (uses the same project, same drag) |
| Preview playback dropped frames | = baseline |
| Chat: stream 3,000 tokens + 200-message history scroll | no frame > baseline p95, JS heap ≤ baseline + 5% |
| Opening Preferences / any menu / dialog | ≤ baseline + 20 ms |

---

## 2. Phases

### Phase 0: Baseline, tooling, safety net (no visual change)

**0.1 Isolation from the other agents (done).** The redesign lives in its own git worktree, like the other `zenvi-core-wt-*` worktrees. The main checkout `C:\Users\User4324\zenvi-core` was put back on `fix/bts-agent-timeouts` with its 31 uncommitted files untouched. Rules for the whole project:
- I never run `git switch/checkout/stash/reset/clean/rebase` or edit files in `zenvi-core` or any other `zenvi-core-*` worktree.
- I never kill processes I did not start; I only stop the Zenvi instance I launched.
- I launch Zenvi from my worktree with a separate settings/profile dir and a project copy, so another agent's running app, `~/.openshot_qt` settings, recovery files and test project are not modified (verify where Zenvi writes settings first).
- Tests run only in my worktree, with `pytest -p no:cacheprovider` and unique temp paths (AGENTS.md: no shared temp paths/ports).
- Other agents' edits to `chat.js`, `ai_chat_ui.py`, `plan.js`, `files_model.py` will conflict with Phases 4 and 9; before each of those phases I check the latest state of their branches, and I rebase onto `main` (never onto their branches) when their PRs merge.
- Commits stay local; I do not push or open PRs without being asked.
**0.2 Source launch works.** Point `PYTHONPATH` at the installed build's `lib` (openshot 1.0.1) in a new `_launch_ui.sh/.bat` (untracked, same style as the existing `_launch_pr*.sh`). Acceptance: `./run.sh` opens the 1.3.0 UI without the version dialog; project opens; preview plays; timeline scrubs.
**0.3 Reference capture matrix.** Script-assisted (PowerShell `CopyFromScreen` + Win32 click helper, already proven here) at 100% and the user's 125% DPI, 1536×960 and 1920×1080. Folder `docs/ui-redesign/ref/` (cursor) and `docs/ui-redesign/before/` (zenvi), same filenames so they pair:
- Cursor: Agents view, Editor view, composer closeup, model/agent dropdown, `@` mention popup, slash menu, a tool-call row, a plan card, an approval/permission prompt, a diff card, command palette, context menu, tooltip, Settings (3 pages), a modal dialog, empty states, scrollbars (rest/hover), focus ring, find bar. Also record: font family via DevTools (Help > Toggle Developer Tools → computed style), exact hex/spacing for each.
- Zenvi: main (done), each dock, each menu, each context menu, tooltips, the agent popup, chat empty / streaming / tool rows / plan / approval, Preferences (every tab), Export, File Properties, Title Editor, Add to Timeline, Cutting, message boxes (info/question/warning/critical), progress dialogs, About, login.
Acceptance: 60+ named PNGs, each with a one-line note (hex/px values).
**0.4 Perf baseline.** Record the budget table numbers three times each (median); store in `docs/ui-redesign/perf-baseline.md`. Method: Windows `Get-Process` CPU/WS sampling, app's own log timestamps for start, a scripted scrub using the Win32 helper, Chrome-devtools-style timeline via `QTWEBENGINE_REMOTE_DEBUGGING` for chat. Reuse any existing perf hooks in `src/classes/` if present; do not add production code for measurement.
**0.5 Test baseline.** `pytest tests/` and `ruff check src/classes/` green on a clean tree; list any pre-existing failures so they are not blamed on the redesign. Run the real-Qt subset (`ZENVI_REAL_QT=1`).
**0.6 Design-system doc.** `docs/ui-redesign/SPEC.md`: final token table, type ladder, radii, spacing grid (4px base, 8px rhythm), icon rules, state matrix (rest/hover/pressed/focus/disabled/selected) with exact values from the capture.
**Exit:** user approves SPEC.md and the side-by-side reference sheet before Phase 1.

### Phase 1: Design tokens and type (foundation)

Files: `src/themes/cosmic/tokens.py`, `src/chat_ui/chat.css` (`:root` mirror), `src/themes/cosmic/theme.py` (font setup), tests.
- Replace the true-black ramp with the charcoal ramp from the SPEC (start from Cursor's sampled `#141414 / #181818 / #1f1f1f / #252525`, lines `#242424`; adjust for video: **preview stage and timeline canvas stay near-black** so footage reads true, everything around it is charcoal). Add tokens only where a state is missing (`selected`, `focus_ring`, `bubble`).
- Add the type ladder as tokens (`font_ui=13`, `font_small=12`, `font_caption=11`, `font_chat=14`) and radius tokens, consumed by QSS via `{name}` placeholders (extend `resolve`, no new engine).
- Font: keep bundled Inter unless Phase 0.3 DevTools shows Cursor ships something else; keep a single source for family/size shared by Qt and chat (Qt font hinting set once in `theme.py`; chat uses the bundled `@font-face`). Verify weights 400/500/600 only, no synthetic bold.
- Update `tests/test_design_tokens.py`/`test_chat_design_tokens.py` to the new ramp (they must still enforce Python ↔ CSS equality).
**Verify:** all tests; launch; every existing screen still legible (contrast ≥ 4.5:1 body, ≥ 3:1 UI, checked by a script over TOKENS pairs); screenshots of main window before/after.
**Perf gate:** identical (colours only). **Risk:** painted widgets with hard-coded colours miss the update → grep for `QColor("#`/`QColor(` literals in `src/windows`, `src/timeline*`, `src/classes` and route them through tokens (log each in the phase notes).

### Phase 2: Window chrome (title bar, menus, top toolbar, status bar)

Files: `main_window.py` (toolbar/menu setup only), `theme.py`, `zenvi.qss` (Window, Menu bar, Toolbars), a small Windows helper for the dark title bar.
- **Dark native title bar** via DWM immersive-dark attribute (`DWMWA_USE_IMMERSIVE_DARK_MODE`, plus `DWMWA_CAPTION_COLOR` = sidebar colour on Win11) applied in `theme.py` on window show. Zero cost, no frameless window (keeps snap/resize/accessibility). Linux/macOS: no-op, follow platform dark. Fallback = unchanged. This removes the worst offender without a custom title bar.
- Merge the two chrome rows: menu bar and the four quick-action icons on one 32px row, menus left, project title centred, agent/layout toggles right (Cursor's title bar). Menus stay real `QMenuBar` (keyboard/Alt accelerators, accessibility) styled flat.
- Add a thin 22px **status bar** (timecode, fps/resolution, project name, agent state). Reuses existing signals; read-only.
- Remove native menu underline mnemonics from view (keep functionally).
**Verify checklist:** every menu opens by mouse/Alt; shortcuts unchanged; window maximize/snap/DPI move across monitors; title bar colour after theme switch and after minimise/restore.
**Perf gate:** startup; idle CPU (status bar must update on events, not a timer).

### Phase 3: Menus, context menus, tooltips, combo popups, message boxes (shared popup look)

Files: `zenvi.qss` (QMenu, QToolTip, QComboBox view, QMessageBox, QDialog, QDialogButtonBox, QProgressDialog), `handoff_menus.py`, `linked_source_menu.py`, `agent_panel.py` (look only; relocation is Phase 9).
- One popup recipe from the SPEC: surface = raised charcoal, 1px `line_strong` border, 8px radius, 4px padding, item 28px tall, 6px item radius, hover = `hover` fill (no accent), separators 1px, shortcuts right-aligned and `text_faint`, submenu arrow muted, disabled = faint, checkmark/radio as small muted glyph.
- Tooltips: 12px, `raised` fill, 1px border, 6px radius, 400 ms delay (existing), no shadow.
- Message boxes: left-aligned title (semibold) + muted body, buttons right-aligned, primary = light button, destructive = outlined danger. Done in QSS so the 126 call sites / 53 files **are not edited**. Only add a tiny shared helper if QSS cannot express a needed layout; do not mass-replace calls.
- Translucency: leave `Qt.Popup` windows opaque (a rounded corner via QSS `border-radius` on an opaque popup shows square corners on Windows; if that looks wrong, mask with `QRegion` once at show, not per frame).
**Verify:** screenshot every menu (File/Edit/Title/View/Preview/AI Tools + each submenu), each context menu (clip, track, file, ruler, preview), each message-box type, combo popups in Preferences/Export. Compare with Cursor's menu and dialog captures.
**Perf gate:** menu open latency; no extra windows created.

### Phase 4: Left activity rail + Project Files panel

Files: `zenvi.qss` (activity bar, panel headers, filter bars, lists), `src/windows/views/files_*`, `src/windows/models/files_model.py` (WIP-conflict file), `main-window.ui` only if unavoidable.
- Rail: 36px wide, 20px muted line icons from one set, selected = soft fill chip + brighter icon (drop the white bar), tooltips with names; bottom: settings and account. Panel title row gets text ("Project Files") + small action icons (search, add, view toggle).
- Project Files default view = **compact list** (28px rows: tiny 20×12 thumb, name, duration, type chip muted), thumbnail grid stays as a toggle remembered per user. Larger-grid rendering code is unchanged; only the default view/ delegate sizing and QSS change. Thumbnail loading path untouched (no new I/O on the GUI thread).
- Search field: pill-less rounded 6px input with leading icon, `Ctrl+F` hint.
- Section grouping (Video / Audio / Titles / Images) as collapsible muted headings (lightweight, model proxy only if already present; otherwise skip and list it as a follow-up, no new model code).
**Verify:** import 50 files, rename, drag to timeline, delete, undo, filter, switch views, keyboard nav, large project (500 clips) scroll smoothness vs baseline.
**Perf gate:** scroll FPS in a 500-file bin ≤ baseline (list rows must be cheaper than tiles).

### Phase 5: Preview + transport

Files: `zenvi.qss`, `video_widget.py` (chrome only), transport widgets.
- Stage stays pure black; surrounding frame charcoal with 1px hairline; transport becomes a compact centred control (play, prev/next frame, loop, timecode, quality/zoom dropdown) with muted icons and 28px hit targets; fix icon style mix. No overlay on the video itself.
- Header strip like an editor tab: "Preview" label + resolution/zoom dropdown right.
**Verify:** play/pause, frame-step, scrub, fullscreen, window resize with video playing, DPI change. **Perf gate:** playback dropped frames = baseline (any diff here is a blocker; revert the phase if so).

### Phase 6: Timeline chrome (strictly look)

Files: `zenvi.qss` + token reads in timeline painters (colours only; **no geometry/paint-order changes**).
- Toolbar: grouped icon buttons (edit tools | snap/ripple | zoom) with dividers, active tool = soft selected fill; zoom slider quiet.
- Track headers: 11–12px muted names, 28–32px height hit area kept as-is, chevron muted; mute/lock/solo icons visible on hover.
- Ruler/marker colours from tokens; playhead stays the one saturated red/accent line; selected clip = 1px accent outline + soft tint (no thick blue frame); clips use charcoal-on-near-black with a 1px border; waveform colour muted.
- Scrollbars: 8px, transparent track, hover thumb (existing QSS, retune).
- Timeline "empty" state: one muted line ("Drag media here or ask the agent to rough cut"), no illustration.
**Verify:** razor, ripple, snap, multi-select, drag, trim, zoom, markers, keyframes, undo/redo; automated timeline tests (existing). **Perf gate:** scrub/zoom frame time ≤ baseline +3%; if any change is in a `paint` path, microbenchmark before/after and keep it only if equal.

### Phase 7: Properties, Effects, Transitions, scopes, other docks

Files: `zenvi.qss`, property table/slider painters (colours), dock headers, tabs.
- Dock headers: 28px, label left, collapse/float/close as muted hover icons; **every dock collapsible** with a click on the header (QSS + existing dock actions; no new docking engine).
- Property rows: label muted left, control right, 24px rows, section headers collapsible, sliders thin 2px track with 10px handle, number fields borderless until hover/focus.
- Tabs (Properties/Effects/etc.): Cursor flat tabs (active = canvas colour, no underline box).
- Effects/Transitions lists: same compact list recipe as Project Files, hover preview thumbnail only on hover.
- Scopes, color wheels, recording, Scene Descriptions, Pexels/Freesound docks: tokens + headers only.
**Verify:** change values via slider/typing/keyframe, effect apply/remove, scopes live while playing, undo. **Perf gate:** property-edit latency; scopes FPS.

### Phase 8: Preferences / Settings page

Files: `preferences.py` (layout/style hooks only), `preferences.ui` (spacing/object names), `zenvi.qss`.
- Same widgets and settings logic, new layout: left nav list (General, Editing, Playback, Performance, AI & Agents, Keyboard, Advanced…) replacing the top tab strip; right pane = scrollable **cards** (8px radius, `raised` fill, 1px border), muted group label above each card, row = title + muted description + control right-aligned, 52px rows, inline divider between rows; search box on top filters rows (client-side filter over already-built widgets, no settings I/O).
- Reorder only by grouping existing options; no settings renamed/removed (settings keys are persisted).
- Dialog 840×620 min, remembers size.
**Verify:** change & persist 15 representative settings (restart), reset-to-default, keyboard shortcuts tab (heaviest widget), theme switching; open time. **Perf gate:** Preferences open ≤ baseline +20 ms.

### Phase 9: Chat UI (agent panel look and in-chat popups)

Files: `src/chat_ui/chat.css`, `index.html`, targeted `chat.js` render functions, `src/plan_ui/`, `ai_chat_ui.py` (theme push only), `chat_web_view.py`.
- **Layout:** centred 720px column (fluid below that), header row = chat tabs (Cursor-style flat tabs with `+` and `…`), history drawer (clock icon) listing past chats grouped Pinned / Today / Last 7 days with relative ages; per-chat pin/rename/delete in a `…` menu.
- **Messages:** user = `bubble` (12px radius, no border); assistant = bare text, line-height 1.6, code blocks 8px radius with header (language + copy), inline code chip; headings semibold, max 18px; lists tight; links accent.
- **Status line:** "Worked for 19s" / "Thinking…" quiet muted row, collapsible reasoning.
- **Tool rows** (the thing that currently reads like a prompt dump): one-line rows: icon, verb + object ("Trimmed clip 'broll_main'"), muted result, chevron to expand details; grouped consecutive tool calls under a summary ("Made 6 edits"), consistent with the `tool_rows` tests; show a small timeline-chip for clips touched (links to select in timeline).
- **Plan card** (Cursor's plan mode): bordered card with title, checklist steps (done/active/pending), collapsed by default after completion, "Build" primary button; reuse `plan_ui` data.
- **Approvals/permission popups** (Cursor-style): inline card above the composer, not a modal: action summary, scope ("Delete 3 clips"), `Allow` (primary) / `Allow always` / `Reject`, keyboard `Enter`/`Esc`; one at a time, queued. Hook to the existing approval gate (`tests/test_approval_gate.py`); **no change to gate semantics**.
- **Composer:** one rounded (12px) box: attachments chips on top, auto-growing textarea (max 8 lines), bottom bar left = mode (Agent/Ask/Plan) + **agent/model picker** (Phase 10), right = attach, send/stop (stop replaces send while streaming). `@` mention popup for clips/files/tracks and `/` command popup, both the shared popup recipe from Phase 3. Placeholder short and literal. Empty state = 3 short suggested prompts, no hero art.
- **Streaming perf:** batch DOM updates per animation frame, append-only text nodes for streaming, markdown re-render of only the last block, `content-visibility`/`contain`, virtualise > 300 messages if scroll test fails budget, no CSS filters/shadows.
- Keep Qt/web token parity (`test_chat_design_tokens.py`), enter-key/edit-keys/select-copy/scroll-pin/undo-routing tests green; update any selectors the CSS rename touches.
**Verify:** new chat, stream, tool rows expand/collapse, approval allow/reject, plan build, attach, `@`/`/`, resume old chats, copy, scroll pin, long history, DPI 125%. **Perf gate:** the chat row of the budget table.

### Phase 10: Agent picker and multi-agent flow (Zenvi Assistant, Claude Code, Codex, Hermes, OpenCode, …)

Files: `agent_selector_button.py`, `agent_panel.py`, `main_window.py` (remove toolbar button), `ai_chat_ui.py` (`BACKENDS`/`CLI_RUNNERS` unchanged), `chat.js`/`chat.css`.
- **Move it where Cursor puts the model/agent choice:** inside the composer's bottom-left, next to the mode selector. The toolbar button and its 800 ms ink animation are deleted (less code, no animation timer).
- Closed state: `⚙︎ Zenvi Assistant ▾` as a plain 24px chip, muted text, hover fill. Popup: the Phase 3 popup recipe, 280px wide, search field at top (appears when > 5 entries), sections **Zenvi** (Zenvi Assistant, always first, check on the active one) and **Connected agents** (Claude Code, Codex, Hermes, OpenCode… every entry from `CLI_RUNNERS`, so future runners appear automatically), then **Not connected** group with a muted "Connect" action per runner (reuses `_on_connect_requested`, detection results and error text), footer "Manage agents…" opening Preferences > AI & Agents. Status = small coloured dot (green connected / grey not detected / amber connecting), version in muted text, no paragraphs.
- Keyboard: `Ctrl+/` opens, arrows/Enter/Esc/type-to-filter; `Ctrl+Shift+N` new chat with the current agent.
- Per-chat agent: the chip shows the agent of the *active tab*; switching creates no state loss (same `sync_from_chat` behavior); new tab inherits the last-used agent.
- Multiple agents at once: chat tabs show a tiny agent glyph; history drawer shows agent per chat; background tabs show a quiet spinner while working.
- No behavior change in how backends run; only presentation and the entry point.
**Verify:** switch agent mid-project, connect/disconnect flows, missing-CLI error states, keyboard-only use, two agents concurrently, theme change (the button was previously reparented by `toolbar.clear()`; confirm no leak/crash after removal). Update/replace affected tests (`tests/` for selector/panel) in the same change.
**Perf gate:** window creation time (one fewer custom-painted widget), idle CPU = baseline.

### Phase 11: Panel layout modes + collapse (optional, behavioral: see Question 3)

Only if approved. Files: `classes/docking.py`, `main_window.py`, settings.
- **Editor view** and **Agent view** as two saved dock layouts (Qt `saveState`/`restoreState`), toggled from the title bar. Agent view: past chats left, chat centre-left, preview centre-right, timeline bottom. Editor view: media left, preview centre, timeline bottom, chat collapsed.
- One-click collapse/expand for every region with `Ctrl+B` (left), `Ctrl+J` (timeline), `Ctrl+Alt+B` (chat) shortcuts and edge handles; layouts persist per mode.
- Risk is higher (dock restore across versions): guard with a layout-version key and fall back to the default layout on mismatch. Ships behind the layout toggle, default = Editor view.
**Verify:** switch modes 50×, resize/restart persistence, multi-monitor, corrupt layout recovery. **Perf gate:** mode switch < 100 ms, no preview flicker.

### Phase 12: Dialog sweep, polish, regression, ship

- Remaining dialogs, one pass each against the shared recipe: Export, Export Clips, File Properties, Title Editor, Animated Title, Add to Timeline, Cutting, Profile, Region, Process Effect, Color Grade, About, Login, Update panel, Index panel, Engine runtime, Cloud sync, Integrations. Only QSS/object-name/spacing; no logic.
- Cross-cutting: focus rings on every control, disabled states, hover/pressed parity, scrollbars everywhere, icons audit (one weight), copy audit (short, literal, no AI-flavoured filler), 100/125/150/200% DPI sweep, Windows light/dark OS setting, high-contrast sanity.
- Full automated: `pytest tests/`, `ruff check src/classes/`, `pyright`, real-Qt suite, legacy `src/tests/` integration scripts as CI's `build` job does.
- Full perf table vs baseline; paste numbers in the PR.
- Before/after sheet for every phase; PR description per `docs/PR_FORMAT.md` with the manual test checklist a human runs.
- Delete my temporary launch scripts; keep only what the repo wants.

---

## 3. Per-phase loop (what "test and fix until ready" means concretely)

1. Implement the smallest slice. 2. `ruff` + `pytest tests/` (+ `ZENVI_REAL_QT=1` for touched widgets). 3. Launch from source (Phase 0.2 launcher). 4. Capture the same named screenshots as the baseline folder; produce a side-by-side (before | after | Cursor ref) and judge it against SPEC values by measuring pixels, not by eye alone. 5. Run the phase checklist by driving the app (click helpers); anything I cannot drive is written into a human checklist and flagged as unverified. 6. Run the phase perf gate vs baseline. 7. Any failure → fix → repeat from step 2. Advance only when every box is green. A regression test is added for each bug found.

## 4. Things I will not do

- Electron, a webview for timeline/preview/settings/popups, a frameless custom title bar, drop shadows/blur, new animations, new settings, a new docking engine, mass rewrites of the 126 `QMessageBox` call sites, or changes to `UpdateManager`, tool handlers, libopenshot, or persisted settings keys.

## 5. Open questions (defaults in bold so I can proceed if you say "go")

1. ~~WIP carried over~~ resolved: the redesign is isolated in its own worktree from `64f2b5598`; the other agent's work was left where it was.
2. **Surface colour:** **Cursor-style charcoal around the editor, near-black only for preview/timeline canvas**, or keep the full true-black look?
3. **Layout modes (Phase 11):** **include Editor/Agent view + collapsible regions at the end**, or limit this work to look-and-feel?
4. **Title bar:** **keep the native frame but dark it (DWM)**, or build a custom frameless Cursor-style bar (more work, snap/accessibility risk)?
5. **Project Files default:** **compact list with grid toggle**, or keep the thumbnail grid as default?
6. **Agents to show in the picker:** I read the list from `CLI_RUNNERS` (Claude Code and Codex confirmed in the docstring; Hermes/OpenCode not found in `agent_panel.py` and need checking against `agent_runners.py`). Are Hermes and OpenCode meant to be there now?
