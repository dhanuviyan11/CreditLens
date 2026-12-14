const state = {
  borrowers: [],
  statements: [],
  currentAssessmentId: null,
  currentBorrowerName: "",
};

const fmtNum = (val, decimals = 2) => {
  if (val === null || val === undefined) return "—";
  const n = Number(val);
  return Number.isNaN(n) ? String(val) : n.toLocaleString(undefined, { maximumFractionDigits: decimals });
};

const bandBadgeClass = (band) => {
  if (band === "LOW") return "badge badge-good";
  if (band === "MODERATE") return "badge badge-warn";
  if (band === "ELEVATED" || band === "HIGH" || band === "CRITICAL") return "badge badge-bad";
  return "badge badge-muted";
};

async function apiGet(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`GET ${url} failed (${res.status})`);
  return res.json();
}

async function apiPost(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data?.error?.message || `POST ${url} failed`);
  return data;
}

// Tabs
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
  });
});

async function checkReadiness() {
  const badge = document.getElementById("db-status");
  try {
    const data = await apiGet("/ready");
    badge.textContent = `DB: ${data.database}`;
    badge.className = "badge badge-good";
  } catch {
    badge.textContent = "DB: unavailable";
    badge.className = "badge badge-bad";
  }
}

async function loadPortfolio() {
  const exp = await apiGet("/api/v1/portfolio/exposure");
  const primary = exp.currencies[0];
  if (primary) {
    document.getElementById("kpi-committed").textContent = `${fmtNum(primary.total_committed)} ${primary.currency}`;
    document.getElementById("kpi-drawn").textContent = `${fmtNum(primary.total_drawn)} ${primary.currency}`;
    document.getElementById("kpi-ead").textContent = `${fmtNum(primary.total_ead)} ${primary.currency}`;
    document.getElementById("kpi-facilities").textContent = primary.facility_count;
  }

  const conc = await apiGet("/api/v1/portfolio/concentration?top_n=8");
  const barsEl = document.getElementById("industry-bars");
  barsEl.innerHTML = "";
  conc.by_industry.forEach((b) => {
    const row = document.createElement("div");
    row.className = "bar-row";
    row.innerHTML = `
      <div class="bar-label"><span>${b.label}</span><span>${b.committed_share_pct}% (${fmtNum(b.committed_amount)} ${b.currency})</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${b.committed_share_pct}%"></div></div>
    `;
    barsEl.appendChild(row);
  });

  const tbody = document.getElementById("top-borrowers-body");
  tbody.innerHTML = "";
  conc.top_borrowers.forEach((b) => {
    const tr = document.createElement("tr");
    tr.className = "clickable";
    tr.innerHTML = `
      <td>${b.label}</td>
      <td>${b.currency}</td>
      <td class="num">${fmtNum(b.committed_amount)}</td>
      <td class="num">${fmtNum(b.drawn_amount)}</td>
      <td class="num">${fmtNum(b.ead_amount)}</td>
      <td class="num">${b.committed_share_pct}%</td>
    `;
    tr.addEventListener("click", () => openBorrowerInUnderwriting(b.key));
    tbody.appendChild(tr);
  });

  await loadExpectedLoss();
}

async function loadExpectedLoss() {
  const lgd = document.getElementById("lgd-slider").value;
  const useBand = document.getElementById("use-band-pd").checked;
  document.getElementById("lgd-val").textContent = Number(lgd).toFixed(2);
  const el = await apiGet(`/api/v1/portfolio/expected-loss?illustrative_lgd=${lgd}&use_illustrative_band_pd=${useBand}`);
  const box = document.getElementById("el-summary");
  const cur = el.currencies[0];
  if (!cur) {
    box.textContent = "No loan facilities found.";
    return;
  }
  box.innerHTML = `
    <div><strong>Covered Facilities:</strong> ${cur.covered_facilities} / ${cur.covered_facilities + cur.missing_risk_data_facilities}</div>
    <div><strong>Covered EAD:</strong> ${fmtNum(cur.covered_ead)} ${cur.currency}</div>
    <div><strong>Uncovered EAD (Missing PD/LGD):</strong> ${fmtNum(cur.uncovered_ead)} ${cur.currency}</div>
    <div><strong>Illustrative 1Y Expected Loss:</strong> ${cur.total_expected_loss !== null ? `${fmtNum(cur.total_expected_loss)} ${cur.currency}` : "Not calculable (run assessments first)"}</div>
    ${cur.warnings.map((w) => `<div class="warning-item">${w}</div>`).join("")}
  `;
}

document.getElementById("lgd-slider").addEventListener("input", loadExpectedLoss);
document.getElementById("use-band-pd").addEventListener("change", loadExpectedLoss);

