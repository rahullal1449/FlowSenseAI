import { api } from "./api.js";
import {
  renderCycleRingSvg,
  renderCycleTrendChart,
  renderSeverityTrendChart,
  renderSymptomFrequencyChart,
} from "./charts.js";
import { iconSvg } from "./icons.js";
import { animateCountUpElements } from "./motion.js";
import { mountWellness3D } from "./scene3d.js";

const SYMPTOM_TYPES = [
  "cramps",
  "headache",
  "fatigue",
  "bloating",
  "acne",
  "mood_changes",
  "energy_levels",
  "pcos_observation",
  "other",
];

const WELLNESS_TYPES = [
  { value: "hydration", label: "Hydration" },
  { value: "sleep", label: "Sleep" },
  { value: "nutrition", label: "Nutrition" },
  { value: "gentle_movement", label: "Gentle Movement" },
  { value: "self_care", label: "Self-Care" },
  { value: "other", label: "Other" },
];

const state = {
  user: null,
  currentView: "dashboard",
  dashboard: null,
  cycles: null,
  cycleAnalytics: null,
  symptoms: null,
  symptomAnalytics: null,
  predictionsHistory: null,
  wellnessSummary: null,
  wellnessLogs: null,
  medications: null,
  sosContacts: null,
  sosAlerts: null,
  reports: null,
  doctorSummary: null,
  calendarMonth: new Date(),
};

function esc(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function fmtLabel(value) {
  if (!value) return "—";
  return String(value).replaceAll("_", " ");
}

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

function showToast(msg) {
  const el = document.getElementById("global-toast");
  const errEl = document.getElementById("global-error");
  errEl.classList.add("hidden");
  el.textContent = msg;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 4500);
}

function showError(msg) {
  const el = document.getElementById("global-error");
  const toastEl = document.getElementById("global-toast");
  toastEl.classList.add("hidden");
  el.textContent = msg;
  el.classList.remove("hidden");
}

function clearBanners() {
  document.getElementById("global-toast").classList.add("hidden");
  document.getElementById("global-error").classList.add("hidden");
}

function openModal(title, htmlContent) {
  const modal = document.getElementById("app-modal");
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = htmlContent;
  modal.showModal();
}

function closeModal() {
  const modal = document.getElementById("app-modal");
  if (modal.open) modal.close();
}

async function loadCoreData() {
  const [
    dashboard,
    cyclesResp,
    cycleAnalytics,
    symptomsResp,
    predictionsResp,
    wellnessResp,
    medsResp,
    sosContactsResp,
    sosAlertsResp,
    reportsResp,
    doctorResp,
  ] = await Promise.all([
    api.get("/api/analytics/dashboard"),
    api.get("/api/cycles?limit=50"),
    api.get("/api/analytics/cycles"),
    api.get("/api/symptoms?limit=50"),
    api.get("/api/predictions?limit=20"),
    api.get("/api/wellness?limit=20"),
    api.get("/api/medications?limit=25"),
    api.get("/api/sos/contacts"),
    api.get("/api/sos/alerts?limit=20"),
    api.get("/api/reports/summary"),
    api.get("/api/reports/doctor-summary"),
  ]);
  state.dashboard = dashboard;
  state.cycles = cyclesResp;
  state.cycleAnalytics = cycleAnalytics;
  state.symptoms = symptomsResp;
  state.predictionsHistory = predictionsResp;
  state.wellnessLogs = wellnessResp;
  state.medications = medsResp;
  state.sosContacts = sosContactsResp;
  state.sosAlerts = sosAlertsResp;
  state.wellnessSummary = dashboard.wellness_summary;
  state.symptomAnalytics = dashboard.symptom_analytics;
  state.reports = reportsResp;
  state.doctorSummary = doctorResp;
}

function setActiveNav(view) {
  state.currentView = view;
  document.querySelectorAll("#sidebar-nav .nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === view);
  });
  window.scrollTo({ top: 0, behavior: "instant" });

  const subHeader = document.getElementById("subview-header");
  if (subHeader) {
    subHeader.classList.toggle("hidden", view === "dashboard");
  }

  const titles = {
    dashboard: ["Dashboard", "Real-time overview from your MongoDB Atlas health records"],
    cycles: ["Cycle Tracker", "Log, edit, and review your menstrual cycle calendar and history"],
    symptoms: ["Symptom Tracker", "Track symptoms, severity trends, and estimated phase correlations"],
    predictions: ["Predictions & ML", "Adaptive statistical baseline and scikit-learn regression evaluation"],
    pcos: ["PCOS Awareness", "Medically responsible education and self-reported observations"],
    wellness: ["Wellness & Medications", "Cycle-synced guidance, medication/supplement timing, and hydration logs"],
    sos: ["Safety & SOS Care Circle", "Up to 3 trusted emergency contacts, 1-tap SOS alert handoff, and safety flags"],
    reports: ["Health Reports & Doctor Brief", "Monthly summaries, 1-page printable clinical brief, and CSV/JSON exports"],
    settings: ["Settings & Privacy", "Account preferences, data exports, and permanent deletion"],
  };
  const [title, sub] = titles[view] || titles.dashboard;
  document.getElementById("view-title").textContent = title;
  document.getElementById("view-subtitle").textContent = sub;
}

function buildWeekTimelineHtml(periodDates, predictedDates, fertileDates) {
  const days = [];
  const base = new Date();
  for (let offset = -1; offset < 6; offset++) {
    const dt = new Date(Date.UTC(base.getUTCFullYear(), base.getUTCMonth(), base.getUTCDate() + offset));
    const iso = dt.toISOString().slice(0, 10);
    const weekday = dt.toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" }).toUpperCase();
    const dayNum = dt.getUTCDate();
    let cls = "";
    let label = "Normal";
    if (periodDates.has(iso)) {
      cls = "period";
      label = "Confirmed period";
    } else if (predictedDates.has(iso)) {
      cls = "predicted";
      label = "Estimated period window";
    } else if (fertileDates.has(iso)) {
      cls = "fertile";
      label = "Estimated fertile window";
    }
    days.push(`
      <div class="timeline-day" title="${iso} — ${label}">
        <span>${weekday}</span>
        <span class="timeline-dot ${cls}">${dayNum}</span>
      </div>
    `);
  }
  return `<div class="timeline-strip" aria-label="7-day cycle timeline">${days.join("")}</div>`;
}

function renderRedFlagBannerHtml(redFlags) {
  if (!redFlags || !redFlags.has_alerts || !redFlags.alerts?.length) return "";
  const itemsHtml = redFlags.alerts
    .map(
      (a) => `
      <div style="margin-bottom:0.45rem;">
        <strong>${esc(a.title)}:</strong> ${esc(a.trigger_summary)} ${esc(a.guidance)}
      </div>`
    )
    .join("");
  return `
    <div class="alert alert-error" style="margin-bottom:1.1rem;justify-content:space-between;flex-wrap:wrap;gap:0.75rem;" role="alert">
      <div style="flex:1;min-width:250px;">
        <div style="font-weight:800;margin-bottom:0.35rem;">When to Seek Urgent Care (Non-Diagnostic Safety Notice)</div>
        ${itemsHtml}
        <div class="kpi-sub">${esc(redFlags.disclaimer || "")}</div>
      </div>
      <div style="display:flex;gap:0.5rem;align-items:center;flex-wrap:wrap;">
        <button type="button" class="btn btn-sos btn-sm" data-open-sos="true">Alert Trusted Contact (SOS)</button>
        <button type="button" class="btn btn-secondary btn-sm" data-jump-view="sos">Manage SOS Contacts</button>
      </div>
    </div>`;
}

