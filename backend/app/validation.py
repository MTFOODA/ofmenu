"""Centralized input validation for the Flask backend."""

from __future__ import annotations

import re

# ---- Character classes -----------------------------------------------------
_ARABIC_LETTER = r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
_ARABIC_PUNCT = r"[\u060C\u061B\u061F\u066A-\u066D\u0600-\u0605\u0610-\u0615\u0661-\u066D]"
_ARABIC_DIACRITIC = r"[\u064B-\u065F\u06D6-\u06ED]"
_ARABIC_SPACE = r"\u0020\u00A0\u200F\u202F\u205F\u3000"
_ARABIC_FULLSTOP = r"\u06D4"

_EN_PUNCT = r"[\u0020-\u002F\u003A-\u0040\u005B-\u0060\u007B-\u007E]"
_EN_DASH = r"[\u2010-\u2015\u2212]"

_DECIMAL_POINT = r"\."

# ---- Reusable regexes ------------------------------------------------------
# NOTE: every *_LETTER / *_PUNCT / *_DIACRITIC / *_EN_* constant above is a
# FULL character class ("[...]"). Composing them by string concatenation inside
# another "[" ... "]" would nest the brackets and close the class early, which
# silently rejects valid input. Strip the outer brackets before composing.
_ARABIC_ALLOWED = (
    _ARABIC_LETTER[1:-1]
    + _ARABIC_SPACE
    + _ARABIC_PUNCT[1:-1]
    + _ARABIC_DIACRITIC[1:-1]
    + _ARABIC_FULLSTOP
)
# Arabic script base (letters, spaces, punctuation, diacritics, full stop) is
# composed into the Arabic-field charset below — bilingual menu data routinely
# mixes scripts ("برجر Mushroom"), so the charset adds full printable ASCII,
# tabs/newlines (multi-line descriptions) and common Unicode dashes. A separate
# letter check further down still keeps purely English values out of Arabic
# columns. (Same composition rule as above: concatenate INNER class contents.)
_ARABIC_FIELD_ALLOWED = _ARABIC_ALLOWED + r"\t\n\r\u0020-\u007E\u2010-\u2015\u2212"
_ARABIC_FIELD_RE = re.compile("^[" + _ARABIC_FIELD_ALLOWED + "]+$")

# At least one Arabic LETTER anywhere in the value. Extended Arabic-Indic
# digits / punctuation alone don't count — "123" is not an Arabic name.
_ARABIC_LETTER_ANYWHERE_RE = re.compile(
    "[\u0621-\u064A\u0671-\u06D3\u06FA-\u06FC"
    "\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]"
)

# English / Latin text: any printable ASCII (letters, digits, spaces,
# punctuation — emails contain "@" and "."), tab/newline for multi-line
# descriptions, plus common Unicode dashes/minus. Arabic letters are outside
# this range, so they are still rejected. Built from ranges only so no
# literal bracket/backslash can close the class early.
_EN_ALLOWED = r"\t\n\r\u0020-\u007E\u2010-\u2015\u2212"
_EN_RE = re.compile("^[" + _EN_ALLOWED + "]+$")

_EN_LETTER_DIGIT = r"[A-Za-z0-9]"
_EN_WS_PUNCT = r"[\s\u0020-\u002F\u003A-\u0040\u005B-\u0060\u007B-\u007E\u2010-\u2015\u2212]+"
_NUMERIC_RE = re.compile(r"^[+-]?[0-9]*(?:\.[0-9]+)?$")
_INTEGER_RE = re.compile(r"^[+-]?[0-9]+$")
_DECIMAL_RE = re.compile(r"^[+-]?([0-9]+\.[0-9]+|\.[0-9]+|[0-9]+)$")

# English NAME: single-line printable ASCII (no tab / newline). A name must
# also contain at least one letter, so punctuation-only values such as "@@@"
# are rejected while "McDonald's" and "Big Mac 2" stay valid.
_EN_NAME_ALLOWED = r"\u0020-\u007E\u2010-\u2015\u2212"
_EN_NAME_RE = re.compile("^[" + _EN_NAME_ALLOWED + r"]+$")

