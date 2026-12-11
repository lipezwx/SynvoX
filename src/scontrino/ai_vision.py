"""
AI reader: send the rendered invoice pages to a vision-language model and get the fields back as JSON.
No GUI code here, and no third-party HTTP library (urllib only), so nothing new ships in the installer.

Every provider below speaks the OpenAI-compatible /chat/completions API with image_url parts, so a
"provider" is just a base URL plus a list of suggested models. Any model id can be typed in by hand.

Free options (checked 11 December 2026; free tiers change, so the model box stays editable and the
↻ button asks the server what it offers today):
  * NVIDIA NIM (build.nvidia.com): free key with the NVIDIA Developer Program. Nemotron 3.5 Super VL
    is a free endpoint built for document-heavy work; Qwen3.5 VL stays in the list for paid keys.
  * OpenRouter: Nemotron 3.5 Super VL and Gemma 4 have ":free" vision variants (rate limited).
    No Qwen-VL is free there any more.
  * Ollama: on your own PC, free, offline, private. GLM-OCR (0.9B) is a small document model that
    reads invoices into a JSON schema and runs on modest hardware; Qwen3-VL 8B for harder pages.
  * Custom: any other OpenAI-compatible server (LM Studio, vLLM, SiliconFlow, DashScope...).

How a page is read (see docs/AI-OCR-RESEARCH.md):
  1. page images (first page sharper) + the PDF text layer go to the model with a JSON schema;
     servers that support it constrain the answer to that schema (structured outputs);
  2. the model returns every field with a confidence and, for the money and dates, the text it read;
  3. docintel checks the result against what has check digits (access key, boleto barcode, PIX,
     CNPJ) and against arithmetic (installments, totals);
  4. a short second call re-reads only the fields still in doubt, if any.

Settings live in ai_settings.json in the user data folder. SCONTRINO_AI_KEY overrides the saved key.
"""
import base64
import io
import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field

from . import paths

PROVIDERS = {
    "nvidia": {
        "label": "NVIDIA NIM · free key",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "needs_key": True,
        "key_hint": "nvapi-…  ·  free at build.nvidia.com",
        "models": ["nvidia/nemotron-3.5-super-vl-120b-a12b", "google/gemma-4-31b-it",
                   "nvidia/nemotron-nano-12b-v2-vl", "qwen/qwen3.5-397b-a17b", "qwen/qwen3.5-122b-a10b"],
    },
    "openrouter": {
        "label": "OpenRouter · free models",
        "base_url": "https://openrouter.ai/api/v1",
        "needs_key": True,
        "key_hint": "sk-or-…  ·  free at openrouter.ai",
        "models": ["nvidia/nemotron-3.5-super-vl:free", "google/gemma-4-31b-it:free",
                   "google/gemma-4-26b-a4b-it:free"],
    },
    "ollama": {
        "label": "Ollama · on this PC",
        "base_url": "http://localhost:11434/v1",
        "needs_key": False,
        "key_hint": "not needed",
        "models": ["glm-ocr", "qwen3-vl:8b", "qwen2.5vl:7b", "gemma3:12b"],
    },
    "custom": {
        "label": "Custom (OpenAI-compatible)",
        "base_url": "",
        "needs_key": False,
        "key_hint": "if the server needs one",
        "models": [],
    },
}

MAX_PAGES = 3          # invoices put everything that matters on the first pages
RENDER_DPI = 170       # enough for 8pt print, small enough to upload quickly
FIRST_DPI = 220        # the first page holds the totals and the key: a little sharper
MAX_SIDE = 2000        # px
FIRST_SIDE = 2400      # px
TIMEOUT = 120          # s; big models on a free tier can be slow
VERIFY_BELOW = 0.6     # fields the model is less sure of than this get a second, focused look


_RETIRED = {"qwen/qwen2.5-vl-72b-instruct:free", "qwen/qwen2.5-vl-32b-instruct:free",
            "google/gemma-3-27b-it:free"}


