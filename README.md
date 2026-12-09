<p align="center">
  <img src="docs/icon.png" width="128" alt="Synvox app icon">
</p>

<h1 align="center">Synvox Invoice Extractor</h1>

<p align="center">
  Drop invoice PDFs, review what was read, export to a fixed Excel model.<br>
  A desktop app for accounts-payable teams. Reads Brazilian NF-e, CT-e, NFS-e and freight "fatura" PDFs.
</p>

<p align="center"><a href="https://github.com/lipezwx/SynvoX/releases/latest"><b>⬇️ Download for Windows</b></a> · v1.5.0 · Free · Open source · No account · Works offline</p>

<p align="center">
  <img src="docs/screenshot.png" alt="Synvox Invoice Extractor" width="860">
</p>

## What it does

Pages live in a floating **dock** at the bottom of the window (Overview · Bills · Income · Scan invoices), next to the
one main action for the page (*＋ New bill*, *＋ New income*…). Ctrl+1…4 switch pages, Ctrl+N adds an entry.


> **New in 1.5.0:** a handwritten welcome on a slow animated sea, a simpler layout (one main button per screen,
> always top right), and **＋ New** to type bills and income by hand in Personal finance. Company books stay
> document-only. See the [changelog](CHANGELOG.md).
>
> **Since 1.3.0: Synvox is a finance manager.** Pick **Company** or **Personal** on the welcome screen, scan
> invoices straight into your **bills**, log your **income**, and see your **balance** and an end-of-month forecast.
> The invoice extractor you know is still there, in the *Scan* tab. See the [changelog](CHANGELOG.md).

<p align="center">
  <img src="docs/welcome.png" alt="Welcome screen: handwritten greeting over animated waves, Company or Personal" width="420">
  <img src="docs/overview.png" alt="Overview: balance, month, bills to pay, forecast" width="420">
</p>
<p align="center">
  <img src="docs/new-entry.png" alt="New entry sheet: type a bill or an income by hand" width="420">
  <img src="docs/bills.png" alt="Bills with filter pills and counts" width="420">
</p>

### Company or personal

Each space has its own book (bills, income, starting balance), stored locally in SQLite. Nothing leaves your
computer. *Switch space* in the top bar goes back to the welcome screen; Synvox remembers the last one you used.

| Tab | What it does |
|---|---|
| **Overview** | One column, top to bottom: three numbers (**Balance**, **Still to pay** this month, **Safe per day** until the month ends), **today's suggestion** (see below), **Next up** (the next four bills, with *In 3 days* / *2 days late*) and **Where it goes** (this month's bills by category, as a ring; hover for amounts). *Starting balance* and *Export report* are in the **⋯** menu. |
| **Bills** | What you owe, with status: *Overdue*, *Due soon* (7 days), *Open*, *Paid*. Five columns: status, name, category, *When* in words (*Today*, *In 3 days*, *2 days late*, *Paid 03/12*), amount; notes show when you hover the name. Select a bill and only the actions that apply appear (*Mark paid*, *Mark unpaid*, *Category ▾*, *Open document*, *Delete*). Double-click switches paid / unpaid. |
| **Income** | What came in: date, source, category, amount. ↻ marks income that repeats every month; turn on *Repeats every month* for salary so it counts toward the forecast. |
| **Scan** | The invoice extractor: drop PDFs, review the table, then **Add to bills** (pick a category) or, in Company mode, **Export XLSX** to the *Contas a Pagar* model. The same bill scanned twice (supplier + number + amount) is skipped. |

#### Adding entries: Personal vs Company

| | Personal | Company |
|---|---|---|
| Bills | **＋ New bill** (typed by hand) or Scan | Scan only: the PDF is the document |
| Income | **＋ New income** (typed by hand) | **＋ Income with document**: the receipt or invoice must be attached, and *Open document* brings it back later |

