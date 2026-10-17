"""Final verification: backend compile + semantic validator behavior."""
import py_compile, pathlib, sys

root = pathlib.Path(__file__).resolve().parent
fail = 0
for p in sorted((root / 'app').rglob('*.py')):
    try:
        py_compile.compile(str(p), doraise=True)
    except Exception as ex:
        fail += 1
        print('COMPILE FAIL', p, ex)
print('backend py_compile:', 'ALL OK' if fail == 0 else f'{fail} FAILED')

sys.path.insert(0, str(root))
from app.validation import (
    validate_english_name, validate_english_text, validate_arabic_text,
    validate_email, validate_username, validate_numeric, validate_decimal,
    validate_password, validate_either_language,
)

cases = [
    ('eng name "McDonald\'s"', validate_english_name("McDonald's"), True),
    ('eng name "Big Mac 2"', validate_english_name('Big Mac 2'), True),
    ('eng name Arabic rejected', validate_english_name('مطعم'), False),
    ('eng name "@@@@" rejected', validate_english_name('@@@@'), False),
    ('eng text punctuation OK', validate_english_text('Normal English punctuation.'), True),
    ('eng text Arabic rejected', validate_english_text('العربية'), False),
    ('arabic text OK', validate_arabic_text('مطعم'), True),
    ('arabic mixed script OK', validate_arabic_text('برجر Mushroom'), True),
    ('arabic description OK', validate_arabic_text('وصف'), True),
    ('arabic text English rejected', validate_arabic_text('Hello'), False),
    ('arabic text digits-only rejected', validate_arabic_text('123'), False),
    ('arabic text punctuation-only rejected', validate_arabic_text('@@@'), False),
    ('either language: English name OK',
     validate_either_language('Burger King', 'Item name', english_validator=validate_english_name), True),
    ('either language: Arabic name OK',
     validate_either_language('برجر', 'Item name', english_validator=validate_english_name), True),
    ('either language: junk rejected',
     validate_either_language('@@@', 'Item name', english_validator=validate_english_name), False),
    ('email OK', validate_email('test@example.com'), True),
    ('email bad rejected', validate_email('not-an-email'), False),
    ('username OK', validate_username('user_123'), True),
    ('username space rejected', validate_username('user name'), False),
    ('numeric OK', validate_numeric('123'), True),
    ('numeric bad rejected', validate_numeric('abc'), False),
    ('decimal OK', validate_decimal('99.50'), True),
    ('decimal bad rejected', validate_decimal('9.9.9'), False),
    ('password OK', validate_password('Str0ngPass!'), True),
    ('password short rejected', validate_password('abc123'), False),
]

passed = failed = 0
for label, res, expect_ok in cases:
    ok = (res is True) if expect_ok else (res is not True)
    if ok:
        passed += 1
        print('  PASS ', label)
    else:
        failed += 1
        print('  FAIL ', label, '->', res)

print(f'backend validators: {passed} passed, {failed} failed')
sys.exit(1 if (fail or failed) else 0)
