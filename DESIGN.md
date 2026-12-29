---
name: FaceFinder
description: Find one chosen person with many phone cameras.
colors:
  foam: "#E3FDFD"
  ice: "#CBF1F5"
  aqua: "#A6E3E9"
  sea: "#71C9CE"
  deep: "#1F6F74"
  deep-hover: "#185A5E"
  ink: "#12393C"
  ink-muted: "#4F7173"
  white: "#FFFFFF"
  line: "rgba(31, 111, 116, .12)"
  line-strong: "rgba(31, 111, 116, .22)"
  tint: "rgba(166, 227, 233, .3)"
  tint-soft: "rgba(166, 227, 233, .16)"
  glass: "rgba(255, 255, 255, .5)"
  glass-strong: "rgba(255, 255, 255, .78)"
  glass-edge: "rgba(255, 255, 255, .85)"
  ok: "#1B6469"
  ok-bg: "rgba(113, 201, 206, .3)"
  warn: "#8F5410"
  warn-bg: "rgba(244, 177, 94, .24)"
  warn-dot: "#E0A040"
  off: "#587476"
  off-bg: "rgba(18, 57, 60, .07)"
  off-dot: "#9DB3B4"
  danger: "#A23A2C"
  danger-bg: "rgba(162, 58, 44, .1)"
  found: "#2F5D3A"
typography:
  found:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "36px"
    fontWeight: 700
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "24px"
    fontWeight: 650
    lineHeight: "32px"
    letterSpacing: "-0.015em"
  stat:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "28px"
    fontWeight: 650
    lineHeight: "36px"
    fontFeature: "tnum"
  brand:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "17px"
    fontWeight: 650
    letterSpacing: "-0.01em"
  section:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "15px"
    fontWeight: 600
  body:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    letterSpacing: "0.02em"
  badge:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "12px"
    fontWeight: 600
  table-head:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    letterSpacing: "0.06em"
  mono:
    fontFamily: "ui-monospace, SF Mono, Menlo, Consolas, monospace"
    fontSize: "13px"
rounded:
  thumb: "6px"
  sm: "10px"
  md: "16px"
  lg: "22px"
  pill: "999px"
spacing:
  s1: "4px"
  s2: "8px"
  s3: "12px"
  s4: "16px"
  s5: "24px"
  s6: "32px"
  s7: "48px"
components:
  button:
    backgroundColor: "{colors.glass-strong}"
    textColor: "{colors.deep}"
    typography: "{typography.body}"
    rounded: "{rounded.pill}"
    padding: "0 16px"
    height: "36px"
  button-hover:
    backgroundColor: "{colors.white}"
  button-primary:
    backgroundColor: "{colors.deep}"
    textColor: "{colors.white}"
    typography: "{typography.body}"
    rounded: "{rounded.pill}"
    padding: "0 16px"
    height: "36px"
  button-primary-hover:
    backgroundColor: "{colors.deep-hover}"
  button-danger:
    backgroundColor: "{colors.glass-strong}"
    textColor: "{colors.danger}"
    rounded: "{rounded.pill}"
    padding: "0 16px"
    height: "36px"
  button-danger-hover:
    backgroundColor: "{colors.danger-bg}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.deep}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "32px"
  button-start:
    backgroundColor: "{colors.deep}"
    textColor: "{colors.white}"
    rounded: "{rounded.pill}"
    height: "48px"
    width: "100%"
  field:
    backgroundColor: "rgba(255, 255, 255, .7)"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.pill}"
    padding: "0 16px"
    height: "36px"
  header-bar:
    backgroundColor: "{colors.glass}"
    rounded: "{rounded.pill}"
    padding: "0 12px 0 16px"
    height: "60px"
  tab:
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.pill}"
    padding: "0 16px"
    height: "32px"
  tab-current:
    backgroundColor: "{colors.white}"
    textColor: "{colors.deep}"
  badge:
    backgroundColor: "{colors.ok-bg}"
    textColor: "{colors.deep}"
    typography: "{typography.badge}"
    rounded: "{rounded.pill}"
    padding: "2px 10px"
  pill-ok:
    backgroundColor: "{colors.ok-bg}"
    textColor: "{colors.ok}"
    typography: "{typography.badge}"
    rounded: "{rounded.pill}"
    padding: "2px 10px"
  pill-warn:
    backgroundColor: "{colors.warn-bg}"
    textColor: "{colors.warn}"
    typography: "{typography.badge}"
    rounded: "{rounded.pill}"
    padding: "2px 10px"
  pill-off:
    backgroundColor: "{colors.off-bg}"
    textColor: "{colors.off}"
    typography: "{typography.badge}"
    rounded: "{rounded.pill}"
    padding: "2px 10px"
  panel:
    backgroundColor: "{colors.glass}"
    rounded: "{rounded.lg}"
    padding: "24px"
  stat-card:
    backgroundColor: "{colors.glass}"
    typography: "{typography.stat}"
    rounded: "{rounded.md}"
    padding: "16px 24px"
  table-head-cell:
    textColor: "{colors.ink-muted}"
    typography: "{typography.table-head}"
    padding: "12px"
  table-cell:
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    padding: "12px"
    height: "54px"
  segmented-checked:
    backgroundColor: "{colors.deep}"
    textColor: "{colors.white}"
    rounded: "{rounded.pill}"
    padding: "4px 12px"
  found-screen:
    backgroundColor: "{colors.found}"
    textColor: "{colors.white}"
    typography: "{typography.found}"
  login-card:
    backgroundColor: "{colors.glass}"
    rounded: "{rounded.lg}"
    padding: "32px"
    width: "380px"
