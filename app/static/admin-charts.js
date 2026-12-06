// Staff dashboard charts (Chart.js, served from /static/vendor). The numbers come from a JSON block in the page.
(function () {
  "use strict";
  var el = document.getElementById("chart-data");
  if (!el || typeof window.Chart === "undefined") { return; }
  var d = JSON.parse(el.textContent);
  var ink = getComputedStyle(document.documentElement).getPropertyValue("--p-ink").trim() || "#363e3c";
  // Calm charts: ink for the main series, grey for the second; colour stays for meaning elsewhere.
  var css = getComputedStyle(document.documentElement);
  var accent = css.getPropertyValue("--p-ink").trim() || "#363e3c";
  var soft = css.getPropertyValue("--accent-soft").trim() || "#cfd3d1";
  var blue = css.getPropertyValue("--p-muted").trim() || "#676e6d";
  var grey = css.getPropertyValue("--accent-soft").trim() || "#cfd3d1";
  Chart.defaults.borderColor = css.getPropertyValue("--p-line").trim() || "rgba(0,0,0,.1)";
  Chart.defaults.color = ink;
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
  Chart.defaults.plugins.legend.labels.boxWidth = 12;
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduced) { Chart.defaults.animation = false; }
  var common = { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom" } } };

  function make(id, config) {
    var canvas = document.getElementById(id);
    if (canvas) { new Chart(canvas, config); canvas.closest(".chart-card").classList.remove("is-loading"); }
  }
  make("chart-daily", { type: "line", options: Object.assign({}, common, { scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }),
    data: { labels: d.series.map(function (s) { return s.day.slice(5).split("-").reverse().join("."); }),
      datasets: [{ label: "Chat", data: d.series.map(function (s) { return s.chat; }), borderColor: accent, backgroundColor: accent, tension: .3 },
                 { label: "Tickets", data: d.series.map(function (s) { return s.tickets; }), borderColor: blue, backgroundColor: blue, tension: .3 }] } });
  make("chart-categories", { type: "bar", options: Object.assign({}, common, { indexAxis: "y", scales: { x: { beginAtZero: true, ticks: { precision: 0 } } } }),
    data: { labels: d.busiest.map(function (b) { return b.category; }),
      datasets: [{ label: "Chat", data: d.busiest.map(function (b) { return b.chat; }), backgroundColor: accent },
                 { label: "Tickets", data: d.busiest.map(function (b) { return b.tickets; }), backgroundColor: blue }] } });
  make("chart-solved", { type: "doughnut", options: common,
    data: { labels: ["Solved by the AI", "Sent to staff from the chat"],
      datasets: [{ data: [d.solved, d.chat_tickets], backgroundColor: [accent, grey], borderWidth: 0 }] } });
  make("chart-ratings", { type: "bar", options: Object.assign({}, common, { scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } }),
    data: { labels: ["1★", "2★", "3★", "4★", "5★"],
      datasets: [{ label: "Chat", data: d.chat_ratings, backgroundColor: accent },
                 { label: "Staff answers", data: d.staff_ratings, backgroundColor: soft }] } });
})();
