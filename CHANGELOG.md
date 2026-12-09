# Changelog

## 1.7.0 (2026-12-09)

- **Less to read, nothing said twice.** Overview is one centred column: three numbers (Balance, Still to pay,
  Safe per day), one suggestion, the next four bills, and where the month's money goes. Gone: the list of brief
  lines, the headline (the suggestion says it), per-page titles and subtitles (the dock shows where you are),
  the "All bills" button, the version label, and the bottom settings row (now in a **⋯** menu).
- **One suggestion a day, from your AI model.** With the AI reader set up, the model writes today's
  suggestion from totals only (no names, notes or documents), once a day. Without it, or if the call fails,
  Synvox's own rules pick the most useful thing to do, and say so.
- **Floating dock.** Pages and the page's one main action sit in a glass dock floating at the bottom of the
  window, sized to its contents and centred. The header just says where you are: greeting, date, space.
- **Bigger, clearer type.** Inter is bundled (SIL OFL) so Windows, macOS and Linux look the same, with tabular
  figures so amounts line up. Everything is ~7% larger (UI scale 1.2); captions and secondary text are brighter
  and cards darker underneath, for more contrast.
- **Smoother background.** The ambient glow renders at twice the resolution and drifts slowly at 30 fps (a
  third, sage glow joins it); the waves run at 30 fps inside a space too.
- **Calmer shapes.** Soft rectangles instead of pills: 10 px buttons and fields, 18 px cards, 22 px window.
  Shorter buttons and fields, lighter shadows, and the toast is a small card.
- **A livelier ring.** "Where it goes" slices sweep in one after another while the total counts up; each
  slice is a rounded, gradient-lit segment with clean gaps; hovering a slice or legend row eases it outward
  with a soft glow in its own colour, dims the rest and lights the centre; a faint sheen drifts round the ring;
  legend rows carry a share bar that grows with the sweep.
- **More contrast.** Category colours are now distinct hues at a high, even lightness (mint, amber, cyan,
  coral, lavender…) instead of close greens, with "Other" grey and "Rest" slate kept apart; the ring sits in a
  deeper groove, non-hovered slices dim less, and legend names, shares and bars are brighter. Across the app:
  darker card backgrounds, crisper card edges and row lines, brighter captions and secondary text, and
  clearer field borders.
- **Centred.** New entry (and the AI reader settings) open as a centred dialog that rises into place instead
  of a panel from the right; the Bills filters and Income line sit centred over their tables.
- **Simpler tables.** Bills: status, name, category, when, amount (notes on hover). Income: date, source,
  category, amount (↻ for monthly; notes and document on hover).
- **Scan page.** The toolbar wraps on narrow windows; *Remove* and *Clear all* move to the footer and only
  appear when there is something to remove; the drop zone gets slimmer on short windows.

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