---

# Design System: FaceFinder

## Overview

**Creative North Star: "The Glass Control Room"**

FaceFinder is an operator's console built from frosted glass laid over cool, shallow water. The admin watches many phones at once, so the screen stays quiet: pale aqua light behind, white glass panels in front, dark teal ink for everything that must be read or pressed. Status sits where the eye expects it, numbers line up in their columns, and the only thing allowed to break the calm is a match.

The mood is precise and trustworthy. Precise means tidy alignment, one spacing scale, exact numbers in tables that read like instruments. Trustworthy means sober and careful, never playful, because this is a tool that points cameras at people. The phone pages share the same glass and ink, simplified to one column for a person holding the phone in one hand.

The site must not look vibe coded: no template gradients on buttons, no decorative icons, no filler cards, no emoji. Every element earns its place with data or an action. Earlier palettes (brown, teal, amber, blue) are kept in `docs/mockups/` for reference and are not part of this system.

**Key Characteristics:**
- Frosted white glass panels on a fixed aqua wash.
- Deep Teal is the one strong colour; the four aqua colours are light and atmosphere only.
- Pills for everything you press, rounded rectangles for everything that holds content.
- Tables with small-capital headers and tabular numbers.
- A forest-green FOUND screen that belongs to no other part of the site.
- No motion: states change instantly.

## Colors

A pale aqua palette (Foam, Ice, Aqua, Sea) used as light and atmosphere, anchored by one dark Deep Teal for ink and action.

