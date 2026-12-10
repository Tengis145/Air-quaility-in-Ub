// research.js — Эрүүл мэндийн зөвлөмж, дипломын «Судалгаа» ба «Загварууд» хэсэг
// Дата: window.AQ_DATA (data/data.js), window.RESEARCH (data/research.js)

(function () {
  const AQ = window.AQ_DATA;
  const R = window.RESEARCH;

  const css = getComputedStyle(document.documentElement);
  const v = (name, fb) => css.getPropertyValue(name).trim() || fb;
  const C = {
    s1: v("--series-1", "#2a78d6"),
    s2: v("--series-2", "#eb6834"),
    s3: v("--series-3", "#1baa7c"),
    s4: v("--series-4", "#9a5fd0"),
    grid: v("--gridline", "#e1e0d9"),
    muted: v("--text-muted", "#898781"),
    text: v("--text-secondary", "#52514e"),
  };
  const fmt1 = (x) => (x === null || x === undefined ? "—" : Number(x).toLocaleString("en-US", { maximumFractionDigits: 1 }));

  if (window.Chart) {
    Chart.defaults.color = C.muted;
    Chart.defaults.borderColor = C.grid;
    Chart.defaults.font.family = 'system-ui, -apple-system, "Segoe UI", sans-serif';
    Chart.defaults.plugins.legend.labels.boxWidth = 12;
  }

  // ------------------------------------------------ эрүүл мэндийн зөвлөмж
  // Түвшин бүрт 4 зөвлөмж: [гадаа дасгал, маск, цонх, агаар цэвэршүүлэгч]
  const HEALTH = {
    "Цэвэр": ["Гадаа идэвхтэй байхад тохиромжтой", "Шаардлагагүй", "Цонхоо нээж агааржуулж болно", "Шаардлагагүй"],
    "Дунд зэрэг": ["Мэдрэмтгий хүмүүс удаан, хүчтэй ачааллаас зайлсхий", "Мэдрэмтгий хүмүүст зөвлөнө", "Агааржуулалтыг богино хийх", "Мэдрэмтгий хүмүүст зөвлөнө"],
    "Мэдрэмтгий бүлэгт хортой": ["Хүүхэд, ахмад настан, өвчтэй хүмүүс гадаа байхаа багасга", "Мэдрэмтгий бүлэгт N95/KN95", "Цонхоо хаах", "Асаах"],
    "Эрүүл мэндэд хортой": ["Бүх хүн гадаа ачаалал авахаас зайлсхий", "Гадаа гарахдаа N95/KN95", "Цонхоо хаах", "Асаах"],
    "Маш их хортой": ["Гадаа дасгал хийхгүй байх", "Заавал N95/KN95", "Цонхоо битүү хаах", "Байнга асаах"],
    "Аюултай": ["Гадаа гарахгүй байх", "Заавал N95/KN95", "Цонхоо битүү хаах", "Байнга асаах"],
  };
  const HEALTH_LABELS = ["Гадаа дасгал", "Маск", "Цонх", "Агаар цэвэршүүлэгч"];

  const grid = document.getElementById("healthGrid");
  if (grid && AQ) {
    const cat = AQ.meta.city_category;
    const items = HEALTH[cat];
    if (items) {
      document.getElementById("healthHint").textContent =
        `Хотын дундаж AQI ${AQ.meta.city_avg_aqi} · ${cat}`;
      grid.innerHTML = HEALTH_LABELS.map((label, i) => `
        <div class="health-item" style="--accent:${AQ.meta.city_color}">
          <div><div class="health-k">${label}</div><div class="health-v">${items[i]}</div></div>
        </div>`).join("");
    }
  }

  if (!R) return;
  const T = R.thesis, O = R.overview;

  // ------------------------------------------------ KPI
  const best = T.models.reduce((a, b) => (b.mae < a.mae ? b : a));
  const kpis = [
    [O.n_stations, "хяналтын харуул"],
    [`${O.date_from.slice(0, 4)}–${O.date_to.slice(0, 4)}`, "хугацаа"],
    [O.n_station_days.toLocaleString("en-US"), "харуул-өдөр дата"],
    [T.models.length, "загвар харьцуулсан"],
    [`${best.mae}`, `${best.name}-ийн MAE, µg/m³`],
  ];
  document.getElementById("kpiRow").innerHTML = kpis.map(([n, k]) =>
    `<div class="kpi"><div class="kpi-n">${n}</div><div class="kpi-k">${k}</div></div>`).join("");

  if (!window.Chart) return;
  const monthNames = ["1-р", "2-р", "3-р", "4-р", "5-р", "6-р", "7-р", "8-р", "9-р", "10-р", "11-р", "12-р"];
  const yTitle = (t) => ({ display: true, text: t, color: C.muted });
  const ugTip = { callbacks: { label: (i) => `${i.dataset.label ? i.dataset.label + ": " : ""}${fmt1(i.parsed.y ?? i.parsed.x)} µg/m³` } };

  // Жилийн дундаж
  // 2026 он бүтэн биш тул «2026*» гэж, сүүлийн хэсгийг тасархай, цэгийг хөндий харуулна
  const partialYear = O.months_2026 && O.months_2026.length < 12 ? 2026 : null;
  const yIdx = O.yearly.years.indexOf(partialYear);
  const partialStyle = {
    segment: { borderDash: (ctx) => (yIdx >= 0 && ctx.p1DataIndex === yIdx ? [5, 4] : undefined) },
    pointBackgroundColor: (ctx) => (ctx.dataIndex === yIdx ? "transparent" : ctx.dataset.borderColor),
    pointRadius: (ctx) => (ctx.dataIndex === yIdx ? 4.5 : 3),
  };
  new Chart(document.getElementById("chYearly"), {
    type: "line",
    data: {
      labels: O.yearly.years.map((y) => (y === partialYear ? `${y}*` : y)),
      datasets: [
        { label: "Өвөл", data: O.yearly.winter, borderColor: C.s2, backgroundColor: C.s2, tension: 0, ...partialStyle },
        { label: "Жилийн дундаж", data: O.yearly.all, borderColor: C.s1, backgroundColor: C.s1, tension: 0, borderWidth: 2.5, ...partialStyle },
        { label: "Зун", data: O.yearly.summer, borderColor: C.s3, backgroundColor: C.s3, tension: 0, ...partialStyle },
      ],
    },
    options: { maintainAspectRatio: false, plugins: { tooltip: ugTip }, scales: { y: { beginAtZero: true, title: yTitle("NO₂, µg/m³") } } },
  });
  const note26 = document.getElementById("yearlyNote2026");
  if (note26 && partialYear) {
    note26.textContent = `* ${partialYear} он бүтэн биш: зөвхөн ${O.months_2026.join(", ")}-р сарын дата ` +
      "(3–5 сард цөөн хоног, ихэнх нь 11/01–12/09). Өвлийн утга нь зөвхөн 11–12 сарынх, зуны дата байхгүй. " +
      "Харуулын бүрэлдэхүүн өөр тул бусад жилтэй шууд харьцуулахгүй байхыг анхаарна уу.";
  }

  // Сарын хэв маяг
  const heating = (m) => [10, 11, 12, 1, 2, 3, 4].includes(m);
  new Chart(document.getElementById("chMonthly"), {
    type: "bar",
    data: {
      labels: O.monthly.months.map((m) => monthNames[m - 1]),
      datasets: [{ data: O.monthly.no2, backgroundColor: O.monthly.months.map((m) => (heating(m) ? C.s2 : C.s1)), borderRadius: 4 }],
    },
    options: { maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: ugTip },
      scales: { y: { beginAtZero: true, title: yTitle("NO₂, µg/m³") }, x: { grid: { display: false } } },
    },
  });

  // KNN k
  const kBest = T.knn.mae.indexOf(Math.min(...T.knn.mae));
  new Chart(document.getElementById("chKnn"), {
    type: "bar",
    data: {
      labels: T.knn.k.map((k) => `k = ${k}`),
      datasets: [{ data: T.knn.mae, backgroundColor: T.knn.mae.map((_, i) => (i === kBest ? C.s1 : C.grid)), borderRadius: 4 }],
    },
    options: { maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: ugTip },
      scales: { y: { min: 14, title: yTitle("Validation MAE") }, x: { grid: { display: false } } },
    },
  });

  // Feature engineering алхам
  new Chart(document.getElementById("chFe"), {
    type: "bar",
    data: {
      labels: T.fe_steps.map((s) => [s[0], `${s[1]} feature`]),
      datasets: [{ data: T.fe_steps.map((s) => s[2]), backgroundColor: T.fe_steps.map((_, i) => (i === 0 ? C.grid : C.s1)), borderRadius: 4 }],
    },
    options: { maintainAspectRatio: false,
      plugins: { legend: { display: false }, tooltip: ugTip },
      scales: { y: { beginAtZero: true, title: yTitle("MAE, µg/m³") }, x: { grid: { display: false } } },
    },
  });

  // Загваруудын MAE / RMSE
  new Chart(document.getElementById("chModels"), {
    type: "bar",
    data: {
      labels: T.models.map((m) => m.name),
      datasets: [
        { label: "MAE", data: T.models.map((m) => m.mae), backgroundColor: C.s1, borderRadius: 4 },
        { label: "RMSE", data: T.models.map((m) => m.rmse), backgroundColor: C.s2, borderRadius: 4 },
      ],
    },
    options: { maintainAspectRatio: false,
      plugins: { tooltip: ugTip },
      scales: { y: { beginAtZero: true, title: yTitle("µg/m³") }, x: { grid: { display: false } } },
    },
  });

  // Feature importance
  new Chart(document.getElementById("chImportance"), {
    type: "bar",
    data: {
      labels: T.importance.map((f) => `${f[0]} · ${f[2]}`),
      datasets: [{ data: T.importance.map((f) => f[1]), backgroundColor: C.s1, borderRadius: 4 }],
    },
    options: { maintainAspectRatio: false,
      indexAxis: "y",
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: (i) => `Importance: ${i.parsed.x}` } } },
      scales: { x: { beginAtZero: true, title: yTitle("Importance") }, y: { grid: { display: false } } },
    },
  });

  // 100 айл: бодит ба таамаглал
  const S = T.sample_100ail;
  new Chart(document.getElementById("chSample"), {
    type: "line",
    data: {
      labels: S.dates.map((d) => d.slice(5).replace("-", "/")),
      datasets: [
        { label: "Бодит", data: S.actual, borderColor: C.text, backgroundColor: C.text, borderWidth: 2.5, pointRadius: 2, tension: 0 },
        { label: "XGBoost", data: S["XGBoost"], borderColor: C.s1, backgroundColor: C.s1, borderWidth: 2, pointRadius: 0, tension: 0 },
        { label: "Сайжруулсан NN", data: S["Сайжруулсан NN"], borderColor: C.s2, backgroundColor: C.s2, borderWidth: 2, pointRadius: 0, tension: 0, borderDash: [5, 4] },
      ],
    },
    options: { maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: { tooltip: ugTip },
      scales: { y: { beginAtZero: true, title: yTitle("NO₂, µg/m³") }, x: { ticks: { maxTicksLimit: 12, autoSkip: true } } },
    },
  });

  // Загваруудын бүтэц
  const arch = T.architecture;
  document.getElementById("archTable").innerHTML =
    `<thead><tr><th></th>${arch.cols.map((c) => `<th>${c}</th>`).join("")}</tr></thead>` +
    `<tbody>${arch.rows.map((r) => `<tr>${r.map((c, i) => (i === 0 ? `<th>${c}</th>` : `<td>${c}</td>`)).join("")}</tr>`).join("")}</tbody>`;

  // Тухай
  document.getElementById("aboutTitle").textContent = T.title;
  document.getElementById("aboutSchool").textContent = `${T.school} · ${T.year}`;
  document.getElementById("aboutDl").innerHTML = [
    ["Гүйцэтгэсэн", T.author], ["Удирдагч", T.advisor], ["Шүүмжлэгч", T.reviewer],
  ].map(([k, val]) => `<dt>${k}</dt><dd>${val}</dd>`).join("");
})();
