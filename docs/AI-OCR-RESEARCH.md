# Reading Brazilian invoices better: AI + OCR research (December 2026)

This note is the research behind Scontrino 2.0's reader: what is accurate today, what is free, and which
techniques make a vision model's answer trustworthy enough to pay a bill from. Sources are linked inline.

## The short version

1. **Small document models now beat big general ones at reading pages.** On OmniDocBench v1.6 the top
   scores belong to compact models built for documents (TeleOCR, OvisOCR2, PaddleOCR-VL-1.6, all around
   1B parameters or less), while a 235B general model like Qwen3-VL lands near 90
   ([Docsumo](https://www.docsumo.com/blog/best-ocr-models), [Roboflow](https://roboflow.com/blog/best-open-source-ocr-models)).
   For a desktop app this means a free, local model is now realistic: **GLM-OCR (0.9B)** runs in Ollama
   with `ollama run glm-ocr` and supports extraction into a JSON schema
   ([Ollama library](https://registry.ollama.ai/library/glm-ocr), [model card](https://huggingface.co/textagent/GLM-OCR/blob/main/README.md)).
2. **Valid JSON is not correct JSON.** In a 2026 structured-output benchmark one model produced valid JSON
   almost every time yet had fully correct answers only about half the time
   ([Structured Output Benchmark](https://arxiv.org/pdf/2604.25359)). Schema constraints fix the shape,
   not the values.
3. **So the values must be checked.** Brazilian documents carry check digits everywhere: the 44-digit NF-e
   / CT-e access key (mod 11), the boleto's typed line and barcode (mod 10 / mod 11, with amount and due
   date inside), the PIX code (CRC16), the CNPJ. Anything that can be verified exactly should overrule the
   model; anything that can't should come with a confidence and, when low, a second look.

## 1. Models: what reads documents best, and what is free

| Option | What it is | Cost | Fit for Scontrino |
|---|---|---|---|
| **GLM-OCR** (Z.ai, 0.9B) | Document OCR + key-information extraction into a JSON schema | Free, local (Ollama, vLLM, SGLang) | Best local default for modest PCs |
| **PaddleOCR-VL-1.5 / 1.6** (0.9B) | State of the art on OmniDocBench; strong on skewed, real-world photos | Free, local (vLLM / PaddleOCR) | Strong alternative behind an OpenAI-compatible server |
| **Nemotron 3.5 Super VL** (NVIDIA, 120B MoE, 12B active) | Vision-language model aimed at document-heavy agents | Free endpoint on build.nvidia.com; `:free` on OpenRouter | Best free cloud default |
| **Gemma 4 31B** | General vision model | `:free` on OpenRouter and NVIDIA | Fallback |
| **Qwen3.5 VL** | Strong general VLM | Paid on most hosts now | Kept in the list for paid keys |

Evidence:
- GLM-OCR's report puts it at 94.6 on OmniDocBench v1.5, ahead of PaddleOCR-VL-1.5, DeepSeek-OCR 2, MinerU
  2.5 and dots.ocr, and ahead of Gemini-3-Pro and GPT-5.2 on that parsing benchmark
  ([GLM-OCR technical report](https://arxiv.org/pdf/2603.10910)).
- PaddleOCR-VL-1.5 reports a large gain on skewed pages, the kind of photo-of-a-boleto input people really
  send ([PaddleOCR-VL-1.5](https://arxiv.org/pdf/2601.21957)).
- NVIDIA's free tier changed in late October 2026 to add Nemotron 3.5 Super VL
  ([free-tier tracker](https://mvalentsev.github.io/awesome-free-ai-coding/providers/nvidia-nim/)); its API id
  is `nvidia/nemotron-3.5-super-vl-120b-a12b`
  ([review](https://www.university-365.com/post/nemotron-3-5-super-vl-120b-nvidia-s-open-vision-language-model-for-document-heavy-agents)).
- OpenRouter's free list on 8 December 2026 had no Qwen model at all
  ([AtomicAgent](https://atomicagent.io/blog/openrouter-free-models/)); the free vision ids today include
  `nvidia/nemotron-3.5-super-vl:free` and `google/gemma-4-31b-it:free`
  ([CostGoat, 10 Dec 2026](https://costgoat.com/pricing/openrouter-free-models)). Synvox 1.x defaulted to
  `qwen2.5-vl…:free` ids that no longer exist; 2.0 migrates saved settings off them.

## 2. Making the model's answer trustworthy

**Structured outputs.** Ollama constrains generation to a JSON schema passed in `format`, and that works
with vision models too ([Ollama docs](https://docs.ollama.com/capabilities/structured-outputs)). NVIDIA NIM
for VLMs accepts `response_format` with `json_schema`
([NIM docs](https://docs.nvidia.com/nim/vision-language-models/1.2.0/structured-generation.html)). Servers
differ, so Scontrino tries a strict schema, then plain JSON mode, then no format.

**Per-field confidence.** Recent work derives a confidence for each extracted field from the model's token
probabilities and routes fields to auto-accept or human review
([Could This BE Any More Wrong?](https://arxiv.org/html/2611.30119v1)). Free endpoints rarely expose
log-probabilities, so Scontrino asks the model for a 0–1 confidence and the exact printed text
(*evidence*) for the money, date and number fields, then corrects that confidence with checks it can run
itself. A public extraction harness uses the same idea with an explicit "not present / unreadable" status,
so the model can abstain instead of guessing ([document-extraction](https://github.com/nandes007/document-extraction)).

**A second look, only where needed.** Re-reading every field doubles the cost. Scontrino re-asks only for
fields that are still under 0.6 after the checks and are not backed by a check digit. If both readings
agree the field goes to 0.9; if not, the newer value is shown in amber for a person to confirm.

**Arithmetic.** Installments must add up to the total; products + freight + insurance + other + IPI + ICMS-ST
− discount must equal the invoice total; the due date can't precede the issue date. Each failed rule lowers
the confidence of the fields involved and becomes a plain sentence in the document's details.

## 3. Brazil-specific anchors (exact, checkable)

| Anchor | What it proves | Rule |
|---|---|---|
| **Access key** (NF-e 55, NFC-e 65, CT-e 57/67), 44 digits | Issuer CNPJ, year/month, model, series, **number** | Fields are UF, AAMM, CNPJ, model, series, number, emission type, random code and a mod-11 DV ([Senior](https://suporte.senior.com.br/hc/pt-br/articles/53127658474772-GKO-FRETE-Nota-fiscal-Estrutura-da-chave-de-acesso)). Printed as text and as a CODE-128 barcode on the DANFE. |
| **Boleto** typed line (47) / barcode (44) | **Amount** and **due date** | Bank code, currency 9, general DV, a 4-digit due-date factor and a 10-digit amount ([Totvs layout](https://tdn.totvs.com/download/attachments/271857827/Doc5175Bloqueto.pdf?api=v2)). The factor reached 9999 on 21/02/2025 and restarted at 1000 on 22/02/2025 ([Alterdata](https://ajuda.alterdata.com.br/prosofterp/e1781-company-novo-processo-para-emissao-de-boletos-253563447.html), [Senior](https://documentacao.senior.com.br/gestaodetransportestms/3.33/manual-por-rotinas/gestao-financeira/bf-padrao.htm)), so a factor maps to two dates and the one nearest today wins. |
| **Convênio / arrecadação** (48 digits, starts with 8) | **Amount** (utilities, taxes) | Different block layout and DV rules from bank boletos ([Brasilex](https://hex.pm/packages/brasilex/0.1.0/files)). |
| **PIX copia-e-cola** | **Amount**, receiver name | EMV BR Code with a CRC16 checksum. |
| **CNPJ / CPF** | Issuer identity | Two mod-11 check digits. Alphanumeric CNPJs keep the 44-position key but allow letters in the first 12 CNPJ positions and change the DV calculation ([NFe.io](https://nfe.io/blog/nota-fiscal/consulta-de-chave-do-mdf/)): a to-do below. |

Barcodes are read from the rendered page with **zxing-cpp** (ITF for boletos, CODE-128 for the DANFE key,
QR for NFC-e and PIX) ([PyPI](https://pypi.org/project/zxing-cpp)). A barcode decodes the exact digits even
when the printed line is blurred, which is where OCR and VLMs make most of their single-digit mistakes.

## 4. More of the document, understood

The 2026 tax reform puts new taxes on every invoice: since 1 January 2026 the IBS and CBS fields are
mandatory on NF-e with test rates of 0.1% and 0.9%
([Contábeis](https://www.contabeis.com.br/noticias/74556/reforma-tributaria-novas-regras-para-df-e-e-ibs-cbs-em-vigor/)),
and NT 2026.010 adds a "Total do IBS/CBS/IS" block to the DANFE
([Inventti](https://inventti.com.br/?p=25143)). Services moved to a national NFS-e layout with a standard
DANFSe that shows ISSQN, IBS and CBS ([Inventti](https://inventti.com.br/?p=24494)). Scontrino's schema now
reads, besides the accounts-payable columns:

- issuer and buyer (name, CNPJ/CPF), nature of the operation;
- totals: products, services, freight, insurance, discount, other, IPI, ICMS-ST, invoice total;
- taxes: ICMS, IPI, PIS, COFINS, ISS, **IBS, CBS, Imposto Seletivo**, IRRF, INSS, CSLL, approximate taxes
  (Lei 12.741), and withheld amounts;
- installments (duplicatas): number, due date, amount. *Add to bills* turns each one into its own bill;
- payment: method, bank, typed line, PIX code; and the main items;
- a suggested category, mapped to the book's categories when your own history has no answer.

## 5. What Scontrino 2.0 does with all this

| Step | Where |
|---|---|
| Render page 1 sharper (220 DPI, 2400 px), the rest lighter; once, shared by the model and the barcode reader | `ai_vision.render_for_reading` |
| Ask with a JSON schema; fall back to JSON mode, then plain | `ai_vision._chat` |
| Model returns confidence + evidence per key field | `ai_vision.PROMPT`, `confidence_of` |
| Decode barcodes and QR codes; find typed lines, keys, PIX and CNPJs in the text layer | `docintel.anchors` |
| Overrule with check-digit-backed values; run arithmetic; produce plain checks | `docintel.reconcile` |
| Second look at fields still under 0.6 | `ai_vision.verify_fields`, `core.extract_document` |
| Amber cells for doubtful values, red for missing; a Details sheet with checks, taxes, installments, payment | `app.RowDelegate`, `app.DetailsPanel` |
| Without the AI, the same anchors still correct the rules + OCR reading | `core.extract_document` |

## 6. Next steps worth doing

1. **Import the NF-e / CT-e XML** when the supplier sends it: the XML is the legal document, so it is exact.
2. **Alphanumeric CNPJ** support in key and CNPJ validation.
3. **Log-probability confidence** for servers that return `logprobs` (vLLM, Ollama), following the
   field-alignment method above, instead of the self-reported number.
4. **Crop-and-zoom pass**: locate the totals box and the due date first, then send just those crops at high
   resolution for the second look.
5. **A small labelled test set** of real (anonymised) DANFEs, boletos and NFS-e to measure per-field accuracy
   for each model, so the default model is chosen by data.
