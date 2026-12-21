---
name: Ternvault
description: A coastal field guide for a personal file library and its Android app.
colors:
  sea: "#112d53"
  action: "#2057cf"
  action-hover: "#1545aa"
  current: "#295490"
  ink: "#142942"
  muted: "#536a80"
  line: "#dfe6ee"
  mist: "#f3f7fa"
  surface: "#ffffff"
  warning: "#9f3a28"
  images: "#3359c8"
  audio: "#7635aa"
  video: "#b13253"
  documents: "#126c5c"
  other: "#4a5a78"
  folder: "#276cce"
  night-surface: "#101d2d"
  night-action: "#a6c9ff"
  night-on-action: "#09284c"
typography:
  headline:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "30px"
    fontWeight: 790
    lineHeight: 1.3
    letterSpacing: "-1px"
  title:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 760
    lineHeight: 1.5
    letterSpacing: "-0.45px"
  body:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.5
  filename:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 680
    lineHeight: 1.5
  button:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 650
    lineHeight: 1.5
  label:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 650
    lineHeight: 1.5
  metadata:
    fontFamily: "Manrope, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.5
  digest:
    fontFamily: "monospace"
    fontSize: "13px"
    lineHeight: 1.6
rounded:
  field: "8px"
  control: "9px"
  search: "10px"
  preview: "12px"
  sample: "13px"
  dialog: "18px"
spacing:
  g: "clamp(22px, 3.2vw, 56px)"
  mobile-gutter: "16px"
  icon-gap: "9px"
  tools-gap: "10px"
  row-gap: "12px"
  row-inset: "14px"
  strip-gap: "18px"
  dialog-inset: "26px"
components:
  button-primary:
    backgroundColor: "{colors.action}"
    textColor: "{colors.surface}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: "9px 14px"
  button-primary-hover:
    backgroundColor: "{colors.action-hover}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.button}"
    rounded: "{rounded.control}"
    padding: "9px 14px"
  button-plain:
    textColor: "{colors.muted}"
    rounded: "{rounded.control}"
    padding: "7px"
  navigation-current:
    backgroundColor: "{colors.current}"
    textColor: "{colors.surface}"
    rounded: "{rounded.control}"
    padding: "11px 15px"
  search:
    backgroundColor: "{colors.mist}"
    textColor: "{colors.ink}"
    rounded: "{rounded.search}"
    height: "42px"
    padding: "0 13px"
  field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.field}"
    padding: "9px 11px"
  sample:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sample}"
    padding: "0"
  file-row:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    padding: "11px 14px"
  dialog:
    textColor: "{colors.ink}"
    rounded: "{rounded.dialog}"
    padding: "{spacing.dialog-inset}"
---

# Design System: Ternvault

## Overview

**Creative North Star: "Coastal field guide"**

Ternvault gives each file two ways to be found. The contact sheet shows what the file looks like. The directory below it lines up names, dates and sizes for a closer comparison.

The folded wings of the tern and the straight edges of the illustrated coastline carry across to the phone. In the library, the landscapes belong to the sample files. A person's own files supply the pictures in their vault.

**Key Characteristics:**

- A deep blue frame around a quiet reading surface.
- Wide previews with the filename on a separate line below the image.
- Consistent file icons and tabular numbers down the directory.

## Colors

Deep sea blue anchors navigation, while brighter blues identify actions and cool greys separate rows.

### Primary

