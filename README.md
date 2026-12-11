<p align="center">
  <img src="docs/icon.png" width="128" alt="Scontrino app icon: a perforated revenue stamp with a Bodoni S">
</p>

<h1 align="center">Scontrino</h1>

<p align="center">
  <i>Scontrino</i> is Italian for a till receipt.<br>
  Drop invoices, bills and boletos; an AI model reads them, check digits prove them,<br>
  and your bills, income and balance keep themselves. Company or personal, in Português or English.
</p>

<p align="center"><a href="https://github.com/lipezwx/Scontrino/releases/latest"><b>⬇️ Download</b></a> · v2.0.0 · Windows · macOS · Linux · Free · Open source · No account · Works offline</p>

<p align="center">
  <img src="docs/welcome.png" alt="Scontrino welcome screen: handwritten Bem-vindo ao Scontrino, Company or Personal" width="860">
</p>

> **2.0: Synvox is now Scontrino.** New name and identity, a bilingual welcome (Português (Brasil) or
> English), a reader that checks the AI against barcodes and check digits, taxes and installments read from
> every document, and a lot more motion. Your Synvox books and settings move over on the first start.
> See the [changelog](CHANGELOG.md) and the [AI + OCR research](docs/AI-OCR-RESEARCH.md) behind the reader.

<p align="center">
  <img src="docs/welcome-language.png" alt="First run: Benvenuto, choose Português or English" width="420">
  <img src="docs/overview.png" alt="Overview: today in words, balance, safe to spend per day, where the month goes" width="420">
</p>
<p align="center">
  <img src="docs/scan.png" alt="Scan: drop zone, reader chip, review table with amber cells for unsure values" width="420">
  <img src="docs/details.png" alt="Document details: checks, issuer and buyer, taxes including IBS and CBS, installments" width="420">
</p>
<p align="center">
  <img src="docs/paid-stamp.png" alt="Marking a bill paid: a PAGATO rubber stamp" width="420">
  <img src="docs/settings.png" alt="Settings: AI reader, local OCR, language and reduce motion" width="420">
</p>

English screenshots are in [docs/en](docs/en).

## Em português

O Scontrino lê notas fiscais (NF-e, NFS-e, CT-e), faturas, boletos e contas de consumo em PDF, confere os
valores pelos códigos de barras e dígitos verificadores, e lança tudo em **contas a pagar**, com **receitas**,
**saldo** e uma previsão do fim do mês. Há dois espaços, **Empresa** e **Pessoal**, cada um com seus livros.
Na primeira vez ele pergunta o idioma; dá para trocar depois no rodapé da tela inicial ou em *Configurações*.

## What it does

### Two spaces, one app

Pick **Company** or **Personal** on the welcome screen (keys `1` / `2`). Each space has its own book (bills,
income, starting balance) in a local SQLite file; nothing leaves your computer unless you turn on a cloud AI.
Click the space name (or the logo) to switch.

| Tab | What it does |
|---|---|
| **Overview** | **Today**, in plain words (overdue, due this week, this month in and out, where the month should end) next to your **balance** and what you can **safely spend per day**; both count up like a till. **Where it goes**: this month's bills by category in a ring. **Coming up**: the next bills. |
| **Bills** | What you owe: *Overdue*, *Due soon*, *Open*, *Paid*, with counts on the filter pills. *Mark paid* lands a **PAGATO** stamp. |
| **Income** | What came in. *Repeats every month* feeds the forecast. |
| **Scan** | Drop PDFs, review, then **Add to bills** (installments become one bill each) or, in Company mode, **Export XLSX** to the *Contas a Pagar* model. |

Personal books take entries typed by hand (**＋ New**); company books only take what has a document.

### The reader

Every PDF goes through the same steps (details in [docs/AI-OCR-RESEARCH.md](docs/AI-OCR-RESEARCH.md)):

1. **Read.** A vision AI model reads the page images (first page sharper) plus the text layer, answering in a
   fixed JSON schema with a confidence per field. Without AI, rules + local OCR read it.
2. **Prove.** Barcodes and QR codes on the page are decoded (boleto, DANFE access key, NFC-e, PIX), and typed
   lines, keys, PIX codes and CNPJs in the text are validated by their check digits. Anything proven
   overrules the reading: a boleto barcode fixes the amount and due date, an access key fixes the number and
   issuer CNPJ. The boleto due-date factor reset of 22/02/2025 is handled.
3. **Check.** Installments must add up to the total, item totals to the invoice total, the due date can't come
   before the issue date.
4. **Second look.** Fields still in doubt get one short, focused re-read. Agreeing readings are accepted; if
   they differ, the cell turns **amber** for you to confirm. Missing required cells are **red**.
5. **Details.** Double-click the file name: checks passed and failed, issuer and buyer, totals and taxes
   (ICMS, IPI, PIS, COFINS, ISS, **IBS, CBS**, Imposto Seletivo, withholdings, approximate taxes),
   installments, how to pay (typed line, PIX, access key; one click copies) and the main items.

### AI providers

Open **Settings** (⚙, `Ctrl+,`, or the *Reader* chip).

