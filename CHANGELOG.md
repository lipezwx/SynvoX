# Changelog

## 2.2.0 (2026-12-15)

The window behaves like a window.

- **Maximize.** A maximize button sits between minimize and close (double-clicking the top bar does the same).
  The window fills the screen's work area, so the taskbar stays visible, with square corners; the button turns
  into *Restore*. Dragging the top bar of a maximized window brings it back to its size under the cursor.
- **Resize from any edge.** Every border and corner of the frameless window resizes it (the system's own
  resize on Windows and Linux), instead of the small grip in the bottom-right corner.
- **Shrinks without clipping.** The minimum size now comes from the pages themselves: about 830 × 725
  (a little wider for the company Scan page in Portuguese), so it fits a 1366 × 768 screen. Long lines on the
  welcome screen shrink a touch instead of widening the window; the Scan footer and fields narrow, and a
  summary that no longer fits ends in "…" with the full text on hover. Before, the window could be dragged
  smaller than its content, which then overlapped.
- **Remembers its size.** Synvox opens at the size and place you left it (`window.json`), maximized if it was,
  as long as that still fits a screen.
- **Wide dock.** The floating dock runs along the bottom of the page and its places share the width, so it
  grows and shrinks with the window.
- **Centred sheets.** Settings, *New entry*, document details and the rest open in the middle of the window,
  rising and fading in over the dimmed page, instead of sliding in on the right. Each sheet is as tall as its
  content (Settings grows when the AI section opens) and scrolls when the window is short. Monthly limits still
  open next to the category that was clicked.
- Screenshots refreshed (pt and en).

## 2.1.0 (2026-12-14)

Merges the 1.7.0 branch, which was never released, into 2.0. Same Synvox name, logo and colours.

- **Today's suggestion** on the Net balance page: one concrete thing to do today. With the AI reader set up and
  on, the model writes it once a day per space, in the app's language (cached in `daily_tip.json`; a new
  language asks again). It only sees totals and categories: no names, no notes, no documents. Without a model,
  or if the call fails, Synvox's rules pick it (overdue first, then a month that ends short, bills due in three
  days, entries in Other, the biggest category, savings), with the reason on hover. A *Use an AI model* button
  opens Settings.
- **Inter** is bundled (SIL OFL) and used for the whole interface on every OS, with tabular figures so amounts
  line up. Caveat stays for the handwriting.
- **More contrast**: captions, secondary text and hairlines are brighter.
- The welcome cards shrink a long bullet slightly instead of clipping it.
- Screenshots refreshed (pt and en).

Left out of 1.7.0 on purpose, because 2.0 already redid the same screens: its Overview column and category ring
(2.0 has Net balance and per-category bars with limits), its dock and centred dialogs (2.0 has its own dock and
sheets), its 5-column Bills table (2.0 keeps Notes and Document), its background and its soft-rectangle shapes
at UI scale 1.2 (2.0 keeps the Synvox pills, sage bokeh and scale 1.12).

## 2.0.0 (2026-12-11)

Same Synvox name and look (Ink, Mist and Sage, the two-arc S, Caveat). A short-lived "Scontrino" rebrand
on `main` was rolled back before any release; everything it added to how the app works stays.

**Bilingual.** Português (Brasil) and English for the whole app, the daily summary and the exported report.
The first start opens on *Bem-vindo · Welcome* and asks for the language; change it later from the welcome screen or
Settings. Stored categories stay language-neutral, so a book opens in either language.

**A reader you can trust**
- The AI now answers in a JSON schema (structured outputs where the server supports them, then JSON mode,
  then plain), with a confidence and the printed evidence for the key fields.
- New `docintel` module: decodes barcodes and QR codes on the page (boleto ITF, DANFE CODE-128, NFC-e and
  PIX QR) with zxing-cpp, and validates typed lines, access keys, PIX (CRC16) and CNPJ/CPF by their check
  digits. Proven values overrule the reading. Handles the boleto due-date factor reset of 22/02/2025 and
  convênio slips.
