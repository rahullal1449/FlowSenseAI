/**
 * Pure SVG radial cycle ring and trend chart renderers driven strictly by MongoDB backend records.
 */

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function polarToCartesian(cx, cy, r, angleDeg) {
  const rad = ((angleDeg - 90) * Math.PI) / 180;
  return {
    x: cx + r * Math.cos(rad),
    y: cy + r * Math.sin(rad),
  };
}

function describeArc(cx, cy, r, startAngle, endAngle) {
  const start = polarToCartesian(cx, cy, r, endAngle);
  const end = polarToCartesian(cx, cy, r, startAngle);
  const largeArc = endAngle - startAngle <= 180 ? "0" : "1";
  return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 ${largeArc} 0 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
}

export function renderCycleRingSvg(overview, prediction) {
  const hasPrediction = Boolean(prediction && prediction.predicted_period_date);
  let headline = "—";
  let subline = "Insufficient History";
  let caption = "Log at least 2 period start dates";

  const cycleDay = overview?.current_cycle_day;
  const estLen = Number(prediction?.predicted_cycle_length_days || overview?.average_cycle_length || 0);

  if (hasPrediction) {
    const today = new Date();
    const todayUtc = Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate());
    const predParts = String(prediction.predicted_period_date).split("-").map(Number);
    const predUtc = Date.UTC(predParts[0], predParts[1] - 1, predParts[2]);
    const daysUntil = Math.round((predUtc - todayUtc) / 86400000);

    if (daysUntil > 0) {
      headline = String(daysUntil);
      subline = daysUntil === 1 ? "Day Until Est. Period" : "Days Until Est. Period";
    } else if (daysUntil === 0) {
      headline = "Today";
      subline = "Estimated Period Start";
    } else {
      headline = `${Math.abs(daysUntil)}d`;
      subline = "Past Estimated Date";
    }
    caption = `Cycle Day ${cycleDay ?? "—"} · Est. ${escapeHtml(prediction.predicted_period_date)}`;
  } else if (cycleDay) {
    headline = `Day ${cycleDay}`;
    subline = "Current Cycle";
    caption = "Log 1 more start date to forecast";
  }

  // Multi-phase spectrum segments (Menstrual, Follicular, Ovulatory/Fertile, Luteal)
  const segments = [
    { start: 2, end: 68, color: "#D9576E" },
    { start: 72, end: 158, color: "#F2B6A0" },
    { start: 162, end: 226, color: "#789786" },
    { start: 230, end: 356, color: "#B8A8E0" },
  ];

  const arcsSvg = segments
    .map(
      (s) =>
        `<path class="cycle-ring-arc" d="${describeArc(120, 120, 96, s.start, s.end)}" fill="none" stroke="${s.color}" stroke-width="18" stroke-linecap="round" opacity="0.92" />`
    )
    .join("");

  // Optional current-day marker dot around the ring when cycleDay and estLen are known
  let markerSvg = "";
  if (cycleDay && estLen > 0) {
    const ratio = Math.min(1, Math.max(0, (cycleDay - 1) / estLen));
    const angle = ratio * 360;
    const pos = polarToCartesian(120, 120, 96, angle);
    markerSvg = `<circle class="cycle-ring-marker" cx="${pos.x.toFixed(1)}" cy="${pos.y.toFixed(1)}" r="8" fill="#FFFFFF" stroke="#2B1C21" stroke-width="3" />`;
  }

  const numericTarget = /^\d+$/.test(headline) ? ` data-count-target="${headline}"` : "";

  return `
    <div class="cycle-ring-wrap">
      <svg viewBox="0 0 240 240" role="img" aria-label="Menstrual cycle phase ring">
        <circle cx="120" cy="120" r="96" fill="none" stroke="#F6DCE1" stroke-width="18" />
        ${arcsSvg}
        <circle cx="120" cy="120" r="76" fill="#FFFFFF" stroke="#F0DFE3" stroke-width="2" />
        ${markerSvg}
        <text x="120" y="112" text-anchor="middle" font-size="${headline.length > 3 ? "28" : "38"}" font-weight="800" fill="#2B1C21"${numericTarget}>${escapeHtml(headline)}</text>
        <text x="120" y="136" text-anchor="middle" font-size="11.5" font-weight="700" fill="#C8465E">${escapeHtml(subline)}</text>
        <text x="120" y="156" text-anchor="middle" font-size="9.5" font-weight="600" fill="#5A454C">${hasPrediction ? "Estimated (Not Confirmed)" : "From Logged History"}</text>
      </svg>
    </div>
    <div style="font-size:0.86rem;font-weight:700;color:var(--charcoal);margin-top:0.25rem;">${caption}</div>
  `;
}