function renderDashboardView(container) {
  const d = state.dashboard;
  const ov = d.cycle_overview;
  const pred = d.latest_prediction;
  const sym = d.symptom_analytics;
  const prefs = d.preferences?.dashboard_preferences || {};
  const recs = d.wellness_summary?.recommendations || [];
  const firstName = (state.user?.name || "there").split(" ")[0];

  const { periodDates, predictedDates, fertileDates } = buildCalendarDateSets();
  const timelineHtml = buildWeekTimelineHtml(periodDates, predictedDates, fertileDates);

  const redFlagHtml = renderRedFlagBannerHtml(d.red_flag_alerts);

  const warningsHtml =
    ov.data_quality_warnings && ov.data_quality_warnings.length
      ? `<div class="alert alert-warning" style="margin-bottom:1.1rem;">
           <div><strong>Data Quality Notice:</strong> ${ov.data_quality_warnings.map(esc).join(" ")}</div>
         </div>`
      : "";

  const statusLine = ov.current_cycle_day
    ? `Cycle Day ${ov.current_cycle_day} | ${pred?.predicted_period_date ? `Estimated ${esc(pred.predicted_period_date)}` : "Need 2+ starts to forecast"}`
    : "No cycles recorded yet | Log your first period";

  const topRec = recs[0];
  const secondRec = recs[1];

  const fertileBox =
    prefs.show_fertile_window !== false
      ? `<div class="card card-sage" style="padding:0.95rem;">
           <div style="display:flex;align-items:center;justify-content:space-between;gap:0.4rem;">
             <strong style="font-size:0.92rem;">Fertile Window</strong>
             <span style="color:var(--sage-dark);">${iconSvg("checkCircle", 18)}</span>
           </div>
           <div class="kpi-sub" style="margin-top:0.35rem;">
             ${
               pred?.estimated_fertile_window?.start
                 ? `${esc(pred.estimated_fertile_window.start)} to ${esc(pred.estimated_fertile_window.end)} <span class="badge badge-sage" style="margin-top:0.35rem;">Estimated</span>`
                 : "Available once 2+ cycles are logged"
             }
           </div>
         </div>`
      : `<div class="card" style="padding:0.95rem;">
           <strong style="font-size:0.92rem;">Fertile Window Hidden</strong>
           <div class="kpi-sub" style="margin-top:0.35rem;">Hidden by your Settings preferences.</div>
         </div>`;

  container.innerHTML = `
    ${redFlagHtml}
    ${warningsHtml}

    <section class="dash-hero-grid" aria-label="Dashboard Hero">
      <div class="card card-blush" style="display:flex;flex-direction:column;justify-content:space-between;">
        <div>
          <h1 class="greeting-title">Welcome, ${esc(firstName)}!</h1>
          <p class="greeting-sub">Track &amp; understand your menstrual health.</p>

          <div class="cycle-status-strip">
            <span>${statusLine}</span>
            <span class="badge badge-blush" style="text-transform:capitalize;">${ov.current_estimated_phase ? esc(fmtLabel(ov.current_estimated_phase)) : "New"}</span>
          </div>

          <div style="display:flex;gap:0.65rem;flex-wrap:wrap;">
            <button type="button" class="btn btn-primary" data-jump-view="cycles">${iconSvg("plus", 16)}Log Period</button>
            <button type="button" class="btn btn-blush" data-jump-view="symptoms">${iconSvg("activity", 16)}Log Symptoms</button>
          </div>
        </div>

        <div class="quick-action-dock" aria-label="Quick module shortcuts">
          <button type="button" class="dock-tile" data-jump-view="cycles">
            <span class="dock-icon icon-blush">${iconSvg("calendar", 17)}</span>
            <span>Log Period</span>
          </button>
          <button type="button" class="dock-tile" data-jump-view="symptoms">
            <span class="dock-icon icon-lavender">${iconSvg("activity", 17)}</span>
            <span>Symptoms</span>
          </button>
          <button type="button" class="dock-tile" data-jump-view="predictions">
            <span class="dock-icon icon-blush">${iconSvg("sparkles", 17)}</span>
            <span>ML Forecast</span>
          </button>
          <button type="button" class="dock-tile" data-jump-view="pcos">
            <span class="dock-icon icon-sage">${iconSvg("book", 17)}</span>
            <span>PCOS Info</span>
          </button>
          <button type="button" class="dock-tile" data-jump-view="reports">
            <span class="dock-icon icon-sage">${iconSvg("fileText", 17)}</span>
            <span>Reports</span>
          </button>
        </div>
      </div>

      <div class="card cycle-ring-card">
        ${renderCycleRingSvg(ov, pred)}
      </div>

      <div class="card" style="display:flex;flex-direction:column;justify-content:space-between;">
        <div>
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.6rem;">
            <strong style="font-size:1.02rem;">Cycle Summary</strong>
            <span class="badge badge-sage">Confirmed Logs</span>
          </div>
          <div style="display:grid;gap:0.5rem;font-size:0.89rem;">
            <div style="display:flex;justify-content:space-between;">
              <span style="color:var(--muted);">Last Period</span>
              <strong>${ov.last_recorded_period ? esc(ov.last_recorded_period.period_start_date) : "—"}</strong>
            </div>
            <div style="display:flex;justify-content:space-between;">
              <span style="color:var(--muted);">Avg Cycle Length</span>
              <strong>${ov.average_cycle_length !== null ? `${ov.average_cycle_length} days` : "—"}</strong>
            </div>
            <div style="display:flex;justify-content:space-between;">
              <span style="color:var(--muted);">Avg Duration</span>
              <strong>${ov.average_period_duration !== null ? `${ov.average_period_duration} days` : "—"}</strong>
            </div>
            <div style="display:flex;justify-content:space-between;">
              <span style="color:var(--muted);">Prediction Model</span>
              <strong style="text-transform:capitalize;">${esc(fmtLabel(pred?.prediction_method || "none"))}</strong>
            </div>
            <div style="display:flex;justify-content:space-between;">
              <span style="color:var(--muted);">Uncertainty Range</span>
              <strong>${pred?.uncertainty_information?.margin_days ? `±${pred.uncertainty_information.margin_days} days` : "—"}</strong>
            </div>
          </div>
          <p class="kpi-sub" style="margin:0.75rem 0 0;">${esc(ov.regularity_summary)}</p>
        </div>
        <button type="button" class="btn btn-primary btn-sm" style="margin-top:0.9rem;width:100%;" data-jump-view="cycles">Open Cycle Calendar</button>
      </div>
    </section>

    <section class="dash-lower-grid">
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <h2 style="margin:0;font-size:1.12rem;">Today's Insights</h2>
          <button type="button" class="btn btn-secondary btn-sm" data-jump-view="wellness">All Wellness Tips</button>
        </div>

        <div class="insight-feature-grid">
          <div class="insight-photo-card">
            <img src="assets/women-wellness-care.jpg" alt="Calm menstrual self-care illustration" />
            <div class="insight-photo-caption">
              ${topRec ? esc(topRec.title) : "Cycle-Synced Self-Care"}
            </div>
          </div>

          <div style="display:grid;gap:0.65rem;">
            <div class="card card-blush" style="padding:0.85rem;">
              <strong style="font-size:0.9rem;display:block;margin-bottom:0.2rem;">${topRec ? esc(topRec.title) : "Daily Check-In"}</strong>
              <p class="kpi-sub" style="margin:0;">${topRec ? esc(topRec.guidance) : "Log your period and symptoms to unlock phase-aware suggestions."}</p>
            </div>
            <div class="card card-lavender" style="padding:0.85rem;">
              <strong style="font-size:0.9rem;display:block;margin-bottom:0.2rem;">${secondRec ? esc(secondRec.title) : "Symptom Patterns"}</strong>
              <p class="kpi-sub" style="margin:0;">${secondRec ? esc(secondRec.guidance) : `Total symptoms logged: ${sym.total_records}. Track daily comfort and mood.`}</p>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <h2 style="margin:0;font-size:1.12rem;">Upcoming Windows &amp; Timeline</h2>
          <span class="badge badge-lavender">Estimated</span>
        </div>

        <div class="grid-2" style="margin-top:0.85rem;">
          <div class="card card-blush" style="padding:0.95rem;">
            <div style="display:flex;align-items:center;justify-content:space-between;gap:0.4rem;">
              <strong style="font-size:0.92rem;">Period Window</strong>
              <span class="badge badge-blush">${pred?.uncertainty_information?.confidence_tier ? esc(pred.uncertainty_information.confidence_tier) : "none"}</span>
            </div>
            <div class="kpi-sub" style="margin-top:0.35rem;">
              ${
                pred?.predicted_date_range?.start
                  ? `${esc(pred.predicted_date_range.start)} to ${esc(pred.predicted_date_range.end)}`
                  : "Log 2+ period start dates to estimate."
              }
            </div>
          </div>
          ${fertileBox}
        </div>

        ${timelineHtml}
      </div>
    </section>

    <section class="card" style="margin-bottom:1.25rem;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:0.75rem;flex-wrap:wrap;">
        <div>
          <h2 style="margin:0;font-size:1.08rem;">Your Menstrual Cycle Phase Journey</h2>
          <p class="kpi-sub" style="margin:0.2rem 0 0;">${esc(ov.phase_basis)}</p>
        </div>
        <span class="badge badge-blush" style="text-transform:capitalize;">${ov.current_estimated_phase ? `Current: ${esc(fmtLabel(ov.current_estimated_phase))}` : "Awaiting cycle data"}</span>
      </div>
      <div class="phase-tracker-bar">
        <div class="phase-step ${ov.current_estimated_phase === "menstrual" ? "current-menstrual" : ""}">
          <strong>1. Menstrual</strong>
          <span>Rest, warmth &amp; flow tracking</span>
        </div>
        <div class="phase-step ${ov.current_estimated_phase === "follicular" ? "current-follicular" : ""}">
          <strong>2. Follicular</strong>
          <span>Rising estrogen &amp; renewal</span>
        </div>
        <div class="phase-step ${ov.current_estimated_phase === "ovulatory" ? "current-ovulatory" : ""}">
          <strong>3. Ovulatory</strong>
          <span>Estimated fertile window</span>
        </div>
        <div class="phase-step ${ov.current_estimated_phase === "luteal" ? "current-luteal" : ""}">
          <strong>4. Luteal</strong>
          <span>Pre-period comfort &amp; balance</span>
        </div>
      </div>
    </section>

    <div class="grid-2" style="margin-bottom:1.25rem;">
      <section class="card">
        <h3 style="margin-top:0;">Historical Cycle Length Trend</h3>
        <div id="dash-cycle-chart"></div>
      </section>
      <section class="card">
        <h3 style="margin-top:0;">Symptom Frequency</h3>
        <div id="dash-symptom-chart"></div>
      </section>
    </div>

    <div class="alert alert-info">
      <div><strong>Medical Notice:</strong> ${esc(d.medical_disclaimer)}</div>
    </div>
  `;

  container.querySelectorAll("[data-jump-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      clearBanners();
      setActiveNav(btn.dataset.jumpView);
      renderCurrentView();
    });
  });

  container.querySelectorAll("[data-open-sos]").forEach((btn) => {
    btn.addEventListener("click", () => openSosTriggerModal());
  });

  renderCycleTrendChart(
    document.getElementById("dash-cycle-chart"),
    state.cycleAnalytics?.cycle_trend || []
  );
  renderSymptomFrequencyChart(
    document.getElementById("dash-symptom-chart"),
    sym?.frequency || []
  );
}

function buildCalendarDateSets() {
  const periodDates = new Set();
  const cycles = state.cycles?.items || [];
  for (const c of cycles) {
    const start = new Date(`${c.period_start_date}T00:00:00Z`);
    const end = c.period_end_date ? new Date(`${c.period_end_date}T00:00:00Z`) : start;
    const cursor = new Date(start);
    while (cursor <= end) {
      periodDates.add(cursor.toISOString().slice(0, 10));
      cursor.setUTCDate(cursor.getUTCDate() + 1);
    }
  }

  const predictedDates = new Set();
  const fertileDates = new Set();
  const pred = state.dashboard?.latest_prediction;
  if (pred?.predicted_date_range?.start && pred?.predicted_date_range?.end) {
    const cur = new Date(`${pred.predicted_date_range.start}T00:00:00Z`);
    const end = new Date(`${pred.predicted_date_range.end}T00:00:00Z`);
    while (cur <= end) {
      predictedDates.add(cur.toISOString().slice(0, 10));
      cur.setUTCDate(cur.getUTCDate() + 1);
    }
  }
  if (pred?.estimated_fertile_window?.start && pred?.estimated_fertile_window?.end) {
    const cur = new Date(`${pred.estimated_fertile_window.start}T00:00:00Z`);
    const end = new Date(`${pred.estimated_fertile_window.end}T00:00:00Z`);
    while (cur <= end) {
      fertileDates.add(cur.toISOString().slice(0, 10));
      cur.setUTCDate(cur.getUTCDate() + 1);
    }
  }

  const symptomDates = new Set((state.symptoms?.items || []).map((s) => s.recorded_date));
  return { periodDates, predictedDates, fertileDates, symptomDates };
}

