// The same sums as waiting.py, for the page.
export const MOST = 0.8, END = 695; // 8 in 10; and the day the list was last updated

/** Unpack the tickets: for each kind, the day each came in and how many days it took, or -1 if it's still open. */
export function unpack(bytes, kinds) {
  let at = 0;
  const next = () => {
    let value = 0, shift = 0, byte;
    do {
      byte = bytes[at++];
      value |= (byte & 127) << shift;
      shift += 7;
    } while (byte > 127);
    return value;
  };
  return Array.from({ length: kinds }, () => {
    const came = [], took = [];
    for (let day = 0; day < 365; day++) for (let n = next(); n; n--) came.push(day);
    for (let i = 0; i < came.length; i++) took.push(next() - 1);
    return { came, took };
  });
}

/** What you'd know that morning, counting up to the end of yesterday. */
export function seenOn({ came, took }, today, before = today) {
  const out = [];
  for (let i = 0; i < came.length && came[i] < before; i++) {
    const done = took[i] >= 0 && came[i] + took[i] < today;
    out.push({ waited: done ? took[i] : today - 1 - came[i], done });
  }
  return out;
}

/** The obvious way: of the finished ones, what share took this many days or fewer? */
export function finishedOnly(seen) {
  const done = seen.filter((s) => s.done), counts = [];
  for (const s of done) counts[s.waited] = (counts[s.waited] ?? 0) + 1;
  let sum = 0;
  return Array.from(counts, (n) => (sum += n ?? 0) / done.length);
}

/** Kaplan and Meier: each day, of those who have waited this long, what share gets finished? */
export function everyone(seen) {
  const last = seen.reduce((m, s) => Math.max(m, s.waited), 0), ends = Array(last + 1).fill(0), leaves = Array(last + 1).fill(0);
  for (const s of seen) {
    leaves[s.waited]++;
    if (s.done) ends[s.waited]++;
  }
  let left = seen.length, still = 1;
  return leaves.map((n, day) => {
    still *= left ? 1 - ends[day] / left : 1;
    left -= n;
    return 1 - still;
  });
}

/** The first day that enough of them are done, or null if it never gets there. */
export function daysUntil(share, enough = MOST) {
  const day = share.findIndex((s) => s >= enough - 1e-12);
  return day < 0 ? null : day;
}
