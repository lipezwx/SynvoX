"""
synvox_invoice.daily_tip
One suggestion a day for the Overview.

  * If an AI reader is configured (Settings > AI reader), that model writes it: Synvox sends it a short list
    of totals (balance, this month in/out, bills by category, what's due) and nothing else: no names of
    people, suppliers or employers, no documents.
  * Otherwise (or if the call fails), a rule picks the most useful thing to say, from local data only.

The text is cached per space and per day in daily_tip.json, so the model is asked at most once a day.
No GUI code here.
"""
import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import date, timedelta

from . import core, paths

LOCAL = "local"


@dataclass
class Tip:
    day: str            # ISO date it was made for
    text: str
    source: str         # LOCAL, or the model id that wrote it


def _r(v):
    return "R$ " + core.fmt_money(v)


# ---------------------------------------------------------------
# cache
# ---------------------------------------------------------------
def _path():
    return os.path.join(paths.data_dir(), "daily_tip.json")


def _load_all():
    try:
        with open(_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def cached(mode, today=None):
    """Today's tip for this space, or None."""
    today = (today or date.today()).isoformat()
    raw = _load_all().get(mode)
    if isinstance(raw, dict) and raw.get("day") == today and raw.get("text"):
        return Tip(raw["day"], raw["text"], raw.get("source", LOCAL))
    return None


def save(mode, tip):
    data = _load_all()
    data[mode] = asdict(tip)
    tmp = _path() + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, _path())
    except OSError:
        pass


# ---------------------------------------------------------------
# what we know today
# ---------------------------------------------------------------
def facts(ledger, today=None):
    """Plain-text totals for the model. Amounts and categories only: no names, no notes."""
    today = today or date.today()
    s = ledger.summary(today)
    b = ledger.daily_brief(today)
    unpaid = [x for x in ledger.bills() if not x.paid_on]
    week = [x for x in unpaid if x.due and today <= x.due <= today + timedelta(days=7)]
    spend = ledger.spending_by_category(today)
    lines = [
        f"Book: {'personal finances' if ledger.mode == 'personal' else 'a small company'} in Brazil (BRL).",
        f"Today: {today:%A %d %B %Y}; {b.days_left} days left in the month.",
        f"Balance now: {_r(s.balance)}.",
        f"This month: received {_r(s.month_income)}, paid {_r(s.month_paid)}.",
        f"Still to pay by month end: {_r(s.due_month)}"
        + (f" (of which overdue: {s.overdue_count} bills, {_r(s.overdue_total)})" if s.overdue_count else "")
        + ".",
        f"Due in the next 7 days: {len(week)} bills, {_r(sum(x.amount for x in week))}.",
        f"Recurring income still expected this month: {_r(b.expected)}.",
        f"Projected balance at month end: {_r(s.projected)}; safe to spend per day: {_r(b.safe_per_day)}.",
    ]
    if spend:
        total = sum(v for _c, v in spend)
        lines.append("This month's bills by category: " + ", ".join(
            f"{c} {_r(v)} ({round(100 * v / total)}%)" for c, v in spend[:6]) + ".")
    return "\n".join(lines)


def local_tip(ledger, today=None):
    """The single most useful thing to do today, from rules. Always returns a sentence."""
    today = today or date.today()
    s = ledger.summary(today)
    b = ledger.daily_brief(today)
    bills, incomes = ledger.bills(), ledger.incomes()
    if not bills and not incomes:
        return ("Start with the one number that matters: add this month's income and your fixed bills, "
                "and Synvox will tell you how much you can spend each day.")
    unpaid = sorted((x for x in bills if not x.paid_on and x.due), key=lambda x: x.due)
    overdue = [x for x in unpaid if x.due < today]
    if overdue:
        x = overdue[0]
        days = (today - x.due).days
        return (f"Pay {x.supplier} ({_r(x.amount)}) today: it is {days} day{'s' if days != 1 else ''} late, "
                f"and late fees cost more than anything else on your list.")
    if s.projected < 0:
        return (f"The month is on course to end {_r(-s.projected)} short. Hold off on anything that isn't "
                f"essential until the next income arrives.")
    soon = [x for x in unpaid if x.due <= today + timedelta(days=3)]
    if soon:
        x = soon[0]
        when = "today" if x.due == today else "tomorrow" if x.due == today + timedelta(days=1) \
            else f"on {x.due:%d/%m}"
        return f"Set aside {_r(x.amount)} for {x.supplier}, due {when}, so it doesn't catch you by surprise."
    if b.untidy:
        return (f"{b.untidy} entr{'ies sit' if b.untidy != 1 else 'y sits'} in Other. Sort them on Overview "
                f"so 'Where it goes' shows where your money really goes.")
    spend = ledger.spending_by_category(today)
    total = sum(v for _c, v in spend)
    named = [(c, v) for c, v in spend if c != "Other"]
    if named and total and named[0][1] / total >= 0.4 and len(spend) > 1:
        c, v = named[0]
        return (f"{c} is {round(100 * v / total)}% of this month's bills ({_r(v)}). "
                f"It's the one place where a small cut would show.")
    if s.projected > 0:
        save_amt = max(10.0, round(s.projected * 0.10 / 10) * 10)
        return (f"You're on track to end the month with {_r(s.projected)}. Moving {_r(save_amt)} to savings "
                f"now keeps it from quietly turning into spending.")
    return "Nothing urgent today. A good day to check that every fixed bill is on the list."


# ---------------------------------------------------------------
# the model
# ---------------------------------------------------------------
PROMPT = """You are the calm, practical money assistant inside a finance app.
From the facts below, give ONE suggestion for what to do today.
Rules: one or two short sentences, at most 35 words; concrete and actionable; use the real R$ amounts from the
facts when helpful; no greeting, no lists, no markdown, no disclaimers; write in English.
If something is overdue or the month ends short, address that first.

Facts:
{facts}"""


def clean(text):
    """Model reply → one tidy suggestion (no thinking blocks, quotes, markdown, or overlong rambles)."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    text = re.sub(r"[*_#`>]+", "", text).strip().strip('"“”').strip()
    text = re.sub(r"^(suggestion|tip|today)\s*[:\-–]\s*", "", text, flags=re.I)
    text = " ".join(text.split())
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out = " ".join(sentences[:2])
    if len(out) > 260:
        out = out[:257].rsplit(" ", 1)[0] + "…"
    return out


def ask_model(fact_text, settings):
    """Ask the configured AI model (safe off the GUI thread: takes text, not the ledger).
    Raises ai_vision.AiError on any failure."""
    from . import ai_vision
    ok, why = settings.ready()
    if not ok:
        raise ai_vision.AiError(why)
    payload = {"model": settings.model, "temperature": 0.4, "max_tokens": 400,
               "messages": [{"role": "user", "content": PROMPT.format(facts=fact_text)}]}
    data = ai_vision._request(settings, "/chat/completions", payload, timeout=60)
    text = clean(ai_vision._content(data))
    if len(text) < 12:
        raise ai_vision.AiError("the model gave an empty answer")
    return text