- Arithmetic checks: installments vs total, item totals vs invoice total, due vs issue date.
- A short **second look** re-reads only the fields still in doubt.
- Works without the AI too: the same anchors correct the rules + OCR reading.
- Much more of each document is read: issuer and buyer, nature of operation, totals, taxes (ICMS, IPI,
  PIS, COFINS, ISS, **IBS, CBS**, Imposto Seletivo, IRRF, INSS, CSLL, approximate taxes), withholdings,
  installments, payment (method, bank, typed line, PIX), main items and a suggested category.
- **Details** sheet per document (double-click the file name), with one-click copy of the typed line, PIX and
  access key.
- **Installments become bills**: a duplicata with three parcelas adds three bills with their own due dates.
- Free model lists updated for December 2026: Nemotron 3.5 Super VL (NVIDIA, OpenRouter `:free`), Gemma 4,
  GLM-OCR on Ollama. Retired `qwen2.5-vl…:free` ids are migrated.
- Research notes: [docs/AI-OCR-RESEARCH.md](docs/AI-OCR-RESEARCH.md).

**Net balance, with a floating dock**
- The tabs moved from the top to a floating glass dock at the bottom that reads like a sum:
  **Income − Bills = Net balance**, then **Scan**. The selected pill glides; Bills carries a count
  (terracotta when something is overdue). `Ctrl+1…4` follow the dock's order.
- The Overview is now **Net balance**, and the category ring is gone. In its place:
  - **Rest of the month**: every bill still to pay and every income still to come (including recurring
    income, on the day it came last month), in date order, with the balance after each one and the
    month's end at the bottom. If the money would run out on some day before an income lands, that day is
    flagged, the brief says by how much and which income fixes it, and the headline warns.
  - **Where the month goes**: each category this month against last month (▲ / ▼ %), as a bar with
    last month's amount as a tick. Click a category to give it a **monthly limit**; the bar then measures
    against the limit and turns amber near it and terracotta past it.
- **Safe to spend per day** no longer only divides the month-end balance by the days left: it is the most you
  can spend each day without going below zero on any day (for example, before the salary lands).
- Income dated later this month now counts in the forecast.
- **Today, at a glance.** The summary card is mostly numbers and shapes now: the date, one headline, three
  tiles (*Overdue*, *Next 7 days*, *In × Out*; the numbers count up and a click opens those bills) and the
  month on one line: the days already lived, a breathing dot on today, each bill and income still to come
  as a dot sized by its amount, and the line in terracotta on the days the balance would be below zero,
  with how short it gets. Hover a dot to read it; the brief's full sentences are in the headline's tooltip.
  The starting balance and the report export sit in the balance card.

**Simpler screens**
- One **Settings** sheet (⚙, `Ctrl+,`) for the reader, local OCR, language, motion and the acrylic window.
  The separate OCR switch on the Scan tab is gone; the *Reader* chip opens Settings.
- The space name is the space switcher (and the logo goes home): no more *Switch space* button or version
  label in the top bar.
- No toasts for "AI is reading" / "running OCR": the drop zone says it, with the file name. No overdue toast
  on opening a space: the Net balance headline already says it.
- Scan shows *Details* / *Remove* / *Clear all* only when they apply. Red = missing, amber = unsure.

**Motion everywhere**, in the Synvox colours (all of it off with **Settings → Reduce motion**): the logo's S
draws itself in one stroke, the welcome title writes itself with a sage nib, cards rise with overshoot and
tilt toward the cursor, soft sage bokeh on the welcome screen, a gliding dock pill, pages whose cards rise in
sequence, count-up money, a receipt printing while a file is read, marching-ants border while dragging,
**PAID / ADDED** stamps (PAGO / LANÇADO in Portuguese), sliding toasts, a sheen sweep on primary buttons,
springy switches, a sage flash on new rows.

**Upgrading:** same data folder, installer ids and package names as 1.x, so 2.0 installs over 1.6 and keeps
every book and setting. New dependency: `zxing-cpp` (bundled in the installers).

**Builds:** the installer builds no longer need cairo to regenerate the logo (they failed on every system
while the rebrand was on `main`).