@dataclass
class AiSettings:
    enabled: bool = False
    provider: str = "nvidia"
    model: str = PROVIDERS["nvidia"]["models"][0]
    api_keys: dict = field(default_factory=dict)      # one key per provider
    base_url: str = ""                                 # only used by "custom" (or to override)
    ocr_fallback: bool = True                          # use local OCR if the AI call fails
    local_ocr: bool = True                             # read scanned PDFs with local OCR (no AI)
    verify: bool = True                                # re-read doubtful fields in a 2nd call
    window_acrylic: bool = True                        # Windows only: blur the desktop behind the window
    reduce_motion: bool = False                        # calmer UI: no big entrances or stamps

    # ---- persistence ----
    @staticmethod
    def path():
        return os.path.join(paths.data_dir(), "ai_settings.json")

    @classmethod
    def load(cls):
        try:
            with open(cls.path(), encoding="utf-8") as f:
                raw = json.load(f)
            known = {k: v for k, v in raw.items() if k in cls.__dataclass_fields__}
            st = cls(**known)
            if st.model in _RETIRED:                    # free ids that were withdrawn
                st.model = PROVIDERS[st.provider]["models"][0]
            return st
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self):
        tmp = self.path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, indent=2)
        os.replace(tmp, self.path())

    # ---- resolved values ----
    @property
    def api_key(self):
        return os.environ.get("SCONTRINO_AI_KEY") or os.environ.get("SYNVOX_AI_KEY") or self.api_keys.get(self.provider, "")

    @property
    def url(self):
        return (self.base_url or PROVIDERS.get(self.provider, {}).get("base_url", "")).rstrip("/")

    def ready(self):
        """(ok, reason). ok means a request can be attempted."""
        if not self.model.strip():
            return False, "Pick a model"
        if not self.url:
            return False, "Set the server address"
        if PROVIDERS.get(self.provider, {}).get("needs_key") and not self.api_key:
            return False, "Add your API key"
        return True, ""

    def short_model(self):
        name = self.model.split("/")[-1].replace(":free", "")
        return name if len(name) <= 26 else name[:25] + "…"


# ---------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------
class AiError(RuntimeError):
    pass


