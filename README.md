<p align="center">
  <img src="docs/icon.png" width="128" alt="Synvox app icon">
</p>

<h1 align="center">Synvox Invoice Extractor</h1>

<p align="center">
  Drop invoices, bills and boletos; an AI model reads them, check digits prove them,<br>
  and your bills, income and balance keep themselves. Company or personal, in Português or English.
</p>

<p align="center"><a href="https://github.com/lipezwx/SynvoX/releases/latest"><b>⬇️ Download</b></a> · v2.2.0 · Windows · macOS · Linux · Free · Open source · No account · Works offline</p>

<p align="center">
  <img src="docs/welcome.png" alt="Synvox welcome screen: handwritten Bem-vindo ao Synvox, Company or Personal" width="860">
</p>

> **New in 2.2:** the window behaves like a window. Maximise it, resize it from any edge down to about 830 × 725, and
> it opens next time where you left it. Settings, new entries and document details open in the middle of the page.
>
> **2.1** brought the 1.7 work. **Today's suggestion** on the Net balance page: one concrete thing to do
> today, written once a day by your AI model (in Português or English; it only sees totals) or by Synvox's own
> rules. **Inter** is bundled so the app looks the same on Windows, macOS and Linux, with figures that line up,
> and captions and secondary text are brighter.
>
> **2.0** brought Português (Brasil) or English for the whole app, the **Net balance** page that walks you
> through the rest of the month (and warns before money runs short), the floating dock, a reader that checks
> the AI against barcodes and check digits, taxes and installments from every document, a Details sheet and one
> Settings sheet. See the [changelog](CHANGELOG.md) and the [AI + OCR research](docs/AI-OCR-RESEARCH.md).

<p align="center">
  <img src="docs/welcome-language.png" alt="First run: choose Português or English" width="420">
  <img src="docs/overview.png" alt="Net balance: today at a glance, today's suggestion, the rest of the month with the balance after each bill, categories against last month" width="420">
</p>
<p align="center">
  <img src="docs/scan.png" alt="Scan: drop zone, reader chip, review table with amber cells for unsure values" width="420">
  <img src="docs/details.png" alt="Document details: checks, issuer and buyer, taxes including IBS and CBS, installments" width="420">
</p>
<p align="center">
  <img src="docs/paid-stamp.png" alt="Marking a bill paid: a PAGO stamp" width="420">
  <img src="docs/settings.png" alt="Settings: AI reader, local OCR, language and reduce motion" width="420">
</p>

English screenshots are in [docs/en](docs/en).

## Em português

O Synvox lê notas fiscais (NF-e, NFS-e, CT-e), faturas, boletos e contas de consumo em PDF, confere os
valores pelos códigos de barras e dígitos verificadores, e lança tudo em **contas a pagar**, com **receitas**,
**saldo** e uma previsão do fim do mês. Há dois espaços, **Empresa** e **Pessoal**, cada um com seus livros.
Na primeira vez ele pergunta o idioma; dá para trocar depois no rodapé da tela inicial ou em *Configurações*.

## What it does

### Two spaces, one app

Pick **Company** or **Personal** on the welcome screen (keys `1` / `2`). Each space has its own book (bills,
income, starting balance) in a local SQLite file; nothing leaves your computer unless you turn on a cloud AI.
Click the space name (or the logo) to switch. Pages are switched from the floating dock that runs along the
bottom of the window, which reads like the sum it stands for: **Income − Bills = Net balance**, then **Scan**.
Settings, new entries and document details open as a sheet in the middle of the window.

### The window

Drag any border or corner to resize it, as small as about 830 × 725 (it fits a 1366 × 768 screen), or use the
maximize button (or double-click the top bar) to fill the screen; drag the top bar to bring it back. Synvox opens
next time at the size and place you left it.

| Page | What it does |
|---|---|
| **Income** | What came in. *Repeats every month* feeds the forecast. |
| **Bills** | What you owe: *Overdue*, *Due soon*, *Open*, *Paid*, with counts on the filter pills (and on the dock). *Mark paid* lands a **PAID** stamp (**PAGO** in Portuguese). |
| **Net balance** | **Today** at a glance: the date, one headline, three tiles (**overdue**, **next 7 days**, **in × out** this month; click one to open those bills) and the month on one line, with today, every bill and income still to come and the days you'd be in the red (hover a dot to read it). Next to it, your **net balance** and what you can **safely spend per day** (worked out so you never go below zero on any day, not just at the end of the month). **Today's suggestion**: one thing to do today, from your AI model once a day or from Synvox's rules. **Rest of the month**: every bill still to pay and every income still to come, in date order, with your balance after each one; the day money would run short is flagged before it happens. **Where the month goes**: each category against last month (▲ / ▼), and an optional **monthly limit** per category (click it): the bar turns amber near the limit and terracotta past it. |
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
saved in `ai_settings.json` in your data folder; set `SYNVOX_AI_KEY` instead if you prefer.

The same model can write **today's suggestion** on the Net balance page, once a day per space (cached in
`daily_tip.json`). It is sent a short list of totals and categories only: no names of people or suppliers,
no notes, no documents. If it can't answer, Synvox's own rules write the suggestion.

### Local OCR

Scanned PDFs are read offline with **Tesseract** (Portuguese model, if installed) or the bundled
**RapidOCR**. Look-alike characters in numbers are fixed and a single misread digit in an access key is
repaired by its check digit. Turn it off in Settings.

