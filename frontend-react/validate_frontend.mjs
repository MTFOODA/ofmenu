import * as m from './src/utils/validation.js';

// [value, validator, expectedValid]
const cases = [
  ["McDonald's", m.validateEnglishName, true],
  ['Big Mac 2', m.validateEnglishName, true],
  ['مطعم', m.validateEnglishName, false],
  ['@@@@', m.validateEnglishName, false],
  ['Normal English punctuation.', m.validateEnglishText, true],
  ['العربية', m.validateEnglishText, false],
  ['test@example.com', m.validateEmail, true],
  ['not-an-email', m.validateEmail, false],
  ['user_123', m.validateUsername, true],
  ['user name', m.validateUsername, false],
  ['99.50', m.validateDecimal, true],
  ['123', m.validateNumeric, true],
  ['abc', m.validateNumeric, false],
  ['abc123', m.validatePassword, false],
  ['short', m.validatePassword, false],
  ['Str0ngPass!', m.validatePassword, true],
  // Arabic fields: mixed script is fine, but at least one Arabic LETTER.
  ['مطعم', m.validateArabicText, true],
  ['برجر Mushroom', m.validateArabicText, true],
  ['وصف', m.validateArabicText, true],
  ['Hello', m.validateArabicText, false],
  ['123', m.validateArabicText, false],
  ['@@@', m.validateArabicText, false],
];

let pass = 0;
let fail = 0;
for (const [v, fn, expected] of cases) {
  const r = fn(v);
  const ok = r.valid === expected;
  if (ok) { pass++; } else { fail++; }
  console.log(
    ok ? 'PASS' : 'FAIL',
    JSON.stringify(v),
    '-> got', r.valid ? 'VALID' : 'INVALID',
    '| expected', expected ? 'VALID' : 'INVALID',
    r.error || ''
  );
}
console.log('FRONTEND VALIDATORS:', pass, 'passed,', fail, 'failed');
process.exit(fail > 0 ? 1 : 0);
