# Typography System & Tokens

This document specifies the typography system for the AI CV Screening application. It defines the typefaces, typographic scale, tokens, and contrast standards used across all light and dark interfaces.

---

## 1. Typefaces

| Role | Font Family | Source | Usage |
| :--- | :--- | :--- | :--- |
| **Primary Sans** | `'Geist Sans', 'Inter', system-ui, -apple-system, sans-serif` | Self-hosted (`@fontsource/geist-sans`) | Headings, UI labels, buttons, navigation, table data, scores |
| **Drawer Score Serif** | `'Newsreader', Georgia, serif` | Self-hosted (`@fontsource/newsreader`) | **Only** for the large score number in the candidate drawer (weight 300–400) |

- **Offline-ready**: Loaded via `@fontsource` packages bundled directly into the Vite build. No external Google Fonts CDN or runtime network calls.
- **No Monospace for Scores**: All score numbers use the primary sans with `font-variant-numeric: tabular-nums` (`tabular-nums`) to ensure vertical alignment without code-like styling.

---

## 2. Typographic Scale & Tokens

All typography classes are defined as semantic Tailwind classes and CSS custom properties. **No element in the app renders below 12px.**

| Token | Class | Size | Weight | Line Height | Letter Spacing | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `--type-page-title` | `text-page-title` | `28px` (`1.75rem`) | `600` (SemiBold) | `1.2` | `-0.02em` | Main view / page title |
| `--type-section-title` | `text-section-title` | `16px` (`1rem`) | `600` (SemiBold) | `1.3` | `-0.01em` | Section headers, card titles, drawer candidate name |
| `--type-body` | `text-body` | `14px` (`0.875rem`) | `400` (Regular) | `1.55` | `normal` | General content, descriptions, summaries, modal text |
| `--type-table-body` | `text-table-body` | `14px` (`0.875rem`) | `400` / `500` | `1.4` | `normal` | Candidate names (`500`), table cells, job titles |
| `--type-score` | `text-score` | `15px` (`0.9375rem`) | `600` (SemiBold) | `1` | `normal` | Inline table & card scores (tabular numbers) |
| `--type-secondary` | `text-secondary` | `13px` (`0.8125rem`) | `400` (Regular) | `1.4` | `normal` | Subtitles, emails, metadata, timestamps, badges |
| `--type-caption` / Table Header | `text-caption` | `12px` (`0.75rem`) | `500` (Medium) | `1.3` | `normal` | Table headers (sentence case, NOT uppercase), micro-tags |
| `--type-drawer-score` | `text-drawer-score` | `38px` (`2.375rem`) | `350`–`400` (Light Serif) | `1` | `-0.02em` | Primary candidate drawer overall score |

---

## 3. Contrast & Color Tokens

Text colors ensure a minimum contrast ratio of **4.5:1** against backgrounds in both light and dark modes:

| Semantic Token | Light Mode Value | Dark Mode Value | Min Contrast |
| :--- | :--- | :--- | :--- |
| `text-ink` | `#1A1A17` | `#EAE7E1` | > 12:1 (high contrast body/titles) |
| `text-ink-muted` | `#5C5850` | `#B5B1A8` | > 5.2:1 (accessible secondary text) |
| `text-ink-faint` | `#767269` | `#969288` | > 4.6:1 (subtle borders/placeholders) |
| `accent` | `#1F5D50` | `#34A08B` | > 4.8:1 (brand accent & interactive) |

---

## 4. Spacing & Rhythm (8px Grid)

- **Page Header**:
  - `margin-bottom: 24px` (3 × 8px)
  - Title and subtitle separated by `4px–6px`
  - Subtitle is concise (under 10 words)
- **Table Data Density**:
  - Headers: `py-2.5 px-3.5`, `12px`, weight `500`, sentence case, muted ink
  - Candidate row: `py-2.5 px-3.5`, names `14px / 500`, emails `13px / text-ink-muted`
  - Scores: `15px / 600 tabular-nums` with `/100` in `12px / text-ink-muted`
- **Candidate Drawer**:
  - Big score: `text-drawer-score font-serif` at light weight `350-400`
  - Verdict badge directly adjacent or beneath
  - Sub-score rows: `13px` label with `13px tabular-nums` and a `3px` thin accent bar.
