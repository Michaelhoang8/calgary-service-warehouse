const D = JSON.parse(document.getElementById('data').textContent);
const $ = (id) => document.getElementById(id);
const say = (n) => n.toLocaleString('en');
const KINDS = unpack(Uint8Array.from(atob($('tickets').textContent), (c) => c.charCodeAt(0)), D.kinds.length);
const date = (day) => new Date(Date.UTC(2025, 0, 1 + day)).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
const days = (n) => `${say(n)} ${n === 1 ? 'day' : 'days'}`;
let shown = false, now;

function work() {
  const kind = KINDS[$('kind').value], today = +$('day').value, seen = seenOn(kind, today);
  const later = seenOn(kind, END, today), curves = [finishedOnly(seen), everyone(seen), everyone(later)];
  now = { today, seen, curves, a: daysUntil(curves[0]), b: daysUntil(curves[1]), c: daysUntil(curves[2]) };
  draw();
}
const digits = (n) => (n === null ? '---' : String(n));
function draw() {
  const { today, seen, a, b, c } = now, waiting = seen.filter((s) => !s.done).length;
  $('today').textContent = `It’s ${date(today)}`;
  $('a').textContent = digits(a);
  $('b').textContent = digits(b);
  $('bsay').textContent = b === null ? `Too soon to say. Over ${days(now.curves[1].length - 1)}` : '8 in 10 will be done within this many days';
  $('c').textContent = shown ? digits(c) : '';
  $('csay').textContent = !shown ? 'Nobody knows yet' : c === null ? `More than 2 in 10 still weren’t done by ${date(END)}` : '8 in 10 were done within this many days';
  $('see').textContent = shown ? 'Hide what happened' : 'Wait and see';
  const near = (x) => x !== null && c !== null && Math.abs(x - c) <= Math.max(1, c / 4);
  $('say').textContent = !shown
    ? `${say(seen.length)} people have reported one this year. ${say(waiting)} are still waiting.`
    : c === null
      ? `Asking the ones who’d been served, you’d have been told ${days(a)}. ${b === null ? 'The other way knew it couldn’t tell yet.' : ''}`
      : a === b && near(a)
        ? 'Hardly anyone was left waiting, so both ways get it right.'
        : b === null
          ? `You’d have been told ${days(a)}, and it took ${days(c)}. The other way knew it couldn’t tell yet, and said so.`
          : near(b)
            ? `You’d have been told ${days(a)}, and it took ${days(c)}. Counting the line said ${days(b)}.`
            : `You’d have been told ${days(a)}, and it took ${days(c)}. Counting the line said ${days(b)}, which is off too.`;
  // a hundred tickets that stand for all of them, shortest first
  const order = [...seen].sort((x, y) => x.waited - y.waited || y.done - x.done);
  $('who').textContent = `Here’s everyone who reported one before ${date(today)}, squeezed into 100 tickets. ${Math.round((100 * waiting) / seen.length)} are still waiting.`;
  $('line').replaceChildren(
    ...Array.from({ length: 100 }, (_, k) => {
      const s = order[Math.floor(((k + 0.5) * order.length) / 100)], i = document.createElement('i');
      i.textContent = s.waited + (s.done ? '' : '+');
      i.className = s.done ? '' : 'wait';
      return i;
    }),
  );
  chart();
}
function chart() {
  const w = $('chart').clientWidth, h = $('chart').clientHeight, { curves, a, b, c } = now;
  const far = Math.min(400, Math.max(12, 1.5 * Math.max(a ?? 0, b ?? now.curves[1].length, shown ? (c ?? 300) : 0))), X = (d) => 48 + (d / far) * (w - 60), Y = (s) => h - 44 - s * (h - 66);
  const line = (curve, on) => {
    let path = `M${X(0)} ${Y(0)}`;
    for (let d = 0; d <= far && d < curve.length; d++) path += `V${Y(curve[d]).toFixed(1)}H${X(Math.min(far, d + 1)).toFixed(1)}`;
    if (on && curve.length < far) path += `H${X(far)}`;
    return path;
  };
  const step = [1, 2, 5, 10, 20, 50, 100].find((s) => far / s <= (w < 600 ? 5 : 9)) ?? 100;
  let out = `<path d="M${X(0)} ${Y(0.8)}H${w - 12}" stroke="#2b1712" stroke-dasharray="4 5"/><g font-size="16" fill="#2b1712" font-family="Work"><text x="${w - 12}" y="${Y(0.8) + 22}" text-anchor="end" font-weight="700">8 in 10 done</text><text x="40" y="${Y(1) + 5}" text-anchor="end">All</text><text x="40" y="${Y(0)}" text-anchor="end">0</text>`;
  for (let d = 0; d <= far; d += step) out += `<text x="${X(d)}" y="${h - 20}" text-anchor="middle">${d}</text>`;
  out += `<text x="${w - 12}" y="${h - 2}" text-anchor="end">Days</text></g>`;
  if (shown) out += `<path d="${line(curves[2])}" fill="none" stroke="#17633a" stroke-width="10" stroke-opacity=".38"/>`;
  out += `<path d="${line(curves[0], true)}" fill="none" stroke="#c91f26" stroke-width="3.5"/><path d="${line(curves[1])}" fill="none" stroke="#2b1712" stroke-width="3.5"/>`;
  out += `<g font-size="17" font-weight="700" font-family="Work" transform="translate(${X(0) + (w < 600 ? 34 : w * 0.5)} ${Y(0) - 74})"><text fill="#c91f26">Only the ones already served</text><text y="24" fill="#2b1712">Everyone in the line</text>${shown ? '<text y="48" fill="#17633a">What really happened</text>' : ''}</g>`;
  $('chart').innerHTML = out;
}
D.kinds.forEach((k, i) => $('kind').add(new Option(k, i)));
$('kind').onchange = $('day').oninput = work;
$('see').onclick = () => {
  shown = !shown;
  draw();
};