| Provider | Default model | Cost | Setup |
|---|---|---|---|
| **NVIDIA NIM** | `nvidia/nemotron-3.5-super-vl-120b-a12b` | free key | [build.nvidia.com](https://build.nvidia.com) → *Get API Key* |
| **OpenRouter** | `nvidia/nemotron-3.5-super-vl:free`, `google/gemma-4-31b-it:free` | free, rate limited | [openrouter.ai](https://openrouter.ai) → *Keys* |
| **Ollama** | `glm-ocr` (0.9B document model), `qwen3-vl:8b` | free, offline, private | `ollama pull glm-ocr` |
| **Custom** | any | — | any OpenAI-compatible `/v1` server (LM Studio, vLLM…) |

Free model lists change often: the model box is editable and ↻ asks the server what it offers today.
With a cloud provider the page images are sent to it; use Ollama to keep everything local. The key is
saved in `ai_settings.json` in your data folder; set `SCONTRINO_AI_KEY` instead if you prefer.

### Local OCR

Scanned PDFs are read offline with **Tesseract** (Portuguese model, if installed) or the bundled
**RapidOCR**. Look-alike characters in numbers are fixed and a single misread digit in an access key is
repaired by its check digit. Turn it off in Settings.

| Variable | Effect |
|---|---|
| `SCONTRINO_OCR=0` | Disable OCR |
| `SCONTRINO_OCR_ENGINE=tesseract` / `rapidocr` | Force an engine |
| `SCONTRINO_TESSERACT=C:\path\tesseract.exe` | Custom Tesseract location |

### Motion, and less of it

Handwriting that writes itself, a stamp that lands on the logo, cards that rise and tilt toward the cursor,
tab pills that glide, numbers that count, a receipt that prints while a file is read, PAGATO and REGISTRATO
stamps. **Settings → Reduce motion** turns the big moves off and keeps the small hover feedback.

### Keyboard

`1` / `2` choose on the welcome screen · `Ctrl+1…4` tabs · `Ctrl+N` new entry · `Ctrl+,` settings ·
`Enter` saves · `Esc` closes a panel · `Del` deletes the selection.

## Install

Open the [latest release](https://github.com/lipezwx/Scontrino/releases/latest):

| System | File | How |
|---|---|---|
| **Windows 10/11** (x64) | `Scontrino-Setup-<version>.exe` | Run it (per user, no admin). It replaces a Synvox 1.x install. If SmartScreen warns: **More info → Run anyway**. |
| **macOS 12+** (Apple silicon) | `Scontrino-<version>-macOS-arm64.dmg` | Drag to *Applications*; first launch: right-click → **Open**. |
| **Linux** Debian / Ubuntu | `scontrino_<version>_amd64.deb` | `sudo apt install ./scontrino_<version>_amd64.deb` (replaces the Synvox package) |
| **Linux** any distro | `Scontrino-<version>-x86_64.AppImage` | `chmod +x` and run (needs `libfuse2`). |

**Coming from Synvox?** On the first start Scontrino copies your books, settings, learned categories and logs
from the old `Synvox/InvoiceExtractor` folder into `Scontrino`, and leaves the old folder untouched.

## Run from source

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=src python -m scontrino      # or: pip install -e . && scontrino
```

## Build the installers

PyInstaller bundles the app (`installer/scontrino.spec`), then the bundle runs `--selftest` before it is
packaged. Python 3.10–3.12. Every push to `main` builds all three on GitHub Actions and publishes release
`v<version>` when it doesn't exist yet.

| System | Command | Output |
|---|---|---|
| Windows | `BUILD-INSTALLER.bat` or `.\installer\build_installer.ps1` (needs Inno Setup 6.3+) | `Scontrino-Setup-<version>.exe` |
| macOS | `installer/build_macos.sh` | `Scontrino-<version>-macOS-<arch>.dmg` |
| Linux | `installer/build_linux.sh` | `.deb` and `.AppImage` |

## Data

| What | Where (Windows · macOS · Linux) |
|---|---|
| Books, settings, language, logs | `%LOCALAPPDATA%\Scontrino` · `~/Library/Application Support/Scontrino` · `~/.local/share/Scontrino` |
| Default export | `Documents/Contas_a_Pagar.xlsx` |
| Default *Entered by* | `SCONTRINO_USER`, else the OS user name |

## Project layout

```
src/scontrino/
  core.py        PDF text, rule-based parsing, extract_document() pipeline, XLSX export
  docintel.py    check-digit anchors: access keys, boletos, PIX, CNPJ/CPF, barcodes; reconcile()
  ai_vision.py   vision-model reader: providers, JSON schema, confidence, second look
  ocr.py         Tesseract / RapidOCR, page rendering
  finance.py     ledger: bills (with installments), income, balance, forecast, daily brief, report
  categorize.py  smart categories for Brazilian bills and income
  i18n.py        tr() / trn(); i18n_pt.py holds the Português (Brasil) strings
  app.py         window, logo, glass widgets, motion helpers, scan tab, settings and details sheets
  finance_ui.py  welcome (language + space), segmented tabs, entry sheet, Bills / Income / Overview
  theme.py       palette (Nero, Panna, Oro, Salvia, Rosso), fonts, motion switch, stylesheet
  assets/        icon (svg/png/ico/icns), logo, S outline, Bodoni Moda + Great Vibes (SIL OFL)
scripts/         make_assets.py (logo and icons, vector), screenshots.py (README images)
docs/            BRAND.md, AI-OCR-RESEARCH.md, screenshots (pt) and docs/en
```

## Develop

```bash
pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen pytest
pip install cairocffi fonttools && python scripts/make_assets.py     # after changing the logo
QT_QPA_PLATFORM=offscreen python scripts/screenshots.py pt docs        # refresh screenshots
```

New UI text goes through `tr("English text")`; `tests/test_i18n.py` fails until it has a Portuguese entry in
`i18n_pt.py`.

## Brand

Nero, Panna and Oro, with a quiet Salvia / Panna / Rosso tricolore. A *marca da bollo* for a logo, Bodoni for
print, Great Vibes for handwriting. See [docs/BRAND.md](docs/BRAND.md).

## License

[MIT](LICENSE). Bundled fonts: Bodoni Moda and Great Vibes, SIL Open Font License (see `assets/*-OFL.txt`).