function renderCalendarGrid() {
  const { periodDates, predictedDates, fertileDates, symptomDates } = buildCalendarDateSets();
  const ref = state.calendarMonth;
  const year = ref.getFullYear();
  const month = ref.getMonth();
  const firstDay = new Date(Date.UTC(year, month, 1));
  const startWeekday = firstDay.getUTCDay();
  const daysInMonth = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const monthLabel = firstDay.toLocaleDateString("en-US", { month: "long", year: "numeric", timeZone: "UTC" });
  const today = todayIso();

  const weekdays = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    .map((w) => `<div class="cal-weekday">${w}</div>`)
    .join("");

  let cells = "";
  for (let i = 0; i < startWeekday; i++) {
    cells += `<div class="cal-day empty"></div>`;
  }
  for (let day = 1; day <= daysInMonth; day++) {
    const iso = `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
    const classes = ["cal-day"];
    if (periodDates.has(iso)) classes.push("period-day");
    else if (predictedDates.has(iso)) classes.push("predicted-day");
    else if (fertileDates.has(iso)) classes.push("fertile-day");
    if (iso === today) classes.push("today");
    const dot = symptomDates.has(iso) ? `<span class="cal-dot" title="Symptom logged"></span>` : "";
    cells += `<div class="${classes.join(" ")}" title="${iso}"><span>${day}</span>${dot}</div>`;
  }

  return `
    <div class="calendar-header">
      <button type="button" class="btn btn-secondary btn-sm" id="cal-prev-btn">Prev</button>
      <strong>${esc(monthLabel)}</strong>
      <button type="button" class="btn btn-secondary btn-sm" id="cal-next-btn">Next</button>
    </div>
    <div class="calendar-grid">${weekdays}${cells}</div>
    <div class="calendar-legend">
      <span class="legend-item"><span class="legend-swatch" style="background:var(--blush);"></span>Confirmed Period</span>
      <span class="legend-item"><span class="legend-swatch" style="background:var(--lavender-soft);border:1px dashed #8a79b8;"></span>Estimated Period Window</span>
      <span class="legend-item"><span class="legend-swatch" style="background:var(--sage-soft);border:1px solid var(--sage);"></span>Estimated Fertile Window</span>
      <span class="legend-item"><span class="cal-dot" style="margin:0;"></span>Symptom Logged</span>
    </div>
  `;
}

function renderCyclesView(container) {
  const cycles = state.cycles?.items || [];
  const warnings = state.cycles?.warnings || [];

  const rowsHtml = cycles.length
    ? cycles
        .map(
          (c) => `
        <tr>
          <td>${esc(c.period_start_date)}</td>
          <td>${c.period_end_date ? esc(c.period_end_date) : '<span class="badge badge-warning">Ongoing / Missing</span>'}</td>
          <td>${c.period_duration !== null ? `${c.period_duration} days` : "—"}</td>
          <td>${c.cycle_length !== null ? `${c.cycle_length} days` : "Ongoing"}</td>
          <td>${
            c.data_quality_flags?.length
              ? c.data_quality_flags.map((f) => `<span class="badge badge-warning">${esc(fmtLabel(f))}</span>`).join(" ")
              : '<span class="badge badge-sage">Valid</span>'
          }</td>
          <td>${esc(c.notes || "—")}</td>
          <td>
            <div style="display:flex;gap:0.4rem;">
              <button type="button" class="btn btn-secondary btn-sm edit-cycle-btn" data-id="${esc(c.id)}">Edit</button>
              <button type="button" class="btn btn-danger btn-sm delete-cycle-btn" data-id="${esc(c.id)}">Delete</button>
            </div>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="7"><div class="empty-state">No cycle records yet. Log your first period on the right.</div></td></tr>`;

  container.innerHTML = `
    ${
      warnings.length
        ? `<div class="alert alert-warning" style="margin-bottom:1rem;"><div>${warnings.map(esc).join(" ")}</div></div>`
        : ""
    }
    <div class="grid-2" style="margin-bottom:1.25rem;align-items:start;">
      <section class="card">
        <h2 style="margin-top:0;font-size:1.1rem;">Interactive Cycle Calendar</h2>
        <div id="calendar-wrapper">${renderCalendarGrid()}</div>
      </section>

      <section class="card">
        <h2 style="margin-top:0;font-size:1.1rem;">Record Period Dates</h2>
        <form id="cycle-create-form" class="form-stack">
          <div class="form-row">
            <div class="field">
              <label for="cycle-start">Period Start Date</label>
              <input id="cycle-start" type="date" required max="${todayIso()}" />
            </div>
            <div class="field">
              <label for="cycle-end">Period End Date (optional)</label>
              <input id="cycle-end" type="date" max="${todayIso()}" />
            </div>
          </div>
          <div class="field">
            <label for="cycle-notes">Notes (optional)</label>
            <textarea id="cycle-notes" rows="2" maxlength="1000" placeholder="Flow heaviness, travel, stress, etc."></textarea>
          </div>
          <button type="submit" class="btn btn-primary">Save Cycle Record</button>
        </form>
      </section>
    </div>

    <section class="card">
      <h2 style="margin-top:0;font-size:1.1rem;">Historical Cycle Records (${cycles.length})</h2>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Start Date</th>
              <th>End Date</th>
              <th>Period Duration</th>
              <th>Cycle Length</th>
              <th>Status</th>
              <th>Notes</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    </section>
  `;

  const bindCalendarNav = () => {
    document.getElementById("cal-prev-btn")?.addEventListener("click", () => {
      state.calendarMonth = new Date(state.calendarMonth.getFullYear(), state.calendarMonth.getMonth() - 1, 1);
      document.getElementById("calendar-wrapper").innerHTML = renderCalendarGrid();
      bindCalendarNav();
    });
    document.getElementById("cal-next-btn")?.addEventListener("click", () => {
      state.calendarMonth = new Date(state.calendarMonth.getFullYear(), state.calendarMonth.getMonth() + 1, 1);
      document.getElementById("calendar-wrapper").innerHTML = renderCalendarGrid();
      bindCalendarNav();
    });
  };
  bindCalendarNav();

  document.getElementById("cycle-create-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    clearBanners();
    const start = document.getElementById("cycle-start").value;
    const end = document.getElementById("cycle-end").value || null;
    const notes = document.getElementById("cycle-notes").value.trim() || null;
    if (!start) {
      showError("Please choose a period start date.");
      return;
    }
    try {
      await api.post("/api/cycles", { period_start_date: start, period_end_date: end, notes });
      await loadCoreData();
      renderCurrentView();
      if (state.dashboard?.red_flag_alerts?.has_alerts) {
        showToast("Cycle saved. Please review the non-diagnostic safety notice on your Dashboard.");
      } else {
        showToast("Cycle record saved and intervals recalculated.");
      }
    } catch (err) {
      showError(err.message);
    }
  });

  document.querySelectorAll(".edit-cycle-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = cycles.find((c) => c.id === btn.dataset.id);
      if (!target) return;
      openModal(
        "Edit Cycle Record",
        `
        <form id="modal-edit-cycle-form" class="form-stack">
          <div class="field">
            <label for="edit-cycle-start">Period Start Date</label>
            <input id="edit-cycle-start" type="date" required value="${esc(target.period_start_date)}" max="${todayIso()}" />
          </div>
          <div class="field">
            <label for="edit-cycle-end">Period End Date</label>
            <input id="edit-cycle-end" type="date" value="${esc(target.period_end_date || "")}" max="${todayIso()}" />
          </div>
          <div class="field">
            <label for="edit-cycle-notes">Notes</label>
            <textarea id="edit-cycle-notes" rows="2" maxlength="1000">${esc(target.notes || "")}</textarea>
          </div>
          <div class="modal-actions">
            <button type="submit" class="btn btn-primary">Save Changes</button>
          </div>
        </form>`
      );
      document.getElementById("modal-edit-cycle-form").addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          await api.put(`/api/cycles/${target.id}`, {
            period_start_date: document.getElementById("edit-cycle-start").value,
            period_end_date: document.getElementById("edit-cycle-end").value || null,
            notes: document.getElementById("edit-cycle-notes").value.trim() || null,
          });
          closeModal();
          await loadCoreData();
          renderCurrentView();
          showToast("Cycle record updated.");
        } catch (err) {
          showError(err.message);
        }
      });
    });
  });

  document.querySelectorAll(".delete-cycle-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      openModal(
        "Delete Cycle Record",
        `
        <p>Delete this cycle record? Any linked symptoms will remain saved without a cycle reference, and your cycle lengths will be recalculated.</p>
        <div class="modal-actions">
          <button type="button" class="btn btn-danger" id="confirm-delete-cycle">Delete Record</button>
        </div>`
      );
      document.getElementById("confirm-delete-cycle").addEventListener("click", async () => {
        try {
          await api.delete(`/api/cycles/${btn.dataset.id}`);
          closeModal();
          await loadCoreData();
          renderCurrentView();
          showToast("Cycle record deleted.");
        } catch (err) {
          showError(err.message);
        }
      });
    });
  });
}

function renderSymptomsView(container) {
  const symptoms = state.symptoms?.items || [];
  const analytics = state.symptomAnalytics || {};

  const optionsHtml = SYMPTOM_TYPES.map(
    (s) => `<option value="${s}">${fmtLabel(s)}</option>`
  ).join("");

  const phaseCards = (analytics.cycle_phase_associations || []).length
    ? analytics.cycle_phase_associations
        .map(
          (p) => `
          <div class="card card-sage" style="padding:1rem;">
            <strong style="text-transform:capitalize;">${esc(fmtLabel(p.cycle_phase))} Phase</strong>
            <div class="kpi-sub">${p.total_logs} logs · Avg severity ${p.average_severity}/5</div>
            <div style="margin-top:0.45rem;font-size:0.84rem;">
              Top: ${p.top_symptoms.map((t) => `${esc(fmtLabel(t.symptom_type))} (${t.count})`).join(", ")}
            </div>
          </div>`
        )
        .join("")
    : `<div class="empty-state">Log symptoms alongside cycle dates to view cycle-phase associations.</div>`;

  const rowsHtml = symptoms.length
    ? symptoms
        .map(
          (s) => `
        <tr>
          <td>${esc(s.recorded_date)}</td>
          <td style="text-transform:capitalize;font-weight:600;">${esc(fmtLabel(s.symptom_type))}</td>
          <td><span class="badge ${s.severity >= 4 ? "badge-blush" : "badge-lavender"}">${s.severity} / 5</span></td>
          <td style="text-transform:capitalize;">${s.estimated_cycle_phase ? esc(fmtLabel(s.estimated_cycle_phase)) : "—"}</td>
          <td>${esc(s.notes || "—")}</td>
          <td>
            <div style="display:flex;gap:0.4rem;">
              <button type="button" class="btn btn-secondary btn-sm edit-sym-btn" data-id="${esc(s.id)}">Edit</button>
              <button type="button" class="btn btn-danger btn-sm del-sym-btn" data-id="${esc(s.id)}">Delete</button>
            </div>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="6"><div class="empty-state">No symptoms recorded yet.</div></td></tr>`;

  container.innerHTML = `
    <div class="grid-2" style="margin-bottom:1.25rem;align-items:start;">
      <section class="card">
        <h2 style="margin-top:0;font-size:1.1rem;">Log Symptom</h2>
        <form id="symptom-create-form" class="form-stack">
          <div class="form-row">
            <div class="field">
              <label for="sym-type">Symptom Type</label>
              <select id="sym-type" style="text-transform:capitalize;">${optionsHtml}</select>
            </div>
            <div class="field">
              <label for="sym-date">Recorded Date</label>
              <input id="sym-date" type="date" required value="${todayIso()}" max="${todayIso()}" />
            </div>
          </div>
          <div class="field">
            <label for="sym-severity">Severity (1 = Mild, 5 = Severe)</label>
            <select id="sym-severity">
              <option value="1">1 — Mild</option>
              <option value="2">2 — Noticeable</option>
              <option value="3" selected>3 — Moderate</option>
              <option value="4">4 — Strong</option>
              <option value="5">5 — Severe</option>
            </select>
          </div>
          <div class="field">
            <label for="sym-notes">Notes (optional)</label>
            <textarea id="sym-notes" rows="2" maxlength="1000" placeholder="Timing, triggers, or context"></textarea>
          </div>
          <button type="submit" class="btn btn-primary">Save Symptom</button>
        </form>
      </section>

      <section class="card">
        <h2 style="margin-top:0;font-size:1.1rem;">Symptom Frequency &amp; Monthly Severity</h2>
        <div id="sym-freq-chart" style="margin-bottom:1.25rem;"></div>
        <div id="sym-sev-chart"></div>
      </section>
    </div>

    <section class="card" style="margin-bottom:1.25rem;">
      <h2 style="margin-top:0;font-size:1.1rem;">Cycle-Phase Associations &amp; Historical Comparison</h2>
      <p class="kpi-sub" style="margin-top:0;">${esc(analytics.disclaimer || "")}</p>
      <p style="font-size:0.9rem;">
        ${
          analytics.historical_comparison?.has_comparison
            ? `Last 30 days: <strong>${analytics.historical_comparison.recent_30_days_count}</strong> logs (avg severity ${analytics.historical_comparison.recent_30_days_avg_severity}) vs prior 30 days: <strong>${analytics.historical_comparison.prior_30_days_count}</strong> logs (avg ${analytics.historical_comparison.prior_30_days_avg_severity}) — trend is <strong>${esc(analytics.historical_comparison.direction)}</strong>.`
            : esc(analytics.historical_comparison?.message || "")
        }
      </p>
      <div class="grid-3">${phaseCards}</div>
    </section>

    <section class="card">
      <h2 style="margin-top:0;font-size:1.1rem;">Symptom Log History (${symptoms.length})</h2>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Symptom</th>
              <th>Severity</th>
              <th>Estimated Phase</th>
              <th>Notes</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>
    </section>
  `;

  renderSymptomFrequencyChart(document.getElementById("sym-freq-chart"), analytics.frequency || []);
  renderSeverityTrendChart(document.getElementById("sym-sev-chart"), analytics.severity_trend || []);

  document.getElementById("symptom-create-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    clearBanners();
    try {
      const sevVal = Number(document.getElementById("sym-severity").value);
      await api.post("/api/symptoms", {
        symptom_type: document.getElementById("sym-type").value,
        severity: sevVal,
        recorded_date: document.getElementById("sym-date").value,
        notes: document.getElementById("sym-notes").value.trim() || null,
      });
      await loadCoreData();
      renderCurrentView();
      if (sevVal === 5) {
        openModal(
          "When to Seek Urgent Care",
          `
          <p>You logged a <strong>5/5 severe symptom</strong>. If you are experiencing sudden severe abdominal pain, fever, dizziness, fainting, or heavy bleeding, please contact a healthcare professional or local emergency services immediately.</p>
          <div class="modal-actions" style="justify-content:space-between;">
            <button type="button" class="btn btn-sos btn-sm" id="modal-open-sos-btn">Alert Trusted Contact (SOS)</button>
            <button type="button" class="btn btn-secondary btn-sm" id="modal-ack-care-btn">Got It</button>
          </div>`
        );
        document.getElementById("modal-open-sos-btn")?.addEventListener("click", () => {
          closeModal();
          openSosTriggerModal("Severe 5/5 menstrual symptom support needed");
        });
        document.getElementById("modal-ack-care-btn")?.addEventListener("click", closeModal);
      } else {
        showToast("Symptom recorded.");
      }
    } catch (err) {
      showError(err.message);
    }
  });

  document.querySelectorAll(".edit-sym-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = symptoms.find((s) => s.id === btn.dataset.id);
      if (!target) return;
      openModal(
        "Edit Symptom Record",
        `
        <form id="modal-edit-sym-form" class="form-stack">
          <div class="field">
            <label for="edit-sym-sev">Severity (1-5)</label>
            <input id="edit-sym-sev" type="number" min="1" max="5" required value="${target.severity}" />
          </div>
          <div class="field">
            <label for="edit-sym-date">Date</label>
            <input id="edit-sym-date" type="date" required value="${esc(target.recorded_date)}" max="${todayIso()}" />
          </div>
          <div class="field">
            <label for="edit-sym-notes">Notes</label>
            <textarea id="edit-sym-notes" rows="2">${esc(target.notes || "")}</textarea>
          </div>
          <div class="modal-actions">
            <button type="submit" class="btn btn-primary">Save Changes</button>
          </div>
        </form>`
      );
      document.getElementById("modal-edit-sym-form").addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          await api.put(`/api/symptoms/${target.id}`, {
            severity: Number(document.getElementById("edit-sym-sev").value),
            recorded_date: document.getElementById("edit-sym-date").value,
            notes: document.getElementById("edit-sym-notes").value.trim() || null,
          });
          closeModal();
          await loadCoreData();
          renderCurrentView();
          showToast("Symptom record updated.");
        } catch (err) {
          showError(err.message);
        }
      });
    });
  });

  document.querySelectorAll(".del-sym-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.delete(`/api/symptoms/${btn.dataset.id}`);
        await loadCoreData();
        renderCurrentView();
        showToast("Symptom record deleted.");
      } catch (err) {
        showError(err.message);
      }
    });
  });
}

function renderPredictionsView(container) {
  const pred = state.dashboard?.latest_prediction;
  const history = state.predictionsHistory?.items || [];
  const evalMetrics = pred?.evaluation_metrics || {};

  const evalHtml = evalMetrics.evaluated
    ? `
      <div class="grid-4" style="margin-top:0.85rem;">
        <div class="kpi-card"><div class="kpi-label">Model MAE</div><div class="kpi-value">${evalMetrics.model_mae}d</div></div>
        <div class="kpi-card"><div class="kpi-label">Model RMSE</div><div class="kpi-value">${evalMetrics.model_rmse}d</div></div>
        <div class="kpi-card"><div class="kpi-label">Baseline MAE</div><div class="kpi-value">${evalMetrics.baseline_mae}d</div></div>
        <div class="kpi-card"><div class="kpi-label">Holdout Size</div><div class="kpi-value">${evalMetrics.test_samples}</div></div>
      </div>`
    : `<div class="alert alert-info" style="margin-top:0.85rem;"><div>${esc(evalMetrics.reason || "Train/test MAE and RMSE become available once 4+ valid cycle intervals are logged.")}</div></div>`;

  const historyRows = history.length
    ? history
        .map(
          (h) => `
          <tr>
            <td>${esc(String(h.generated_at).slice(0, 10))}</td>
            <td><span class="badge badge-lavender">${esc(fmtLabel(h.status))}</span></td>
            <td>${esc(h.predicted_period_date || "Insufficient data")}</td>
            <td>${h.predicted_date_range ? `${esc(h.predicted_date_range.start)} to ${esc(h.predicted_date_range.end)}` : "—"}</td>
            <td>${esc(fmtLabel(h.prediction_method))}</td>
            <td>${h.evaluation_metrics?.model_mae !== undefined && h.evaluation_metrics?.model_mae !== null ? `${h.evaluation_metrics.model_mae}d` : "—"}</td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="6"><div class="empty-state">No stored prediction snapshots yet. Click Generate Prediction above.</div></td></tr>`;

  container.innerHTML = `
    <section class="card card-lavender" style="margin-bottom:1.25rem;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;">
        <div>
          <h2 style="margin:0;font-size:1.15rem;">Cycle Prediction &amp; Model Evaluation</h2>
          <p class="kpi-sub" style="margin:0.25rem 0 0;">Evaluates statistical baseline, Linear Regression, and Random Forest Regressor on your historical cycle intervals.</p>
        </div>
        <button type="button" class="btn btn-primary" id="generate-pred-btn">Generate &amp; Save Prediction</button>
      </div>

      <div class="grid-3" style="margin-top:1rem;">
        <div class="card">
          <div class="kpi-label">Predicted Next Period</div>
          <div class="kpi-value" style="font-size:1.3rem;">${esc(pred?.predicted_period_date || "Insufficient data")}</div>
          <div class="kpi-sub">${pred?.predicted_date_range ? `${esc(pred.predicted_date_range.start)} to ${esc(pred.predicted_date_range.end)}` : "Needs 2+ period starts"}</div>
        </div>
        <div class="card">
          <div class="kpi-label">Selected Method</div>
          <div class="kpi-value" style="font-size:1.15rem;text-transform:capitalize;">${esc(fmtLabel(pred?.prediction_method || "none"))}</div>
          <div class="kpi-sub">Valid intervals: ${pred?.data_sufficiency?.valid_intervals ?? 0}</div>
        </div>
        <div class="card">
          <div class="kpi-label">Uncertainty Margin</div>
          <div class="kpi-value" style="font-size:1.3rem;">${pred?.uncertainty_information?.margin_days ? `±${pred.uncertainty_information.margin_days} days` : "—"}</div>
          <div class="kpi-sub">Confidence: ${esc(pred?.uncertainty_information?.confidence_tier || "none")}</div>
        </div>
      </div>

      ${evalHtml}
      <p class="kpi-sub" style="margin-top:0.85rem;margin-bottom:0;">${esc(pred?.disclaimer || "")}</p>
    </section>

    <section class="card" style="margin-bottom:1.25rem;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.75rem;">
        <div>
          <h3 style="margin:0;">Run Combined Health Insights API</h3>
          <p class="kpi-sub" style="margin:0.2rem 0 0;">Queries <code>POST /api/health-insights</code> directly against your MongoDB Atlas profile.</p>
        </div>
        <button type="button" class="btn btn-secondary" id="run-insights-btn">Refresh Health Insights</button>
      </div>
      <div id="insights-output" style="margin-top:1rem;"></div>
    </section>

    <section class="card">
      <h3 style="margin-top:0;">Prediction History (${history.length})</h3>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Generated</th>
              <th>Status</th>
              <th>Predicted Date</th>
              <th>Date Range</th>
              <th>Method</th>
              <th>Holdout MAE</th>
            </tr>
          </thead>
          <tbody>${historyRows}</tbody>
        </table>
      </div>
    </section>
  `;

  document.getElementById("generate-pred-btn").addEventListener("click", async () => {
    clearBanners();
    try {
      await api.post("/api/predictions/generate", {});
      await loadCoreData();
      renderCurrentView();
      showToast("Prediction generated and saved to MongoDB Atlas.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("run-insights-btn").addEventListener("click", async () => {
    const out = document.getElementById("insights-output");
    out.innerHTML = `<div class="loading-state"><span class="spinner"></span><span>Running POST /api/health-insights...</span></div>`;
    try {
      const res = await api.post("/api/health-insights", { include_recommendations: true });
      out.innerHTML = `
        <div class="alert alert-success">
          <div>
            <strong>Source:</strong> ${esc(res.source)} ·
            <strong>Avg Cycle:</strong> ${res.cycle_summary?.average_cycle_length ?? "—"} days ·
            <strong>Recommendations:</strong> ${res.wellness_recommendations?.length ?? 0} generated.
            <div class="kpi-sub" style="margin-top:0.35rem;">${esc(res.medical_disclaimer)}</div>
          </div>
        </div>`;
    } catch (err) {
      out.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
    }
  });
}

function renderPcosView(container) {
  const pcosLogs = (state.symptoms?.items || []).filter((s) => s.symptom_type === "pcos_observation");
  const ov = state.dashboard?.cycle_overview || {};
  const validLengths = ov.valid_cycle_lengths || [];
  const longCycles = validLengths.filter((len) => len > 35).length;
  const shortCycles = validLengths.filter((len) => len < 21).length;

  const indicatorSummary = validLengths.length
    ? `From your ${validLengths.length} completed cycle interval(s): average ${ov.average_cycle_length} days${
        ov.cycle_length_std !== null ? ` (variability std dev ${ov.cycle_length_std} days)` : ""
      }. Intervals >35 days: ${longCycles}; intervals <21 days: ${shortCycles}.`
    : "Log at least 2 period start dates to view your personal cycle interval indicators here.";

  const logsHtml = pcosLogs.length
    ? pcosLogs
        .map(
          (l) => `
        <tr>
          <td>${esc(l.recorded_date)}</td>
          <td>${l.severity} / 5</td>
          <td>${esc(l.notes || "—")}</td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="3"><div class="empty-state">No self-reported PCOS awareness observations logged yet.</div></td></tr>`;

  container.innerHTML = `
    <section class="card card-blush editorial-banner" style="margin-bottom:1.25rem;">
      <img src="assets/women-wellness-care.jpg" alt="Calm woman practicing menstrual cycle self-care" class="editorial-thumb" />
      <div>
        <span class="badge badge-blush">05. PCOS Awareness &amp; Educational Screening</span>
        <h2 style="margin:0.4rem 0 0.35rem;font-size:1.15rem;">PCOS Awareness &amp; Cycle Irregularity Support</h2>
        <p style="margin:0;font-size:0.91rem;">
          <strong>Not a Diagnostic Tool:</strong> FlowSenseAI does <strong>not</strong> diagnose PCOS, estimate clinical risk scores, or replace medical care. Use the educational questionnaire and personal log below to organize questions for a healthcare professional.
        </p>
      </div>
    </section>

    <section class="card card-lavender" style="margin-bottom:1.25rem;">
      <h3 style="margin-top:0;">Cycle Irregularity Indicators (From Your Logs)</h3>
      <p style="margin:0 0 0.65rem;font-size:0.93rem;">${esc(indicatorSummary)}</p>
      <p class="kpi-sub" style="margin:0;">${esc(ov.regularity_summary || "")}</p>
    </section>

    <div class="grid-2" style="margin-bottom:1.25rem;align-items:start;">
      <section class="card">
        <h2 style="margin-top:0;font-size:1.15rem;">Educational Self-Assessment Questionnaire</h2>
        <p class="kpi-sub" style="margin-top:0;">Check any patterns you have noticed over recent months to prepare discussion notes for a clinician (does not compute a medical risk score):</p>
        <form id="pcos-questionnaire-form" class="form-stack">
          <label><input type="checkbox" name="pcos_q" value="Cycles frequently longer than 35 days or fewer than 8 periods/year" /> Cycles frequently longer than 35 days or fewer than 8 periods per year</label>
          <label><input type="checkbox" name="pcos_q" value="Unpredictable gaps or skipped months without pregnancy" /> Unpredictable cycle gaps or skipped periods</label>
          <label><input type="checkbox" name="pcos_q" value="Persistent hormonal acne or oily skin flare-ups" /> Persistent adult or jawline acne</label>
          <label><input type="checkbox" name="pcos_q" value="Unwanted facial/body hair changes or scalp hair thinning" /> Noticeable unwanted facial/body hair growth or scalp hair thinning</label>
          <label><input type="checkbox" name="pcos_q" value="Ongoing fatigue or energy fluctuations" /> Ongoing fatigue, sleep disruption, or energy crashes</label>
          <div class="form-row">
            <div class="field">
              <label for="pcos-q-date">Assessment Date</label>
              <input id="pcos-q-date" type="date" required value="${todayIso()}" max="${todayIso()}" />
            </div>
            <div class="field">
              <label for="pcos-q-impact">Overall Impact (1-5)</label>
              <input id="pcos-q-impact" type="number" min="1" max="5" value="3" required />
            </div>
          </div>
          <div style="display:flex;gap:0.65rem;flex-wrap:wrap;">
            <button type="submit" class="btn btn-primary">Review Guidance &amp; Save Self-Assessment</button>
          </div>
        </form>
        <div id="pcos-questionnaire-guidance" style="margin-top:1rem;"></div>
      </section>

      <section class="card">
        <h2 style="margin-top:0;font-size:1.15rem;">When to Seek Medical Advice &amp; Personal Notes</h2>
        <p style="font-size:0.92rem;color:var(--muted);margin-top:0;">
          PCOS is evaluated clinically using medical history, hormone blood tests, and/or ultrasound. Consult a doctor or gynecologist if you notice repeated cycles over 35–45 days, missed periods for 90+ days, severe pelvic pain, or very heavy bleeding.
        </p>
        <form id="pcos-obs-form" class="form-stack">
          <div class="form-row">
            <div class="field">
              <label for="pcos-date">Observation Date</label>
              <input id="pcos-date" type="date" required value="${todayIso()}" max="${todayIso()}" />
            </div>
            <div class="field">
              <label for="pcos-impact">Noticeability (1-5)</label>
              <input id="pcos-impact" type="number" min="1" max="5" value="3" required />
            </div>
          </div>
          <div class="field">
            <label for="pcos-notes">Observation Details</label>
            <textarea id="pcos-notes" rows="3" required maxlength="1000" placeholder="e.g., 42-day cycle gap, persistent jawline acne, questions for upcoming appointment"></textarea>
          </div>
          <button type="submit" class="btn btn-secondary">Save Observation Note</button>
        </form>
      </section>
    </div>

    <section class="card">
      <h3 style="margin-top:0;">Self-Reported Observations &amp; Assessments (${pcosLogs.length})</h3>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr><th>Date</th><th>Impact</th><th>Notes</th></tr>
          </thead>
          <tbody>${logsHtml}</tbody>
        </table>
      </div>
    </section>
  `;

  document.getElementById("pcos-questionnaire-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const checked = Array.from(document.querySelectorAll('input[name="pcos_q"]:checked')).map(
      (cb) => cb.value
    );
    const guidanceBox = document.getElementById("pcos-questionnaire-guidance");
    const summaryText = checked.length
      ? `Self-assessment checklist: ${checked.join("; ")}`
      : "Self-assessment checklist: No listed items selected.";

    try {
      await api.post("/api/symptoms", {
        symptom_type: "pcos_observation",
        severity: Number(document.getElementById("pcos-q-impact").value),
        recorded_date: document.getElementById("pcos-q-date").value,
        notes: summaryText.slice(0, 1000),
      });
      await loadCoreData();
      renderCurrentView();
      const refreshedBox = document.getElementById("pcos-questionnaire-guidance");
      if (refreshedBox) {
        refreshedBox.innerHTML = `
          <div class="alert alert-info">
            <div>
              <strong>Saved Educational Summary:</strong> ${
                checked.length
                  ? `You noted ${checked.length} topic(s) to discuss with a qualified healthcare clinician alongside your cycle history export. FlowSenseAI does not diagnose PCOS.`
                  : "No listed items were selected. Continue logging cycle dates to monitor regularity over time."
              }
            </div>
          </div>`;
      }
      showToast("Self-reported educational assessment saved.");
    } catch (err) {
      if (guidanceBox) {
        guidanceBox.innerHTML = `<div class="alert alert-error">${esc(err.message)}</div>`;
      }
    }
  });

  document.getElementById("pcos-obs-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/symptoms", {
        symptom_type: "pcos_observation",
        severity: Number(document.getElementById("pcos-impact").value),
        recorded_date: document.getElementById("pcos-date").value,
        notes: document.getElementById("pcos-notes").value.trim(),
      });
      await loadCoreData();
      renderCurrentView();
      showToast("Personal observation saved.");
    } catch (err) {
      showError(err.message);
    }
  });
}

function renderWellnessView(container) {
  const summary = state.wellnessSummary || {};
  const recs = summary.recommendations || [];
  const logs = state.wellnessLogs?.items || [];
  const medsData = state.medications || {};
  const meds = medsData.items || [];
  const comfort = medsData.comfort_comparison || {};

  const recsHtml = recs
    .map(
      (r) => `
      <article class="card card-sage">
        <span class="badge badge-lavender" style="text-transform:capitalize;">${esc(fmtLabel(r.category))}</span>
        <h3 style="margin:0.6rem 0 0.35rem;font-size:1.02rem;">${esc(r.title)}</h3>
        <p style="margin:0 0 0.5rem;font-size:0.9rem;">${esc(r.guidance)}</p>
        <div class="kpi-sub">Basis: ${esc(r.basis)}</div>
      </article>`
    )
    .join("");

  const logRows = logs.length
    ? logs
        .map(
          (l) => `
        <tr>
          <td>${esc(l.recorded_date)}</td>
          <td style="text-transform:capitalize;font-weight:600;">${esc(fmtLabel(l.activity_type))}</td>
          <td>${esc(l.description)}</td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="3"><div class="empty-state">No wellness activities logged yet.</div></td></tr>`;

  const medRows = meds.length
    ? meds
        .map(
          (m) => `
        <tr>
          <td>${esc(m.taken_date)}</td>
          <td><strong>${esc(m.item_name)}</strong><div class="kpi-sub" style="text-transform:capitalize;">${esc(fmtLabel(m.category))}</div></td>
          <td>${esc(m.dosage_or_amount)}</td>
          <td style="text-transform:capitalize;">${esc(fmtLabel(m.time_of_day))}</td>
          <td><button type="button" class="btn btn-danger btn-sm del-med-btn" data-id="${esc(m.id)}">Delete</button></td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="5"><div class="empty-state">No iron, vitamin D, medication, or hydration timing logs yet.</div></td></tr>`;

  const comfortHtml = comfort.has_comparison
    ? `<div class="alert alert-info" style="margin-bottom:1rem;">
         <div><strong>Routine vs. Comfort Pattern:</strong> Average symptom severity on routine-logged days is <strong>${comfort.avg_severity_on_routine_days}/5</strong> vs <strong>${comfort.avg_severity_other_days}/5</strong> on other days. ${esc(comfort.note)}</div>
       </div>`
    : `<p class="kpi-sub">${esc(comfort.note || "")}</p>`;

  container.innerHTML = `
    <section class="card card-sage editorial-banner" style="margin-bottom:1.25rem;">
      <img src="assets/women-wellness-care.jpg" alt="Woman enjoying warm herbal tea for menstrual cycle wellness" class="editorial-thumb" />
      <div>
        <span class="badge badge-sage">04. Cycle-Synced Self-Care &amp; Reminders</span>
        <h2 style="margin:0.4rem 0 0.35rem;font-size:1.15rem;">Personalized Wellness, Supplements &amp; Hydration</h2>
        <p style="margin:0;font-size:0.91rem;">${esc(summary.disclaimer || "")}</p>
      </div>
    </section>

    <h2 style="margin-top:0;font-size:1.15rem;">Tailored Educational Suggestions</h2>
    <div class="grid-3" style="margin-bottom:1.5rem;">${recsHtml}</div>

    <div class="grid-2" style="align-items:start;margin-bottom:1.5rem;">
      <section class="card card-lavender">
        <h3 style="margin-top:0;">Log Medication, Supplement or Hydration</h3>
        <p class="kpi-sub" style="margin-top:0;">Track daily iron, vitamin D, prescribed meds, hydration, or pain-relief timing alongside your cycle days.</p>
        <form id="med-create-form" class="form-stack">
          <div class="form-row">
            <div class="field">
              <label for="med-name">Item Name</label>
              <input id="med-name" type="text" required minlength="2" maxlength="80" placeholder="e.g., Iron, Vitamin D, Ibuprofen, Water" />
            </div>
            <div class="field">
              <label for="med-cat">Category</label>
              <select id="med-cat">
                <option value="supplement">Supplement</option>
                <option value="medication">Prescribed Medication</option>
                <option value="pain_relief">Pain Relief</option>
                <option value="hydration">Hydration</option>
              </select>
            </div>
          </div>
          <div class="form-row">
            <div class="field">
              <label for="med-dose">Dosage / Amount</label>
              <input id="med-dose" type="text" required maxlength="60" placeholder="e.g., 65mg, 1000 IU, 500ml" />
            </div>
            <div class="field">
              <label for="med-time">Timing</label>
              <select id="med-time">
                <option value="morning">Morning</option>
                <option value="afternoon">Afternoon</option>
                <option value="evening">Evening</option>
                <option value="bedtime">Bedtime</option>
                <option value="as_needed">As Needed</option>
              </select>
            </div>
          </div>
          <div class="form-row">
            <div class="field">
              <label for="med-date">Date</label>
              <input id="med-date" type="date" required value="${todayIso()}" max="${todayIso()}" />
            </div>
            <div class="field">
              <label for="med-notes">Notes (optional)</label>
              <input id="med-notes" type="text" maxlength="500" placeholder="e.g., Taken after meal" />
            </div>
          </div>
          <button type="submit" class="btn btn-primary">Save Routine Log</button>
        </form>
      </section>

      <section class="card">
        <h3 style="margin-top:0;">Medication &amp; Supplement History (${meds.length})</h3>
        ${comfortHtml}
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Date</th><th>Item</th><th>Amount</th><th>Time</th><th>Action</th></tr></thead>
            <tbody>${medRows}</tbody>
          </table>
        </div>
      </section>
    </div>

    <div class="grid-2" style="align-items:start;">
      <section class="card">
        <h3 style="margin-top:0;">Log General Wellness Activity</h3>
        <form id="wellness-form" class="form-stack">
          <div class="form-row">
            <div class="field">
              <label for="well-type">Category</label>
              <select id="well-type">
                ${WELLNESS_TYPES.map((w) => `<option value="${w.value}">${w.label}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label for="well-date">Date</label>
              <input id="well-date" type="date" required value="${todayIso()}" max="${todayIso()}" />
            </div>
          </div>
          <div class="field">
            <label for="well-desc">Description</label>
            <input id="well-desc" type="text" required minlength="2" maxlength="500" placeholder="e.g., 2L water, 8h sleep, 20-min walk" />
          </div>
          <button type="submit" class="btn btn-secondary">Save Wellness Log</button>
        </form>
      </section>

      <section class="card">
        <h3 style="margin-top:0;">Recent Wellness Logs (${logs.length})</h3>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Date</th><th>Category</th><th>Description</th></tr></thead>
            <tbody>${logRows}</tbody>
          </table>
        </div>
      </section>
    </div>
  `;

  document.getElementById("med-create-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    clearBanners();
    try {
      await api.post("/api/medications", {
        item_name: document.getElementById("med-name").value.trim(),
        category: document.getElementById("med-cat").value,
        dosage_or_amount: document.getElementById("med-dose").value.trim(),
        taken_date: document.getElementById("med-date").value,
        time_of_day: document.getElementById("med-time").value,
        notes: document.getElementById("med-notes").value.trim() || null,
      });
      await loadCoreData();
      renderCurrentView();
      showToast("Medication / routine entry saved.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.querySelectorAll(".del-med-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.delete(`/api/medications/${btn.dataset.id}`);
        await loadCoreData();
        renderCurrentView();
        showToast("Routine log deleted.");
      } catch (err) {
        showError(err.message);
      }
    });
  });

  document.getElementById("wellness-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/wellness", {
        activity_type: document.getElementById("well-type").value,
        recorded_date: document.getElementById("well-date").value,
        description: document.getElementById("well-desc").value.trim(),
      });
      await loadCoreData();
      renderCurrentView();
      showToast("Wellness log recorded.");
    } catch (err) {
      showError(err.message);
    }
  });
}

