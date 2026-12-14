"""
synvox_invoice.docintel
Deterministic anchors for invoice reading: things that are either provably right or provably wrong.

An AI model (or OCR + rules) reads a page the way a person does and can misread a digit. Brazilian
fiscal and payment documents also carry machine-readable data with check digits, and those can be
verified exactly:

  * NF-e / CT-e / NFC-e access key (44 digits, mod-11 DV): issuer CNPJ, year/month, model,
    series and number.  Printed as text and as a CODE-128 barcode on the DANFE / DACTE.
  * Boleto (banking, 47-digit "linha digitável" or the 44-digit ITF barcode): amount and due date
    (with FEBRABAN's due-date factor reset of 22/02/2025), each block checked by mod 10 / mod 11.
  * Arrecadação / convênio slips (utilities, taxes; 48 digits starting with 8): amount.
  * PIX "copia e cola" (EMV BR Code, CRC16): amount and the receiver's name.
  * CNPJ / CPF check digits, to tell a real issuer id from a misread one.

`anchors(text, images)` collects all of them from the text layer and, when zxing-cpp is installed,
from the barcodes and QR codes on the rendered pages. `reconcile(fields, anchors)` lays them over a
reading, fixes what a checksum proves wrong and returns per-field confidence and plain-language checks.
No GUI code here.
"""
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

UF_CODES = {"11", "12", "13", "14", "15", "16", "17", "21", "22", "23", "24", "25", "26", "27",
            "28", "29", "31", "32", "33", "35", "41", "42", "43", "50", "51", "52", "53"}
UF_NAMES = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
            "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
            "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
            "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
MODELS = {"55": "NF-e", "57": "CT-e", "65": "NFC-e", "67": "CT-e OS", "58": "MDF-e"}
BANKS = {"001": "Banco do Brasil", "033": "Santander", "041": "Banrisul", "077": "Inter",
         "104": "Caixa", "136": "Unicred", "208": "BTG Pactual", "237": "Bradesco", "260": "Nubank",
         "290": "PagBank", "323": "Mercado Pago", "336": "C6 Bank", "341": "Itaú", "380": "PicPay",
         "422": "Safra", "748": "Sicredi", "756": "Sicoob"}

# FEBRABAN: factor 1000 = 03/07/2000 in the first cycle; 9999 = 21/02/2025; then it restarted at
# 1000 = 22/02/2025. A factor therefore maps to two dates 9000 days apart; the one nearer to the
# reference date is the right one.
_FACTOR_BASE_1 = date(1997, 10, 7)
_FACTOR_BASE_2 = date(2025, 2, 22)


def digits(s):
    return re.sub(r"\D", "", str(s or ""))


# ------------------------------------------------------------------ check digits
def mod11_key(body):
    """DV of an access key (weights 2..9 from the right)."""
    w, t = 2, 0
    for d in reversed(body):
        t += int(d) * w
        w = w + 1 if w < 9 else 2
    r = t % 11
    return 0 if r < 2 else 11 - r


def key_ok(k):
    k = digits(k)
    if len(k) != 44 or k[:2] not in UF_CODES or not 1 <= int(k[4:6]) <= 12:
        return False
    if k[20:22] not in MODELS:
        return False
    return mod11_key(k[:43]) == int(k[43])


def parse_key(k):
    """Fields packed in a valid access key, or None."""
    k = digits(k)
    if not key_ok(k):
        return None
    return {"key": k, "uf": UF_NAMES.get(k[:2], k[:2]), "year": 2000 + int(k[2:4]),
            "month": int(k[4:6]), "cnpj": k[6:20], "model": k[20:22],
            "kind": MODELS.get(k[20:22], k[20:22]), "series": str(int(k[22:25])),
            "number": str(int(k[25:34])), "emission": k[34]}


def cnpj_ok(c):
    c = digits(c)
    if len(c) != 14 or c == c[0] * 14:
        return False
    for n in (12, 13):
        w = list(range(n - 7, 1, -1)) + list(range(9, 1, -1))
        s = sum(int(a) * b for a, b in zip(c[:n], w))
        dv = 0 if s % 11 < 2 else 11 - s % 11
        if dv != int(c[n]):
            return False
    return True


