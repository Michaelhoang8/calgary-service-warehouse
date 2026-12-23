"use strict";

const data = window.REVIEW_DATA;
const recovery = window.RECOVERY_DATA;
const format = new Intl.NumberFormat("en-CA");
const number = (value) => format.format(value);
const escape = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (character) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        character
      ],
  );
const sum = (rows, field) =>
  rows.reduce((total, row) => total + Number(row[field] ?? 0), 0);
const monthName = (value) =>
  new Date(`${value.slice(0, 7)}-02T00:00:00Z`).toLocaleDateString("en-CA", {
    month: "short",
    timeZone: "UTC",
  });
const search = document.querySelector("#search");
const month = document.querySelector("#month");
const dialog = document.querySelector("#service-detail");
const query = new URLSearchParams(location.search);
let displayed = [];
let visibleLimit = 25;

document.querySelector("#quality-badge").textContent = number(
  data.summary.outcome_unknown,
);
document.querySelector("#snapshot-date").textContent =
  `Downloaded ${data.source.retrieved_at.slice(0, 10)} UTC. Source updated through ${data.summary.latest_source_update.slice(0, 10)}.`;
document.querySelector("#totals").innerHTML = [
  [
    "Public requests",
    number(data.summary.accepted_requests),
    "Distinct source request IDs",
  ],
  ["Open at snapshot", number(data.summary.open_requests), "2025 cohort only"],
  [
    "Service / agency pairs",
    number(data.summary.services),
    "Source labels, not standardized types",
  ],
  [
    "Outcome needs review",
    number(data.summary.outcome_unknown),
    "Excluded from 30-day denominator",
  ],
]
  .map(
    ([label, value, note]) =>
      `<div><span class="total-label">${label}</span><strong class="total-value">${value}</strong><span class="total-note">${note}</span></div>`,
  )
  .join("");

const months = [
  ...new Set(data.monthly.map((row) => row.request_month)),
].sort();
months.forEach((value) =>
  month.add(new Option(`${monthName(value)} 2025`, value)),
);
month.value = months.includes(query.get("month")) ? query.get("month") : "all";
search.value = query.get("search") || "";
const monthlyTotals = months.map((value) => ({
  month: value,
  count: sum(
    data.monthly.filter((row) => row.request_month === value),
    "requests",
  ),
}));
const maxMonthly = Math.max(...monthlyTotals.map((row) => row.count));
document.querySelector("#month-chart").innerHTML = monthlyTotals
  .map(
    (row) =>
      `<button class="month-bar" data-month="${row.month}" aria-label="Filter${monthName(row.month)}: ${number(row.count)} requests"><strong>${number(row.count)}</strong><i style="height:${(row.count / maxMonthly) * 105}px"></i><span>${monthName(row.month)}</span></button>`,
  )
  .join("");

function selectedRows() {
  const term = search.value.toLowerCase().trim();
  return data.monthly.filter(
    (row) =>
      (month.value === "all" || row.request_month === month.value) &&
      (!term ||
        `${row.service_name} ${row.agency}`.toLowerCase().includes(term)),
  );
}

