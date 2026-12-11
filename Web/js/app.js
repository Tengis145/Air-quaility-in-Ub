// app.js — Улаанбаатар агаарын чанарын самбар
// Дата window.AQ_DATA (data/data.js) дотор урьдчилж боловсруулагдсан байдаг:
//   AQ_DATA.meta      — хотын нэгдсэн үзүүлэлт, загварын метрик
//   AQ_DATA.stations  — станц бүрийн одоогийн (сүүлийн ирсэн) төлөв
//   AQ_DATA.history   — станц бүрийн сүүлийн ~120 өдрийн NO2/AQI трэнд
//   AQ_DATA.forecast  — станц бүрийн 30 хоногийн NO2 таамаглал

(function () {
  const DATA = window.AQ_DATA;
  const AQI_LEVELS = [
    { max: 50, label: "Цэвэр", color: "#0ca30c" },
    { max: 100, label: "Дунд зэрэг", color: "#fab219" },
    { max: 150, label: "Мэдрэмтгий бүлэгт хортой", color: "#ec835a" },
    { max: 200, label: "Эрүүл мэндэд хортой", color: "#d03b3b" },
    { max: 300, label: "Маш их хортой", color: "#4a3aa7" },
    { max: Infinity, label: "Аюултай", color: "#7e0023" },
  ];

  if (!DATA) {
    document.getElementById("stationList").innerHTML =
      '<div class="empty-state">Өгөгдөл олдсонгүй. Эхлээд Jupyter notebook-оос no2_pipeline.export_web_json()-ийг ажиллуулж, data/data.js файлыг үүсгэнэ үү.</div>';
    return;
  }

  let activeStation = null;
  let historyChart = null;

  // ---------------------------------------------------------------- helpers
  // Браузерууд "mn-MN" огнооны форматыг ихэвчлэн дэмждэггүй тул гараар: 2026.12.09
  function fmtDate(iso) {
    return iso ? iso.slice(0, 10).replaceAll("-", ".") : "—";
  }

  // Станцын нэрийг монголоор (Тайлбар.xlsx-ийн дагуу)
  const MN_NAMES = {
    MO: "Мишээл экспо", RS: "Баруун 4 зам", U3: "Тахилт", U1: "Бөхийн өргөө", U2: "100 айл",
    IN: "Цахилгаан станц", BG: "Ургах наран хороолол", UB11: "Хайлааст", UB12: "5-р буудал",
    UB13: "Зайсан", UB14: "Шархад", UB15: "Налайх", NIS: "Нисэх", TOL: "Толгойт",
    MNB: "Зурагт (МҮОНРТ)", AMG: "Амгалан", UB16: "Яармаг",
  };
  // 3-аас дээш хоног мэдээлэл ирээгүй станцын AQI нь одоогийн биш тул саарал
  // өнгөөр, «Хуучирсан» гэж харуулна (хуучин утгыг одоогийнх мэт андуурахгүйн тулд).
  const STALE_COLOR = "#9e9e9e";
  DATA.stations.forEach(s => {
    s.name = MN_NAMES[s.code] || s.name;
    if (s.is_stale) {
      s.category = "Хуучирсан мэдээлэл";
      s.color = STALE_COLOR;
    }
  });

  // ---------------------------------------------------------------- header
  document.getElementById("updatedBadge").textContent =
    "Ажиглалтын хугацаа: " + fmtDate(DATA.meta.last_data_date);

  const heroCircle = document.getElementById("heroCircle");
  heroCircle.style.background = DATA.meta.city_color;
  document.getElementById("heroNum").textContent = DATA.meta.city_avg_aqi ?? "—";
  const heroCat = document.getElementById("heroCat");
  heroCat.textContent = DATA.meta.city_category;
  heroCat.style.background = DATA.meta.city_color;

  const staleCount = DATA.stations.filter(s => s.is_stale).length;
  // Загварын алдааг (MAE) «Загварууд» хэсэгт дипломын үр дүнгээр харуулна.
  document.getElementById("heroMeta").innerHTML = `
    <span>Хяналтын харуул: <b>${DATA.meta.n_stations}</b></span>
    <span>Шинэ мэдээлэлтэй: <b>${DATA.stations.length - staleCount}</b></span>
    <span>Хуучирсан (&gt;3 хоног): <b>${staleCount}</b></span>
    <span>Хотын дундажийг зөвхөн шинэ мэдээлэлтэй харуулаар тооцсон</span>
  `;

  // ---------------------------------------------------------------- legend
  const nApprox = DATA.stations.filter(s => s.location_precision === "approx").length;
  document.getElementById("legendRow").innerHTML =
    AQI_LEVELS.map(l =>
      `<span class="legend-item"><span class="legend-swatch" style="background:${l.color}"></span>${l.label}</span>`
    ).join("") +
    `<span class="legend-item"><span class="legend-swatch" style="background:${STALE_COLOR}"></span>Хуучирсан мэдээлэл</span>` +
    (nApprox ? `<span class="legend-item">Тасархай ирмэгтэй цэг = байршил ойролцоо (${nApprox} харуул)</span>` : "");

  // ---------------------------------------------------------------- footer
  document.getElementById("footerNote").innerHTML = `
    Эх сурвалж: Улаанбаатар хотын агаарын чанарын хяналтын сүлжээ (ЦУОШГ / НАОБТГ), 2020–2026 оны цаг тутмын өгөгдөл.
    Агаарын чанарын индексийг (AQI) АНУ-ын Байгаль орчныг хамгаалах агентлагийн (US EPA) босго утгад (breakpoint) үндэслэн
    азотын давхар исэл (NO₂), хүхэрлэг хий (SO₂), нүүрстөрөгчийн дутуу исэл (CO), нарийн ба том ширхэглэгт тоосонцор (PM2.5, PM10)
    тус бүрийн дэд индексээс (sub-index) хамгийн ихийг сонгож тооцсон.
    NO₂-ийн 30 хоногийн таамаглалыг XGBoost загвар (өмнөх өдрийн утга (lag), гулсах дундаж (rolling), олон жилийн сарын дундаж) ашиглан
    харуул тус бүрээр алхам алхмаар (recursive) гаргасан. Энэ нь чиг хандлагын ойролцоо тооцоо тул бодит
    хэмжилтийн оронд ашиглахгүй байхыг зөвлөж байна.
    3-аас дээш хоног шинэ өгөгдөл ирүүлээгүй харуулыг "Хуучирсан мэдээлэл" гэж саарал өнгөөр тэмдэглэсэн; тэдгээрийн индекс (AQI) нь
    сүүлд ирсэн өдрийн утга бөгөөд одоогийн байдлыг илэрхийлэхгүй.
    Харуулын байршил: ${DATA.stations.length - nApprox}/${DATA.stations.length} харуулын солбицлыг Дэлхийн агаарын чанарын индекс төслийн сан (WAQI, aqicn.org)
    болон Wikipedia-аас баталгаажуулсан бодит утгаар авсан; үлдсэн ${nApprox} харуул (тасархай ирмэгтэй) нь тухайн харуулын нэртэй
    тохирох хороолол/дүүргийн ТӨВ цэгээр орлуулсан ойролцоо байршил тул газрын зураг дээрх байрлал зарим метр-км хазайж болно.
  `;

  // ---------------------------------------------------------------- map
  const map = L.map("map", { scrollWheelZoom: false }).setView([47.918, 106.917], 11);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap",
    maxZoom: 18,
  }).addTo(map);

  const markers = {};
  DATA.stations.forEach(s => {
    const isApprox = s.location_precision === "approx";
    const marker = L.circleMarker([s.lat, s.lon], {
      radius: 11,
      fillColor: s.color,
      color: "#fff",
      weight: 2,
      // Байршил нь баталгаагүй (ойролцоо, дүүргийн төвөөр орлуулсан) станцуудыг
      // цэг тасархай ирмэгээр ялгаж харуулна — яг тодорхой байршилтай мэт
      // андуурахгүйн тулд.
      dashArray: isApprox ? "3,3" : null,
      fillOpacity: s.is_stale ? 0.45 : 0.92,
    }).addTo(map);
    marker.bindPopup(
      `<b>${s.name}</b> (${s.code})<br>Агаарын чанарын индекс (AQI): <b>${s.aqi ?? "—"}</b> · ${s.category}<br>` +
      `Азотын давхар исэл (NO₂): ${s.no2 ?? "—"} µg/m³<br>Ажиглалтын хугацаа: ${fmtDate(s.last_reported)}` +
      (isApprox ? '<br><span style="color:#898781">Байршил ойролцоо (яг солбицол баталгаажаагүй)</span>' : "") +
      (s.is_stale ? '<br><span style="color:#d03b3b">Удаан хугацаанд мэдээлэл ирээгүй</span>' : "")
    );
    marker.on("click", () => selectStation(s.code));
    markers[s.code] = marker;
  });

  // Бүх станцыг агуулах хэмжээнд газрын зургийг автоматаар тааруулна (координат
  // цаашид шинэчлэгдэх/өргөжих үед ч зөв харагдахын тулд, тогтмол zoom биш)
  const bounds = L.latLngBounds(DATA.stations.map(s => [s.lat, s.lon]));
  if (bounds.isValid()) map.fitBounds(bounds, { padding: [24, 24] });

  // ---------------------------------------------------------------- list
  const listEl = document.getElementById("stationList");
  // Шинэ мэдээлэлтэй станцууд эхэнд, дараа нь AQI-ээр буурахаар
  const sorted = [...DATA.stations].sort((a, b) => (a.is_stale - b.is_stale) || (b.aqi ?? -1) - (a.aqi ?? -1));
  listEl.innerHTML = sorted.map(s => `
    <button class="station-card" data-code="${s.code}">
      <div class="station-badge" style="background:${s.color}">${s.aqi ?? "–"}</div>
      <div>
        <div class="station-name">${s.name} ${s.location_precision === "approx" ? '<span title="Байршил ойролцоо" style="color:var(--text-muted); font-weight:400; font-size:11px;">(ойролцоо)</span>' : ""}</div>
        <div class="station-sub">${s.code} · NO₂ ${s.no2 ?? "—"} µg/m³ ${s.is_stale ? "· хуучирсан" : ""}</div>
      </div>
      <div class="station-cat" style="color:${s.color}">${s.category}</div>
    </button>
  `).join("");

  listEl.querySelectorAll(".station-card").forEach(btn => {
    btn.addEventListener("click", () => selectStation(btn.dataset.code));
  });

  // ---------------------------------------------------------------- detail
  function selectStation(code) {
    activeStation = code;
    const s = DATA.stations.find(x => x.code === code);
    if (!s) return;

    document.querySelectorAll(".station-card").forEach(el =>
      el.classList.toggle("active", el.dataset.code === code));
    if (markers[code]) markers[code].openPopup();
    map.panTo([s.lat, s.lon]);

    const panel = document.getElementById("detailPanel");
    panel.innerHTML = `
      <div class="detail-head">
        <div>
          <h2>${s.name} <span style="color:var(--text-muted); font-weight:500;">(${s.code})</span></h2>
          <div class="sub">Ажиглалтын хугацаа: ${fmtDate(s.last_reported)}
            ${s.is_stale ? ` · <span style="color:#d03b3b">${s.days_stale} өдөр шинэчлэгдээгүй</span>` : ""}
            ${s.location_precision === "approx" ? ` · <span title="Харуулын нэрээр тохирох хороолол/дүүргийн төвд байрлуулсан ойролцоо цэг">Байршил ойролцоо</span>` : ""}
          </div>
        </div>
        <div class="detail-aqi">
          <div class="num" style="color:${s.color}" title="Агаарын чанарын индекс (AQI)">${s.aqi ?? "—"}</div>
          <span class="tag" style="background:${s.color}">${s.category}</span>
        </div>
      </div>
      <div class="stat-row">
        <div class="stat-tile"><div class="v">${s.no2 ?? "—"}</div><div class="k">Азотын давхар исэл (NO₂), µg/m³</div></div>
        <div class="stat-tile"><div class="v">${s.pm25 ?? "—"}</div><div class="k">Нарийн ширхэглэгт тоосонцор (PM2.5), µg/m³</div></div>
        <div class="stat-tile"><div class="v">${s.pm10 ?? "—"}</div><div class="k">Том ширхэглэгт тоосонцор (PM10), µg/m³</div></div>
        <div class="stat-tile"><div class="v">${s.co ?? "—"}</div><div class="k">Нүүрстөрөгчийн дутуу исэл (CO), mg/m³</div></div>
        <div class="stat-tile"><div class="v">${s.so2 ?? "—"}</div><div class="k">Хүхэрлэг хий (SO₂), µg/m³</div></div>
        ${s.temp != null ? `<div class="stat-tile"><div class="v">${s.temp}°</div><div class="k">Агаарын температур, °C</div></div>` : ""}
      </div>
      <div class="chart-box">
        <h3>${DATA.forecast[code] ? "Азотын давхар исэл (NO₂): өмнөх хэмжилт ба 30 хоногийн таамаглал" : "Азотын давхар исэл (NO₂): 24 цагийн дундаж (таамаглал шинэчлэгдээгүй)"}</h3>
        <div class="chart-legend">
          <span class="item"><span class="swatch" style="background:var(--series-1)"></span>Бодит хэмжилт</span>
          ${DATA.forecast[code] ? `<span class="item"><span class="swatch" style="background:var(--series-2)"></span>Таамаглал (30 хоног)</span>` : ""}
        </div>
        <canvas id="historyChart" height="110"></canvas>
      </div>
    `;

    drawChart(code);
  }

  function drawChart(code) {
    const hist = DATA.history[code];
    const fcst = DATA.forecast[code];
    if (!hist) return;

    const labels = [...hist.dates, ...(fcst ? fcst.dates : [])];
    const histData = [...hist.no2, ...(fcst ? fcst.dates.map(() => null) : [])];
    // Таамаглалын шугам сүүлийн бодит цэгээс тасралтгүй үргэлжилж харагдахын
    // тулд эхний утгыг сүүлийн бодит NO2-той тэнцүүлнэ.
    const fcstData = hist.dates.map(() => null);
    if (fcst) {
      fcstData[fcstData.length - 1] = hist.no2[hist.no2.length - 1];
      fcstData.push(...fcst.no2);
    }

    const ctx = document.getElementById("historyChart");
    if (historyChart) historyChart.destroy();

    const styles = getComputedStyle(document.documentElement);
    const seriesActual = styles.getPropertyValue("--series-1").trim() || "#2a78d6";
    const seriesForecast = styles.getPropertyValue("--series-2").trim() || "#eb6834";
    const grid = styles.getPropertyValue("--gridline").trim() || "#e1e0d9";
    const muted = styles.getPropertyValue("--text-muted").trim() || "#898781";

    historyChart = new Chart(ctx, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Бодит NO₂",
            data: histData,
            borderColor: seriesActual,
            backgroundColor: seriesActual,
            borderWidth: 2,
            pointRadius: 0,
            tension: 0.25,
            spanGaps: true,
          },
          {
            label: "Таамаглал NO₂",
            data: fcstData,
            borderColor: seriesForecast,
            backgroundColor: seriesForecast,
            borderWidth: 2,
            borderDash: [6, 4],
            pointRadius: 0,
            tension: 0.25,
            spanGaps: true,
          },
        ],
      },
      options: {
        responsive: true,
        interaction: { mode: "index", intersect: false },
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: (item) => `${item.dataset.label}: ${item.formattedValue} µg/m³`,
            },
          },
        },
        scales: {
          x: {
            ticks: { color: muted, maxTicksLimit: 10, autoSkip: true },
            grid: { color: grid },
          },
          y: {
            ticks: { color: muted },
            grid: { color: grid },
            title: { display: true, text: "NO₂ (µg/m³)", color: muted },
          },
        },
      },
    });
  }

  // Default: select the least-stale, highest-AQI station on load
  if (sorted.length) {
    const preferred = sorted.find(s => !s.is_stale) || sorted[0];
    selectStation(preferred.code);
  }
})();