def _request(settings, route, payload=None, timeout=TIMEOUT):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if settings.api_key:
        headers["Authorization"] = f"Bearer {settings.api_key}"
    if settings.provider == "openrouter":
        headers["HTTP-Referer"] = "https://github.com/lipezwx/Scontrino"
        headers["X-Title"] = "Scontrino"
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(settings.url + route, data=data, headers=headers,
                                 method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            return json.loads(res.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", "replace")[:300]
        msg = {401: "the API key was refused", 403: "the API key has no access to this model",
               404: "model or address not found", 429: "rate limit reached, try again in a minute"
               }.get(err.code, f"HTTP {err.code}")
        try:
            detail = json.loads(body).get("error", {})
            detail = detail.get("message", "") if isinstance(detail, dict) else str(detail)
        except ValueError:
            detail = body
        raise AiError(f"{msg}" + (f" ({detail.strip()[:140]})" if detail else "")) from None
    except urllib.error.URLError as err:
        raise AiError(f"can't reach {settings.url} ({err.reason})") from None
    except TimeoutError:
        raise AiError("the model took too long to answer") from None


def list_models(settings):
    """Model ids the server offers (vision ones first when the server says which)."""
    data = _request(settings, "/models", timeout=20)
    items = data.get("data", data.get("models", []))
    ids = []
    for m in items:
        mid = (m.get("id") or m.get("name")) if isinstance(m, dict) else str(m)
        if not mid:
            continue
        mods = (m.get("architecture", {}) or {}).get("input_modalities") if isinstance(m, dict) else None
        if mods is not None and "image" not in mods:
            continue
        ids.append(mid)
    return sorted(set(ids))


def test_connection(settings):
    """Tiny text-only call. Returns the model's reply."""
    ok, why = settings.ready()
    if not ok:
        raise AiError(why)
    data = _request(settings, "/chat/completions", {
        "model": settings.model, "max_tokens": 8, "temperature": 0,
        "messages": [{"role": "user", "content": "Reply with the single word: ok"}]}, timeout=60)
    return _content(data).strip()[:40] or "ok"


# ---------------------------------------------------------------
# Invoice extraction
# ---------------------------------------------------------------
FIELDS = ("number", "issue", "due", "amount", "supplier", "cnpj")

PROMPT = """You read Brazilian fiscal and payment documents: NF-e/DANFE, NFC-e, NFS-e/DANFSe (national
layout), CT-e/DACTE, faturas/duplicatas, boletos, utility bills (água, luz, gás, telefone), tax slips
(DARF, GPS, DAS, GNRE) and receipts. Look at the page images (the text layer, if given, may be garbled).
Return ONLY one JSON object, no prose, with these keys (use "" / null / [] when absent, never invent):

{
  "tipo": "NF" | "NFC-e" | "NFS-e" | "CTE" | "Fatura" | "Boleto" | "Conta de consumo" | "Guia de imposto" | "Recibo" | "Outro",
  "numero": document number, digits only, no leading zeros (fatura: the fatura code),
  "serie": series or "",
  "cte": CT-e number (digits) or "",
  "nfs_referenciadas": NF numbers a CT-e or fatura refers to, [] if none,
  "chave_acesso": 44-digit access key, digits only, or "",
  "emissao": issue date "DD/MM/YYYY" or "",
  "vencimento": due date "DD/MM/YYYY" (first installment if several) or "",
  "competencia": reference month "MM/YYYY" when printed (contas, NFS-e, guias) or "",
  "valor_total": amount to pay, a number with a dot decimal (e.g. 38025.75), or null,
  "fornecedor": legal name of the ISSUER / seller / service provider / cedente / beneficiário. Never the buyer,
  "cnpj_fornecedor": issuer CNPJ or CPF, digits only, or "",
  "destinatario": {"nome": buyer / tomador / sacado / pagador, "cnpj_cpf": digits or ""},
  "pedido": purchase order (pedido / PO / ordem de compra) or "",
  "natureza_operacao": natureza da operação or service description (short) or "",
  "totais": {"produtos": n, "servicos": n, "frete": n, "seguro": n, "desconto": n, "outras": n,
             "ipi": n, "icms_st": n, "total_nota": n},
  "impostos": {"icms": n, "ipi": n, "pis": n, "cofins": n, "iss": n, "ibs": n, "cbs": n, "is": n,
               "irrf": n, "inss": n, "csll": n, "tributos_aproximados": n},
  "retencoes": total withheld taxes (ISS/IR/INSS/PIS/COFINS/CSLL retidos) as a number or null,
  "parcelas": [{"numero": "001", "vencimento": "DD/MM/YYYY", "valor": n}],
  "pagamento": {"forma": "boleto" | "pix" | "cartao" | "debito automatico" | "transferencia" | "dinheiro" | "",
                "linha_digitavel": typed line digits or "", "pix_copia_cola": the PIX payload or "",
                "banco": bank name or ""},
  "itens": up to 8 main items [{"descricao": short, "quantidade": n, "valor_total": n}],
  "categoria_sugerida": one of "Fornecedores", "Frete", "Serviços", "Impostos", "Aluguel", "Energia",
                        "Água", "Telefone/Internet", "Mercado", "Saúde", "Educação", "Assinaturas",
                        "Transporte", "Cartão de crédito", "Outros",
  "confianca": {"numero": 0-1, "emissao": 0-1, "vencimento": 0-1, "valor_total": 0-1,
                "fornecedor": 0-1, "cnpj_fornecedor": 0-1},
  "evidencia": {"valor_total": the amount exactly as printed, "vencimento": as printed,
                "numero": as printed}
}

Rules: n = number with a dot decimal or null. Copy what is printed; do not compute a value that is not
on the page. Confidence 1 = printed clearly and unambiguous; lower it when the print is blurry,
handwritten, cut, or when two candidates exist. The buyer (destinatário / tomador / sacado / pagador)
is NOT the fornecedor."""

_N = {"type": ["number", "null"]}
_S = {"type": "string"}
SCHEMA = {
    "type": "object",
    "properties": {
        "tipo": _S, "numero": _S, "serie": _S, "cte": _S,
        "nfs_referenciadas": {"type": "array", "items": _S},
        "chave_acesso": _S, "emissao": _S, "vencimento": _S, "competencia": _S,
        "valor_total": _N, "fornecedor": _S, "cnpj_fornecedor": _S,
        "destinatario": {"type": "object", "properties": {"nome": _S, "cnpj_cpf": _S}},
        "pedido": _S, "natureza_operacao": _S,
        "totais": {"type": "object", "properties": {k: _N for k in (
            "produtos", "servicos", "frete", "seguro", "desconto", "outras", "ipi", "icms_st", "total_nota")}},
        "impostos": {"type": "object", "properties": {k: _N for k in (
            "icms", "ipi", "pis", "cofins", "iss", "ibs", "cbs", "is", "irrf", "inss", "csll",
            "tributos_aproximados")}},
        "retencoes": _N,
        "parcelas": {"type": "array", "items": {"type": "object", "properties": {
            "numero": _S, "vencimento": _S, "valor": _N}}},
        "pagamento": {"type": "object", "properties": {
            "forma": _S, "linha_digitavel": _S, "pix_copia_cola": _S, "banco": _S}},
        "itens": {"type": "array", "items": {"type": "object", "properties": {
            "descricao": _S, "quantidade": _N, "valor_total": _N}}},
        "categoria_sugerida": _S,
        "confianca": {"type": "object", "properties": {k: _N for k in (
            "numero", "emissao", "vencimento", "valor_total", "fornecedor", "cnpj_fornecedor")}},
        "evidencia": {"type": "object", "properties": {"valor_total": _S, "vencimento": _S, "numero": _S}},
    },
    "required": ["tipo", "numero", "emissao", "vencimento", "valor_total", "fornecedor"],
}

VERIFY_PROMPT = """Look again, carefully, at this Brazilian invoice / payment document. Re-read ONLY these
fields and return ONLY a JSON object with exactly these keys: {keys}.
Dates as "DD/MM/YYYY", money as a number with a dot decimal, numbers as digits only.
{hints}
If a value is genuinely not printed, return "" (or null for money). Zoom into small print: totals,
due dates and document numbers are often in boxes near the top right or the bottom of the page."""

# model field -> reading field (docintel / core)
CONF_KEYS = {"numero": "number", "emissao": "issue", "vencimento": "due", "valor_total": "amount",
             "fornecedor": "supplier", "cnpj_fornecedor": "cnpj"}


def confidence_of(ai):
    """Model confidence per reading field, as floats 0..1 (missing = 0.7)."""
    raw = ai.get("confianca") if isinstance(ai.get("confianca"), dict) else {}
    out = {}
    for k, f in CONF_KEYS.items():
        try:
            v = float(raw.get(k))
            out[f] = min(1.0, max(0.0, v / 100 if v > 1 else v))
        except (TypeError, ValueError):
            out[f] = 0.7
    return out


def render_for_reading(pdf_path, max_pages=MAX_PAGES):
    """PIL pages for the model and the barcode reader: page 1 sharper, the rest lighter."""
    from .ocr import render_pages
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(pdf_path)
        n = len(doc)
        doc.close()
    except Exception:
        n = max_pages
    imgs = render_pages(pdf_path, [0], dpi=FIRST_DPI)
    if n > 1:
        imgs += render_pages(pdf_path, list(range(1, min(n, max_pages))), dpi=RENDER_DPI)
    return imgs


def _encode(imgs):
    out = []
    for i, img in enumerate(imgs):
        img = img.convert("RGB")
        side = FIRST_SIDE if i == 0 else MAX_SIDE
        scale = side / max(img.size)
        if scale < 1:
            img = img.resize((int(img.width * scale), int(img.height * scale)))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=88, optimize=True)
        out.append(base64.b64encode(buf.getvalue()).decode())
    return out


def _page_images(pdf_path, max_pages=MAX_PAGES):
    return _encode(render_for_reading(pdf_path, max_pages))


def _content(data):
    try:
        msg = data["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        raise AiError("unexpected answer from the server") from None
    c = msg.get("content") or ""
    if isinstance(c, list):                       # some servers return content parts
        c = "".join(p.get("text", "") for p in c if isinstance(p, dict))
    return c


def parse_json_reply(text):
    """Pull the JSON object out of a model reply (code fences, <think> blocks, chatter around it)."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    if start < 0:
        raise AiError("the model did not return JSON")
    depth, in_str, esc = 0, False, False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except ValueError:
                    break
    raise AiError("the model returned broken JSON")


def _chat(settings, parts, max_tokens, schema=None):
    """One chat call with images. Tries a strict JSON schema, then plain JSON mode, then no format,
    so the same code works with NIM, OpenRouter, Ollama, LM Studio and older servers."""
    payload = {"model": settings.model, "temperature": 0, "max_tokens": max_tokens,
               "messages": [{"role": "user", "content": parts}]}
    formats = []
    if schema is not None:
        formats.append({"type": "json_schema", "json_schema": {"name": "document", "schema": schema}})
    if settings.provider in ("openrouter", "custom", "ollama"):
        formats.append({"type": "json_object"})
    formats.append(None)
    last = None
    for fmt in formats:
        if fmt is None:
            payload.pop("response_format", None)
        else:
            payload["response_format"] = fmt
        try:
            return parse_json_reply(_content(_request(settings, "/chat/completions", payload)))
        except AiError as err:
            last = err
            msg = str(err)
            # a format the server doesn't accept (or a reply that isn't JSON) is worth another try;
            # auth, rate-limit and network errors are not
            if fmt is not None and ("HTTP 400" in msg or "HTTP 422" in msg or "JSON" in msg):
                continue
            raise
    raise last


def read_invoice(pdf_path, settings, text_layer="", images=None):
    """Ask the model for the fields. Returns the parsed dict (keys as in PROMPT)."""
    ok, why = settings.ready()
    if not ok:
        raise AiError(why)
    images = images if images is not None else render_for_reading(pdf_path)
    if not images:
        raise AiError("could not render the PDF pages")
    parts = [{"type": "text", "text": PROMPT}]
    if text_layer.strip():
        parts.append({"type": "text", "text": "Text layer extracted from the PDF (may be incomplete or "
                                              "garbled; trust the images when they disagree):\n"
                                              + text_layer[:6000]})
    for b64 in _encode(images):
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    return _chat(settings, parts, 1600, SCHEMA)


def verify_fields(settings, images, fields, hints=""):
    """Second, focused look at the fields still in doubt (model field names, e.g. 'valor_total').
    Only the first page is sent. Returns a dict with those keys."""
    keys = ", ".join(f'"{f}"' for f in fields)
    parts = [{"type": "text", "text": VERIFY_PROMPT.format(keys=keys, hints=hints)}]
    for b64 in _encode(images[:1]):
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    props = {f: (_N if f == "valor_total" else _S) for f in fields}
    return _chat(settings, parts, 300, {"type": "object", "properties": props, "required": list(fields)})
