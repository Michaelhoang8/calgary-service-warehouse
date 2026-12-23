/* Phone line view. The queue formulas mirror pipeline/phones.py; tests compare the two. */
(function (root) {
  function erlangA(perHour, handle, agents, patience) {
    const arrive = perHour / 3600, serve = 1 / handle, quit = 1 / patience;
    let weight = 1, total = 1, queue = 0, below = 1;
    for (let n = agents; n > 0; n--) {
      below *= (n * serve) / arrive;
      total += below;
      if (below < 1e-15) break;
    }
    for (let k = 1; ; k++) {
      weight *= arrive / (agents * serve + k * quit);
      total += weight;
      queue += k * weight;
      if (weight * k < 1e-12 * total && k > arrive / quit) break;
    }
    const waiting = queue / total;
    return { gaveUp: (waiting * quit) / arrive, wait: waiting / arrive };
  }
  function agentsFor(perHour, handle, patience, limit) {
    if (perHour <= 0) return 0;
    let low = 1, high = Math.max(2, Math.ceil(((perHour * handle) / 3600) * 2) + 10);
    while (low < high) {
      const mid = (low + high) >> 1;
      if (erlangA(perHour, handle, mid, patience).gaveUp <= limit) high = mid;
      else low = mid + 1;
    }
    return low;
  }
  if (typeof module !== "undefined") module.exports = { erlangA, agentsFor };
  const data = root.PHONES;
  if (!data || typeof document === "undefined") return;

  const $ = (id) => document.getElementById(id), n = (x) => Math.round(x).toLocaleString("en-CA"), pct = (x) => `${Math.round(x * 100)}%`;
  const first = data.years.find((y) => y.year === 2016), last = data.years.at(-1);
  $("phones-scope").innerHTML = `${n(data.source.calls)} calls to the main line,<br>${data.source.first} to ${data.source.last}.`;
  $("phones-totals").innerHTML = [
    ["Calls in 2016", n(first.offered), `${pct(first.gave_up)} gave up`], ["Calls in 2022", n(last.offered), `${pct(last.gave_up)} gave up, to 7 December`],
    ["Average wait, 2022", `${(last.wait / 60).toFixed(1)} min`, `${(first.wait / 60).toFixed(1)} min in 2016`], ["Callers hold for about", `${Math.round(data.patience / 60)} min`, "estimated average before hanging up"],
  ].map(([label, value, note]) => `<div><p class="total-label">${label}</p><p class="total-value">${value}</p><p class="total-note">${note}</p></div>`).join("");

  const W = 1080, H = 250, most = Math.max(...data.months.map((m) => m[1])), step = (W - 44) / data.months.length, y = (v) => 210 - (v / most) * 180;
  $("phones-months").innerHTML = `<svg class="phone-chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Calls per day fell by about a quarter while the share giving up rose from ${pct(first.gave_up)} to ${pct(last.gave_up)}">${data.months.map(([month, calls, gone, wait], i) => {
    const x = 44 + i * step, lost = calls * gone;
    return `<g><title>${month}: ${n(calls)} calls, ${pct(gone)} gave up, average wait ${wait} s</title><rect x="${x}" y="${y(calls - lost)}" width="${step - 1.5}" height="${210 - y(calls - lost)}" fill="#087b82"/><rect x="${x}" y="${y(calls)}" width="${step - 1.5}" height="${y(calls - lost) - y(calls)}" fill="#d98324"/></g>${month.endsWith("-01") ? `<text x="${x}" y="230">${month.slice(0, 4)}</text>` : ""}`;
  }).join("")}<text x="38" y="${y(80000) + 4}" text-anchor="end">80k</text><text x="38" y="${y(40000) + 4}" text-anchor="end">40k</text></svg>`;

  const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  function staff() {
    const f = Object.fromEntries([...new FormData($("staff-form"))].map(([k, v]) => [k, Number(v)]));
    if (!(f.handle >= 1 && f.handle <= 30 && f.open >= 1 && f.open <= 24 && f.limit >= 1 && f.limit <= 50 && f.shrink >= 0 && f.shrink <= 60)) {
      $("staff-note").textContent = "Check the four numbers: one is empty or out of range.";
      return;
    }
    const handle = f.handle * 60, plan = data.weekdays.map((calls) => {
      const hourly = calls / f.open, agents = agentsFor(hourly, handle, data.patience, f.limit / 100), now = agentsFor(hourly, handle, data.patience, last.gave_up);
      return { calls, agents, now, shift: Math.ceil(agents / (1 - f.shrink / 100)), wait: erlangA(hourly, handle, agents, data.patience).wait };
    });
    $("staff-rows").innerHTML = plan.map((p, i) => `<tr><td>${DAYS[i]}</td><td>${n(p.calls)}</td><td>${p.agents}</td><td>${p.shift}</td><td>${p.wait < 60 ? `${Math.round(p.wait)} s` : `${(p.wait / 60).toFixed(1)} min`}</td></tr>`).join("");
    const busy = plan.reduce((a, b) => (b.calls > a.calls ? b : a));
    $("staff-note").textContent = `On the busiest day, getting from ${pct(last.gave_up)} giving up to ${f.limit}% takes about ${busy.agents - busy.now} more agents on the phones at once (${busy.now} to ${busy.agents}). Calls are spread evenly over the busy hours, so a real roster needs more at peaks. Minutes per call and busy hours are your assumptions; the City does not publish them.`;
  }
  $("staff-form").addEventListener("input", staff);
  $("staff-form").addEventListener("submit", (e) => e.preventDefault());
  staff();

  const top = Math.max(...data.forecast.map((d) => d[1]));
  $("phones-ahead").innerHTML = `<svg class="phone-chart" viewBox="0 0 520 210" role="img" aria-label="Forecast calls per day">${data.forecast.map(([day, calls], i) => {
    const h = (calls / top) * 150, x = i * 18.5, when = new Date(`${day}T12:00`), monday = when.getDay() === 1;
    return `<g><title>${when.toLocaleDateString("en-CA", { weekday: "long", month: "long", day: "numeric" })}: ${n(calls)}</title><rect x="${x}" y="${170 - h}" width="15.500" height="${h}" fill="${[0, 6].includes(when.getDay()) ? "#9cc9cb" : "#087b82"}"/></g>${monday ? `<text x="${x}" y="190">${when.toLocaleDateString("en-CA", { month: "short", day: "numeric" })}</text>` : ""}`;
  }).join("")}</svg>`;
  const b = data.backtest;
  $("phones-test").innerHTML = `The forecast starts from the last day on file. Tested four weeks ahead from the first of every month, it was off by <strong>${pct(b.steady.error)}</strong> in 2018 and 2019, against ${pct(b.steady.simple_error)} for averaging the last four weeks. In the pandemic it was off by ${pct(b.pandemic.error)}, and since by ${pct(b.recent.error)}. Holidays dip because offices close.`;
})(typeof window === "undefined" ? globalThis : window);
