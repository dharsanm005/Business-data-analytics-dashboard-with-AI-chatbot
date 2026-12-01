(function () {
  const dataEl = document.getElementById('summary-data');
  if (!dataEl || typeof Chart === 'undefined') return;

  const summary = JSON.parse(dataEl.textContent);

  const palette = ['#3762f0', '#4d7bff', '#7aa0ff', '#9fbcff', '#2a4dc7', '#b9ceff', '#1d3161'];

  Chart.defaults.font.family = "'Inter', -apple-system, sans-serif";
  Chart.defaults.color = '#6b7385';
  Chart.defaults.font.size = 12;

  function currency(n) {
    if (n === null || n === undefined) return '-';
    const abs = Math.abs(n);
    if (abs >= 1e9) return '$' + (n / 1e9).toFixed(1) + 'B';
    if (abs >= 1e6) return '$' + (n / 1e6).toFixed(1) + 'M';
    if (abs >= 1e3) return '$' + (n / 1e3).toFixed(1) + 'K';
    return '$' + n.toFixed(0);
  }

  // ---------------- Revenue trend (line) ----------------
  const lineCanvas = document.getElementById('revenueLineChart');
  if (lineCanvas && summary.revenue_trend && summary.revenue_trend.available) {
    const t = summary.revenue_trend;
    new Chart(lineCanvas, {
      type: 'line',
      data: {
        labels: t.labels,
        datasets: [{
          label: summary.value_label || 'Value',
          data: t.values,
          borderColor: '#3762f0',
          backgroundColor: (ctx) => {
            const gradient = ctx.chart.ctx.createLinearGradient(0, 0, 0, 240);
            gradient.addColorStop(0, 'rgba(55, 98, 240, 0.25)');
            gradient.addColorStop(1, 'rgba(55, 98, 240, 0.0)');
            return gradient;
          },
          fill: true,
          tension: 0.4,
          pointRadius: 3,
          pointBackgroundColor: '#3762f0',
          pointBorderColor: '#fff',
          pointBorderWidth: 2,
          borderWidth: 2.5,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: '#0f1c3f',
            padding: 10,
            cornerRadius: 8,
            callbacks: { label: (c) => currency(c.parsed.y) },
          },
        },
        scales: {
          x: { grid: { display: false }, border: { display: false } },
          y: {
            grid: { color: '#eef1f8' },
            border: { display: false },
            ticks: { callback: (v) => currency(v) },
          },
        },
      },
    });
  }

  // ---------------- Category / product donut ----------------
  const donutCanvas = document.getElementById('salesDonutChart');
  if (donutCanvas && summary.donut && summary.donut.available) {
    const d = summary.donut;
    new Chart(donutCanvas, {
      type: 'doughnut',
      data: {
        labels: d.labels,
        datasets: [{
          data: d.values,
          backgroundColor: palette,
          borderWidth: 3,
          borderColor: '#fff',
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '68%',
        plugins: {
          legend: {
            position: 'bottom',
            labels: { boxWidth: 8, boxHeight: 8, usePointStyle: true, padding: 14, font: { size: 11.5 } },
          },
          tooltip: {
            backgroundColor: '#0f1c3f',
            padding: 10,
            cornerRadius: 8,
            callbacks: { label: (c) => `${c.label}: ${currency(c.parsed)}` },
          },
        },
      },
    });
  }

  // ---------------- Region bar ----------------
  const barCanvas = document.getElementById('regionBarChart');
  if (barCanvas && summary.region_bar && summary.region_bar.available) {
    const r = summary.region_bar;
    new Chart(barCanvas, {
      type: 'bar',
      data: {
        labels: r.labels,
        datasets: [{
          data: r.values,
          backgroundColor: '#4d7bff',
          borderRadius: 8,
          maxBarThickness: 38,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            backgroundColor: '#0f1c3f',
            padding: 10,
            cornerRadius: 8,
            callbacks: { label: (c) => currency(c.parsed.y) },
          },
        },
        scales: {
          x: { grid: { display: false }, border: { display: false } },
          y: { grid: { color: '#eef1f8' }, border: { display: false }, ticks: { callback: (v) => currency(v) } },
        },
      },
    });
  }
})();
