# Zenvi UI spec: "Cursor, for video"

Single source of truth for the redesign. Colours live in `src/themes/cosmic/tokens.py`; `src/chat_ui/chat.css`
mirrors them (`tests/test_chat_design_tokens.py` enforces equality). Nothing here is a second implementation.

Reference: live Cursor capture, 2026-11-17 (sampled pixels). Baseline: Zenvi 1.3.0.

## 1. Colour

Charcoal chrome; near-black only where footage is judged (preview stage, timeline tracks).

| Token | Value | Use | Cursor ref |
|---|---|---|---|
| `bg` | `#141414` | window floor, title/menu row, sidebar, rail, inactive tabs | sidebar/title `#141414` |
| `surface` | `#181818` | panels, chat canvas, active tab | editor/chat `#181818` |
| `raised` | `#1f1f1f` | menus, popovers, cards, user bubble, composer | bubble `#1f1f1f` |
| `hover` | `#252525` | hover and selected row fill | selected row `#252525` |
| `active` | `#2a2a2a` | pressed | n/a |
| `stage` | `#050505` | preview stage, timeline track area | Zenvi-specific |
| `line` | `#242424` | hairlines between panels and rows | divider `#242424` |
| `line_strong` | `#303030` | control and popup borders | n/a |
| `text` | `#e4e4e4` | primary text | n/a |
| `text_muted` | `#9a9a9a` | secondary text, idle icons | n/a |
| `text_faint` | `#6b6b6b` | captions, shortcuts, placeholders | n/a |
| `accent` | `#3a72f5` | focus ring, progress, links, selected-clip outline only | n/a |
| `accent_soft` | `rgba(58,114,245,.16)` | selection tint | n/a |
| `primary` / `primary_text` | `#e4e4e4` / `#141414` | the one main action per view | light-on-dark button |
| `danger` / `success` | `#f04438` / `#3ccf6e` | state only | n/a |
| `playhead` | `#ff4a3d` | playhead line only | n/a |

Final values are confirmed against Cursor DevTools in P0.2; changes go through this table first.

Contrast gates (script-checked): body text ≥ 4.5:1, UI components and icons ≥ 3:1 on their surface.

## 2. Type

One family (bundled Inter, weights 400/500/600 only). Painted widgets and the chat webview use the same
family and sizes via tokens.

| Role | Size | Weight | Notes |
|---|---|---|---|
| UI body / labels / menu items | 13px | 400, labels 500 | default |
| Secondary, descriptions, tabs | 12px | 400/500 | `text_muted` |
| Caption, timecode, badges | 11px | 400/500 | `text_faint`; timecode uses a mono face |
| Chat body | 14px / 1.6 | 400 | 720px max column |
| Section titles | 13px | 600 | no all-caps |

## 3. Shape and space

- Radius: 6px controls, 8px menus/cards/popovers, 12px chat bubbles and composer.
- Borders: 1px hairlines only (`line` between regions, `line_strong` on controls/popups). No shadows, glow,
  gradients or blur anywhere.
- Spacing: 4px base, 8px rhythm. Control height 28px. List rows 28px (compact) / 36px (sidebar, settings 52px).
- Hit targets ≥ 28px.

## 4. Icons

One line-icon set, 1.5px stroke, 16px (inline) and 20px (rail). `text_muted` at rest, `text` on hover, accent never.
Recoloured by the theme loader, not duplicated per colour.

## 5. State matrix (every interactive control)

| State | Fill | Border | Text/icon |
|---|---|---|---|
| Rest | transparent (ghost) / `raised` (secondary) | none / `line_strong` | `text_muted` |
| Hover | `hover` | unchanged | `text` |
| Pressed | `active` | unchanged | `text` |
| Focus (keyboard) | unchanged | 1px `accent` ring | unchanged |
| Selected | `hover` (rows) / `accent_soft` (clips) | none / 1px `accent` (clips) | `text` |
| Disabled | unchanged | unchanged | `text_faint`, no hover |
| Primary button | `primary` | none | `primary_text` |
| Destructive button | transparent | 1px `danger` | `danger` |

Motion: none by default. Hover is an instant fill change. Chat-only: opacity/transform ≤ 120 ms.

## 6. Components (recipes)

- **Popup** (menus, context menus, dropdowns, tooltips, `@`/`/` palettes): `raised`, 1px `line_strong`,
  8px radius, 4px padding, items 28px with 6px radius and `hover` fill, shortcuts right-aligned `text_faint`,
  separators 1px `line`.
- **Card** (settings, plan, approval): `raised`, 1px `line`, 8px radius; muted 11px group label above.
- **Tab** (chat, docks): flat; active = `surface`, inactive = `bg`; close icon only on active/hover.
- **List row**: 28px, 6px radius selected fill `hover`, secondary text right-aligned `text_faint`.
- **Scrollbar**: 8px, transparent track, thumb `line_strong` visible on hover.

## 7. Never

Drop shadows, blur, gradients, glow, emoji or sparkle glyphs in chrome, filler copy, new animations/timers,
new webviews, accent used as decoration.

## 8. Baseline observations (Zenvi 1.3.0, 1920x1200 at 125% DPI)

- Light native title bar (`#f1f3f9`) over a `#000` app; Preferences and file dialogs use a light/pink title bar.
- Two chrome rows (menu bar, then a 4-icon toolbar) before content; agent button `Zenvi Assistant →` at far right.
- Project Files: 128px thumbnail cards with a blue 1px border; "Music Gen" form pinned beneath the bin.
- Timeline: toolbar, zoom scrubber, ruler, 5 tracks, `Track N` labels at ~13px.
- Chat: right dock ~400px, flat tabs, composer bottom bar `Plan | Agent | model | mic ... send`.
- Agent popup: radio rows, two-line descriptions, navy selected row, `Connect`/`Sign in` buttons, footer link
  "Model is set in the chat panel".
- Model menu: search + list with provider icons and `New/High/Medium` tags.
- Preferences: search field and horizontal tab strip (General/Preview/Timeline/Autosave/Cache/Debug/Keyboard/
  Performance/...), label-left control-right rows.

## 9. Known exceptions

- OS-owned common dialogs (the Windows Open/Save file dialogs) are drawn by Windows, not Qt, and stay light.
  Replacing them with Qt's own dialog would change behaviour and add cost, so they are left alone.