| Variable | Effect |
|---|---|
| `SYNVOX_OCR=0` | Disable OCR |
| `SYNVOX_OCR_ENGINE=tesseract` / `rapidocr` | Force an engine |
| `SYNVOX_TESSERACT=C:\path\tesseract.exe` | Custom Tesseract location |

### Motion, and less of it

Handwriting that writes itself, a logo whose S draws itself in one stroke, cards that rise and tilt toward the cursor,
a dock pill that glides, category bars that fill, numbers that count, a receipt that prints while a file is read, PAID and ADDED
stamps. **Settings → Reduce motion** turns the big moves off and keeps the small hover feedback.

### Keyboard

`1` / `2` choose on the welcome screen · `Ctrl+1…4` Income, Bills, Net balance, Scan · `Ctrl+N` new entry · `Ctrl+,` settings ·
`Enter` saves · `Esc` closes a panel · `Del` deletes the selection.

## Install

Open the [latest release](https://github.com/lipezwx/SynvoX/releases/latest):

| System | File | How |
|---|---|---|
| **Windows 10/11** (x64) | `Synvox-Invoice-Extractor-Setup-<version>.exe` | Run it (per user, no admin); it upgrades 1.x in place. If SmartScreen warns: **More info → Run anyway**. |
| **macOS 12+** (Apple silicon) | `Synvox-Invoice-Extractor-<version>-macOS-arm64.dmg` | Drag to *Applications*; first launch: right-click → **Open**. |
| **Linux** Debian / Ubuntu | `synvox-invoice-extractor_<version>_amd64.deb` | `sudo apt install ./synvox-invoice-extractor_<version>_amd64.deb` |
| **Linux** any distro | `Synvox-Invoice-Extractor-<version>-x86_64.AppImage` | `chmod +x` and run (needs `libfuse2`). |

**Coming from an earlier version?** Nothing to do: 2.2 uses the same data folder, books and settings.

## Run from source

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=src python -m synvox_invoice      # or: pip install -e . && synvox-invoice-extractor
```

## Build the installers

PyInstaller bundles the app (`installer/synvox.spec`), then the bundle runs `--selftest` before it is
packaged. Python 3.10–3.12. Every push to `main` builds all three on GitHub Actions and publishes release
`v<version>` when it doesn't exist yet.

| System | Command | Output |
|---|---|---|
| Windows | `BUILD-INSTALLER.bat` or `.\installer\build_installer.ps1` (needs Inno Setup 6.3+) | `Synvox-Invoice-Extractor-Setup-<version>.exe` |
| macOS | `installer/build_macos.sh` | `Synvox-Invoice-Extractor-<version>-macOS-<arch>.dmg` |
| Linux | `installer/build_linux.sh` | `.deb` and `.AppImage` |

## Data

| What | Where (Windows · macOS · Linux) |
|---|---|
| Books, settings, language, window size, logs | `%LOCALAPPDATA%\Synvox\InvoiceExtractor` · `~/Library/Application Support/Synvox/InvoiceExtractor` · `~/.local/share/Synvox/InvoiceExtractor` |
| Default export | `Documents/Contas_a_Pagar.xlsx` |
| Default *Entered by* | `SYNVOX_USER`, else the OS user name |

## Project layout

```
src/synvox_invoice/
  core.py        PDF text, rule-based parsing, extract_document() pipeline, XLSX export
  docintel.py    check-digit anchors: access keys, boletos, PIX, CNPJ/CPF, barcodes; reconcile()
  ai_vision.py   vision-model reader: providers, JSON schema, confidence, second look
  ocr.py         Tesseract / RapidOCR, page rendering
  finance.py     ledger: bills (with installments), income, balance, forecast, daily brief, report
  daily_tip.py   today's suggestion: AI model once a day, or local rules; cached per space and language
  categorize.py  smart categories for Brazilian bills and income
  i18n.py        tr() / trn(); i18n_pt.py holds the Português (Brasil) strings
  app.py         window, logo, glass widgets, motion helpers, scan tab, settings and details sheets
  finance_ui.py  welcome (language + space), floating dock, entry sheet, Bills / Income / Net balance
  theme.py       palette (Ink, Mist, Sage), Inter + Caveat, motion switch, stylesheet
  assets/        logo, icon (svg/png/ico/icns), combo-box chevron, Inter and Caveat fonts (SIL OFL)
scripts/         make_assets.py (logo, icons, installer art), screenshots.py (README images)
docs/            BRAND.md, AI-OCR-RESEARCH.md, screenshots (pt) and docs/en
```

## Develop

```bash
pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen pytest
python scripts/make_assets.py                                        # after changing the logo
QT_QPA_PLATFORM=offscreen python scripts/screenshots.py pt docs        # refresh screenshots
```

New UI text goes through `tr("English text")`; `tests/test_i18n.py` fails until it has a Portuguese entry in
`i18n_pt.py`.

## Brand

Ink, Mist and Sage, monochrome with a faint green cast; the two-arc S in a rounded frame; Inter for the
interface and Caveat for the handwritten touches. See [docs/BRAND.md](docs/BRAND.md).

## License

[MIT](LICENSE). Bundled fonts: Inter and Caveat, SIL Open Font License (see `assets/Inter-OFL.txt` and
`assets/Caveat-OFL.txt`).
