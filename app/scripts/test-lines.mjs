// Run: node --experimental-strip-types scripts/test-lines.mjs
// The bike status on Home comes from these helpers, so they must never overstate it.
import assert from 'node:assert/strict';

import { bikesAt, holdAxis } from '../src/clock.ts';

const peaks = [{ from: '07:30', to: '09:30' }, { from: '16:00', to: '19:00' }];
const at = (h, m = 0) => h * 60 + m;

assert.deepEqual(bikesAt(peaks, at(10)), { inside: null, next: peaks[1] });
assert.equal(bikesAt(peaks, at(16)).inside, peaks[1], 'the first minute of a peak is a peak');
assert.equal(bikesAt(peaks, at(18, 59)).inside, peaks[1]);
assert.deepEqual(bikesAt(peaks, at(19)), { inside: null, next: null }, 'bikes return when the window ends');
assert.deepEqual(bikesAt([], at(8)), { inside: null, next: null });

const first = holdAxis(null, { a: 600, b: 660, ticks: [] }, 30);
assert.equal(first.b, 690, 'leaves room for late trains');
assert.equal(holdAxis(first, { a: 600, b: 680, ticks: [] }, 30), first, 'a train that fits does not rescale the lines');
assert.equal(holdAxis(first, { a: 600, b: 720, ticks: [] }, 30).b, 720, 'one that overflows widens it');

console.log('lines ok');