function renderSosResultBox(alertData) {
  const modeLabel =
    alertData.delivery_mode === "server_sms_twilio"
      ? "SMS dispatched automatically via Twilio."
      : "Alert logged in MongoDB. Use the 1-tap actions below to send the pre-filled SOS via SMS, WhatsApp, or Phone Call from your device.";

  return `
    <div class="card card-blush" style="margin-top:0.85rem;">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem;">
        <strong>Prepared Alert for ${esc(alertData.contact_name)} (${esc(alertData.contact_relationship)})</strong>
        <span class="badge badge-blush">${esc(fmtLabel(alertData.status))}</span>
      </div>
      <p class="kpi-sub" style="margin:0.45rem 0;">${modeLabel}</p>
      <div style="background:var(--white);border:1px solid var(--border);border-radius:10px;padding:0.75rem;font-size:0.86rem;margin-bottom:0.75rem;">
        ${esc(alertData.alert_message)}
      </div>
      <div style="display:flex;gap:0.55rem;flex-wrap:wrap;">
        <a href="${esc(alertData.sms_uri)}" class="btn btn-primary btn-sm">Send SMS</a>
        <a href="${esc(alertData.tel_uri)}" class="btn btn-sos btn-sm">Call ${esc(alertData.contact_phone)}</a>
        <a href="${esc(alertData.whatsapp_url)}" target="_blank" rel="noopener noreferrer" class="btn btn-sage btn-sm">Send WhatsApp</a>
        <button type="button" class="btn btn-secondary btn-sm copy-sos-msg-btn" data-msg="${esc(alertData.alert_message)}">Copy Message</button>
      </div>
    </div>`;
}