The **New entry** sheet asks for the amount first, then who / where from, the date and a category. Dates are
forgiving: `15` means the 15th of this month, `15/01` January 15, and *Today*, *In 7 days* or *Yesterday* are one
click. A sentence at the bottom says what will happen before you press *Add* (for example
"Enel · R$ 212,40 goes in Bills as Due soon, due 09/12/2026").

#### Smart categories

Synvox files bills and income for you, in two layers:

1. **What you did before.** Move an entry with *Category ▾* and the next entry with the same name lands there
   too (names match without accents or case: *ENEL Distribuição* = *enel distribuicao*).
2. **Built-in rules** for Brazilian names: Enel, Sabesp, Vivo → *Utilities*; iFood → *Dining*; Netflix,
   Spotify → *Subscriptions*; USF, faculdade → *Education*; Unimed, Drogasil → *Health*; aluguel,
   condomínio → *Housing*; salário → *Salary*; CDB, dividendos → *Investments*. Company books: CT-e,
   transportadora → *Freight*; DARF, ICMS, DAS → *Taxes*; folha, FGTS → *Payroll*…

The New entry sheet picks the category as you type the name (*✦ auto*), until you choose one yourself. Scan's
**Auto category** does the same for each scanned bill. Entries already sitting in *Other* get a one-click
**✦ Sort from Other** on Overview.

#### Learn it once

- One main button per screen, always top right next to the tabs. Its label follows the tab.
- Actions appear only when they apply to what is selected.
- Nothing is deleted on one click: *Delete* turns terracotta and asks for a second click.
- Empty lists say what to do next.
- Keyboard: `1` / `2` pick a space on the welcome screen, `Ctrl+1…4` switch tabs, `Ctrl+N` opens New entry,
  `Enter` saves it, `Esc` closes any panel, `Del` deletes the selection.

### The invoice scanner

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

#### Today's suggestion