# Practical email syntax: local@domain.tld (ASCII only, TLD at least 2 chars).
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

# Application username rule (defined in user_routes): letters, digits and
# underscores only.
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


def _is_blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def validate_required(value, field_name="field", errors=None):
    """Reject empty / whitespace-only values."""
    if errors is None:
        errors = []
    if _is_blank(value):
        errors.append(f"{field_name} is required.")
    return not _is_blank(value)


def validate_arabic_text(value, field_name="field", errors=None, allow_digits=False):
    """Arabic text for a bilingual field: Arabic script content that may ALSO
    embed Latin words, digits and normal punctuation — real menu data mixes
    scripts ("برجر Mushroom"). The value must contain at least one Arabic
    letter so a purely English string can never be stored in an Arabic
    column (mirrors validate_english_name's "at least one English letter").

    Must pass : "مطعم", "برجر Mushroom", "وصف"
    Must fail : "Hello" (no Arabic letter), "123" (no Arabic letter),
                "🍔" (outside the allowed charset)

    `allow_digits` is kept for call-site compatibility — digits are always
    allowed here (they are part of the printable-ASCII range).
    """
    if errors is None:
        errors = []
    if not value:
        return True
    text = str(value).strip()
    if not _ARABIC_FIELD_RE.match(text):
        errors.append(f"Please enter Arabic or English characters only for {field_name}.")
        return False
    if not _ARABIC_LETTER_ANYWHERE_RE.search(text):
        errors.append(f"{field_name} must contain at least one Arabic letter.")
        return False
    return True


def validate_english_text(value, field_name="field", errors=None, allow_digits=False):
    """English/Latin FREE TEXT (descriptions): A-Z, a-z, digits, spaces, English
    punctuation and newlines for multi-line text. Arabic characters are outside
    the allowed range and are rejected. Use validate_english_name for names,
    validate_email for email addresses and validate_username for usernames.
    `allow_digits` is kept for call-site compatibility — digits are always
    allowed here."""
    if errors is None:
        errors = []
    if not value:
        return True
    text = str(value).strip()
    if not _EN_RE.match(text):
        errors.append(f"Please enter English characters only for {field_name}.")
        return False
    return True


def validate_numeric(value, field_name="field", errors=None, allow_decimal=False):
    """Numbers only (digits + optional sign).  Allow a decimal point where the
    field genuinely needs decimals (prices, durations)."""
    if errors is None:
        errors = []
    if not value:
        return True
    text = str(value).strip()
    if not _NUMERIC_RE.match(text):
        errors.append(f"{field_name} must contain only numbers.")
        return False
    if allow_decimal:
        if not _DECIMAL_RE.match(text):
            errors.append(f"{field_name} must be a valid decimal number.")
            return False
    elif "." in text:
        errors.append(f"{field_name} must be a whole number.")
        return False
    return True


def validate_integer(value, field_name="field", errors=None, min_value=None, max_value=None):
    """Whole numbers only, optionally bounded."""
    if errors is None:
        errors = []
    if not value:
        return True
    text = str(value).strip()
    if not _INTEGER_RE.match(text):
        errors.append(f"{field_name} must be a whole number.")
        return False
    try:
        int_val = int(text)
    except ValueError:
        errors.append(f"{field_name} must be a whole number.")
        return False
    if min_value is not None and int_val < min_value:
        errors.append(f"{field_name} must be at least {min_value}.")
        return False
    if max_value is not None and int_val > max_value:
        errors.append(f"{field_name} must be at most {max_value}.")
        return False
    return True


