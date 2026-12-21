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

<!-- impeccable:design-map -->
Name: Ternvault
Colors: primary: sea #112d53; secondary: warning #9f3a28; neutral: ink #142942; primary: action #2057cf; primary: action-hover #1545aa; primary: current #295490; primary: night-action #a6c9ff (+12 more in the sidecar)
Fonts: Manrope (headline, title, body, filename, button, label, metadata); monospace (digest)
Type sizes: headline 30px, title 18px, body 14px, filename 14px, button 14px, label 13px, metadata 12px, digest 13px
Spacing: g clamp(22px, 3.2vw, 56px), mobile-gutter 16px, icon-gap 9px, tools-gap 10px, row-gap 12px, row-inset 14px, strip-gap 18px, dialog-inset 26px
Radius: field 8px, control 9px, search 10px, preview 12px, sample 13px, dialog 18px
North Star: "Coastal field guide"
Rules:
- The Filename Rule. Give the filename the flexible column.
Don't:
- Don't place filenames over artwork.
- Don't repeat the contact sheet shadow on directory rows.
- Don't run the 230ms drawer reveal or button transitions when the user requests reduced motion.
Do:
- Do keep a 12px gap between desktop directory columns so sizes and dates stay easy to compare.
- Do keep the 38px thumbnail visible when the date column disappears.
- Do show the temporary demo label beside the page heading when the rail collapses.
Components (11): Navigation, Buttons and fields, Inspector and prompts, Upload, Cancel, Grid view, Library navigation, Vault search, Vault name, Recent file, Directory row
Full: .impeccable/design-full.md (read a section when you need its detail)