function renderServices(resetLimit = true) {
  if (resetLimit) visibleLimit = 25;
  const rows = selectedRows();
  const grouped = new Map();
  rows.forEach((row) => {
    if (!grouped.has(row.service_key)) grouped.set(row.service_key, []);
    grouped.get(row.service_key).push(row);
  });
  displayed = [...grouped.entries()]
    .map(([key, values]) => {
      const known = sum(values, "known_30d_outcomes");
      return {
        key,
        name: values[0].service_name,
        agency: values[0].agency,
        requests: sum(values, "requests"),
        open: sum(values, "open_at_snapshot"),
        unknown: sum(values, "requests") - known,
        known,
        closed30: sum(values, "closed_within_30d"),
        percent: known
          ? (sum(values, "closed_within_30d") / known) * 100
          : null,
      };
    })
    .sort((a, b) => b.requests - a.requests || a.name.localeCompare(b.name));
  document.querySelector("#result-count").textContent =
    `${number(displayed.length)} services · ${number(sum(displayed, "requests"))} requests · ${month.value === "all" ? "all 2025" : monthName(month.value)}`;
  document.querySelector("#service-rows").innerHTML = displayed.length
    ? displayed
        .slice(0, visibleLimit)
        .map(
          (row) =>
            `<tr><td><button data-service="${row.key}">${escape(row.name)}<small>${escape(row.agency)}</small></button></td><td>${number(row.requests)}</td><td>${number(row.open)}</td><td>${row.percent === null ? "Unavailable" : `<span class="mini-bar"><i style="width:${row.percent}%"></i></span><span class="percent">${row.percent.toFixed(1)}%</span>`}</td><td class="${row.unknown ? "uncertain" : ""}">${number(row.unknown)}</td></tr>`,
        )
        .join("")
    : '<tr><td colspan="5" class="empty">No services match these filters.</td></tr>';
  document.querySelector("#page-count").textContent =
    `Showing ${Math.min(visibleLimit, displayed.length)} of ${displayed.length} services`;
  document.querySelector("#more-services").hidden =
    visibleLimit >= displayed.length;
  document
    .querySelectorAll(".month-bar")
    .forEach((button) =>
      button.classList.toggle("selected", button.dataset.month === month.value),
    );
  const params = new URLSearchParams();
  if (month.value !== "all") params.set("month", month.value);
  if (search.value) params.set("search", search.value);
  history.replaceState(
    null,
    "",
    `${location.pathname}${params.size ? `?${params}` : ""}${location.hash}`,
  );
}

function openService(key) {
  const selected = displayed.find((row) => row.key === key);
  if (!selected) return;
  const profile = data.services.find((row) => row.service_key === key);
  const monthsForService = data.monthly
    .filter((row) => row.service_key === key)
    .sort((a, b) => a.request_month.localeCompare(b.request_month));
  const chosen =
    month.value === "all"
      ? profile
      : monthsForService.find((row) => row.request_month === month.value);
  const lower = (selected.closed30 / selected.requests) * 100;
  const upper =
    ((selected.closed30 + selected.unknown) / selected.requests) * 100;
  const max = Math.max(...monthsForService.map((row) => row.requests));
  const value = (numberOrNull) =>
    numberOrNull === null
      ? "Unavailable"
      : `${Number(numberOrNull).toFixed(1)} days`;
  document.querySelector("#detail-content").innerHTML =
    `<h2 id="detail-title">${escape(selected.name)}</h2><p class="detail-agency">${escape(selected.agency)} · ${month.value === "all" ? "all 2025" : monthName(month.value)}</p><div class="detail-stat"><span>Request records</span><strong>${number(selected.requests)}</strong></div><div class="detail-stat"><span>Known 30-day outcomes</span><strong>${number(selected.known)}</strong></div><div class="detail-stat"><span>Closed within 30 calendar days</span><strong>${number(selected.closed30)}</strong></div><div class="detail-stat"><span>Rate among known outcomes</span><strong>${selected.percent === null ? "Unavailable" : `${selected.percent.toFixed(1)}%`}</strong></div><div class="detail-stat"><span>Median dated closure</span><strong>${value(chosen.median_closed_days)}</strong></div><div class="detail-stat"><span>90th percentile dated closure</span><strong>${value(chosen.p90_closed_days)}</strong></div><div class="detail-warning">${number(selected.unknown)} outcomes are unknown. Across <strong>all ${number(selected.requests)} requests</strong>, the 30-day closure share is bounded by <strong>${lower.toFixed(1)}%–${upper.toFixed(1)}%</strong>, depending on their outcomes. These are uncertainty bounds, not statistical confidence intervals or an SLA.</div><h2>Monthly request volume</h2>${monthsForService.map((row) => `<div class="detail-month"><span>${monthName(row.request_month)}</span><i style="width:${(row.requests / max) * 100}%"></i><b>${number(row.requests)}</b></div>`).join("")}<p class="metric-note">Dated closure percentiles describe closed records only. Case mix and service-specific targets are not available, so cross-service speed rankings are not supported.</p>`;
  dialog.showModal();
}