def cpf_ok(c):
    c = digits(c)
    if len(c) != 11 or c == c[0] * 11:
        return False
    for n in (9, 10):
        s = sum(int(a) * b for a, b in zip(c[:n], range(n + 1, 1, -1)))
        dv = (s * 10 % 11) % 10
        if dv != int(c[n]):
            return False
    return True


def fmt_cnpj(c):
    c = digits(c)
    if len(c) == 14:
        return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"
    if len(c) == 11:
        return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"
    return c


def _mod10(block):
    t, w = 0, 2
    for d in reversed(block):
        p = int(d) * w
        t += p // 10 + p % 10
        w = 1 if w == 2 else 2
    return (10 - t % 10) % 10


def _mod11_boleto(body):
    t, w = 0, 2
    for d in reversed(body):
        t += int(d) * w
        w = w + 1 if w < 9 else 2
    r = 11 - t % 11
    return 1 if r in (0, 1, 10, 11) else r


def factor_to_date(factor, ref=None):
    """Due date from a boleto due-date factor (0 = no due date)."""
    if not factor:
        return None
    ref = ref or date.today()
    cands = [_FACTOR_BASE_1 + timedelta(days=factor)]
    if factor >= 1000:
        cands.append(_FACTOR_BASE_2 + timedelta(days=factor - 1000))
    return min(cands, key=lambda d: abs((d - ref).days))