function openSosTriggerModal(defaultReason = "Urgent menstrual health or safety support requested") {
  const contacts = state.sosContacts?.items || [];
  if (!contacts.length) {
    openModal(
      "Emergency SOS — Add Trusted Contacts First",
      `
      <p>You have not saved any trusted emergency contacts yet. Add up to 3 trusted people (family, partner, or close friend) in <strong>Safety &amp; SOS</strong> so you can alert them in one tap.</p>
      <div class="modal-actions">
        <button type="button" class="btn btn-primary" id="modal-go-sos-btn">Add Trusted Contacts</button>
      </div>`
    );
    document.getElementById("modal-go-sos-btn")?.addEventListener("click", () => {
      closeModal();
      setActiveNav("sos");
      renderCurrentView();
    });
    return;
  }

  const contactOpts = contacts
    .map(
      (c) =>
        `<option value="${esc(c.id)}">Priority #${c.priority}: ${esc(c.name)} (${esc(c.relationship)} — ${esc(c.phone)})</option>`
    )
    .join("");

  openModal(
    "Trigger Emergency SOS Alert",
    `
    <form id="modal-sos-form" class="form-stack">
      <div class="field">
        <label for="modal-sos-contact">Send Alert To</label>
        <select id="modal-sos-contact">${contactOpts}</select>
      </div>
      <div class="field">
        <label for="modal-sos-reason">Reason</label>
        <input id="modal-sos-reason" type="text" required maxlength="200" value="${esc(defaultReason)}" />
      </div>
      <div class="field">
        <label for="modal-sos-location">Location / Room / Note (optional)</label>
        <input id="modal-sos-location" type="text" maxlength="200" placeholder="e.g., At home, hostel room 204, please call" />
      </div>
      <div class="modal-actions">
        <button type="submit" class="btn btn-sos">Confirm &amp; Prepare SOS Alert</button>
      </div>
    </form>
    <div id="modal-sos-result"></div>`
  );

  document.getElementById("modal-sos-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const alertData = await api.post("/api/sos/trigger", {
        contact_id: document.getElementById("modal-sos-contact").value,
        reason: document.getElementById("modal-sos-reason").value.trim(),
        location_hint: document.getElementById("modal-sos-location").value.trim() || null,
      });
      await loadCoreData();
      const box = document.getElementById("modal-sos-result");
      if (box) {
        box.innerHTML = renderRedirSafeSosResult(alertData);
        box.querySelector(".copy-sos-msg-btn")?.addEventListener("click", async (ev) => {
          await navigator.clipboard?.writeText(ev.currentTarget.dataset.msg);
          showToast("SOS message copied.");
        });
      }
      if (state.currentView === "sos") renderCurrentView();
    } catch (err) {
      showError(err.message);
    }
  });
}

