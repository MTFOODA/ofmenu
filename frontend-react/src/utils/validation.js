/**
 * src/utils/validation.js
 * ---------------------------------------------------------------------------
 * Centralized, reusable input validation for the React frontend.
 *
 * Rules mirror the Flask backend exactly (see app/validation.py) so a value is
 * either valid or rejected with a clear, translated error message — never
 * silently converted and never trusted on the client alone.
 */

/* ---- Arabic text ------------------------------------------------------------
   Mirrors backend validate_arabic_text: Arabic script PLUS embedded Latin
   words/digits/punctuation — bilingual menu data mixes scripts
   ("برجر Mushroom") — but the value must contain at least one Arabic letter
   so a purely English string is rejected ("Hello" fails, "مطعم" passes). */
const ARABIC_LETTER = '[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]';
const ARABIC_SPACE = '\\s';
const ARABIC_PUNCT = '[\\u060C\\u061B\\u061F\\u066A-\\u066D\\u0600-\\u0605\\u0610-\\u0615\\u0661-\\u066D]';
const ARABIC_DIACRITIC = '[\\u064B-\\u065F\\u06D6-\\u06ED]';
const ARABIC_FULLSTOP = '\\u06D4';

/* Charset for an Arabic field: Arabic letters/punctuation/diacritics/full stop
   PLUS full printable ASCII (Latin letters, digits, punctuation), tab/newline
   for multi-line descriptions and common Unicode dashes. */
export const ARABIC_PATTERN = new RegExp(
  `^[\\u0600-\\u06FF\\u0750-\\u077F\\u08A0-\\u08FF\\uFB50-\\uFDFF\\uFE70-\\uFEFF` +
  `\\u060C\\u061B\\u061F\\u066A-\\u066D\\u0600-\\u0605\\u0610-\\u0615\\u0661-\\u066D` +
  `\\u064B-\\u065F\\u06D6-\\u06ED\\u06D4\\s\\t\\n\\r\\u0020-\\u007E\\u2010-\\u2015\\u2212]+$`
);

/* At least one Arabic LETTER anywhere (digits/punctuation alone don't count).
   Same ranges as backend _ARABIC_LETTER_ANYWHERE_RE. */
const ARABIC_LETTER_ANYWHERE = /[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]/;

/* ---- English-only text ---------------------------------------------------
   Allows A-Z, a-z, digits (when the field legitimately needs them), spaces and
   common English punctuation. */