const S = D.score, bar = (name, parts) => {
  const box = document.createElement('div');
  box.append(Object.assign(document.createElement('b'), { textContent: name }));
  const row = Object.assign(document.createElement('div'), { className: 'bar' });
  row.append(...parts.filter((p) => p[1]).map(([cls, n, word]) => Object.assign(document.createElement('i'), { className: cls, textContent: n / S.tries > 0.2 ? `${say(n)} ${word}` : n / S.tries > 0.05 && innerWidth > 700 ? say(n) : '', title: word, style: `width:${(100 * n) / S.tries}%` })));
  box.append(row);
  return box;
};
$('tries').textContent = `This stood at the counter on the first of every month from March to December, asked about every kind of request that takes over a week, and then checked what really happened. That’s ${say(S.tries)} questions.`;
$('bars').append(
  bar('Asking the ones who’ve been served', [['r', S.finished, 'right'], ['n', S.tries - S.finished, 'wrong']]),
  bar('Counting everyone in the line', [['r', S.everyone, 'right'], ['u', S.unsure, 'said it was too soon'], ['n', S.tries - S.everyone - S.unsure, 'wrong']]),
);
$('fair').textContent = `Counting everyone was wrong ${say(S.tries - S.everyone - S.unsure)} times. Another ${say(S.unsure)} times, in white, it said it was too soon to tell. “Right” means within a quarter of the real answer. The obvious way was too short ${say(S.short)} times out of ${say(S.tries)}.`;
$('notes').innerHTML = `These are real requests to Calgary’s 311 line in 2025, <a href="https://data.calgary.ca/Services-and-Amenities/311-Service-Requests/iahh-g8bj">published by the City</a> and last updated on 27 November 2026. ${say(KINDS.reduce((s, k) => s + k.came.length, 0))} of them are on this page. Each morning is rebuilt from the dates on the list, so it can’t show dates that were changed later. “Done” means the City closed it, which isn’t always the same as fixed. The method is Kaplan and Meier’s, from 1958. It assumes that requests still waiting will go like earlier ones did, which can fail when the season changes or a backlog gets cleared. This is an independent project, not the City’s.`;
$('kind').value = D.kinds.indexOf('A parking sign');
new ResizeObserver(() => now && chart()).observe($('chart'));
document.fonts.ready.then(work);
work();