function renderRedirSafeSosResult(alertData) {
  return renderSosResultBox(alertData);
}

function renderSosView(container) {
  const contacts = state.sosContacts?.items || [];
  const alerts = state.sosAlerts?.items || [];
  const redFlags = state.dashboard?.red_flag_alerts || {};
  const canAdd = contacts.length < 3;

  const contactRows = contacts.length
    ? contacts
        .map(
          (c) => `
        <tr>
          <td><span class="badge badge-blush">Priority ${c.priority}</span></td>
          <td><strong>${esc(c.name)}</strong><div class="kpi-sub">${esc(c.relationship)}</div></td>
          <td>${esc(c.phone)}</td>
          <td>${esc(c.email || "—")}</td>
          <td>
            <div style="display:flex;gap:0.4rem;flex-wrap:wrap;">
              <button type="button" class="btn btn-sos btn-sm trigger-contact-sos-btn" data-id="${esc(c.id)}">Alert Now</button>
              <button type="button" class="btn btn-danger btn-sm del-contact-btn" data-id="${esc(c.id)}">Remove</button>
            </div>
          </td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="5"><div class="empty-state">No trusted emergency contacts saved yet. Add up to 3 known people on the left.</div></td></tr>`;

  const alertRows = alerts.length
    ? alerts
        .map(
          (a) => `
        <tr>
          <td>${esc(String(a.triggered_at).slice(0, 16).replace("T", " "))}</td>
          <td><strong>${esc(a.contact_name)}</strong> (${esc(a.contact_phone)})</td>
          <td>${esc(a.reason)}</td>
          <td><span class="badge badge-lavender">${esc(fmtLabel(a.delivery_mode))}</span></td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="4"><div class="empty-state">No SOS alerts triggered yet.</div></td></tr>`;

  container.innerHTML = `
    ${renderRedFlagBannerHtml(redFlags)}

    <section class="card card-blush" style="margin-bottom:1.25rem;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;">
        <div>
          <span class="badge badge-blush">Trusted Care Circle (${contacts.length} / 3 Contacts)</span>
          <h2 style="margin:0.4rem 0 0.25rem;font-size:1.2rem;">SOS Emergency Alert &amp; Safety Contacts</h2>
          <p class="kpi-sub" style="margin:0;">Save up to 3 trusted individuals. Trigger an SOS alert to notify Priority #1 (or pick any contact) via automatic SMS (when Twilio is configured) or 1-tap SMS, Phone Call, and WhatsApp handoff.</p>
        </div>
        <button type="button" class="btn btn-sos" id="sos-page-trigger-btn">Trigger SOS Alert Now</button>
      </div>
      <div id="sos-inline-dispatch"></div>
    </section>

    <div class="grid-2" style="margin-bottom:1.25rem;align-items:start;">
      <section class="card">
        <h3 style="margin-top:0;">Add Trusted Contact (${contacts.length}/3)</h3>
        <form id="sos-contact-form" class="form-stack">
          <div class="form-row">
            <div class="field">
              <label for="sos-c-name">Contact Name</label>
              <input id="sos-c-name" type="text" required minlength="2" maxlength="80" placeholder="e.g., Priya Sharma" ${!canAdd ? "disabled" : ""} />
            </div>
            <div class="field">
              <label for="sos-c-rel">Relationship</label>
              <input id="sos-c-rel" type="text" required minlength="2" maxlength="50" placeholder="e.g., Mother, Sister, Friend" ${!canAdd ? "disabled" : ""} />
            </div>
          </div>
          <div class="form-row">
            <div class="field">
              <label for="sos-c-phone">Phone Number (with country code)</label>
              <input id="sos-c-phone" type="tel" required minlength="7" maxlength="20" placeholder="+91 9876543210" ${!canAdd ? "disabled" : ""} />
            </div>
            <div class="field">
              <label for="sos-c-prio">Alert Priority (1 = Primary)</label>
              <select id="sos-c-prio" ${!canAdd ? "disabled" : ""}>
                <option value="1">1 — Primary Contact</option>
                <option value="2">2 — Secondary Contact</option>
                <option value="3">3 — Backup Contact</option>
              </select>
            </div>
          </div>
          <div class="field">
            <label for="sos-c-email">Email (optional)</label>
            <input id="sos-c-email" type="email" placeholder="contact@example.com" ${!canAdd ? "disabled" : ""} />
          </div>
          <button type="submit" class="btn btn-primary" ${!canAdd ? "disabled" : ""}>
            ${canAdd ? "Save Trusted Contact" : "Maximum 3 Contacts Reached"}
          </button>
        </form>
      </section>

      <section class="card">
        <h3 style="margin-top:0;">Saved Trusted Contacts</h3>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Priority</th><th>Name</th><th>Phone</th><th>Email</th><th>Actions</th></tr></thead>
            <tbody>${contactRows}</tbody>
          </table>
        </div>
      </section>
    </div>

    <section class="card">
      <h3 style="margin-top:0;">SOS Alert History (${alerts.length})</h3>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Timestamp (UTC)</th><th>Recipient</th><th>Reason</th><th>Delivery Mode</th></tr></thead>
          <tbody>${alertRows}</tbody>
        </table>
      </div>
    </section>
  `;

  document.getElementById("sos-page-trigger-btn")?.addEventListener("click", () => {
    openSosTriggerModal();
  });

  document.getElementById("sos-contact-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    clearBanners();
    try {
      await api.post("/api/sos/contacts", {
        name: document.getElementById("sos-c-name").value.trim(),
        relationship: document.getElementById("sos-c-rel").value.trim(),
        phone: document.getElementById("sos-c-phone").value.trim(),
        priority: Number(document.getElementById("sos-c-prio").value),
        email: document.getElementById("sos-c-email").value.trim() || null,
      });
      await loadCoreData();
      renderCurrentView();
      showToast("Trusted emergency contact saved.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.querySelectorAll(".trigger-contact-sos-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const alertData = await api.post("/api/sos/trigger", {
          contact_id: btn.dataset.id,
          reason: "Urgent support requested via FlowSenseAI SOS",
        });
        await loadCoreData();
        renderCurrentView();
        const box = document.getElementById("sos-inline-dispatch");
        if (box) {
          box.innerHTML = renderSosResultBox(alertData);
          box.querySelector(".copy-sos-msg-btn")?.addEventListener("click", async (ev) => {
            await navigator.clipboard?.writeText(ev.currentTarget.dataset.msg);
            showToast("SOS message copied.");
          });
        }
        showToast(`SOS alert prepared for ${alertData.contact_name}.`);
      } catch (err) {
        showError(err.message);
      }
    });
  });

  document.querySelectorAll(".del-contact-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        await api.delete(`/api/sos/contacts/${btn.dataset.id}`);
        await loadCoreData();
        renderCurrentView();
        showToast("Trusted contact removed.");
      } catch (err) {
        showError(err.message);
      }
    });
  });
}

