# Changelog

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
- **Fix: the installed app didn't start** ("attempted relative import with no known parent package").
  PyInstaller runs `__main__.py` as a plain script, so it now uses absolute imports only; a new test runs it
  both as a script and as a module so this can't come back unnoticed.
- **Waves and handwriting everywhere.** After the welcome screen the sea stays as a calm strip along the
  bottom edge (10 fps, only its band repaints); the greeting, card titles, empty states and the New entry
  title are handwritten.
- **New entry is a centred card** that rises and fades in, with date and category side by side, so it fits
  without scrolling.
- **Simpler words and tables.** Overview tiles read *You have now*, *This month*, *Still to pay*, *Left at
  month end*; bill statuses are *Late*, *Soon*, *Later*, *Paid*; Personal tables drop the columns people
  rarely need (notes move to a hover), the amount is always the last column, and the starting balance is
  one line.
- **New Overview chart.** Two smooth areas, money in over bills paid, on a rounded scale with month names;
  the current month is spelled out (in, paid, left) and hovering any month shows its numbers. It grows in
  when the data changes and says what to do when there is nothing to show yet.
- Wave crests use Qt's fast 1 px line path (≈50× cheaper than the 1.2 px stroke).
- **Python 3.15.** Runs and is tested on Python 3.10 to 3.15 (CI: 3.10, 3.14, 3.15, plus Windows), and the
  installer is now built with 3.15. ONNX Runtime has no 3.15 wheels, so RapidOCR is only installed on 3.14
  and older; a new **Windows OCR** engine (Windows.Media.Ocr, built into Windows 10/11) takes over as the
  bundled offline reader. Dependencies use environment markers, so one `pip install -r requirements.txt` works
  on every supported version. Fixed the `rapidocr-onnxruntime>=1.3` pin some mirrors couldn't satisfy.
- **Faster.**
  - Idle CPU: the ambient glow runs at 8 fps and stops while minimized (idle Overview ~22% → ~10% of a core;
    minimized ~21% → ~2%); welcome waves at 20 fps, repainting only their own band (~56% → ~26%).
  - Acrylic panels blit a pre-scaled blur instead of rescaling it on every repaint (table repaints ~20% faster).
  - The ledger caches its reads until the next write: Overview summary 15 ms → 2 ms with 6,000 entries,
    bill selection 24 ms → 4 ms; the monthly forecast is no longer quadratic in the number of incomes.
  - Tables fill in one pass (Income tab with 3,000 rows: 258 ms → 128 ms); only the visible tab refreshes
    after a new entry.
  - AI reader: pages are rendered straight at upload size instead of 300 dpi then shrunk, and two PDFs are
    read at the same time.
  - OCR renders and reads pages one at a time; PDF handles are always closed; the app closes its book on exit.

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