## 1.6.0 (2026-12-07)

- **Installers for Windows, macOS and Linux.** Each release now ships a Windows setup `.exe`, a macOS `.dmg`
  (Apple silicon) and, for Linux, a `.deb` and an `.AppImage`. GitHub Actions builds all of them, runs each bundled
  app's self-test, and publishes them together.
- **Fixed: bundled builds didn't start.** PyInstaller ran `__main__.py` directly, where its package-relative
  imports fail; the windowed app then sat on an error dialog (why earlier CI builds timed out and no installer
  was attached to a release). The bundle now starts from `installer/launch.py`.

- **Today, in plain words.** Overview opens with a daily summary: the date in handwriting, one headline
  ("All calm. You're on track.", "1 bill overdue. Start there."), what's overdue or due this week, this month in
  and out, income still expected, and where the month should end. Beside it: your balance and what you can
  **safely spend per day** until the month ends (*daily headroom* in Company books).
- **Where it goes.** The 6-month bar chart is replaced by a ring of this month's bills by category, with a
  legend and percentages. Hover a slice or a legend row to read it in the middle of the ring.
- **Smart categories.** Entries are filed by name: first by what you chose before for the same name, then by
  built-in rules for Brazilian bills and income (Enel → Utilities, iFood → Dining, DARF → Taxes, CT-e →
  Freight…). The New entry sheet picks it as you type (*✦ auto*); Scan has **Auto category**; Bills and
  Income have **Category ▾** to move selected rows; Overview offers **✦ Sort from Other** for old entries.
  New personal categories: *Dining*, *Leisure*.
- **The sea, everywhere.** The welcome waves now run behind the whole app: lively on the welcome screen,
  then lower, slower and fainter inside a space, and blurred through the acrylic cards. Only the band the
  waves reach repaints, at a lower frame rate in a space.
- **Bigger, easier to read.** One UI scale (`theme.UI_SCALE`, 1.12) grows every text; fields, buttons, tabs
  and table rows are taller. Tables say dates in words (*In 3 days*, *2 days late*, *Paid 03/12*), show a
  colour dot per category, and drop low-priority columns (Notes, Number) instead of cutting them when the
  window is narrow. The large title steps down on narrow windows.
- **Handwriting in more places.** Greeting, Today's date, card titles, New entry title and empty states use
  the Caveat hand.

## 1.5.0 (2026-12-04)

- **New welcome screen.** "Welcome to Synvox" writes itself in by hand (Caveat, SIL OFL, bundled) over a slow,
  layered sea of animated waves; the question, the two spaces and a key hint follow in one gesture. Press `1`
  or `2` to pick a space; arrows and `Enter` work too. The waves only animate while the welcome screen is shown.
- **Add bills and income by hand (Personal).** A *New entry* sheet: Bill / Income toggle, a big amount field,
  forgiving dates (`15`, `15/01`, today / ontem…, one-click *Today*, *In 7 days*, *Yesterday*), category,
  *Already paid* or *Repeats every month*, notes, and a live sentence saying where the entry will land.
- **Company books stay document-only.** No hand-typed bills: they come through Scan, where the PDF is the
  document. Company income needs its receipt or invoice attached (*Income with document*), kept with the
  entry and opened with *Open document* or a double-click. Reports list the document per income.
- **Usability pass.**
  - Tabs in reading order: Overview · Bills · Income · Scan. `Ctrl+1…4` switch tabs, `Ctrl+N` opens New entry.
  - One primary button per screen, always top right; its label follows the tab and the space.
  - Bills filters are pills with counts instead of a drop-down.
  - Selection-aware actions: *Mark paid* / *Mark unpaid* / *Open document* / *Delete* only appear when they apply.
  - *Delete* takes two clicks (it turns terracotta and asks again), so nothing goes by accident.
  - Empty lists say what to do next; Overview tiles open their tab.
  - Personal Scan hides the AP-only fields (*Lançado por*, *Tipo operação*).
- Books from 1.4 are upgraded in place (new `document` column on incomes).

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