function renderReportsView(container) {
  const rep = state.reports || {};
  const monthly = rep.monthly_reports || [];
  const docBrief = state.doctorSummary || {};
  const stats = docBrief.cycle_statistics || {};
  const lastSix = docBrief.last_six_cycles || [];
  const topSymptoms = docBrief.top_symptoms || [];
  const pcosNotes = docBrief.pcos_self_reported_notes || [];
  const recentMeds = docBrief.recent_medications_and_supplements || [];

  const rows = monthly.length
    ? monthly
        .map(
          (m) => `
        <tr>
          <td><strong>${esc(m.month)}</strong></td>
          <td>${m.cycles_started}</td>
          <td>${m.avg_cycle_length !== null ? `${m.avg_cycle_length} days` : "—"}</td>
          <td>${m.avg_period_duration !== null ? `${m.avg_period_duration} days` : "—"}</td>
          <td>${m.symptom_logs}</td>
          <td>${m.avg_symptom_severity !== null ? `${m.avg_symptom_severity} / 5` : "—"}</td>
          <td>${m.wellness_logs}</td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="7"><div class="empty-state">Log cycles, symptoms, or wellness activities to generate monthly summaries.</div></td></tr>`;

  const lastSixRows = lastSix.length
    ? lastSix
        .map(
          (c) => `
        <tr>
          <td>${esc(c.period_start_date)}</td>
          <td>${esc(c.period_end_date || "Ongoing")}</td>
          <td>${c.period_duration !== null ? `${c.period_duration}d` : "—"}</td>
          <td>${c.cycle_length !== null ? `${c.cycle_length}d` : "Ongoing"}</td>
          <td>${esc(c.notes || "—")}</td>
        </tr>`
        )
        .join("")
    : `<tr><td colspan="5">No cycles recorded yet.</td></tr>`;

  container.innerHTML = `
    <section class="card no-print" style="margin-bottom:1.25rem;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;">
        <div>
          <h2 style="margin:0;font-size:1.15rem;">Exportable Health Reports &amp; Doctor-Visit Summary</h2>
          <p class="kpi-sub" style="margin:0.25rem 0 0;">Download your MongoDB Atlas records as CSV/JSON or print the 1-page Clinical Handover Brief below.</p>
        </div>
        <div style="display:flex;gap:0.65rem;flex-wrap:wrap;">
          <button type="button" class="btn btn-secondary" id="export-csv-btn">Export CSV</button>
          <button type="button" class="btn btn-soft" id="export-json-btn">Export JSON</button>
          <button type="button" class="btn btn-primary" id="print-report-btn">Print / Save Clinical Brief (PDF)</button>
        </div>
      </div>
    </section>

    <section class="doctor-brief-sheet" style="margin-bottom:1.25rem;" aria-label="Doctor-Visit Summary Mode">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:1rem;flex-wrap:wrap;border-bottom:1.5px solid var(--border);padding-bottom:0.85rem;margin-bottom:1rem;">
        <div>
          <span class="badge badge-blush">Doctor-Visit Summary Mode (1-Page Clinical Brief)</span>
          <h2 style="margin:0.4rem 0 0.2rem;font-size:1.25rem;">FlowSenseAI Menstrual &amp; Symptom Summary</h2>
          <div class="kpi-sub">Patient: <strong>${esc(docBrief.patient_name || state.user?.name || "—")}</strong> · Generated: ${esc(String(docBrief.generated_at || "").slice(0, 10))}</div>
        </div>
        <div style="text-align:right;font-size:0.85rem;">
          <div><strong>Avg Cycle:</strong> ${stats.average_cycle_length_days !== null && stats.average_cycle_length_days !== undefined ? `${stats.average_cycle_length_days} days` : "—"}</div>
          <div><strong>Range:</strong> ${stats.cycle_length_range_days ? `${stats.cycle_length_range_days.min}–${stats.cycle_length_range_days.max} days` : "—"} (SD ${stats.cycle_variability_std_days ?? "—"})</div>
          <div><strong>Avg Duration:</strong> ${stats.average_period_duration_days !== null && stats.average_period_duration_days !== undefined ? `${stats.average_period_duration_days} days` : "—"}</div>
        </div>
      </div>

      <h3 style="margin:0 0 0.5rem;font-size:1rem;">Last 6 Recorded Cycles</h3>
      <div class="table-wrap" style="margin-bottom:1rem;">
        <table class="data-table">
          <thead><tr><th>Start</th><th>End</th><th>Duration</th><th>Cycle Length</th><th>Notes</th></tr></thead>
          <tbody>${lastSixRows}</tbody>
        </table>
      </div>

      <div class="grid-2" style="margin-bottom:0.85rem;">
        <div>
          <h4 style="margin:0 0 0.4rem;">Top Recurring Symptoms</h4>
          <ul style="margin:0;padding-left:1.15rem;font-size:0.88rem;">
            ${
              topSymptoms.length
                ? topSymptoms
                    .map(
                      (s) =>
                        `<li><strong style="text-transform:capitalize;">${esc(fmtLabel(s.symptom_type))}</strong>: ${s.count} log(s), avg severity ${s.average_severity}/5</li>`
                    )
                    .join("")
                : "<li>No symptoms recorded.</li>"
            }
          </ul>
        </div>
        <div>
          <h4 style="margin:0 0 0.4rem;">Recent Medications / Supplements &amp; PCOS Notes</h4>
          <ul style="margin:0;padding-left:1.15rem;font-size:0.88rem;">
            ${
              recentMeds.length
                ? recentMeds
                    .slice(0, 4)
                    .map((m) => `<li>${esc(m.taken_date)}: <strong>${esc(m.item_name)}</strong> (${esc(m.dosage_or_amount)})</li>`)
                    .join("")
                : "<li>No medication/supplement routines logged.</li>"
            }
            ${
              pcosNotes.length
                ? pcosNotes
                    .slice(0, 3)
                    .map((p) => `<li><em>PCOS Note (${esc(p.recorded_date)}):</em> ${esc(p.notes || "Logged")}</li>`)
                    .join("")
                : ""
            }
          </ul>
        </div>
      </div>

      <p class="kpi-sub" style="margin:0;border-top:1px solid var(--border);padding-top:0.65rem;">
        <strong>Clinical Note:</strong> ${esc(docBrief.clinical_disclaimer || "")}
      </p>
    </section>

    <div class="grid-2 no-print" style="margin-bottom:1.25rem;">
      <section class="card">
        <h3 style="margin-top:0;">Cycle Variability &amp; Length Trend</h3>
        <p class="kpi-sub" style="margin-top:0;">${esc(rep.overview?.regularity_summary || "")}</p>
        <div id="reports-cycle-chart"></div>
      </section>
      <section class="card">
        <h3 style="margin-top:0;">Symptom Frequency Overview</h3>
        <div id="reports-symptom-chart"></div>
      </section>
    </div>

    <section class="card no-print">
      <h3 style="margin-top:0;">Monthly Health Summary</h3>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Month</th>
              <th>Cycles Started</th>
              <th>Avg Cycle Length</th>
              <th>Avg Period Duration</th>
              <th>Symptom Logs</th>
              <th>Avg Symptom Severity</th>
              <th>Wellness Logs</th>
            </tr>
          </thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      <p class="kpi-sub" style="margin-bottom:0;margin-top:1rem;">${esc(rep.disclaimer || "")}</p>
    </section>
  `;

  renderCycleTrendChart(
    document.getElementById("reports-cycle-chart"),
    state.cycleAnalytics?.cycle_trend || []
  );
  renderSymptomFrequencyChart(
    document.getElementById("reports-symptom-chart"),
    rep.symptom_analytics?.frequency || []
  );

  document.getElementById("export-csv-btn").addEventListener("click", async () => {
    try {
      await api.downloadFile("/api/reports/export?format=csv", "flowsense-report.csv");
      showToast("CSV report downloaded.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("export-json-btn").addEventListener("click", async () => {
    try {
      await api.downloadFile("/api/reports/export?format=json", "flowsense-report.json");
      showToast("JSON report downloaded.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("print-report-btn").addEventListener("click", () => window.print());
}

function renderSettingsView(container) {
  const user = state.user;
  const prefs = state.dashboard?.preferences || {};
  const notif = prefs.notification_preferences || {};
  const dashPrefs = prefs.dashboard_preferences || {};
  const priv = prefs.privacy_preferences || {};

  container.innerHTML = `
    <div class="grid-2" style="align-items:start;">
      <section class="card">
        <h2 style="margin-top:0;font-size:1.1rem;">Profile &amp; Preferences</h2>
        <form id="profile-form" class="form-stack" style="margin-bottom:1.5rem;">
          <div class="field">
            <label for="prof-name">Display Name</label>
            <input id="prof-name" type="text" required minlength="2" value="${esc(user?.name || "")}" />
          </div>
          <div class="field">
            <label for="prof-email">Email</label>
            <input id="prof-email" type="email" disabled value="${esc(user?.email || "")}" />
          </div>
          <button type="submit" class="btn btn-secondary">Update Profile</button>
        </form>

        <form id="prefs-form" class="form-stack">
          <h3 style="margin:0;font-size:1rem;">Dashboard &amp; Privacy Controls</h3>
          <label><input type="checkbox" id="pref-fertile" ${dashPrefs.show_fertile_window !== false ? "checked" : ""} /> Show estimated fertile window on dashboard</label>
          <label><input type="checkbox" id="pref-ovulation" ${dashPrefs.show_ovulation_estimate !== false ? "checked" : ""} /> Show estimated ovulation window on dashboard</label>
          <label><input type="checkbox" id="pref-hydration" ${notif.hydration_reminder_enabled !== false ? "checked" : ""} /> Include hydration reminders in wellness tips</label>
          <label><input type="checkbox" id="pref-sleep" ${notif.sleep_reminder_enabled !== false ? "checked" : ""} /> Include sleep reminders in wellness tips</label>
          <label><input type="checkbox" id="pref-ml" ${priv.allow_ml_training_on_own_history !== false ? "checked" : ""} /> Allow regression modeling on my own cycle history</label>
          <label><input type="checkbox" id="pref-export-notes" ${priv.include_notes_in_exports !== false ? "checked" : ""} /> Include personal notes in exported files</label>
          <button type="submit" class="btn btn-primary">Save Preferences</button>
        </form>
      </section>

      <section class="card card-blush">
        <h2 style="margin-top:0;font-size:1.1rem;">Data Ownership &amp; Account Deletion</h2>
        <p style="font-size:0.92rem;color:var(--muted);">
          Your records are stored exclusively in MongoDB Atlas and isolated to your account. You can export all data or permanently delete your account and every associated document at any time.
        </p>
        <div style="display:grid;gap:0.75rem;margin-top:1rem;">
          <button type="button" class="btn btn-secondary" id="settings-export-btn">Download Complete JSON Archive</button>
          <button type="button" class="btn btn-danger" id="delete-account-btn">Permanently Delete Account &amp; All Data</button>
        </div>
      </section>
    </div>
  `;

  document.getElementById("profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      state.user = await api.put("/api/auth/me", {
        name: document.getElementById("prof-name").value.trim(),
      });
      document.getElementById("user-display-name").textContent = state.user.name;
      showToast("Profile updated.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("prefs-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.put("/api/auth/preferences", {
        notification_preferences: {
          period_reminder_enabled: true,
          period_reminder_days_before: notif.period_reminder_days_before || 3,
          hydration_reminder_enabled: document.getElementById("pref-hydration").checked,
          sleep_reminder_enabled: document.getElementById("pref-sleep").checked,
        },
        dashboard_preferences: {
          show_fertile_window: document.getElementById("pref-fertile").checked,
          show_ovulation_estimate: document.getElementById("pref-ovulation").checked,
          compact_cards: Boolean(dashPrefs.compact_cards),
        },
        privacy_preferences: {
          allow_ml_training_on_own_history: document.getElementById("pref-ml").checked,
          include_notes_in_exports: document.getElementById("pref-export-notes").checked,
        },
      });
      await loadCoreData();
      showToast("Preferences saved.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("settings-export-btn").addEventListener("click", async () => {
    try {
      await api.downloadFile("/api/auth/export", "flowsense-health-export.json");
      showToast("Archive downloaded.");
    } catch (err) {
      showError(err.message);
    }
  });

  document.getElementById("delete-account-btn").addEventListener("click", () => {
    openModal(
      "Confirm Permanent Account Deletion",
      `
      <p>This action permanently removes your account, cycle records, symptom logs, predictions, wellness logs, and preferences from MongoDB Atlas. This cannot be undone.</p>
      <div class="modal-actions">
        <button type="button" class="btn btn-danger" id="confirm-account-delete">Yes, Delete Everything</button>
      </div>`
    );
    document.getElementById("confirm-account-delete").addEventListener("click", async () => {
      try {
        await api.delete("/api/auth/account");
        api.clearSession();
        closeModal();
        window.location.href = "index.html";
      } catch (err) {
        showError(err.message);
      }
    });
  });
}

function renderCurrentView() {
  const container = document.getElementById("view-container");
  container.classList.remove("view-enter");
  // Force reflow so switching views reliably replays the entrance transition
  void container.offsetWidth;
  container.classList.add("view-enter");

  switch (state.currentView) {
    case "cycles":
      renderCyclesView(container);
      break;
    case "symptoms":
      renderSymptomsView(container);
      break;
    case "predictions":
      renderPredictionsView(container);
      break;
    case "pcos":
      renderPcosView(container);
      break;
    case "wellness":
      renderWellnessView(container);
      break;
    case "sos":
      renderSosView(container);
      break;
    case "reports":
      renderReportsView(container);
      break;
    case "settings":
      renderSettingsView(container);
      break;
    default:
      renderDashboardView(container);
  }
  animateCountUpElements(container);
}

document.addEventListener("DOMContentLoaded", async () => {
  mountWellness3D("app-3d-canvas", "ambient");
  const brandIcon = document.getElementById("app-brand-icon");
  if (brandIcon) brandIcon.innerHTML = iconSvg("lotus", 20);
  const searchSlot = document.getElementById("search-icon-slot");
  if (searchSlot) searchSlot.innerHTML = iconSvg("search", 16);
  document.querySelectorAll("[data-nav-icon]").forEach((el) => {
    el.innerHTML = iconSvg(el.getAttribute("data-nav-icon"), 16);
  });

  if (!api.getToken()) {
    window.location.href = "auth.html";
    return;
  }

  try {
    state.user = await api.get("/api/auth/me");
    document.getElementById("user-display-name").textContent = state.user.name;
    document.getElementById("user-display-email").textContent = state.user.email;
    const avatarEl = document.getElementById("user-avatar-initial");
    if (avatarEl && state.user.name) {
      avatarEl.textContent = state.user.name.trim()[0].toUpperCase();
    }
    await loadCoreData();
    setActiveNav("dashboard");
    renderCurrentView();
  } catch (err) {
    if (err.status === 401) {
      api.clearSession();
      window.location.href = "auth.html";
      return;
    }
    showError(err.message || "Unable to load application data.");
  }

  document.querySelectorAll("#sidebar-nav .nav-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      clearBanners();
      setActiveNav(btn.dataset.view);
      renderCurrentView();
    });
  });

  document.getElementById("quick-jump-input")?.addEventListener("change", (e) => {
    const val = e.target.value.trim().toLowerCase();
    const map = {
      dashboard: "dashboard",
      "cycle tracker": "cycles",
      symptoms: "symptoms",
      "predictions & ml": "predictions",
      "pcos awareness": "pcos",
      wellness: "wellness",
      "safety & sos": "sos",
      "health reports": "reports",
      "settings & privacy": "settings",
    };
    const match = Object.entries(map).find(([k]) => k.includes(val) || val.includes(k));
    if (match) {
      clearBanners();
      setActiveNav(match[1]);
      renderCurrentView();
      e.target.value = "";
    }
  });

  document.getElementById("sos-quick-btn")?.addEventListener("click", () => {
    openSosTriggerModal();
  });

  document.getElementById("logout-btn").addEventListener("click", () => {
    api.clearSession();
    window.location.href = "index.html";
  });

  document.getElementById("modal-close-btn").addEventListener("click", closeModal);
  document.getElementById("quick-log-cycle-btn").addEventListener("click", () => {
    setActiveNav("cycles");
    renderCurrentView();
  });
  document.getElementById("quick-log-symptom-btn").addEventListener("click", () => {
    setActiveNav("symptoms");
    renderCurrentView();
  });
});
