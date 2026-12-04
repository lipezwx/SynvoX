<p align="center">
  <img src="docs/icon.png" width="128" alt="Synvox app icon">
</p>

<h1 align="center">Synvox Invoice Extractor</h1>

<p align="center">
  Bills, income and balance for your company or your own pocket, with an invoice scanner built in.<br>
  Scan Brazilian NF-e, CT-e, NFS-e and freight "fatura" PDFs into bills, or type them by hand (Personal),
  and export to Excel.
</p>

<p align="center"><a href="https://github.com/lipezwx/SynvoX/releases/latest"><b>⬇️ Download for Windows</b></a> · v1.5.0 · Free · Open source · No account · Works offline</p>

<p align="center">
  <img src="docs/overview.png" alt="Synvox: Overview with balance, this month, bills to pay and forecast" width="860">
</p>

## What it does

Pick **Company** or **Personal** on the welcome screen. Scan invoices straight into your **bills**, log your
**income**, and see your **balance** with an end-of-month forecast. The invoice extractor is still there, in the
*Scan* tab.

> **New in 1.5.0:** a handwritten welcome over animated waves that stay with you as a calm strip on every
> screen, a new money-in vs bills-paid chart, a simpler layout (one main button per screen,
> always top right), and **＋ New** to type bills and income by hand in Personal finance. Company books stay
> document-only. See the [changelog](CHANGELOG.md).

<p align="center">
<p align="center">
  <img src="docs/welcome.png" alt="Welcome screen: handwritten greeting over animated waves, Company or Personal" width="280">
  <img src="docs/new-entry.png" alt="New entry sheet: type a bill or an income by hand" width="280">
  <img src="docs/bills.png" alt="Bills with filter pills and counts" width="280">
</p>

### Company or personal

Each space has its own book (bills, income, starting balance), stored locally in SQLite. Nothing leaves your
computer. *Switch space* in the top bar goes back to the welcome screen; Synvox remembers the last one you used.

| Tab | What it does |
|---|---|
| **Overview** | Where you stand, in plain words: *You have now*, *This month*, *Still to pay* and *Left at month end*. A smooth chart compares money in with bills paid over the last 6 months (hover a month for its numbers), plus what's coming up and **Export to Excel**. The *This month* and *Still to pay* tiles open their tabs. |
| **Bills** | What you owe, with a status in everyday words: *Late*, *Soon* (next 7 days), *Later*, *Paid*. Filter pills show a count each. Personal shows only status, name, category, due date and amount (notes on hover); Company adds the document number and payment date. Select a bill and only the actions that apply appear (*Mark paid*, *Mark unpaid*, *Open document*, *Delete*). Double-click switches paid / unpaid. |
| **Income** | What came in. Turn on *Repeats every month* for salary and other regular income so it counts toward the forecast. |
| **Scan** | The invoice extractor: drop PDFs, review the table, then **Add to bills** (pick a category) or, in Company mode, **Export XLSX** to the *Contas a Pagar* model. The same bill scanned twice (supplier + number + amount) is skipped. |

#### Adding entries: Personal vs Company

| | Personal | Company |
|---|---|---|
| Bills | **＋ New bill** (typed by hand) or Scan | Scan only: the PDF is the document |
| Income | **＋ New income** (typed by hand) | **＋ Income with document**: the receipt or invoice must be attached, and *Open document* brings it back later |

The **New entry** card opens in the middle of the window and asks for the amount first, then who / where from, the date and a category. Dates are
forgiving: `15` means the 15th of this month, `15/01` January 15, and *Today*, *In 7 days* or *Yesterday* are one
click. A sentence at the bottom says what will happen before you press *Add* (for example
"Enel · R$ 212,40 goes in Bills as Due soon, due 09/12/2026").

#### Learn it once

- One main button per screen, always top right next to the tabs. Its label follows the tab.
- Actions appear only when they apply to what is selected.
- Nothing is deleted on one click: *Delete* turns terracotta and asks for a second click.
- Empty lists say what to do next.
- Keyboard: `1` / `2` pick a space on the welcome screen, `Ctrl+1…4` switch tabs, `Ctrl+N` opens New entry,
  `Enter` saves it, `Esc` closes any panel, `Del` deletes the selection.

### The invoice scanner

<p align="center">
  <img src="docs/screenshot.png" alt="Scan tab: drop PDFs and review what was read" width="700">
</p>

1. **Drop PDFs** (one or many) onto the window, or click to browse. Text PDFs and scanned images both work.
2. **Extraction** reads each PDF (with **OCR** when it has no text layer) and fills the 13 columns of the *Contas a Pagar* model.
3. **Review** in an editable table (double-click a cell to edit, `Del` removes the selected rows). Required cells left empty are highlighted in red so nothing slips through.
4. **Export XLSX**. If the target file already exists, new rows are appended below the last filled row.

### What gets extracted

