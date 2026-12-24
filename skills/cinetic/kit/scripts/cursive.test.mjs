import assert from 'node:assert/strict';
import test from 'node:test';
import { accentKey, hasCursiveLetter } from '../src/kit/cursive.ts';

test('only words with cursive letters opt out of character timing on a mixed line', () => {
  const words = 'مرحبا، API، 123، ١٢٣'.split(' ');
  assert.deepEqual(words.map(hasCursiveLetter), [true, false, false, false]);
});

test('an Arabic mark alone does not change Latin line spacing', () => {
  assert.equal(hasCursiveLetter('API\u0651،'), false);
  assert.equal(hasCursiveLetter('API مَرْحَبًا،'), true);
});

test('Words accents keep hamza and dakuten distinct from the unmarked letter', () => {
  assert.equal(accentKey('ا\u0654رسل'), accentKey('أَرْسِلْ،'));
  assert.notEqual(accentKey('ا\u0654رسل'), accentKey('ارسل'));
  assert.equal(accentKey('か\u3099く'), accentKey('がく'));
  assert.notEqual(accentKey('か\u3099く'), accentKey('かく'));
});

test('Words accents preserve attached marks that have no NFC composition', () => {
  assert.equal(new Set(['ขาว', 'ข่าว', 'ข้าว'].map(accentKey)).size, 3);
  assert.notEqual(accentKey('कि'), accentKey('की'));
  assert.equal(accentKey('ข่าว！'), accentKey('ข่าว'));
  assert.equal(accentKey('API\u0651،'), accentKey('api'));
});