export const ENGLISH_PATTERN = /^[A-Za-z0-9\s\-',.\u2010-\u2015\u2212]+$/;

/* ---- English free text (descriptions): printable ASCII + tab/newline -----
   Mirrors backend _EN_RE — normal English punctuation and multi-line text
   are allowed, Arabic characters are rejected. */
export const ENGLISH_TEXT_PATTERN = /^[\t\n\r\u0020-\u007E\u2010-\u2015\u2212]+$/;

/* ---- English name: single-line printable ASCII (no tab/newline) ----------
   The name must additionally contain at least one letter (see
   validateEnglishName) so "@@@" is rejected but "McDonald's" / "Big Mac 2"
   stay valid. */
export const ENGLISH_NAME_PATTERN = /^[\u0020-\u007E\u2010-\u2015\u2212]+$/;

/* ---- Email / username ----------------------------------------------------
   EMAIL_PATTERN  mirrors backend _EMAIL_RE (also matches the register page's
   inline email check). USERNAME_PATTERN is the application's username rule
   (letters, digits, underscores — see backend user_routes.py). */
export const EMAIL_PATTERN = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;
export const USERNAME_PATTERN = /^[A-Za-z0-9_]+$/;

/* ---- Numeric / integer / decimal -----------------------------------------
   Digits + optional sign.  Decimal allows a single decimal point.
   Integers reject a decimal point. */
export const NUMERIC_PATTERN = /^[+-]?[0-9]*(?:\.[0-9]+)?$/;
export const INTEGER_PATTERN = /^[+-]?[0-9]+$/;
export const DECIMAL_PATTERN = /^[+-]?([0-9]+\.[0-9]+|\.[0-9]+|[0-9]+)$/;

/* ---- Helpers ------------------------------------------------------------- */
export function isBlank(value) {
  return value === null || value === undefined || String(value).trim() === '';
}

export function validateArabicText(value, fieldName = 'field', options = {}) {
  // allowDigits kept for call-site compatibility — digits are always allowed
  // (they are part of the printable-ASCII range), mirroring the backend.
  if (isBlank(value)) return { valid: true };
  const text = String(value).trim();
  if (!ARABIC_PATTERN.test(text)) {
    return { valid: false, error: `Please enter Arabic or English characters only for ${fieldName}.` };
  }
  if (!ARABIC_LETTER_ANYWHERE.test(text)) {
    return { valid: false, error: `${fieldName} must contain at least one Arabic letter.` };
  }
  return { valid: true };
}

export function validateEnglishText(value, fieldName = 'field', options = {}) {
  // Mirrors backend validate_english_text (FREE TEXT / descriptions): digits
  // are always allowed, so the legacy allowDigits option is accepted for
  // call-site compatibility but is a no-op.
  if (isBlank(value)) return { valid: true };
  const text = String(value).trim();
  if (!ENGLISH_TEXT_PATTERN.test(text)) {
    return { valid: false, error: `Please enter English characters only for ${fieldName}.` };
  }
  return { valid: true };
}

/**
 * English NAME field (mirrors backend validate_english_name): single-line
 * printable ASCII with at least one letter. "McDonald's" and "Big Mac 2"
 * pass; "@@@" (no letters) and Arabic text fail.
 */
export function validateEnglishName(value, fieldName = 'field', options = {}) {
  if (isBlank(value)) return { valid: true };
  const text = String(value).trim();
  if (!ENGLISH_NAME_PATTERN.test(text)) {
    return { valid: false, error: `Please enter English characters only for ${fieldName}.` };
  }
  if (!/[A-Za-z]/.test(text)) {
    return { valid: false, error: `${fieldName} must contain at least one English letter.` };
  }
  return { valid: true };
}

/**
 * Email address (mirrors backend validate_email) — never validate an email
 * with the generic English-text rule.
 */
export function validateEmail(value, fieldName = 'Email', options = {}) {
  if (isBlank(value)) return { valid: true };
  const text = String(value).trim();
  if (!EMAIL_PATTERN.test(text)) {
    return { valid: false, error: `Please enter a valid email address for ${fieldName}.` };
  }
  return { valid: true };
}

/**
 * Username (mirrors backend validate_username): letters, digits and
 * underscores only. Customer usernames are intentionally format-free and are
 * only checked for uniqueness server-side.
 */
export function validateUsername(value, fieldName = 'Username', options = {}) {
  if (isBlank(value)) return { valid: true };
  const text = String(value).trim();
  if (!USERNAME_PATTERN.test(text)) {
    return { valid: false, error: `${fieldName} may only contain letters, numbers and underscores.` };
  }
  return { valid: true };
}

export function validateNumeric(value, fieldName = 'field', options = {}) {
  const { allowDecimal = false } = options;
  if (isBlank(value)) return { valid: true };
  const text = String(value).trim();
  if (!NUMERIC_PATTERN.test(text)) {
    return { valid: false, error: `${fieldName} must contain only numbers.` };
  }
  if (allowDecimal) {
    if (!DECIMAL_PATTERN.test(text)) {
      return { valid: false, error: `${fieldName} must be a valid decimal number.` };
    }
  } else if (text.includes('.')) {
    return { valid: false, error: `${fieldName} must be a whole number.` };
  }
  return { valid: true };
}


export function validateDecimal(value, fieldName = 'field', options = {}) {
  const { min, max } = options;
  if (isBlank(value)) return { valid: true };
  const text = String(value).trim();
  if (!DECIMAL_PATTERN.test(text)) {
    return { valid: false, error: `${fieldName} must be a valid decimal number.` };
  }
  const n = Number(text);
  if (min !== undefined && n < min) {
    return { valid: false, error: `${fieldName} must be at least ${min}.` };
  }
  if (max !== undefined && n > max) {
    return { valid: false, error: `${fieldName} must be at most ${max}.` };
  }
  return { valid: true };
}

export function validatePassword(value, fieldName = 'password', options = {}) {
  const { minLength = 8 } = options;
  if (isBlank(value)) {
    return { valid: false, error: `${fieldName} is required.` };
  }
  const errors = [];
  if (value.length < minLength) {
    errors.push(`${fieldName} must be at least ${minLength} characters.`);
  }
  if (!/[A-Za-z]/.test(value)) {
    errors.push(`${fieldName} must contain at least one letter.`);
  }
  if (!/[0-9]/.test(value)) {
    errors.push(`${fieldName} must contain at least one number.`);
  }
  if (errors.length > 0) {
    return { valid: false, error: errors.join(' '), errors };
  }
  return { valid: true };
}

/**
 * Simple boolean check matching the backend password rules
 * (8+ chars, at least 1 letter, at least 1 number).
 * Use together with a translated message, e.g.:
 *   if (!isStrongPassword(pw)) setErr(t('shared.password_rule'));
 */
export function isStrongPassword(value) {
  return (
    typeof value === 'string' &&
    value.length >= 8 &&
    /[A-Za-z]/.test(value) &&
    /[0-9]/.test(value)
  );
}

export function validateInteger(value, fieldName = 'field', options = {}) {
  const { min, max } = options;
  if (isBlank(value)) return { valid: true };
  const text = String(value).trim();
  if (!INTEGER_PATTERN.test(text)) {
    return { valid: false, error: `${fieldName} must be a whole number.` };
  }
  const n = Number(text);
  if (min !== undefined && n < min) {
    return { valid: false, error: `${fieldName} must be at least ${min}.` };
  }
  if (max !== undefined && n > max) {
    return { valid: false, error: `${fieldName} must be at most ${max}.` };
  }
  return { valid: true };
}