### Primary
- **Deep Teal** (#1F6F74): the only colour strong enough to read on the pale background. Primary buttons, links, the current tab's text, the focus ring, the checked segment, the role and count badges' text, the Online dot and the brand mark. Darkens to Deep Teal Hover (#185A5E) under the pointer.

### Secondary
- **Sea** (#71C9CE): hover edges on buttons and fields, the border of the running-search panel, the lower-right wash of the page background, and the default stat dot.
- **Aqua** (#A6E3E9): tints, never fills you read on. The tab track (30% alpha), table row hover (16% alpha), and the upper-left wash of the page background.
- **Ice** (#CBF1F5): the bottom of the page gradient; expanded History rows at 35% alpha.
- **Foam** (#E3FDFD): the top of the page gradient and the glyph inside the brand mark.

### Neutral
- **Ink** (#12393C): body text, headings, numbers.
- **Ink Muted** (#4F7173): secondary text, labels, hints, table headers, inactive tabs.
- **Lines** (rgba(31, 111, 116, .12); stronger rgba(31, 111, 116, .22)): row dividers and toolbar rules; the stronger one outlines buttons, fields and the segmented control.
- **Glass** (white at 50%, 78% for buttons and the segmented control, 85% for edges): the material of every panel.

### Status
- **Online** (#1B6469 on rgba(113, 201, 206, .3)), **Lost** (#8F5410 on rgba(244, 177, 94, .24), dot #E0A040), **Offline** (#587476 on rgba(18, 57, 60, .07), dot #9DB3B4), **Danger** (#A23A2C on rgba(162, 58, 44, .1)) for delete actions and error messages.
- **Found** (#2F5D3A): the full-screen match alert on the phone, and nothing else.

### Named Rules
**The Pale Palette Rule.** Foam, Ice, Aqua and Sea are never text or the fill of something you read on; they are too pale. Anything a person must read or press uses Deep Teal, Ink or Ink Muted.

**The Green Means Found Rule.** The FOUND screen is forest green (#2F5D3A), outside the aqua family, so a match can never be mistaken for the theme. No other element uses it.

**The Status Pair Rule.** A status is always a dark text colour on its own translucent background, with a dot and a word (Online, Lost, Offline). Colour never carries the meaning alone.

## Typography

**Body Font:** Inter, falling back to ui-sans-serif, system-ui, -apple-system, Segoe UI and Roboto. No web font is loaded, so most phones show their own system face (San Francisco on iPhone, Roboto on Android); every layout must hold in any of them.
**Mono Font:** ui-monospace, SF Mono, Menlo, Consolas, for device IDs and the phone link.

### Hierarchy
- **Found** (700, 36px, -0.01em): the FOUND title on the phone's match screen. Its score line is 20px.
- **Title** (650, 24px, 32px line, -0.015em): one page heading per page. The login card and running-search name use a 20px, 28px-line version.
- **Stat** (650, 28px, 36px line, tabular figures): the numbers on the Phones count cards.
- **Brand** (650, 17px, -0.01em): the FaceFinder wordmark in the header and on the login card.
- **Section** (600, 15px): panel toolbar headings.
- **Body** (400, 14px, 1.5 line): everything else, including buttons (500) and tabs (500). The phone's Start button and state line step up to 16px.
- **Label** (400, 12px, 0.02em): small captions such as the stat labels and hints.
- **Badge** (600, 12px): the role badge, count badges and status pills.
- **Table Head** (600, 11px, 0.06em, uppercase): column headers only.
- **Mono** (13px): device IDs under phone names; the phone link uses the 14px body size.

### Named Rules
**The Tabular Numbers Rule.** Every number that can change (counts, stats, table cells, the FOUND detail) uses tabular figures, so columns never jitter as values update.

## Layout

- **Page:** content is centred at most 1200px wide with 32px top, 24px side and 48px bottom padding. Phone pages narrow to 520px with 16px sides.
- **Spacing:** one 4px-based scale (4, 8, 12, 16, 24, 32, 48). Panels sit 24px apart; panel bodies have 24px padding; toolbars are at least 56px tall with 12px × 24px padding.
- **Grids:** Search uses two columns (2fr : 3fr), Users uses 1fr : 2fr, and the Phones count cards are four equal columns, all with 24px gaps (16px between cards).
- **Heights:** header 60px, controls 36px, tabs 32px, table rows 54px, the phone's Start button 48px, the login button 44px.
- **Header:** sticky, floating 12px from the top and 16px from the sides.
- **Breakpoints:** at 900px the two-column grids become one column and the count cards become two columns. At 640px the header wraps into a rounded card with the tabs on their own full-width row, the username hides, and toolbar fields go full width.

## Elevation & Depth

Depth comes from layered frosted glass over a fixed background: a top-to-bottom gradient from Foam to Ice, washed with Aqua light from the upper left and Sea light from the lower right. Every glass surface blurs what is behind it (24px blur, 160% saturation) and casts one soft teal shadow.

**Shadow Vocabulary**
- **Glass** (`0 1px 0 rgba(255, 255, 255, .95) inset, 0 12px 32px -14px rgba(31, 111, 116, .3)`): the header, panels, count cards, the camera frame and the login card. A bright inner top edge plus a low, diffuse teal drop.
- **Current tab** (`0 1px 2px rgba(31, 111, 116, .16), 0 0 0 1px rgba(31, 111, 116, .06)`): lifts the white pill of the current tab out of its track.

### Named Rules
**The One Glass Rule.** Every raised surface uses the same glass recipe (the `.glass` class): one blur, one edge, one shadow. Glass sits on the page background, never on other glass, and no surface gets a shadow of its own.

## Shapes

Fully rounded pills (999px) for everything interactive or small: buttons, fields, tabs and their track, badges, status pills, the segmented control and the header bar. Rounded rectangles for everything that holds content: panels, the camera frame and the login card (22px); count cards and the camera video (16px); the brand mark, file picker, snapshots, search photos and the QR code (10px); photo thumbnails (6px). Borders are always 1px. On narrow screens the header changes from a pill to a 22px card because it wraps to two rows.

### Named Rules
**The Pill-or-Panel Rule.** Things you press are pills; things that hold content are rounded rectangles. A control never gets a 10px or 16px corner, and a panel never becomes a pill.

## Components

### Buttons
Quiet glass pills that only turn solid for the one action that matters.
- **Default:** glass (white 78%), 1px stronger-line border, Deep Teal text, 36px tall, 16px sides. Hover goes white with a Sea border.
- **Primary:** solid Deep Teal with white text; hover darkens to #185A5E. One per form or page action.
- **Danger:** default shape with Danger text; hover adds a Danger border and the Danger tint. Used for delete and remove.
- **Ghost:** no background or border, 32px tall, 12px sides; hover shows Sea at 20%. For Log out, Close and the actions inside table rows; row deletes use Ghost with Danger text.
- **Start (phone):** primary, full width, 48px tall, 16px text.
- **States:** disabled at 55% opacity with a default cursor; keyboard focus is a 2px Deep Teal outline offset 2px. No pressed state is drawn.

### Fields
Pills of white at 70% with a 1px stronger-line border, Ink text, 36px tall, 16px sides; hover turns the border Sea; focus uses the Deep Teal outline. The narrow number field is 72px; the file picker is the one field with a 10px corner and auto height. Hints sit under the label in 12px Ink Muted; errors show as a Danger message line below the form.

### Segmented control
A glass pill track with a 1px stronger-line border and 2px inset; each option is a pill of 4px × 12px in Ink Muted. The checked option is solid Deep Teal with white text. Used to choose all phones or chosen phones.

### Navigation
A floating glass pill header: the brand mark (30px Deep Teal square, 10px corner, Foam face glyph) and the FaceFinder wordmark, then the tab track (Aqua at 30%, 4px inset), then the role badge, the username and Log out on the right. Tabs are 32px pills in Ink Muted; hover brightens them to Ink on white at 50%; the current tab is a white pill with Deep Teal text and the current-tab shadow, marked with `aria-current="page"`.

### Badges and status pills
- **Role and count badges:** Badge type, Deep Teal on Online tint, 2px × 10px (counts 0 × 8px). An empty count hides itself.
- **Status pills:** Badge type, a 6px dot in the text colour, then the word, on the status tint (Online, Lost, Offline).

### Count cards
Glass cards with 16px corners and 16px × 24px padding: an 8px status dot and a 12px label, then the number in Stat type. The dot is Deep Teal for Online, #E0A040 for Lost, #9DB3B4 for Offline and Sea for the current search.

### Panels and toolbars
Glass panels with 22px corners that clip their content. A toolbar row (Section heading, count badge, then actions or a search field pushed right) sits above the body, divided by a Line rule. The running-search panel swaps its edge for Sea at 90%.

### Tables
The signature component: data laid out like an instrument panel.
- Headers in Table Head type, Ink Muted, no background, a Line rule below.
- Cells 54px tall with 12px padding and 24px at the outer edges; Line dividers, none under the last row; row hover in Aqua at 16%.
- Numbers right-aligned; dates kept on one line; the device ID in Mono, Ink Muted, on its own line under the phone's name.
- Empty tables show one centred Ink Muted line with 48px padding.
- Expanded History rows open an inner table on Ice at 35%.
- Media in cells: thumbnails 40px (6px corners), snapshots 72 × 54px (10px corners), each with a glass edge.

### Phone camera
A glass frame (22px corners, 12px padding) holding the video at 3 : 4, at most 60% of the screen height, with 16px corners on a near-black teal (#0B2628) while it starts. Below it: the state line (16px, strong) and a 13px Ink Muted meta line, then the full-width Start button.

### FOUND screen
The one loud moment. A full-screen forest-green (#2F5D3A) overlay with white text: "FOUND" and the person's name in Found type, the match score at 20px with tabular figures, and "Tap to close" at 75% opacity.

### Login card
A centred glass card, at most 380px wide, with 22px corners and 32px padding: the brand, a 20px title, one plain sentence, the form, and a full-width 44px primary button.

## Do's and Don'ts

### Do:
- **Do** use the CSS variables in `web/facefinder_web/static/style.css` for every colour, space, corner and type size; a new value goes into `:root` first.
- **Do** use Deep Teal (#1F6F74) for the one primary action and for focus (2px outline, 2px offset).
- **Do** make anything pressable a pill (999px) and anything that holds content a rounded rectangle (22px panels, 16px cards, 10px media).
- **Do** keep spacing on the 4px scale (4, 8, 12, 16, 24, 32, 48) and controls at 36px tall.
- **Do** show status as a word plus a dot on its tint: Online #1B6469, Lost #8F5410, Offline #587476.
- **Do** use tabular figures for every number that changes.
- **Do** check every page at 375px wide as well as on a laptop; the header must wrap cleanly at 640px.

### Don't:
- **Don't** use Foam, Ice, Aqua or Sea for text or for the fill of a button; they are too pale to read on.
- **Don't** use the FOUND green (#2F5D3A) anywhere except the FOUND screen.
- **Don't** add a second shadow, blur or glass recipe, or put glass on glass.
- **Don't** add gradients to buttons, decorative icons, emoji or filler cards; the site must not look vibe coded.
- **Don't** rely on colour alone for status.
- **Don't** load a web font or assume Inter is present; layouts must hold in the phone's system face.
