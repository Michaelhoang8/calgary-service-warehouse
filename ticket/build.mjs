// Pack the page into one file that opens anywhere: node ticket/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';

const at = (name) => new URL(name, import.meta.url);
const text = (name) => readFileSync(at(name), 'utf8').replaceAll('\r\n', '\n');
const base64 = (name) => readFileSync(at(name)).toString('base64');
const { score, services } = JSON.parse(text('results.json'));

let page = text('page/source.html');
for (const [key, value] of Object.entries({
  '@@SHOW@@': base64('page/Lobster.woff2'),
  '@@TEXT@@': base64('page/Work.woff2'),
  '@@DIGITS@@': base64('page/Digits.woff2'),
  '@@TICKETS@@': base64('tickets.bin'),
  '@@DATA@@': JSON.stringify({ score, kinds: services.map((s) => s.shown) }),
  '@@CODE@@': (text('line.js') + text('page/page.js')).replace(/^export /gm, ''),
}))
  page = page.replace(key, () => value);
writeFileSync(at('index.html'), page);