def validate_decimal(value, field_name="field", errors=None, min_value=None, max_value=None):
    """Decimal numbers (e.g. prices like 99.50)."""
    if errors is None:
        errors = []
    if not value:
        return True
    text = str(value).strip()
    if not _DECIMAL_RE.match(text):
        errors.append(f"{field_name} must be a valid decimal number.")
        return False
    try:
        dec_val = float(text)
    except ValueError:
        errors.append(f"{field_name} must be a valid decimal number.")
        return False
    if min_value is not None and dec_val < min_value:
        errors.append(f"{field_name} must be at least {min_value}.")
        return False
    if max_value is not None and dec_val > max_value:
        errors.append(f"{field_name} must be at most {max_value}.")
        return False
    return True


def validate_either_language(value, field_name="field", errors=None,
                             english_validator=None):
    """Legacy single-value fields (item_name / restaurant_name / description)
    are synced to BOTH language columns, so the value must be valid as EITHER
    Arabic or English — never both. Only values that are valid in neither
    language (e.g. "@@@", emoji-only, digits-only) are rejected. This keeps
    old single-language API payloads working regardless of their script.

    `english_validator` is the English-side rule to apply: pass
    validate_english_name for NAME fields (a letter is required) or
    validate_english_text for free-text DESCRIPTION fields.
    """
    if errors is None:
        errors = []
    if not value:
        return True
    if english_validator is None:
        english_validator = validate_english_text
    arabic_errors, english_errors = [], []
    if validate_arabic_text(value, field_name, arabic_errors):
        return True
    if english_validator(value, field_name, english_errors):
        return True
    errors.append(f"{field_name} must contain Arabic or English letters.")
    return False


def validate_password(value, field_name="password", errors=None, min_length=8):
    """Password rules enforced in BOTH frontend and backend."""
    if errors is None:
        errors = []
    if _is_blank(value):
        errors.append(f"{field_name} is required.")
        return False
    if len(value) < min_length:
        errors.append(f"{field_name} must be at least {min_length} characters.")
        return False
    if not re.search(r"[A-Za-z]", value):
        errors.append(f"{field_name} must contain at least one letter.")
        return False
    if not re.search(r"[0-9]", value):
        errors.append(f"{field_name} must contain at least one number.")
        return False
    return True


def validate_english_name(value, field_name="field", errors=None):
    """English NAME field: single-line printable ASCII (letters, digits, spaces
    and normal name punctuation such as apostrophes / hyphens / parentheses),
    and it must contain at least one letter so punctuation-only junk such as
    "@@@" is rejected. Arabic text is rejected (outside the allowed range).

    Must pass : "McDonald's", "Big Mac 2", "KFC (Halal)"
    Must fail : "مطعم" (Arabic), "@@@" (no letters), multi-line text
    """
    if errors is None:
        errors = []
    if not value:
        return True
    text = str(value).strip()
    if not _EN_NAME_RE.match(text):
        errors.append(f"Please enter English characters only for {field_name}.")
        return False
    if not re.search(r"[A-Za-z]", text):
        errors.append(f"{field_name} must contain at least one English letter.")
        return False
    return True


def validate_email(value, field_name="Email", errors=None):
    """Proper email syntax check — never use the generic English-text validator
    for email addresses. Mirrors the frontend register rule (ASCII local part,
    domain, dot, TLD of at least 2 letters)."""
    if errors is None:
        errors = []
    if not value:
        return True
    text = str(value).strip()
    if not _EMAIL_RE.match(text):
        errors.append(f"Please enter a valid email address for {field_name}.")
        return False
    return True


def validate_username(value, field_name="Username", errors=None):
    """Application username rule (originally defined in user_routes.py):
    letters, digits and underscores only. Applies to accounts whose usernames
    follow that rule (restaurant users); customer usernames are intentionally
    format-free (only uniqueness is enforced)."""
    if errors is None:
        errors = []
    if not value:
        return True
    text = str(value).strip()
    if not _USERNAME_RE.match(text):
        errors.append(f"{field_name} may only contain letters, numbers and underscores.")
        return False
    return True