function showView(name, updateUrl = true) {
  if (!["operations", "quality", "phones", "lineage", "recovery"].includes(name))
    name = "operations";
  document
    .querySelectorAll(".view")
    .forEach((section) =>
      section.classList.toggle("active", section.id === name),
    );
  document.querySelectorAll("nav button").forEach((button) => {
    button.classList.toggle("active", button.dataset.view === name);
    if (button.dataset.view === name)
      button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  if (updateUrl)
    history.replaceState(
      null,
      "",
      `${location.pathname}${location.search}#${name}`,
    );
  if (name === "lineage") requestAnimationFrame(drawLineage);
}

document.querySelector("nav").addEventListener("click", (event) => {
  const button = event.target.closest("[data-view]");
  if (button) showView(button.dataset.view);
});
document.querySelector("#service-rows").addEventListener("click", (event) => {
  const button = event.target.closest("[data-service]");
  if (button) openService(button.dataset.service);
});
document.querySelector("#month-chart").addEventListener("click", (event) => {
  const button = event.target.closest("[data-month]");
  if (button) {
    month.value = button.dataset.month;
    renderServices();
  }
});
search.addEventListener("input", renderServices);
month.addEventListener("change", renderServices);
document.querySelector("#more-services").addEventListener("click", () => {
  visibleLimit += 25;
  renderServices(false);
});
document
  .querySelector("#close-detail")
  .addEventListener("click", () => dialog.close());
dialog.addEventListener("click", (event) => {
  if (
    event.target === dialog &&
    event.clientX < dialog.getBoundingClientRect().left
  )
    dialog.close();
});
document.querySelector("#download").addEventListener("click", () => {
  const rows = selectedRows();
  const fields = [
    "service_name",
    "agency",
    "request_month",
    "requests",
    "open_at_snapshot",
    "known_30d_outcomes",
    "closed_within_30d",
    "outcome_unknown",
    "observed_30d_percent",
  ];
  const cell = (value) => `"${String(value ?? "").replace(/"/g, '""')}"`;
  const csv = [
    fields.join(","),
    ...rows.map((row) => fields.map((field) => cell(row[field])).join(",")),
  ].join("\r\n");
  const url = URL.createObjectURL(
    new Blob([csv], { type: "text/csv;charset=utf-8" }),
  );
  const link = Object.assign(document.createElement("a"), {
    href: url,
    download: "calgary-service-selection.csv",
  });
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 500);
});

document.querySelector("#reconciliation").innerHTML = [
  ["Source records", data.source.raw_rows],
  ["Accepted facts", data.summary.accepted_requests],
  ["Quarantined", sum(data.quarantine, "rows")],
  ["Model tests passed", data.dbt.tests],
]
  .map(
    ([label, count]) =>
      `<div><span>${label}</span><strong>${number(count)}</strong></div>`,
  )
  .join("");
const labels = {
  usable: "Known outcome logic",
  unmapped_status: "Unmapped source status",
  status_date_conflict: "Status/date disagreement",
  closed_date_missing: "Closed date missing",
};
document.querySelector("#quality-bars").innerHTML = data.quality
  .map(
    (row) =>
      `<div class="quality-row ${row.outcome_quality !== "usable" ? "warning" : ""}"><div class="row-label"><span>${labels[row.outcome_quality] || escape(row.outcome_quality)}</span><strong>${number(row.rows)}</strong></div><div class="bar"><i style="width:${(row.rows / data.summary.accepted_requests) * 100}%"></i></div></div>`,
  )
  .join("");
document.querySelector("#status-list").innerHTML = data.statuses
  .map(
    (row) =>
      `<div class="status-row"><span>${escape(row.status)}</span><strong>${number(row.rows)}</strong></div>`,
  )
  .join("");
document.querySelector("#quarantine-summary").textContent =
  `${number(sum(data.quarantine, "rows"))} rejected records`;
document.querySelector("#quality-examples").innerHTML = data.examples
  .map(
    (row) =>
      `<tr><td>${escape(row.request_id)}</td><td>${escape(row.status)}</td><td>${row.closed_at ? escape(row.closed_at.slice(0, 10)) : "Unavailable"}</td><td>${escape(labels[row.outcome_quality] || row.outcome_quality)}</td><td>${escape(row.service_name)}</td></tr>`,
  )
  .join("");

const columns = [
  ["current_requests", "versions", "batches", "quarantine"],
  ["stg_requests"],
  ["dim_service", "dim_community", "fct_requests"],
  ["mart_service_month", "mart_community"],
];
document.querySelector("#lineage-graph").innerHTML =
  '<svg class="lineage-edges" aria-hidden="true"></svg>' +
  columns
    .map(
      (names, index) =>
        `<div class="lineage-column">${names
          .map((name) => {
            const node = data.lineage.find((item) => item.name === name);
            return `<button class="lineage-node ${index === 0 ? "first" : ""}" data-node="${escape(node.id)}"><span>${node.kind === "source" ? "SOURCE" : index === 3 ? "MART" : index === 2 ? "MODEL" : "STAGING"}</span><strong>${escape(node.name)}</strong></button>`;
          })
          .join("")}</div>`,
    )
    .join("");
function drawLineage() {
  const graph = document.querySelector("#lineage-graph");
  const bounds = graph.getBoundingClientRect();
  if (!bounds.width) return;
  const elements = new Map(
    [...graph.querySelectorAll("[data-node]")].map((element) => [
      element.dataset.node,
      element,
    ]),
  );
  const svg = graph.querySelector("svg");
  svg.setAttribute("viewBox", `0 0 ${bounds.width} ${bounds.height}`);
  svg.innerHTML = data.lineage
    .flatMap((node) =>
      node.parents.map((parent) => {
        if (!elements.has(parent) || !elements.has(node.id)) return "";
        const from = elements.get(parent).getBoundingClientRect();
        const to = elements.get(node.id).getBoundingClientRect();
        const x1 = from.right - bounds.left,
          y1 = from.top + from.height / 2 - bounds.top;
        const x2 = to.left - bounds.left,
          y2 = to.top + to.height / 2 - bounds.top;
        const middle = (x1 + x2) / 2;
        return `<path d="M${x1},${y1} C${middle},${y1} ${middle},${y2} ${x2},${y2}"/>`;
      }),
    )
    .join("");
}
window.addEventListener("resize", drawLineage);
function selectNode(id) {
  const node = data.lineage.find((item) => item.id === id);
  document
    .querySelectorAll("[data-node]")
    .forEach((button) =>
      button.classList.toggle("selected", button.dataset.node === id),
    );
  const parents = node.parents.map(
    (parent) => data.lineage.find((item) => item.id === parent)?.name || parent,
  );
  document.querySelector("#lineage-detail").innerHTML =
    `<h2>${escape(node.name)}</h2><p>${escape(node.description || "Source audit relation maintained by the transactional ingestion pipeline.")}</p><a href="../warehouse/${escape(node.path)}">Open model or source definition</a><small>Direct dependencies: ${parents.length ? escape(parents.join(", ")) : "Python ingestion"}</small>`;
}
document.querySelector("#lineage-graph").addEventListener("click", (event) => {
  const button = event.target.closest("[data-node]");
  if (button) selectNode(button.dataset.node);
});
selectNode(data.lineage.find((node) => node.name === "fct_requests").id);
document.querySelector("#recovery-checks").innerHTML = recovery.checks
  .map(
    (check) =>
      `<div class="check-row"><span>${check.passed ? "PASS" : "FAIL"}</span><div>${escape(check.check)}</div></div>`,
  )
  .join("");
renderServices();
showView(location.hash.slice(1), false);
