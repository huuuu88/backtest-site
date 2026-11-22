/* 백테스트 사이트 렌더러 — 데이터는 각 페이지의 window.DATA 에 내장 */
(function () {
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  const $ = (sel) => document.querySelector(sel);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const usd = (v, d = 0) => v == null ? "–" : (v < 0 ? "-$" : "$") + Math.abs(v).toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
  const pct = (v, d = 1) => v == null ? "–" : (v > 0 ? "+" : "") + (v * 100).toFixed(d) + "%";
  const num = (v, d = 0) => v == null ? "–" : v.toLocaleString("en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
  const sign = (v) => v == null ? "" : v > 0 ? "pos" : v < 0 ? "neg" : "";
  const SERIES = () => [css("--series-1"), css("--series-2"), css("--series-3")];

  function baseLayout(extra = {}) {
    const grid = css("--grid"), text = css("--text-secondary");
    return Object.assign({
      paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
      font: { family: getComputedStyle(document.body).fontFamily, size: 12, color: text },
      margin: { l: 64, r: 16, t: 8, b: 36 },
      hovermode: "x unified",
      hoverlabel: { bgcolor: css("--surface-1"), bordercolor: css("--border"), font: { color: css("--text-primary") } },
      legend: { orientation: "h", x: 0, y: 1.08, font: { color: css("--text-primary") } },
      xaxis: { gridcolor: grid, linecolor: grid, zeroline: false, showspikes: true, spikemode: "across", spikethickness: 1, spikecolor: css("--neutral-line"), spikedash: "solid" },
      yaxis: { gridcolor: grid, linecolor: grid, zerolinecolor: css("--border") },
    }, extra);
  }
  const CONFIG = { responsive: true, displaylogo: false, modeBarButtonsToRemove: ["select2d", "lasso2d", "autoScale2d"] };

  function seg(el, options, onPick) {
    el.innerHTML = options.map((o, i) => `<button data-v="${o.v}" class="${i === 0 ? "on" : ""}">${o.label}</button>`).join("");
    el.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      el.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
      onPick(b.dataset.v);
    });
  }

  /* ------------------------------------------------------------ index */
  function renderIndex(D) {
    $("#meta").textContent = `공포탐욕지수 ${D.meta.fg_first} ~ ${D.meta.fg_last} · 빌드 ${D.meta.built_at}`;
    const groups = {};
    D.strategies.forEach((s) => (groups[s.group] = groups[s.group] || []).push(s));
    $("#list").innerHTML = Object.entries(groups).map(([g, items]) => `
      <div class="group-title">${esc(g)}</div>
      <div class="card scroll"><table>
        <thead><tr><th class="l">전략</th><th>기간</th><th>매수 횟수</th><th>총 투자금</th><th>평가액</th>
          <th>누적 수익률</th><th>연환산(XIRR)</th><th>월 적립 XIRR</th></tr></thead>
        <tbody>${items.map((s) => `
          <tr class="strategy-row">
            <td class="l"><a href="s/${s.id}.html">${esc(s.title)}</a><div class="s">${esc(s.summary)}</div></td>
            <td>${s.period.start}<br>~ ${s.period.end}</td>
            <td>${num(s.kpi.n_buys)}</td>
            <td>${usd(s.kpi.invested)}</td>
            <td>${usd(s.kpi.value)}</td>
            <td class="${sign(s.kpi.ret)}">${pct(s.kpi.ret)}</td>
            <td class="${sign(s.kpi.xirr)}">${pct(s.kpi.xirr)}</td>
            <td class="${sign(s.kpi.dca_xirr)}">${pct(s.kpi.dca_xirr)}</td>
          </tr>`).join("")}</tbody></table></div>`).join("");
  }

  /* ------------------------------------------------------------ strategy */
  function renderStrategy(D) {
    document.title = D.title;
    $("#title").textContent = D.title;
    $("#summary").textContent = D.summary;
    $("#period").textContent = `분석 기간 ${D.period.start} ~ ${D.period.end} · 빌드 ${D.meta.built_at}`;
    const K = D.kpi;

    const tiles = [
      ["총 투자금", usd(K.invested), `신호 ${num(K.n_signals)}일 · 매수 ${num(K.n_buys)}건`],
      ["현재 평가액", usd(K.value), `손익 ${usd(K.profit)}`],
      ["누적 수익률", pct(K.ret), "평가액 ÷ 투자금 − 1", sign(K.ret)],
      ["연환산 수익률 (XIRR)", pct(K.xirr), "매수 시점별 금액을 반영한 연 수익률", sign(K.xirr)],
      ["최악의 평가 수익률", pct(K.worst_ret), K.worst_date ? `${K.worst_date} 기준` : "", sign(K.worst_ret)],
    ];
    $("#kpis").innerHTML = tiles.map(([l, v, n, c]) =>
      `<div class="kpi"><div class="label">${l}</div><div class="value ${c || ""}">${v}</div><div class="note">${n}</div></div>`).join("");

    $("#compare").innerHTML = K.dca_value == null ? "" :
      `같은 총액을 분석 기간 동안 <b>매월 첫 거래일에 나눠 샀다면</b> → 평가액 <b>${usd(K.dca_value)}</b>,
       누적 <b class="${sign(K.dca_ret)}">${pct(K.dca_ret)}</b>, XIRR <b class="${sign(K.dca_xirr)}">${pct(K.dca_xirr)}</b>
       <span class="muted">(신호 전략 XIRR ${pct(K.xirr)})</span>`;

    $("#rules").innerHTML = D.rules.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join("");
    const notes = [];
    if (D.pending.length) notes.push(`※ 아직 체결되지 않은 신호: ${D.pending.join(", ")} (다음 거래일 시가 데이터가 생기면 반영)`);
    if (D.indicator && D.meta.fg_gaps && D.meta.fg_gaps.length)
      notes.push(`※ 원본 지수 데이터 공백(이 기간엔 신호 없음): ${D.meta.fg_gaps.join(", ")}`);
    $("#pending").innerHTML = notes.map(esc).join("<br>");

    // 1) 투자금 vs 평가액
    const S = D.series;
    const drawValue = (scale) => Plotly.react("chart-value", [
      { x: S.dates, y: S.value, name: "평가액 (신호 전략)", type: "scatter", mode: "lines", line: { color: css("--series-1"), width: 2 },
        hovertemplate: "%{y:$,.0f}<extra></extra>" },
      { x: S.dates, y: S.dca_value, name: "평가액 (월 적립 비교)", type: "scatter", mode: "lines", line: { color: css("--series-2"), width: 2 },
        hovertemplate: "%{y:$,.0f}<extra></extra>" },
      { x: S.dates, y: S.invested, name: "누적 투자금 (신호 전략)", type: "scatter", mode: "lines", line: { color: css("--neutral-line"), width: 2, shape: "hv" },
        hovertemplate: "%{y:$,.0f}<extra></extra>" },
    ], baseLayout({ yaxis: { type: scale, tickformat: "$~s", gridcolor: css("--grid"), linecolor: css("--grid") } }), CONFIG);
    drawValue("linear");
    seg($("#scale"), [{ v: "linear", label: "일반" }, { v: "log", label: "로그" }], drawValue);

    // 2) 종목별 수익률
    const cols = SERIES();
    Plotly.react("chart-ret", D.tickers.map((t, i) => ({
      x: S.dates, y: S.ret_by_ticker[t], name: t, type: "scatter", mode: "lines",
      line: { color: cols[i % cols.length], width: 2 }, connectgaps: false,
      hovertemplate: "%{y:+.1%}<extra></extra>",
    })), baseLayout({ yaxis: { tickformat: "+.0%", gridcolor: css("--grid"), linecolor: css("--grid"), zerolinecolor: css("--neutral-line") } }), CONFIG);

    // 3) 지표 + 신호
    if (D.indicator) {
      const I = D.indicator;
      $("#ind-title").textContent = `${I.name}와 매수 신호`;
      const shapes = I.bands.map((b) => ({
        type: "rect", xref: "paper", x0: 0, x1: 1, y0: b.from, y1: b.to, line: { width: 0 }, layer: "below",
        fillcolor: b.label === "Extreme Fear" ? css("--band") : b.label === "Fear" ? css("--band-2") : css("--band-g"),
      }));
      const annotations = I.bands.map((b) => ({
        xref: "paper", x: 1, xanchor: "right", y: (b.from + b.to) / 2, text: b.label, showarrow: false,
        font: { size: 11, color: css("--text-muted") },
      }));
      Plotly.react("chart-ind", [
        { x: I.dates, y: I.values, name: I.name, type: "scatter", mode: "lines", line: { color: css("--series-1"), width: 1.5 },
          hovertemplate: "%{y:.1f}<extra></extra>" },
        { x: I.signal_dates, y: I.signal_values, name: "매수 신호", type: "scatter", mode: "markers",
          marker: { color: css("--series-2"), size: 8, line: { color: css("--surface-1"), width: 2 } },
          hovertemplate: "신호 %{y:.1f}<extra></extra>" },
      ], baseLayout({ shapes, annotations, yaxis: { range: [0, 100], gridcolor: css("--grid"), linecolor: css("--grid") } }), CONFIG);
    } else {
      $("#ind-card").remove();
    }

    // 종목별 표
    $("#per-ticker").innerHTML = `
      <thead><tr><th>종목</th><th>매수 횟수</th><th>투자금</th><th>보유 주식</th><th>평균 단가</th><th>현재가</th>
      <th>평가액</th><th>누적 수익률</th><th>XIRR</th><th>최악 평가수익률</th><th>월 적립 수익률</th><th>월 적립 XIRR</th></tr></thead>
      <tbody>${D.per_ticker.map((p, i) => `<tr>
        <td><span class="swatch" style="background:${cols[i % cols.length]}"></span>${p.ticker}</td>
        <td>${num(p.n_buys)}</td><td>${usd(p.invested)}</td><td>${num(p.shares, 2)}</td>
        <td>${usd(p.avg_cost, 2)}</td><td>${usd(p.last_price, 2)}</td><td>${usd(p.value)}</td>
        <td class="${sign(p.ret)}">${pct(p.ret)}</td><td class="${sign(p.xirr)}">${pct(p.xirr)}</td>
        <td class="${sign(p.worst_ret)}">${pct(p.worst_ret)}<div class="muted">${p.worst_date || ""}</div></td>
        <td class="${sign(p.dca_ret)}">${pct(p.dca_ret)}</td><td class="${sign(p.dca_xirr)}">${pct(p.dca_xirr)}</td>
      </tr>`).join("")}</tbody>`;

    // 연도별 표
    $("#yearly").innerHTML = `
      <thead><tr><th>연도</th><th>신호 일수</th><th>해당 연도 투자금</th><th>누적 투자금</th><th>연말 평가액</th><th>연말 누적 수익률</th></tr></thead>
      <tbody>${D.yearly.map((y) => `<tr><td>${y.year}</td><td>${num(y.n_signals)}</td><td>${usd(y.invested_year)}</td>
        <td>${usd(y.invested_cum)}</td><td>${usd(y.value_end)}</td><td class="${sign(y.ret_cum)}">${pct(y.ret_cum)}</td></tr>`).join("")}</tbody>`;

    // 매수 내역 (체결일 기준 1행, 종목별 체결가)
    const rows = new Map();
    D.trades.forEach((t) => {
      const key = t.signal_date;
      if (!rows.has(key)) rows.set(key, { signal: t.signal_date, exec: t.exec_date, ind: t.indicator, px: {} });
      rows.get(key).px[t.ticker] = t.price;
    });
    const list = [...rows.values()].reverse();
    $("#trade-count").textContent = `${list.length}회`;
    $("#trades").innerHTML = `
      <thead><tr><th>신호일</th><th>체결일</th>${D.indicator ? "<th>지수</th>" : ""}
      ${D.tickers.map((t) => `<th>${t} 체결가</th>`).join("")}<th>투자금</th></tr></thead>
      <tbody>${list.map((r) => `<tr><td>${r.signal}</td><td>${r.exec}</td>${D.indicator ? `<td>${num(r.ind, 1)}</td>` : ""}
        ${D.tickers.map((t) => `<td>${usd(r.px[t], 2)}</td>`).join("")}
        <td>${usd(D.amount * Object.keys(r.px).length)}</td></tr>`).join("")}</tbody>`;
  }

  window.BT = { renderIndex, renderStrategy };
})();