Overview shows **one** suggestion a day, the single most useful thing to do now (*"Pay Enel (R$ 92,30) today:
it is 2 days late…"*, *"Set aside R$ 227,50 for USF, due tomorrow…"*, *"Moving R$ 80 to savings now…"*).

- With an **AI reader** set up and on (next section), your model writes it, once a day, cached until tomorrow.
  It only receives totals: balance, this month in and out, what's due, bills by category. No names of
  people, employers or suppliers, no notes, no documents.
- Without one, or if the model can't be reached, Synvox picks it with its own rules from local data, and it
  updates as your numbers change. Hover the line under the suggestion to see why the model wasn't used.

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
  2. **RapidOCR**, bundled with the installer: offline, no setup, no internet.
- **OCR-aware parsing**: look-alike characters inside numbers are fixed (`O`→`0`, `l`→`1`, `S`→`5`), and an access
  key with a single misread digit is repaired using its check digit, but only when exactly one fix is valid.
- **In the app**: rows read with OCR are tagged `· OCR` in the *Source PDF* column and show a "double-check" hint.
  The **OCR** switch next to the filters turns it off (scanned PDFs are then rejected with a clear message).
- **Speed**: about 1 to 2 s per page with Tesseract, 5 to 10 s with RapidOCR (the first file also loads the models).

| Setting | Effect |
|---|---|
| `SYNVOX_OCR=0` | Disable OCR entirely |
| `SYNVOX_OCR_ENGINE=tesseract` or `rapidocr` | Force one engine (default `auto`) |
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

## Install

Open the [latest release](https://github.com/lipezwx/SynvoX/releases/latest) and pick the file for your system:

| System | File | How |
|---|---|---|
| **Windows 10/11** (x64) | `Synvox-Invoice-Extractor-Setup-<version>.exe` | Run it. Installs per user (no admin), Start Menu entry, optional desktop shortcut, normal uninstaller. Not code-signed yet: if SmartScreen warns, choose **More info → Run anyway**. |
| **macOS 12+** (Apple silicon) | `Synvox-Invoice-Extractor-<version>-macOS-arm64.dmg` | Open it and drag the app to *Applications*. Not notarized yet: the first time, right-click the app → **Open** (or *System Settings → Privacy & Security → Open Anyway*). |
| **Linux** Debian / Ubuntu (x86_64) | `synvox-invoice-extractor_<version>_amd64.deb` | `sudo apt install ./synvox-invoice-extractor_<version>_amd64.deb` · adds a menu entry and the `synvox-invoice-extractor` command. |
| **Linux** any distro (x86_64) | `Synvox-Invoice-Extractor-<version>-x86_64.AppImage` | `chmod +x` it and run it. Needs `libfuse2` (or run with `--appimage-extract-and-run`). |

## Run from source

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   (source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
python -m synvox_invoice        # with PYTHONPATH=src, or: pip install -e .
```

Optional: `pip install PyMuPDF` for better text layout on difficult PDFs, and Tesseract (+ `por` language pack) for the most accurate OCR. Both are used automatically when present.

## Build the installers yourself

Every build bundles the app with PyInstaller (`installer/synvox.spec`, entry `installer/launch.py`), then
**runs the bundled app with `--selftest`** and stops if it doesn't start. Use Python 3.10–3.12 (RapidOCR /
ONNX Runtime have no 3.13 wheels yet). The version comes from `src/synvox_invoice/__init__.py`; output goes
to `installer/Output/`.

| System | Command | Needs | Output |
|---|---|---|---|
| Windows | double-click `BUILD-INSTALLER.bat`, or `.\installer\build_installer.ps1` (`-SkipTests`, `-Clean`) | Python 3.12, [Inno Setup 6.3+](https://jrsoftware.org/isdl.php) (the .bat installs both with winget) | `Synvox-Invoice-Extractor-Setup-<version>.exe` |
| macOS | `pip install -r requirements-dev.txt && installer/build_macos.sh` | Xcode command-line tools | `…-macOS-<arch>.dmg` (ad-hoc signed; set `MACOS_SIGN_IDENTITY` for a Developer ID) |
| Linux | `pip install -r requirements-dev.txt && installer/build_linux.sh` | `dpkg-deb`; `appimagetool` for the AppImage (`SKIP_APPIMAGE=1` to skip) | `.deb` and `.AppImage` |

**Releases:** every push to `main` builds and self-tests all three on GitHub Actions (each run keeps them
under *Artifacts*). When `__version__` has no release yet, the workflow publishes release `v<version>` with
every installer attached, so bumping the version is all it takes to ship. To release from another branch:
*Actions → Build → Run workflow*, with **publish** on.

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
  finance.py     ledger: bills, income, balance, forecast, daily brief, report export (SQLite, no GUI code)
  categorize.py  smart categories: keyword rules for Brazilian bills and income (no GUI code)
  daily_tip.py   today's suggestion: rules, the AI prompt, the per-day cache (no GUI code)
  app.py         Qt window, glass buttons, drop zone, review table, mode switching
  finance_ui.py  welcome screen (waves, handwriting), tab bar, New entry sheet, Bills / Income / Overview
  theme.py       Synvox design tokens (Ink/Cream tonal ramp), type scale and stylesheet
  paths.py       asset and per-user data locations
  assets/        logo, icon (svg / png / ico / icns), combo-box chevron, Inter UI font and Caveat
                 handwriting font (both SIL OFL)
tests/           pytest suite: extraction, OCR (builds a scanned PDF on the fly), finance ledger
installer/       PyInstaller spec + launcher, Windows (Inno Setup), macOS (.dmg) and Linux (.deb, AppImage) builds
scripts/         make_assets.py (generates the logo and icons)
docs/            brand guide, screenshot
```

## Develop

```bash
pip install -r requirements-dev.txt
pytest
python scripts/make_assets.py   # after changing the logo
```

## Brand

Two-colour identity, ink `#0D1311` and cream `#F6EECA`, with every neutral derived from those two. Inter for the interface (bundled, the same on every OS, tabular figures for amounts), Caveat for handwritten accents, soft rectangles and acrylic glass. See [docs/BRAND.md](docs/BRAND.md).

## License

[MIT](LICENSE)