- **Sea** (#112d53) surrounds sign-in and fills the navigation rail and Android app bar.
- **Action blue** (#2057cf) fills primary controls. Hover deepens it to #1545aa. The current page uses a separate blue (#295490).
- **Night blue** (#101d2d) fills the Android dark surface. Primary controls switch to pale blue (#a6c9ff) with dark lettering (#09284c).

### Secondary

The file type determines the icon colour and its pale background. The storage bar uses brighter colours on the dark rail.

| Type | Icon | Background | Storage segment |
| --- | --- | --- | --- |
| Images | #3359c8 | #e5edff | #86baff |
| Audio | #7635aa | #f1e6ff | #bc9afa |
| Video | #b13253 | #ffe5ec | #f6a6ae |
| Documents | #126c5c | #dcf6ed | #83e3c4 |
| Other | #4a5a78 | #eef2fb | #dae8fe |

Folders use a filled blue silhouette (#62a5ff) with a darker edge (#357dde) on #e6f2ff. Rust (#9f3a28) marks sign-in and dialog errors.

### Neutral

Ink (#142942) carries filenames on white. Slate (#536a80) carries dates and sizes. Mist (#f3f7fa) groups search and column controls. Fine lines (#dfe6ee) separate the toolbar and outline controls.

## Typography

The web interface uses locally bundled Manrope with system-ui and sans-serif fallbacks. Its variable weights distinguish a filename from its neighbours even when both use the same size. Tabular numerals align file sizes.

### Hierarchy

- **Page heading** uses compact spacing (30px, 790, 1.3 line height, −1px tracking). Section titles step down to 18px at 760 with −0.45px tracking.
- **Body and actions** share a 14px size and 1.5 line height. The body uses weight 400, buttons 650 and filenames 680.
- **Details** use 13px for dates, sizes and form labels. Caption sizes and folder counts use 12px. The file digest uses 13px monospace with 1.6 line height.
- **Android** uses native text styles with a 27sp bold heading, 22sp brand, 16sp body and actions, and 14sp status text.

**The Filename Rule.** Give the filename the flexible column. Truncate it to one line in the directory and let it wrap in the open file.

## Layout

On desktop, the rail takes 19vw within a 216–266px range. The toolbar stays above an independently scrolling library. Search and the page heading share the same left inset. Three equal recent files sit 18px apart. Below them, the name takes the available space after the date (22%), size (15%), final icon (24px) and gaps. Grid view fills the width with tiles at least 165px wide.

| Web width | Adaptation |
| --- | --- |
| Up to 1040px | Hide the shortcut hint and caption sizes. Tighten the strip gap to 12px. |
| Up to 860px | Move navigation behind the menu below a 65px toolbar. Show the demo label beside the title when applicable. |
| Up to 620px | Use 16px gutters and 25px and 17px headings. Snap recent files horizontally at the smaller of 73vw and 310px. Omit the date column and use two grid columns. |

Android places one scrolling column below a 72dp app bar. Centre the content within 520dp and keep at least 24dp on either side. Text and buttons follow a 14dp vertical interval.

## Elevation & Depth

Rows share a flat surface. Their fine dividers extend across the list. Recent files lift slightly, and an open dialog dims the library behind it (#0f233c63).

### Shadow Vocabulary

- Recent files use two soft edges (`0 3px 12px #0a294611, 0 1px 3px #0a29461c`).
- Dialogs and the inspector cast the widest shadow (`0 20px 80px #00000032`).
- The mobile rail casts a shadow toward the workspace (`8px 8px 24px #10284c32`). A transient notice uses `0 8px 25px #14294226`.

## Shapes

Controls and thumbnails share a 9px radius. Larger previews round to 12px, recent files to 13px and centred dialogs to 18px. The full-height inspector meets the viewport with square edges. The circular vault initial distinguishes the switcher from rectangular file thumbnails. Most outline icons use a 19px box and round stroke ends.

## Components

### Navigation

The switcher keeps the vault name above its mode. In the rail, use 11px by 15px padding around each destination. Hover adds translucent white. The current page combines a blue fill, white text at weight 730 and a cyan icon.

### Buttons and fields

Primary actions use white text on blue. Secondary actions use a white surface with a fine outline and a mist hover. Plain controls use a 7px inset and turn blue on hover. Buttons change colour over 160ms. A busy disabled button shows a wait cursor and 60% opacity.

Search groups the icon, input and shortcut in a single 42px field with a 2px focus outline (#79b0ff). Other keyboard controls use a 3px outline (#3a99fa) offset by 2px. Form fields use a 1px border (#cdd9e6) and leave space below for error text.

Android file lists pair a document icon with a bold path and a smaller size and time. The selected tab uses the secondary surface. Primary Android actions span the column with 16dp corners and a minimum height of 52dp. The secondary action pairs blue lettering with a pale background (#eaf1fc) that darkens to #203958 in night mode.

### Recent files and directory

Each recent file is a single button. Crop the cover to 2.22:1 and place its icon, name and size in the caption with 14px padding. Hover changes the caption surface to mist. A directory row keeps its 38px thumbnail beside the filename in a minimum height of 62px. Hover colours the entire row (#f0f7ff).

### Inspector and prompts

The inspector opens from the right at up to 485px wide. The preview sits above the details, with media capped at 43vh and actions wrapping below. The reveal takes 230ms from an 18px horizontal offset. Short prompts centre within 440px or 94% of the viewport, whichever is smaller.

## Do's and Don'ts

### Do:

- **Do** keep a 12px gap between desktop directory columns so sizes and dates stay easy to compare.
- **Do** keep the 38px thumbnail visible when the date column disappears.
- **Do** show the temporary demo label beside the page heading when the rail collapses.

### Don't:

- **Don't** place filenames over artwork. Keep the full 2.22:1 cover available for the file.
- **Don't** repeat the contact sheet shadow on directory rows. Use the 1px divider.
- **Don't** run the 230ms drawer reveal or button transitions when the user requests reduced motion.