export function renderCycleTrendChart(container, cycleTrend) {
  const valid = (cycleTrend || []).filter(
    (item) => item.cycle_length !== null && item.cycle_length !== undefined
  );
  if (valid.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <p style="margin:0;">Log at least two period start dates to visualize your actual cycle length trend.</p>
      </div>`;
    return;
  }

  const width = 560;
  const height = 220;
  const padL = 42;
  const padR = 20;
  const padT = 22;
  const padB = 36;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const lengths = valid.map((d) => Number(d.cycle_length));
  const minVal = Math.max(10, Math.min(...lengths) - 4);
  const maxVal = Math.max(...lengths) + 4;
  const span = Math.max(1, maxVal - minVal);

  const points = valid.map((item, idx) => {
    const x = valid.length === 1 ? padL + plotW / 2 : padL + (idx / (valid.length - 1)) * plotW;
    const y = padT + plotH - ((Number(item.cycle_length) - minVal) / span) * plotH;
    return { x, y, item };
  });

  const polyline = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const gridTicks = [minVal, Math.round((minVal + maxVal) / 2), maxVal];

  const gridSvg = gridTicks
    .map((tick) => {
      const y = padT + plotH - ((tick - minVal) / span) * plotH;
      return `
        <line x1="${padL}" y1="${y.toFixed(1)}" x2="${width - padR}" y2="${y.toFixed(1)}" stroke="#E6CDD2" stroke-dasharray="3 3"/>
        <text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="11" font-weight="600" fill="#5A454C">${tick}d</text>
      `;
    })
    .join("");

  const dotsSvg = points
    .map((p) => {
      const label = escapeHtml(String(p.item.period_start_date).slice(2, 7));
      return `
        <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="5.5" fill="#C8465E" stroke="#FFFFFF" stroke-width="2">
          <title>${escapeHtml(p.item.period_start_date)}: ${p.item.cycle_length} days</title>
        </circle>
        <text x="${p.x.toFixed(1)}" y="${(p.y - 10).toFixed(1)}" text-anchor="middle" font-size="11" font-weight="700" fill="#2B1C21">${p.item.cycle_length}d</text>
        <text x="${p.x.toFixed(1)}" y="${height - 12}" text-anchor="middle" font-size="10" font-weight="600" fill="#5A454C">${label}</text>
      `;
    })
    .join("");

  container.innerHTML = `
    <div class="chart-container">
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Historical cycle length trend chart">
        ${gridSvg}
        ${points.length > 1 ? `<polyline fill="none" stroke="#C8465E" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="${polyline}" />` : ""}
        ${dotsSvg}
      </svg>
    </div>
  `;
}

export function renderSymptomFrequencyChart(container, frequencyList) {
  if (!frequencyList || frequencyList.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <p style="margin:0;">No symptom logs recorded yet. Log symptoms to see frequency patterns.</p>
      </div>`;
    return;
  }

  const maxCount = Math.max(...frequencyList.map((f) => f.count), 1);
  const rows = frequencyList
    .slice(0, 7)
    .map((item) => {
      const pct = Math.round((item.count / maxCount) * 100);
      const label = escapeHtml(item.symptom_type.replaceAll("_", " "));
      return `
        <div style="display:grid;gap:0.25rem;">
          <div style="display:flex;justify-content:space-between;font-size:0.85rem;">
            <span style="text-transform:capitalize;font-weight:700;">${label}</span>
            <span style="color:var(--muted);font-weight:600;">${item.count} (${item.percentage}%)</span>
          </div>
          <div style="height:10px;background:var(--blush-soft);border-radius:999px;overflow:hidden;border:1px solid var(--border);">
            <div style="height:100%;width:${pct}%;background:var(--rose);border-radius:999px;"></div>
          </div>
        </div>
      `;
    })
    .join("");

  container.innerHTML = `<div style="display:grid;gap:0.75rem;">${rows}</div>`;
}

export function renderSeverityTrendChart(container, severityTrend) {
  if (!severityTrend || severityTrend.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <p style="margin:0;">No monthly severity data available yet.</p>
      </div>`;
    return;
  }

  const width = 520;
  const height = 190;
  const padL = 36;
  const padR = 20;
  const padT = 20;
  const padB = 34;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const barGap = 12;
  const barW = Math.min(
    48,
    Math.max(18, (plotW - barGap * severityTrend.length) / severityTrend.length)
  );

  const bars = severityTrend
    .map((item, idx) => {
      const x = padL + idx * (plotW / severityTrend.length) + 8;
      const barH = (Number(item.average_severity) / 5) * plotH;
      const y = padT + plotH - barH;
      return `
        <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" rx="6" fill="#DCD6EF" stroke="#4A3875" stroke-width="1.5"/>
        <text x="${(x + barW / 2).toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" font-size="11" font-weight="700" fill="#2B1C21">${item.average_severity}</text>
        <text x="${(x + barW / 2).toFixed(1)}" y="${height - 10}" text-anchor="middle" font-size="10" font-weight="600" fill="#5A454C">${escapeHtml(item.period)}</text>
      `;
    })
    .join("");

  container.innerHTML = `
    <div class="chart-container">
      <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Monthly average symptom severity chart">
        <line x1="${padL}" y1="${padT + plotH}" x2="${width - padR}" y2="${padT + plotH}" stroke="#E6CDD2"/>
        ${bars}
      </svg>
    </div>
  `;
}