async function loadBorrowers() {
  const industry = document.getElementById("industry-filter").value;
  const url = `/api/v1/borrowers?limit=100${industry ? `&industry_code=${industry}` : ""}`;
  const data = await apiGet(url);
  state.borrowers = data.items;

  const indSelect = document.getElementById("industry-filter");
  if (indSelect.options.length === 1) {
    const industries = [...new Set(data.items.map((b) => b.industry_code))].sort();
    industries.forEach((ind) => {
      const opt = document.createElement("option");
      opt.value = ind;
      opt.textContent = ind;
      indSelect.appendChild(opt);
    });
  }

  const bSelect = document.getElementById("borrower-select");
  bSelect.innerHTML = "";
  data.items.forEach((b) => {
    const opt = document.createElement("option");
    opt.value = b.id;
    opt.textContent = `${b.legal_name} [${b.industry_code}]`;
    bSelect.appendChild(opt);
  });

  if (data.items.length > 0) {
    await onBorrowerSelected(data.items[0].id);
  }
}

function openBorrowerInUnderwriting(borrowerId) {
  document.querySelector('[data-tab="underwriting"]').click();
  const bSelect = document.getElementById("borrower-select");
  bSelect.value = borrowerId;
  onBorrowerSelected(borrowerId);
}

async function onBorrowerSelected(borrowerId) {
  const borrower = state.borrowers.find((b) => b.id === borrowerId);
  if (!borrower) return;
  state.currentBorrowerName = borrower.legal_name;

  document.getElementById("borrower-meta").innerHTML = `
    <span class="badge badge-muted">Industry: ${borrower.industry_code}</span>
    <span class="badge badge-muted">Country: ${borrower.country_code}</span>
    <span class="badge badge-muted">Currency: ${borrower.base_currency}</span>
    ${borrower.is_synthetic ? '<span class="badge badge-warn">Synthetic Entity</span>' : ""}
  `;

  const stmts = await apiGet(`/api/v1/borrowers/${borrowerId}/statements?limit=20`);
  state.statements = stmts.items;

  const sSel = document.getElementById("stmt-select");
  const pSel = document.getElementById("prior-stmt-select");
  sSel.innerHTML = "";
  pSel.innerHTML = '<option value="">None</option>';

  stmts.items.forEach((s, idx) => {
    const label = `${s.fiscal_year_label} (${s.statement_basis})`;
    sSel.innerHTML += `<option value="${s.id}" ${idx === 0 ? "selected" : ""}>${label}</option>`;
    pSel.innerHTML += `<option value="${s.id}" ${idx === 1 ? "selected" : ""}>${label}</option>`;
  });

  if (stmts.items.length > 0) {
    await loadStatementDetail(stmts.items[0].id);
  }

  const existingAssessments = await apiGet(`/api/v1/borrowers/${borrowerId}/assessments?limit=1`);
  if (existingAssessments.items.length > 0) {
    const full = await apiGet(`/api/v1/assessments/${existingAssessments.items[0].id}`);
    renderAssessment(full);
  } else {
    document.getElementById("assessment-section").classList.add("hidden");
  }
}

async function loadStatementDetail(statementId) {
  const stmt = await apiGet(`/api/v1/statements/${statementId}`);
  document.getElementById("stmt-meta-note").textContent =
    `${stmt.fiscal_year_label} | ${stmt.currency} (${stmt.unit_scale}) | Source: ${stmt.source_type}`;
  const tbody = document.getElementById("line-items-body");
  tbody.innerHTML = "";
  stmt.line_items.forEach((li) => {
    const stateBadge = li.is_missing
      ? '<span class="badge badge-bad">Missing</span>'
      : li.is_derived
      ? '<span class="badge badge-warn">Derived</span>'
      : '<span class="badge badge-good">Reported</span>';
    tbody.innerHTML += `
      <tr>
        <td><code>${li.metric_code}</code></td>
        <td>${li.reported_label}</td>
        <td class="num">${li.is_missing ? "NULL" : fmtNum(li.amount, 4)}</td>
        <td>${stateBadge}</td>
      </tr>
    `;
  });
}

function renderAssessment(a) {
  state.currentAssessmentId = a.id;
  document.getElementById("assessment-section").classList.remove("hidden");
  document.getElementById("stress-no-assessment").classList.add("hidden");
  document.getElementById("stress-controls").classList.remove("hidden");
  document.getElementById("stress-target-label").textContent =
    `Target: ${state.currentBorrowerName} | Baseline Score: ${a.total_score ?? "Incomplete"} (${a.risk_band})`;

  document.getElementById("total-score").textContent = a.total_score !== null ? `${a.total_score} / 100` : "Incomplete";
  const badge = document.getElementById("score-band-badge");
  badge.textContent = a.risk_band;
  badge.className = bandBadgeClass(a.risk_band);
  document.getElementById("assessment-status-line").textContent = `Status: ${a.status.toUpperCase()}`;

  const compEl = document.getElementById("component-bars");
  compEl.innerHTML = "";
  Object.entries(a.component_scores).forEach(([k, v]) => {
    const pct = v !== null ? Number(v) : 0;
    compEl.innerHTML += `
      <div class="bar-row">
        <div class="bar-label"><span>${k.replaceAll("_", " ")}</span><span>${v !== null ? v : "Missing"}</span></div>
        <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
      </div>
    `;
  });

  document.getElementById("assessment-warnings").innerHTML = a.warnings
    .map((w) => `<div class="warning-item">${w}</div>`)
    .join("");

  const rList = document.getElementById("reasons-list");
  rList.innerHTML = "";
  a.reasons.forEach((r) => {
    const cls = r.impact === "positive" ? "badge-good" : r.impact === "negative" ? "badge-bad" : "badge-muted";
    rList.innerHTML += `
      <li>
        <div><strong>${r.reason_code}</strong> &mdash; ${r.description}</div>
        <span class="badge ${cls}">${r.impact}</span>
      </li>
    `;
  });

  const mBody = document.getElementById("metrics-body");
  mBody.innerHTML = "";
  a.metrics.forEach((m) => {
    const stCls = m.calculation_status === "ok" ? "badge-good" : "badge-warn";
    mBody.innerHTML += `
      <tr>
        <td><code>${m.metric_code}</code></td>
        <td class="num">${m.metric_value !== null ? `${fmtNum(m.metric_value, 2)} ${m.unit}` : "—"}</td>
        <td><span class="badge ${stCls}">${m.calculation_status}</span></td>
        <td><code>${m.formula_description}</code></td>
        <td class="muted-note">${m.warnings.join(" ")}</td>
      </tr>
    `;
  });
}