| Column | How it is found |
|---|---|
| FATURA / NF | 44-digit access key (validated with the mod-11 check digit), else label patterns, else the PDF file name |
| CTE | For CT-e documents, the freight document number from its key; the NF column then lists the invoices it refers to |
| VALOR | Labelled totals (`Valor total da nota`, `Total a pagar`, ...) with a safe fallback |
| DATA EMISSÃO / MÊS DE COMPETÊNCIA | Issue date labels; competence is derived from it, or from the key if no date is printed |
| DATA DE VENCTO | Due-date labels, rejecting due dates earlier than the issue date |
| FORNECEDOR | "Recebemos de ...", the page header, or a labelled issuer / provider field |
| PEDIDO | Purchase-order patterns |
| TIPO OPERAÇÃO | `NF`, `CTE`, `Fatura` detected; otherwise the default chosen in the app |
| LANÇADO POR / DATA INCLUSÃO | The operator field and today's date |

## AI reader (recommended)

Click the **Reader** chip on the Scan tab to open the *Invoice reader* panel. A vision AI model looks at
the page images and returns the invoice fields, which is far more accurate than OCR + rules on
scans, photos and unusual layouts. You can change provider and model at any time.

| Provider | Cost | Setup |
|---|---|---|
| **NVIDIA NIM** (default: `qwen/qwen3.5-397b-a17b`) | free key | [build.nvidia.com](https://build.nvidia.com) → sign in → *Get API Key* |
| **OpenRouter** (`qwen/qwen2.5-vl-72b-instruct:free`…) | free, rate limited | [openrouter.ai](https://openrouter.ai) → *Keys* |
| **Ollama** (`qwen2.5vl:7b`, `qwen3-vl:8b`…) | free, offline, private | install Ollama, `ollama pull qwen2.5vl:7b` |
| **Custom** | — | any OpenAI-compatible `/v1` server (LM Studio, vLLM, DashScope, SiliconFlow…) |

DeepSeek's API has no image input, so it can't read PDF pages and isn't listed.

- The model box is editable; ↻ loads the provider's vision models.
- The AI reading is merged over the PDF's text layer. A checksummed NF-e/CT-e access key always wins,
  and values that don't parse are dropped.
- If the AI is unreachable, the local reader (text layer + OCR) takes over, unless you turn that off.
- Settings are stored in `%LOCALAPPDATA%\Synvox\InvoiceExtractor\ai_settings.json`. The key is kept
  there in plain text, so set `SYNVOX_AI_KEY` instead if you'd rather not store it.
- Privacy: with a cloud provider, page images are sent to that provider. Use Ollama to keep everything local.

## OCR (scanned and image-only PDFs)

Many suppliers send scans or photos saved as PDF. Synvox reads these automatically:

- **When it runs**: if a PDF has (almost) no text layer, only the empty pages are OCR'd. It also runs as a second
  chance when the text layer exists but is garbage (broken fonts) and the normal parse finds almost nothing;
  the more complete reading wins.
- **Engines** (best available is picked automatically):
  1. **Tesseract** with the Portuguese model, if installed (best accuracy on accents).
  2. **RapidOCR**: offline, no setup. Needs Python 3.14 or older (ONNX Runtime has no 3.15 wheels yet).
  3. **Windows OCR**, built into Windows 10/11 and used by the 3.15 installer: offline, nothing to download.
     It reads Portuguese when the *Português (Brasil)* language is installed in Windows, otherwise your
     display language.
- **OCR-aware parsing**: look-alike characters inside numbers are fixed (`O`→`0`, `l`→`1`, `S`→`5`), and an access
  key with a single misread digit is repaired using its check digit, but only when exactly one fix is valid.
- **In the app**: rows read with OCR are tagged `· OCR` in the *Source PDF* column and show a "double-check" hint.
  The **OCR** switch next to the filters turns it off (scanned PDFs are then rejected with a clear message).
- **Speed**: about 1 to 2 s per page with Tesseract or Windows OCR, 5 to 10 s with RapidOCR (the first file also
  loads the models). Pages are rendered and read one at a time, so long scans don't pile up in memory.

| Setting | Effect |
|---|---|
| `SYNVOX_OCR=0` | Disable OCR entirely |
| `SYNVOX_OCR_ENGINE=tesseract`, `rapidocr`, `windows` or `builtin` | Force one engine (default `auto`; `builtin` = RapidOCR or Windows OCR, never an external program) |
| `SYNVOX_TESSERACT=C:\path\tesseract.exe` | Point to a Tesseract install in a custom location |

To use Tesseract on Windows, install it from [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) and tick
the **Portuguese** language data during setup. Synvox finds it automatically.

OCR output is never perfect on poor scans: always review the highlighted cells before exporting.

### The interface

| Area | What it does |
|---|---|
| **Drop zone** | Drop PDFs anywhere on the window, click it, or focus it with `Tab` and press `Space`. While files are read it shows a spinner and how many are left. |
| **Lançado por / Tipo operação** | Company mode only (they feed the *Contas a Pagar* XLSX). Defaults applied to every new row; both stay editable per cell afterwards. |
| **OCR switch** | On by default when an OCR engine is available. Off rejects scanned PDFs with a clear message. |
| **List** | One row per invoice. The *Source PDF* column keeps the file name (full path on hover). |
| **Bottom bar** | Invoice count and total value, **Add to bills** (with a category) and, in Company mode, **Export XLSX**. |

*Remove selected*, *Clear all* and *Export XLSX* only light up when they have something to act on.
The window can be resized by dragging its bottom-right corner.

## Install (Windows)

1. Open the [latest release](https://github.com/lipezwx/SynvoX/releases/latest).
2. Download **`Synvox-Invoice-Extractor-Setup-1.5.0.exe`** and run it.

It installs per user by default, adds a Start Menu entry and an optional desktop shortcut, and has a normal
uninstaller. The installer is not code-signed yet, so Windows SmartScreen may show a warning the first time:
choose **More info → Run anyway**.

## Run from source

```bash
git clone https://github.com/lipezwx/SynvoX.git
cd SynvoX
python -m venv .venv
.venv\Scripts\activate          # Windows   (source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
python -m synvox_invoice        # with PYTHONPATH=src, or: pip install -e .
```

Works on **Python 3.10 to 3.15**. Optional: `pip install PyMuPDF` for better text layout on difficult PDFs, and
Tesseract (+ `por` language pack) for the most accurate OCR. Both are used automatically when present.

## Build the installer yourself

**Easiest:** double-click `BUILD-INSTALLER.bat`. It installs Python 3.12 and Inno Setup with winget if
they're missing, builds and self-tests the app, and opens `installer\Output` with the finished setup `.exe`.

Manual route (Python 3.12 and [Inno Setup 6.3+](https://jrsoftware.org/isdl.php)):

```powershell
.\installer\build_installer.ps1            # add -SkipTests to go faster, -Clean to rebuild the venv
```

Steps: find Python 3.12 → build venv (`.venv-build`) → tests → icons and installer art
(`scripts/make_assets.py`) → PyInstaller (`installer/synvox.spec`) → **run the bundled exe with
`--selftest`** → Inno Setup (`installer/synvox.iss`). The version comes from `src/synvox_invoice/__init__.py`.
Output: `installer\Output\Synvox-Invoice-Extractor-Setup-<version>.exe`.

The installer is built with **Python 3.15** (3.10 to 3.14 work too). On 3.15 the bundled offline OCR is
Windows' own engine; builds made with 3.14 or older also bundle RapidOCR, because ONNX Runtime has no 3.15
wheels yet.

**Releases:** every push to `main` builds the installer on GitHub Actions (downloadable from the run's
*Artifacts*). When `__version__` has no release yet, the workflow publishes release `v<version>` with
the installer attached, so bumping the version is all it takes to ship.

## Configuration

| Setting | Where |
|---|---|
| Default *LANÇADO POR* | `SYNVOX_USER` environment variable, else the OS user name (editable in the app) |
| Raw-text dumps for diagnosing a bad extraction | `%LOCALAPPDATA%\Synvox\InvoiceExtractor\logs` |
| Default export location | `Documents\Contas_a_Pagar.xlsx` |
| Finance books (one per space) | `%LOCALAPPDATA%\Synvox\InvoiceExtractor\ledger_company.db`, `ledger_personal.db` |

## Project layout

```
src/synvox_invoice/
  core.py        PDF text extraction, field parsing, XLSX export (no GUI code)
  ocr.py         OCR engines (Tesseract, RapidOCR), page rendering, OCR text clean-up
  finance.py     ledger: bills, income, balance, forecast, report export (SQLite, no GUI code)
  app.py         Qt window, glass buttons, drop zone, review table, mode switching
  finance_ui.py  welcome screen (waves, handwriting), tab bar, New entry sheet, Bills / Income / Overview
  theme.py       Synvox design tokens (Ink/Cream tonal ramp), type scale and stylesheet
  paths.py       asset and per-user data locations
  assets/        logo, icon (svg / png / ico), combo-box chevron, Caveat handwriting font (SIL OFL)
tests/           pytest suite: extraction, OCR (builds a scanned PDF on the fly), AI reader, finance ledger,
                 New entry sheet end to end (headless Qt)
installer/       PyInstaller spec, Inno Setup script, build script
scripts/         make_assets.py (generates the logo and icons)
docs/            brand guide, screenshots
```

## Develop

```bash
pip install -r requirements-dev.txt
pytest
python scripts/make_assets.py   # after changing the logo
```

## Brand

Monochrome with a subtle green: ink `#0B100E` canvas, mist `#E8EDE7` for text and the primary button, and one
sage accent `#86B596` for focus, "on" states and live AI. Every neutral is a mix of ink and mist. iOS-style type,
pills and floating acrylic glass; the welcome greeting is handwritten in
[Caveat](https://github.com/googlefonts/caveat) (SIL Open Font License, bundled). See [docs/BRAND.md](docs/BRAND.md).

## License

[MIT](LICENSE). The bundled Caveat font is under the SIL Open Font License 1.1
(`src/synvox_invoice/assets/Caveat-OFL.txt`).
