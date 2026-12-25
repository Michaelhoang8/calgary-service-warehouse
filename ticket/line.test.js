import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { END, daysUntil, everyone, finishedOnly, seenOn, unpack } from './line.js';

const read = (name) => readFileSync(new URL(name, import.meta.url), 'utf8');
const before = read('index.html');
await import('./build.mjs');
const { services } = JSON.parse(read('results.json'));
const kinds = unpack(readFileSync(new URL('tickets.bin', import.meta.url)), services.length);
const dayOf = (date) => (Date.parse(date) - Date.parse('2025-01-01')) / 864e5;

test('the page gets the same answers as the Python program', () => {
  assert.equal(END, dayOf('2026-11-27'));
  services.forEach((service, i) => {
    for (const [date, answer] of Object.entries(service.checks)) {
      const today = dayOf(date), seen = seenOn(kinds[i], today);
      assert.equal(seen.length, answer.asked);
      assert.equal(seen.filter((s) => !s.done).length, answer.waiting);
      assert.equal(daysUntil(finishedOnly(seen)), answer.finished, `${service.shown} ${date}`);
      assert.equal(daysUntil(everyone(seen)), answer.everyone, `${service.shown} ${date}`);
      assert.equal(daysUntil(everyone(seenOn(kinds[i], END, today))), answer.truth, `${service.shown} ${date}`);
    }
  });
});

test('with nobody waiting, both ways agree', () => {
  const seen = [0, 1, 1, 4, 9].map((waited) => ({ waited, done: true }));
  const a = finishedOnly(seen), b = everyone(seen);
  a.forEach((x, i) => assert.ok(Math.abs(x - b[i]) < 1e-12));
});

test('the committed page is current', () => assert.equal(read('index.html'), before));
