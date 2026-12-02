# Changelog

## 1.4.0 (2026-12-02)

- **Installer rebuilt.** Branded wizard (ink + green artwork, PT-BR first), per-user install without
  an admin prompt, clean upgrades (closes and restarts a running copy, removes the old bundle), and an
  uninstaller that asks whether to keep your data. The build pins Python 3.12, stops on the first
  failing step, and self-tests the bundled exe (`--selftest`) before packaging.
- **Releases are automatic:** each push to `main` builds the installer; a version without a release is
  published as `v<version>`.

- **AI invoice reader.** PDF pages go to a vision-language model, which reads them like a person
  (layout, stamps, poor scans) and returns the fields as JSON. Much more accurate than OCR + rules.
  - Switchable providers and models in the new *Invoice reader* panel: **NVIDIA NIM** (free key; default
    Qwen3.5 VL 397B), **OpenRouter** free Qwen2.5-VL models, **Ollama** (Qwen-VL on your own PC, offline),
    or any **OpenAI-compatible** server. Type any model id, or load the provider's vision models with ↻.
  - The model's reading is merged over the text-layer parse: a checksummed NF-e/CT-e access key still
    wins, and dates/amounts that don't parse are ignored.
  - If the AI can't be reached, the local text + OCR reader takes over (can be turned off).
  - Rows read by the AI are tagged *· AI*; the raw JSON is kept in the logs folder.
  - No new dependency: HTTP uses the standard library.
- **New look: monochrome with a subtle green.** Cool mist-on-ink palette, one sage accent for on-states,
  focus and live AI.
- **Floating acrylic panels.** Cards blur the backdrop behind them, with grain and soft layered shadows;
  settings open as a floating sheet. On Windows 10/11 the window itself can blur the desktop behind it
  (*Acrylic window*, on by default).

## 1.3.0 (2026-12-02)

- **Company or personal finance.** A new welcome screen lets you pick a space; each keeps its own book of bills,
  income and starting balance (local SQLite, `ledger_company.db` / `ledger_personal.db`). *Switch space* in the
  top bar; the last space used is remembered.
- **Tabs**: Scan · Bills · Income · Overview, in a glass segmented control. Bills shows a badge with overdue +
  due-soon count.
- **Scan → Bills**: scanned invoices become bills to pay in one click (*Add to bills*, with a category), keeping
  supplier, number, amount, issue and due dates, PO and source PDF. Re-scanning the same bill is detected.
- **Bills**: add by hand, statuses (Overdue / Due soon / Open / Paid), filter, double-click to mark paid,
  `Del` to delete.
- **Income**: log received money with category; *Monthly* entries feed the forecast.
- **Overview**: balance, this month net, bills to pay, end-of-month forecast, 6-month income vs bills chart,
  upcoming bills, and an XLSX report (Bills, Income, Summary).
- A toast on opening a space warns about overdue bills.
- *Export XLSX* (Contas a Pagar model) is shown in Company mode only.
- New `finance` module with tests.

## 1.2.0 (2026-11-23)

- **UI redesign, iOS style**: large title, bigger type everywhere (16 px body, 24 px headings), pill-shaped
  fields and buttons, translucent "glass" surfaces over a soft animated glow. Same Ink/Cream identity and logo.
- Neutral tones now come from an Ink→Cream tonal ramp (same recipe as Raining Md), so surfaces, hairlines and
  captions stay on-brand. New `mix()` helper and `PANEL`, `LINE`, `MUTED`, `SOFT`… tokens in `theme.py`.
- Simpler flow: one big drop zone with a progress spinner and "N left" counter, fields with captions above them,
  an **OCR switch** (replaces the *OCR: on/off* button), an empty state, and a summary + big **Export XLSX**
  button at the bottom.
- Buttons only enable when they make sense (*Remove selected* needs a selection; *Clear all* and *Export* need rows).
- Review list restyled: no grid lines, hairline rows, 54 px rows, headers sized to fit and aligned with their
  data, file names elided with the full path in the tooltip, empty required cells shown as a rounded red wash.
- Window is resizable (drag the bottom-right corner) and sized to fit smaller screens.
- Focus ring only for keyboard navigation.

## 1.1.0 (2026-11-17)

- **OCR** for scanned and image-only PDFs: Tesseract (Portuguese) when installed, otherwise the bundled RapidOCR engine.
- Per-page fallback: only empty pages are OCR'd; garbled text layers get a second OCR pass.
- OCR-aware parsing: digit look-alike correction and single-digit repair of NF-e/CT-e access keys.
- UI: **OCR: on/off** toggle, "running OCR" notice, `· OCR` marker on rows read that way.
- `extract_invoice` now returns `(row, missing, used_ocr)`.
- Installer bundles the OCR models and native libraries (larger download).

## 1.0.0 (2026-11-17)

- Rebranded from PyCallebaut to **Synvox**: new name, logo, icon and a cream-on-ink colour palette.
- Restructured into an installable package (`synvox_invoice`) with tests.
- Logs and export default now go to per-user folders instead of next to the executable.
- `LANÇADO POR` defaults to the `SYNVOX_USER` environment variable, or the OS user name.
- Exported XLSX header uses the Synvox palette.
- Added PyInstaller spec, Inno Setup installer and a GitHub Actions workflow that builds it.
