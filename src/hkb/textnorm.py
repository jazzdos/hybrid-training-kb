"""Text normalisation and number extraction shared by the checks."""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

from hkb.config import TASK_IDS

_DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2212"), "-")
_QUOTES = {ord("\u2018"): "'", ord("\u2019"): "'", ord("\u201c"): '"', ord("\u201d"): '"'}
_MIDDLE_DOT_DECIMAL = re.compile(r"(?<=\d)\u00b7(?=\d)")
# The PubMed tool renders subscripts as _2_ and superscripts as ^2^; Europe
# PMC text has neither, so containment checks drop the markers.
_SUB_SUP_MARKUP = re.compile(r"[_^]")

_NUMBER = re.compile(
    r"(?<![A-Za-z0-9_.])(?<![A-Za-z]-)"
    r"(-?)(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?![A-Za-z0-9_])"
)
_YEAR = re.compile(r"(?<![\w.,])(?:19|20)\d{2}(?!\w|,\d|\.\d)")
# Europe PMC often renders a minus sign as "- 0.94", with a space; a
# finding may close it up as -0.94.
_SPACED_MINUS = re.compile(
    r"(?<![\w.])-\s+(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![A-Za-z0-9_])"
)
_STRIP_BEFORE_NUMBERS = (
    re.compile(r"<!--.*?-->", re.S),
    re.compile(r"`[^`]*`"),
    re.compile(r"\]\([^)]*\)"),
    re.compile(r"95\s*%\s*(?:CI|CrI|confidence interval|credible interval)", re.I),
    re.compile(r"\b(?:Gym\s+)?KB\s+\d+\b"),
    re.compile(r"\b(?:sections?|questions?|tasks?)\s+\d+(?:\s*(?:,|and|to)\s*\d+)*", re.I),
    re.compile(rf"\b(?:{'|'.join(TASK_IDS)})-\d+-\d+\b"),
)


def normalise(text: str) -> str:
    """NFKC, ASCII dashes and quotes, full stops for middle-dot decimals."""
    t = unicodedata.normalize("NFKC", text)
    t = t.translate(_DASHES).translate(_QUOTES)
    return _MIDDLE_DOT_DECIMAL.sub(".", t)


def squash(text: str) -> str:
    """Normalise, drop whitespace and _ ^ sub/superscript markers, casefold."""
    return re.sub(r"\s+", "", _SUB_SUP_MARKUP.sub("", normalise(text))).casefold()


def canonical(token: str) -> str:
    try:
        value = Decimal(token.replace(",", ""))
    except InvalidOperation:
        return token
    text = format(value.normalize(), "f")
    return "0" if text in ("0", "-0") else text


def _stripped(text: str) -> str:
    t = normalise(text)
    for pattern in _STRIP_BEFORE_NUMBERS:
        t = pattern.sub(" ", t)
    return t


def extract_numbers(text: str) -> set[str]:
    t = _stripped(text)
    return {canonical(sign + number) for sign, number in _NUMBER.findall(t)}


def spaced_negatives(text: str) -> set[str]:
    """Negative readings of numbers written with a space after the minus, as in '- 0.94'."""
    return {canonical("-" + number) for number in _SPACED_MINUS.findall(_stripped(text))}


def extract_years(text: str) -> set[str]:
    """Four-digit years 1900-2099, excluding digits inside grouped quantities."""
    return {m.group(0) for m in _YEAR.finditer(_stripped(text))}
