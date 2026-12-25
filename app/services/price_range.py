"""Handle simple 52-week questions without asking a model to rewrite prices."""

import re
from dataclasses import dataclass
from math import isfinite


_PERIOD = r"52[ -]?(?:weeks?|wk|w)"
_REQUEST = re.compile(
    rf"(?:please )?(?:what(?: is| are|'s)|show(?: me)?|give me|tell me|get)? *"
    rf"(?:the )?{_PERIOD} *(?P<first>high|low|range)"
    rf"(?: *(?:and|&|/) *(?:{_PERIOD} *)?(?P<second>high|low))?"
    rf"(?: (?:of|for) (?P<subject>[\w.-]+))?[?!.]?",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RangeRequest:
    levels: tuple[str, ...]
    company: str | None

    def matches_company(self, data: dict) -> bool:
        if not self.company:
            return True
        names = [data.get(key) for key in ("longName", "shortName") if data.get(key)]
        return not names or any(
            name.casefold().split()[:1] == [self.company.casefold()] for name in names
        )


def range_request(question: str, ticker: str) -> RangeRequest | None:
    """Only match a whole, single-purpose question with a separate ticker."""
    text = " ".join(question.split())
    text = re.sub(rf"^{re.escape(ticker)}[ :,]+", "", text, flags=re.IGNORECASE)
    match = _REQUEST.fullmatch(text)
    if not match:
        return None
    subject = (match["subject"] or "").rstrip(".")
    if subject.upper() in {ticker, ticker.split(".")[0]}:
        subject = ""
    if subject and (not subject.isalpha() or subject.lower() in {"today", "yesterday"}):
        return None
    first = match["first"].lower()
    levels = ("high", "low") if first == "range" or match["second"] else (first,)
    return RangeRequest(levels, subject or None)


def format_levels(ticker: str, levels: tuple[str, ...], data: dict) -> tuple[str, list[str]]:
    name = data.get("longName") or data.get("shortName")
    lines = [f"{name} ({ticker})" if name else ticker]
    currency = data.get("currency")
    prefix = "₹" if currency == "INR" else (f"{currency} " if currency else "")
    warnings = []
    for level in levels:
        value = data.get("fiftyTwoWeek" + level.title())
        if type(value) in (int, float) and isfinite(value):
            lines.append(f"52-week {level}: {prefix}{value:,.2f}")
        else:
            warnings.append(f"{ticker} is missing the 52-week {level}.")
    answer = "\n".join(lines) if len(lines) > 1 else "Insufficient data to answer the question."
    return answer, warnings
