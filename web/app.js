/* SOFAR dashboard: WebSocket live + REST history */
(function () {
  "use strict";

  const css = (name) =>
    getComputedStyle(document.querySelector(".viz-root")).getPropertyValue(name).trim();

  const fmt = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
  const fmt2 = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });

  const el = (id) => document.getElementById(id);
  const statusPill = el("status-pill");
  const statusText = el("status-text");

  let selectedDay = localISODate(new Date());
  let dayChart = null;
  let monthChart = null;

  function localISODate(d) {
    return d.getFullYear() + "-" +
      String(d.getMonth() + 1).padStart(2, "0") + "-" +
      String(d.getDate()).padStart(2, "0");
  }

  function hhmm(iso) {
    return iso ? iso.slice(11, 16) : "";
  }

  /* ---------- current state (tiles + pill) ---------- */

  function renderCurrent(payload) {
    const r = payload.reading;
    const stale = payload.state !== "online";

    el("tile-power").textContent = r && !stale ? fmt.format(r.power_w) : "—";
    el("tile-today").textContent = r && r.energy_today_kwh != null ? fmt2.format(r.energy_today_kwh) : "—";
    el("tile-total").textContent = r && r.energy_total_kwh != null ? fmt.format(r.energy_total_kwh) : "—";
    el("tile-temp").textContent = r && r.temp_c != null && !stale ? fmt.format(r.temp_c) : "—";

    document.querySelectorAll(".tile").forEach(t => t.classList.toggle("stale", stale));

    statusPill.className = "pill " + payload.state;
    if (payload.state === "online") {
      statusText.textContent = "online — atualizado " + hhmm(payload.last_ok_ts);
    } else if (payload.state === "offline") {
      statusText.textContent = "offline (noite?) — última leitura " +
        (payload.last_ok_ts ? payload.last_ok_ts.replace("T", " ").slice(0, 16) : "—");
    } else {
      statusText.textContent = "aguardando primeira leitura…";
    }

    const cfgErr = el("config-error");
    cfgErr.hidden = !payload.config_error;
    if (payload.config_error) cfgErr.textContent = payload.config_error;

    el("last-update").textContent = payload.last_ok_ts
      ? "Última leitura bem-sucedida: " + payload.last_ok_ts.replace("T", " ")
      : "";

    // live-refresh today's charts as new readings arrive (incl. today's
    // monthly bar, so it fills in even when the page opened on an empty db)
    if (payload.state === "online" && selectedDay === localISODate(new Date())) {
      loadDay(selectedDay);
      loadMonth(selectedDay.slice(0, 7));
    }
  }

  /* ---------- charts ---------- */

  const gridColor = () => css("--gridline");
  const inkMuted = () => css("--text-muted");
  const seriesColor = () => css("--series-1");

  function baseScales() {
    return {
      x: {
        grid: { display: false },
        border: { color: css("--baseline") },
        ticks: { color: inkMuted(), maxTicksLimit: 8 },
      },
      y: {
        beginAtZero: true,
        grid: { color: gridColor(), drawTicks: false },
        border: { display: false },
        ticks: { color: inkMuted(), maxTicksLimit: 6 },
      },
    };
  }

  function renderDayChart(readings) {
    const canvas = el("day-chart");
    el("day-empty").hidden = readings.length > 0;
    canvas.parentElement.style.display = readings.length ? "" : "none";
    if (!readings.length) { if (dayChart) { dayChart.destroy(); dayChart = null; } return; }

    const labels = readings.map(r => hhmm(r.ts));
    const data = readings.map(r => r.power_w);
    const color = seriesColor();

    if (dayChart) {
      dayChart.data.labels = labels;
      dayChart.data.datasets[0].data = data;
      dayChart.update("none");
      return;
    }
    dayChart = new Chart(canvas, {
      type: "line",
      data: {
        labels,
        datasets: [{
          label: "Potência (W)",
          data,
          borderColor: color,
          borderWidth: 2,
          pointRadius: 0,
          pointHoverRadius: 5,
          pointHoverBackgroundColor: color,
          pointHoverBorderColor: css("--surface-1"),
          pointHoverBorderWidth: 2,
          fill: true,
          backgroundColor: color + "1a", /* ~10% wash */
          tension: 0.25,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (ctx) => fmt.format(ctx.parsed.y) + " W",
            },
          },
        },
        scales: baseScales(),
      },
    });
  }

  function renderMonthChart(days) {
    const canvas = el("month-chart");
    el("month-empty").hidden = days.length > 0;
    canvas.parentElement.style.display = days.length ? "" : "none";
    if (!days.length) { if (monthChart) { monthChart.destroy(); monthChart = null; } return; }

    const labels = days.map(d => d.date.slice(8));
    const data = days.map(d => d.kwh);
    const color = seriesColor();

    if (monthChart) {
      monthChart.data.labels = labels;
      monthChart.data.datasets[0].data = data;
      monthChart.update("none");
      return;
    }
    monthChart = new Chart(canvas, {
      type: "bar",
      data: {
        labels,
        datasets: [{
          label: "kWh",
          data,
          backgroundColor: color,
          borderRadius: { topLeft: 4, topRight: 4 },
          maxBarThickness: 24,
          categoryPercentage: 0.85,
          barPercentage: 0.9,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              title: (items) => "Dia " + items[0].label,
              label: (ctx) => fmt2.format(ctx.parsed.y) + " kWh",
            },
          },
        },
        scales: baseScales(),
      },
    });
  }

  /* ---------- data loading ---------- */

  async function loadDay(date) {
    const resp = await fetch("/api/day/" + date);
    if (!resp.ok) return;
    const body = await resp.json();
    const today = localISODate(new Date());
    el("day-title").textContent =
      (date === today ? "Curva de hoje" : "Curva de " + date.split("-").reverse().join("/")) +
      (body.kwh ? " — " + fmt2.format(body.kwh) + " kWh" : "");
    el("next-day").disabled = date >= today;
    renderDayChart(body.readings);
  }

  async function loadMonth(ym) {
    const resp = await fetch("/api/months/" + ym);
    if (!resp.ok) return;
    const body = await resp.json();
    const [y, m] = ym.split("-");
    el("month-title").textContent = "Geração por dia — " + m + "/" + y;
    renderMonthChart(body.days);
  }

  function shiftDay(delta) {
    const d = new Date(selectedDay + "T12:00:00");
    d.setDate(d.getDate() + delta);
    const today = localISODate(new Date());
    let next = localISODate(d);
    if (next > today) next = today;
    selectedDay = next;
    loadDay(selectedDay);
    loadMonth(selectedDay.slice(0, 7));
  }

  el("prev-day").addEventListener("click", () => shiftDay(-1));
  el("next-day").addEventListener("click", () => shiftDay(1));
  el("today").addEventListener("click", () => {
    selectedDay = localISODate(new Date());
    loadDay(selectedDay);
    loadMonth(selectedDay.slice(0, 7));
  });

  /* ---------- live updates: WS with polling fallback ---------- */

  let pollTimer = null;

  function startPolling() {
    if (pollTimer) return;
    pollTimer = setInterval(fetchCurrent, 10_000);
  }

  function stopPolling() {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
  }

  async function fetchCurrent() {
    try {
      const resp = await fetch("/api/current");
      if (resp.ok) renderCurrent(await resp.json());
    } catch (_) { /* server restarting; keep polling */ }
  }

  function connectWS() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(proto + "://" + location.host + "/ws/live");
    ws.onopen = stopPolling;
    ws.onmessage = (ev) => renderCurrent(JSON.parse(ev.data));
    ws.onclose = () => { startPolling(); setTimeout(connectWS, 5000); };
    ws.onerror = () => ws.close();
  }

  /* ---------- boot ---------- */

  fetchCurrent();
  loadDay(selectedDay);
  loadMonth(selectedDay.slice(0, 7));
  connectWS();
})();