# ------------------------------------------------------------------ boletos
@dataclass
class Boleto:
    barcode: str                 # the 44-digit barcode content
    kind: str                    # "bank" | "convenio"
    amount: float = None
    due: date = None
    bank: str = ""
    valid: bool = True
    line: str = ""               # the typed line, formatted for display

    def describe(self):
        bits = [self.bank] if self.bank else []
        if self.amount:
            bits.append("R$ " + f"{self.amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
        if self.due:
            bits.append(f"{self.due:%d/%m/%Y}")
        return " · ".join(bits)


def boleto_from_barcode(code, ref=None):
    """44-digit barcode (bank boleto or convênio) → Boleto, or None if the check digit fails."""
    code = digits(code)
    if len(code) != 44:
        return None
    if code[0] == "8":                            # arrecadação / convênio
        # value is "real" when the 3rd digit is 6 or 8; DV (4th digit) by mod 10 or mod 11
        ident = code[2]
        dv = int(code[3])
        body = code[:3] + code[4:]
        calc = _mod10(body) if ident in "67" else _mod11_conv(body)
        if calc != dv:
            return None
        amount = int(code[4:15]) / 100 if ident in "68" else None
        return Boleto(code, "convenio", amount=amount or None, line=_conv_line(code))
    if _mod11_boleto(code[:4] + code[5:]) != int(code[4]):
        return None
    factor = int(code[5:9])
    amount = int(code[9:19]) / 100
    return Boleto(code, "bank", amount=amount or None, due=factor_to_date(factor, ref),
                  bank=BANKS.get(code[:3], f"banco {code[:3]}"), line=_bank_line(code))


def _mod11_conv(body):
    t, w = 0, 2
    for d in reversed(body):
        t += int(d) * w
        w = w + 1 if w < 9 else 2
    r = t % 11
    return 0 if r in (0, 1) else (1 if r == 10 else 11 - r)


def _bank_line(code):
    f1 = code[:4] + code[19:24]
    f2 = code[24:34]
    f3 = code[34:44]
    f1 += str(_mod10(f1))
    f2 += str(_mod10(f2))
    f3 += str(_mod10(f3))
    return (f"{f1[:5]}.{f1[5:]} {f2[:5]}.{f2[5:]} {f3[:5]}.{f3[5:]} {code[4]} {code[5:19]}")


def _conv_line(code):
    return " ".join(code[i:i + 11] for i in range(0, 44, 11))


def boleto_from_line(line, ref=None):
    """Typed line → Boleto. 47 digits (bank) or 48 digits (convênio); each block is checked."""
    d = digits(line)
    if len(d) == 47:
        f1, f2, f3 = d[:10], d[10:21], d[21:32]
        for blk in (f1, f2, f3):
            if _mod10(blk[:-1]) != int(blk[-1]):
                return None
        code = d[:4] + d[32] + d[33:47] + f1[4:9] + f2[:10] + f3[:10]
        return boleto_from_barcode(code, ref)
    if len(d) == 48 and d[0] == "8":
        code = "".join(d[i:i + 11] for i in range(0, 48, 12))
        return boleto_from_barcode(code, ref)
    return None


LINE_RE = re.compile(r"(?<!\d)(\d{5}[.\s]?\d{5}\s+\d{5}[.\s]?\d{6}\s+\d{5}[.\s]?\d{6}\s+\d\s+\d{14})(?!\d)")
CONV_RE = re.compile(r"(?<!\d)(8\d{10}[\s\-]?\d[\s]+\d{11}[\s\-]?\d[\s]+\d{11}[\s\-]?\d[\s]+\d{11}[\s\-]?\d)(?!\d)")


def find_boletos(text, ref=None):
    out = []
    for rx in (LINE_RE, CONV_RE):
        for m in rx.finditer(text or ""):
            b = boleto_from_line(m.group(1), ref)
            if b and all(b.barcode != o.barcode for o in out):
                out.append(b)
    # a loose 47-digit run (some PDFs print the line without spaces)
    for m in re.finditer(r"(?<!\d)\d{47}(?!\d)", re.sub(r"[ .]", "", text or "")):
        b = boleto_from_line(m.group(0), ref)
        if b and all(b.barcode != o.barcode for o in out):
            out.append(b)
    return out


# ------------------------------------------------------------------ PIX (EMV BR Code)
def _crc16(data):
    crc = 0xFFFF
    for ch in data.encode():
        crc ^= ch << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return f"{crc:04X}"


def parse_pix(payload):
    """'Copia e cola' payload → {'amount', 'name', 'city', 'key', 'valid'} or None."""
    p = (payload or "").strip()
    if not p.startswith("000201"):
        return None
    fields, i = {}, 0
    try:
        while i < len(p):
            tag, ln = p[i:i + 2], int(p[i + 2:i + 4])
            fields[tag] = p[i + 4:i + 4 + ln]
            i += 4 + ln
    except ValueError:
        return None
    valid = "63" in fields and p.endswith(fields["63"]) and _crc16(p[:-4]) == fields["63"].upper()
    key = ""
    acc = fields.get("26", "")
    j = 0
    while j < len(acc) - 4:
        t, ln = acc[j:j + 2], int(acc[j + 2:j + 4]) if acc[j + 2:j + 4].isdigit() else 0
        if t == "01":
            key = acc[j + 4:j + 4 + ln]
        j += 4 + max(ln, 1)
    try:
        amount = float(fields["54"]) if "54" in fields else None
    except ValueError:
        amount = None
    return {"amount": amount, "name": fields.get("59", ""), "city": fields.get("60", ""),
            "key": key, "valid": valid, "payload": p}


PIX_RE = re.compile(r"000201[0-9A-Za-z .@:/\-_*+]{20,}?6304[0-9A-Fa-f]{4}")


# ------------------------------------------------------------------ barcodes on page images
def read_codes(images):
    """Decode barcodes / QR codes on PIL images with zxing-cpp. [] when it isn't installed."""
    try:
        import zxingcpp
    except ImportError:
        return []
    out = []
    for img in images:
        try:
            for b in zxingcpp.read_barcodes(img.convert("L")):
                text = b.text or ""
                if text and text not in [o[1] for o in out]:
                    out.append((str(b.format).split(".")[-1], text))
        except Exception:
            continue
    return out


# ------------------------------------------------------------------ anchors
@dataclass
class Anchors:
    keys: list = field(default_factory=list)          # parsed access keys (dicts)
    boletos: list = field(default_factory=list)       # Boleto
    pix: list = field(default_factory=list)           # parsed pix dicts
    cnpjs: list = field(default_factory=list)         # valid CNPJs seen in the text, in order
    sources: dict = field(default_factory=dict)       # what -> "barcode" | "text"

    def best_key(self):
        return self.keys[0] if self.keys else None

    def best_boleto(self):
        return self.boletos[0] if self.boletos else None


def anchors(text="", images=(), ref=None):
    a = Anchors()
    for fmt, val in read_codes(images):
        d = digits(val)
        if len(d) == 44 and key_ok(d):                       # DANFE / DACTE barcode
            if not any(k["key"] == d for k in a.keys):
                a.keys.append(parse_key(d))
                a.sources["key"] = "barcode"
        elif len(d) == 44:
            b = boleto_from_barcode(d, ref)
            if b:
                a.boletos.append(b)
                a.sources["boleto"] = "barcode"
        m = re.search(r"chNFe=(\d{44})|[?&]p=(\d{44})", val)
        if m:                                                 # NFC-e QR code
            k = parse_key(m.group(1) or m.group(2))
            if k and not any(x["key"] == k["key"] for x in a.keys):
                a.keys.append(k)
                a.sources["key"] = "qrcode"
        px = parse_pix(val)
        if px and px["valid"]:
            a.pix.append(px)
            a.sources["pix"] = "qrcode"
    flat = text or ""
    for run in re.finditer(r"\d(?:[\s.\-]{0,2}\d){43,60}", flat):
        d = digits(run.group(0))
        for off in range(len(d) - 43):
            k = d[off:off + 44]
            if key_ok(k) and not any(x["key"] == k for x in a.keys):
                a.keys.append(parse_key(k))
                a.sources.setdefault("key", "text")
    for b in find_boletos(flat, ref):
        if all(b.barcode != o.barcode for o in a.boletos):
            a.boletos.append(b)
            a.sources.setdefault("boleto", "text")
    for m in PIX_RE.finditer(flat.replace("\n", "")):
        px = parse_pix(m.group(0))
        if px and px["valid"] and all(px["payload"] != o["payload"] for o in a.pix):
            a.pix.append(px)
            a.sources.setdefault("pix", "text")
    for m in re.finditer(r"\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}", flat):
        c = digits(m.group(0))
        if cnpj_ok(c) and c not in a.cnpjs:
            a.cnpjs.append(c)
    return a


# ------------------------------------------------------------------ reconcile
@dataclass
class Check:
    ok: bool                      # True = verified, False = conflict / problem
    text: str                     # English source string (translated by the UI)
    args: dict = field(default_factory=dict)


@dataclass
class Reading:
    """The final say on one document: values, how sure we are of each, and why."""
    fields: dict                                      # number, issue, due, amount, supplier, cnpj, ...
    confidence: dict = field(default_factory=dict)    # field -> 0..1
    checks: list = field(default_factory=list)        # [Check]
    details: dict = field(default_factory=dict)       # the full structured reading (taxes, items...)

    def low(self, threshold=0.6):
        return [k for k, v in self.confidence.items() if v < threshold]


def _money_eq(a, b):
    return a is not None and b is not None and abs(float(a) - float(b)) < 0.015


def reconcile(fields, conf, anc, details=None, today=None):
    """Lay the anchors over a reading. fields: number, issue (date), due (date), amount (float),
    supplier, cnpj, kind. conf: model confidence per field (0..1; missing = 0.7).
    Returns a Reading with corrected values and plain checks."""
    f = dict(fields)
    c = {k: float(conf.get(k, 0.7) if conf else 0.7) for k in
         ("number", "issue", "due", "amount", "supplier", "cnpj")}
    checks = []
    key = anc.best_key()
    if key:
        src = anc.sources.get("key", "text")
        checks.append(Check(True, "Access key verified ({kind} {number}, {uf})",
                            {"kind": key["kind"], "number": key["number"], "uf": key["uf"]}))
        if f.get("number") and digits(f["number"]).lstrip("0") != key["number"] and \
                key["model"] in ("55", "65"):
            checks.append(Check(False, "Number corrected from {old} to {new} (from the access key)",
                                {"old": f["number"], "new": key["number"]}))
        if key["model"] in ("55", "65"):
            f["number"] = key["number"]
            c["number"] = 1.0
        f.setdefault("cnpj", "")
        if f.get("cnpj") and digits(f["cnpj"]) != key["cnpj"]:
            checks.append(Check(False, "Issuer CNPJ on the page differs from the access key"))
        f["cnpj"] = key["cnpj"]
        c["cnpj"] = 1.0
        iss = f.get("issue")
        if iss and (iss.year, iss.month) != (key["year"], key["month"]):
            checks.append(Check(False, "Issue date {date} doesn't match the key's month {mm}/{yy}",
                                {"date": f"{iss:%d/%m/%Y}", "mm": f"{key['month']:02d}", "yy": key["year"]}))
            c["issue"] = min(c["issue"], 0.4)
        elif iss:
            c["issue"] = max(c["issue"], 0.95)
        if src != "text":
            checks.append(Check(True, "Read from the barcode on the page"))
    b = anc.best_boleto()
    if b:
        checks.append(Check(True, "Boleto barcode verified ({what})", {"what": b.describe()}))
        if b.amount:
            if f.get("amount") and not _money_eq(f["amount"], b.amount):
                checks.append(Check(False, "Amount corrected from {old} to {new} (from the boleto barcode)",
                                    {"old": _brl(f["amount"]), "new": _brl(b.amount)}))
            f["amount"] = b.amount
            c["amount"] = 1.0
        if b.due:
            if f.get("due") and f["due"] != b.due:
                checks.append(Check(False, "Due date corrected from {old} to {new} (from the boleto barcode)",
                                    {"old": f"{f['due']:%d/%m/%Y}", "new": f"{b.due:%d/%m/%Y}"}))
            f["due"] = b.due
            c["due"] = 1.0
    for px in anc.pix:
        if px.get("amount"):
            if f.get("amount") and _money_eq(f["amount"], px["amount"]):
                c["amount"] = max(c["amount"], 0.98)
                checks.append(Check(True, "PIX code confirms the amount"))
            elif not f.get("amount"):
                f["amount"] = px["amount"]
                c["amount"] = 0.95
        break
    cn = digits(f.get("cnpj"))
    if cn and len(cn) == 14 and not key:
        if cnpj_ok(cn):
            c["cnpj"] = max(c["cnpj"], 0.95)
        else:
            checks.append(Check(False, "The issuer CNPJ {cnpj} has an invalid check digit",
                                {"cnpj": fmt_cnpj(cn)}))
            c["cnpj"] = 0.2
    elif not cn and anc.cnpjs and not key:
        f["cnpj"] = anc.cnpjs[0]
        c["cnpj"] = 0.6
    # arithmetic on the structured reading
    d = details or {}
    inst = [p for p in (d.get("parcelas") or []) if isinstance(p, dict)]
    vals = [_num(p.get("valor")) for p in inst]
    if len(inst) > 1 and all(v for v in vals) and f.get("amount"):
        if _money_eq(sum(vals), f["amount"]):
            checks.append(Check(True, "{n} installments add up to the total", {"n": len(inst)}))
            c["amount"] = max(c["amount"], 0.95)
        else:
            checks.append(Check(False, "Installments add up to {sum}, the total says {total}",
                                {"sum": _brl(sum(vals)), "total": _brl(f["amount"])}))
            c["amount"] = min(c["amount"], 0.5)
    t = d.get("totais") or {}
    parts = [_num(t.get(k)) for k in ("produtos", "servicos", "frete", "seguro", "outras", "ipi", "icms_st")]
    desc = _num(t.get("desconto")) or 0
    tot = _num(t.get("total_nota"))
    if tot and any(parts) and (parts[0] or parts[1]):
        s = sum(p or 0 for p in parts) - desc
        if _money_eq(s, tot):
            checks.append(Check(True, "Invoice totals add up"))
            if f.get("amount") and _money_eq(f["amount"], tot):
                c["amount"] = max(c["amount"], 0.97)
        elif abs(s - tot) > 0.05:
            checks.append(Check(False, "Item totals ({sum}) don't add up to the invoice total ({total})",
                                {"sum": _brl(s), "total": _brl(tot)}))
    iss, due = f.get("issue"), f.get("due")
    if iss and due and due < iss:
        checks.append(Check(False, "Due date is before the issue date"))
        c["due"] = min(c["due"], 0.3)
    today = today or date.today()
    if iss and iss > today + timedelta(days=1):
        checks.append(Check(False, "Issue date is in the future"))
        c["issue"] = min(c["issue"], 0.4)
    for k in ("number", "issue", "due", "amount", "supplier"):
        if not f.get(k):
            c[k] = 0.0
    return Reading(f, c, checks, d)


def _num(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("R$", "").strip()
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})*,\d{2}|-?\d+,\d{2}", s):
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _brl(v):
    return "R$ " + f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