document.getElementById("industry-filter").addEventListener("change", loadBorrowers);
document.getElementById("borrower-select").addEventListener("change", (e) => onBorrowerSelected(e.target.value));
document.getElementById("stmt-select").addEventListener("change", (e) => loadStatementDetail(e.target.value));

document.getElementById("run-assessment-btn").addEventListener("click", async () => {
  const borrowerId = document.getElementById("borrower-select").value;
  const statementId = document.getElementById("stmt-select").value;
  const priorId = document.getElementById("prior-stmt-select").value || null;
  if (!borrowerId || !statementId) return;
  const btn = document.getElementById("run-assessment-btn");
  btn.disabled = true;
  try {
    const assessment = await apiPost(`/api/v1/borrowers/${borrowerId}/assessments`, {
      statement_id: statementId,
      prior_statement_id: priorId,
    });
    renderAssessment(assessment);
    await loadExpectedLoss();
  } finally {
    btn.disabled = false;
  }
});

// Stress testing sliders
const bindSlider = (id, labelId, suffix, prefixPlus = false) => {
  const el = document.getElementById(id);
  const lbl = document.getElementById(labelId);
  el.addEventListener("input", () => {
    const v = Number(el.value);
    lbl.textContent = `${prefixPlus && v > 0 ? "+" : ""}${v}${suffix}`;
  });
};
bindSlider("rev-shock", "rev-shock-val", "%", true);
bindSlider("cost-shock", "cost-shock-val", "%", true);
bindSlider("rate-shock", "rate-shock-val", " bps", true);
bindSlider("wc-shock", "wc-shock-val", " days", false);

document.getElementById("run-stress-btn").addEventListener("click", async () => {
  if (!state.currentAssessmentId) return;
  const btn = document.getElementById("run-stress-btn");
  btn.disabled = true;
  try {
    const res = await apiPost(`/api/v1/assessments/${state.currentAssessmentId}/stress-tests`, {
      scenario_name: `ui_scenario_${Date.now()}`,
      description: "Interactive UI stress test",
      revenue_shock_pct: document.getElementById("rev-shock").value,
      operating_cost_shock_pct: document.getElementById("cost-shock").value,
      interest_rate_shock_bps: document.getElementById("rate-shock").value,
      receivables_delay_days: Number(document.getElementById("wc-shock").value),
    });

    const bSc = res.baseline_metrics.scorecard;
    const sSc = res.stressed_metrics.scorecard;
    document.getElementById("st-base-score").textContent = bSc.total_score ?? "Incomplete";
    document.getElementById("st-new-score").textContent = sSc.total_score ?? "Incomplete";
    const bB = document.getElementById("st-base-band");
    bB.textContent = bSc.risk_band;
    bB.className = bandBadgeClass(bSc.risk_band);
    const sB = document.getElementById("st-new-band");
    sB.textContent = sSc.risk_band;
    sB.className = bandBadgeClass(sSc.risk_band);

    document.getElementById("stress-warnings").innerHTML = (res.stressed_metrics.warnings || [])
      .map((w) => `<div class="warning-item">${w}</div>`)
      .join("");

    const body = document.getElementById("stress-metrics-body");
    body.innerHTML = "";
    Object.entries(res.baseline_metrics.metrics).forEach(([code, bm]) => {
      const sm = res.stressed_metrics.metrics[code];
      body.innerHTML += `
        <tr>
          <td><code>${code}</code></td>
          <td class="num">${bm.value !== null ? fmtNum(bm.value, 2) : "—"}</td>
          <td class="num">${sm.value !== null ? fmtNum(sm.value, 2) : "—"}</td>
          <td>${bm.unit}</td>
          <td><span class="badge ${sm.status === "ok" ? "badge-good" : "badge-warn"}">${sm.status}</span></td>
        </tr>
      `;
    });
  } finally {
    btn.disabled = false;
  }
});

// Initial load
checkReadiness();
loadPortfolio();
loadBorrowers();

