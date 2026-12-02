"""
AI reader: send the rendered invoice pages to a vision-language model and get the fields back as JSON.
No GUI code here, and no third-party HTTP library (urllib only), so nothing new ships in the installer.

Every provider below speaks the OpenAI-compatible /chat/completions API with image_url parts, so a
"provider" is just a base URL plus a list of suggested models. Any model id can be typed in by hand.

Free options (all checked December 2026; free tiers change, so the model box stays editable):
  * NVIDIA NIM (build.nvidia.com): free API key with the NVIDIA Developer Program.
    Qwen3.5 VL is the default: the strongest open document reader on that endpoint.
  * OpenRouter: the ":free" Qwen2.5-VL models cost nothing (rate limited).
  * Ollama: runs Qwen-VL on your own PC. Free, offline, private; needs a decent GPU.
  * Custom: any other OpenAI-compatible server (LM Studio, vLLM, SiliconFlow, DashScope...).
DeepSeek's public API has no image input, so it can't read a PDF page and is not offered.

Settings live in ai_settings.json in the user data folder. SYNVOX_AI_KEY overrides the saved key.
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
        "models": ["qwen/qwen3.5-397b-a17b", "qwen/qwen3.5-122b-a10b", "nvidia/nemotron-nano-12b-v2-vl",
                   "google/gemma-3-27b-it", "meta/llama-4-maverick-17b-128e-instruct"],
    },
    "openrouter": {
        "label": "OpenRouter · free models",
        "base_url": "https://openrouter.ai/api/v1",
        "needs_key": True,
        "key_hint": "sk-or-…  ·  free at openrouter.ai",
        "models": ["qwen/qwen2.5-vl-72b-instruct:free", "qwen/qwen2.5-vl-32b-instruct:free",
                   "google/gemma-3-27b-it:free"],
    },
    "ollama": {
        "label": "Ollama · on this PC",
        "base_url": "http://localhost:11434/v1",
        "needs_key": False,
        "key_hint": "not needed",
        "models": ["qwen2.5vl:7b", "qwen3-vl:8b", "qwen2.5vl:3b", "gemma3:12b"],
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
MAX_SIDE = 2000        # px
TIMEOUT = 120          # s; big models on a free tier can be slow


@dataclass
class AiSettings:
    enabled: bool = False
    provider: str = "nvidia"
    model: str = PROVIDERS["nvidia"]["models"][0]
    api_keys: dict = field(default_factory=dict)      # one key per provider
    base_url: str = ""                                 # only used by "custom" (or to override)
    ocr_fallback: bool = True                          # use local OCR if the AI call fails
    window_acrylic: bool = True                        # Windows only: blur the desktop behind the window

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
            return cls(**known)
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
        return os.environ.get("SYNVOX_AI_KEY") or self.api_keys.get(self.provider, "")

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
        headers["HTTP-Referer"] = "https://github.com/lipezwx/synvox-invoice-extractor"
        headers["X-Title"] = "Synvox Invoice Extractor"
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
PROMPT = """You read Brazilian invoices and payment documents (NF-e/DANFE, NFS-e, CT-e/DACTE, faturas, boletos).
Look at the page images and return ONLY one JSON object, no prose, with exactly these keys:

{
  "tipo": "NF" | "CTE" | "Fatura" | "Serviço" | "Boleto" | "Outro",
  "numero": document number as digits only, no leading zeros (for a fatura: the fatura code),
  "cte": CT-e number, digits only, or "",
  "nfs_referenciadas": list of NF numbers a CT-e or fatura refers to (digits), or [],
  "emissao": issue date "DD/MM/YYYY" or "",
  "vencimento": due date "DD/MM/YYYY" or "" (first installment if several),
  "valor_total": total amount to pay as a number with a dot decimal, e.g. 38025.75, or null,
  "fornecedor": legal name of the ISSUER/seller (emitente / prestador / cedente), never the buyer,
  "cnpj_fornecedor": issuer CNPJ digits or "",
  "pedido": purchase order (pedido / PO / ordem de compra) or "",
  "chave_acesso": 44-digit access key, digits only, or ""
}

Rules: copy values exactly as printed; never invent; use "" or null when absent.
The buyer (destinatário / tomador / sacado) is NOT the fornecedor."""


def _page_images(pdf_path, max_pages=MAX_PAGES):
    from .ocr import render_pages
    try:
        import pypdfium2 as pdfium
        n = len(pdfium.PdfDocument(pdf_path))
    except Exception:
        n = max_pages
    imgs = render_pages(pdf_path, list(range(min(n, max_pages))), dpi=RENDER_DPI)
    out = []
    for img in imgs:
        img = img.convert("RGB")
        scale = MAX_SIDE / max(img.size)
        if scale < 1:
            img = img.resize((int(img.width * scale), int(img.height * scale)))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=86, optimize=True)
        out.append(base64.b64encode(buf.getvalue()).decode())
    return out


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


def read_invoice(pdf_path, settings, text_layer=""):
    """Ask the model for the fields. Returns the parsed dict (keys as in PROMPT)."""
    ok, why = settings.ready()
    if not ok:
        raise AiError(why)
    images = _page_images(pdf_path)
    if not images:
        raise AiError("could not render the PDF pages")
    parts = [{"type": "text", "text": PROMPT}]
    if text_layer.strip():
        parts.append({"type": "text", "text": "Text layer extracted from the PDF (may be incomplete or "
                                              "garbled; trust the images when they disagree):\n"
                                              + text_layer[:6000]})
    for b64 in images:
        parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    payload = {"model": settings.model, "temperature": 0, "max_tokens": 900,
               "messages": [{"role": "user", "content": parts}]}
    if settings.provider in ("openrouter", "custom", "ollama"):
        payload["response_format"] = {"type": "json_object"}
    try:
        data = _request(settings, "/chat/completions", payload)
    except AiError as err:
        if "response_format" in payload and "HTTP 400" in str(err):    # server doesn't know json mode
            payload.pop("response_format")
            data = _request(settings, "/chat/completions", payload)
        else:
            raise
    return parse_json_reply(_content(data))
