"use strict";

const data = window.SUPPLY_CHAIN_DATA;
const COMPONENTS = [
  ["logistics", "Logistics (LPI)", "#38bdf8"],
  ["trade_openness", "Trade openness", "#34d399"],
  ["high_tech_exports", "High-tech exports", "#f472b6"],
  ["manufacturing", "Manufacturing", "#fb923c"],
  ["internet_users", "Internet users", "#a78bfa"],
];
const WEIGHTS = {
  logistics: 0.30, trade_openness: 0.20, high_tech_exports: 0.20,
  manufacturing: 0.15, internet_users: 0.15,
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

document.getElementById("meta").textContent =
  "Data collected on " + data.generated_on + " · " + data.source;

// Brazil highlight
const brazil = data.ranking.find((r) => r.country === "BRA");
const card = document.getElementById("brazil-card");
card.appendChild(el("h2", null, "Brazil in focus"));
const big = el("div", "big", "#" + brazil.rank + " of " + data.ranking.length +
  " — score " + brazil.score.toFixed(1));
card.appendChild(big);
card.appendChild(el("p", "note",
  "Logistics (LPI) " + rawValue("LP.LPI.OVRL.XQ", "BRA") +
  " · Trade " + rawValue("NE.TRD.GNFS.ZS", "BRA") + "% of GDP" +
  " · Exports " + rawValue("NE.EXP.GNFS.ZS", "BRA") + "% of GDP" +
  " · GDP US$ " + rawValue("NY.GDP.MKTP.CD", "BRA", true) + " trillion"));

function rawValue(code, country, trillions) {
  const value = data.indicators[code].values[country];
  if (value === undefined) return "—";
  return trillions ? (value / 1e12).toFixed(2) : value.toFixed(1);
}

// Ranking bars
const chart = document.getElementById("ranking-chart");
for (const row of data.ranking) {
  const line = el("div", "bar-row" + (row.country === "BRA" ? " brazil" : ""));
  line.appendChild(el("span", "bar-label", row.rank + ". " + row.name));
  const track = el("div", "bar-track");
  const fill = el("div", "bar-fill");
  fill.style.width = row.score + "%";
  track.appendChild(fill);
  line.appendChild(track);
  line.appendChild(el("span", "bar-value", row.score.toFixed(1)));
  chart.appendChild(line);
}

// Stacked component contributions (score x weight, renormalised)
const compChart = document.getElementById("components-chart");
for (const row of data.ranking) {
  const line = el("div", "bar-row" + (row.country === "BRA" ? " brazil" : ""));
  line.appendChild(el("span", "bar-label", row.name));
  const stack = el("div", "stack");
  for (const [key, label, color] of COMPONENTS) {
    const score = row.components[key];
    if (score === null) continue;
    const segment = el("div");
    segment.style.width = (score * WEIGHTS[key] / row.coverage) + "%";
    segment.style.background = color;
    segment.title = label + ": " + score.toFixed(1);
    stack.appendChild(segment);
  }
  line.appendChild(stack);
  line.appendChild(el("span", "bar-value", row.score.toFixed(1)));
  compChart.appendChild(line);
}
const legend = document.getElementById("components-legend");
for (const [, label, color] of COMPONENTS) {
  const item = el("span", null, label);
  item.style.setProperty("--c", color);
  legend.appendChild(item);
}

// Raw indicators table
const table = document.getElementById("indicators-table");
const codes = Object.keys(data.indicators);
const head = el("tr");
head.appendChild(el("th", null, "Country"));
for (const code of codes) {
  const info = data.indicators[code];
  head.appendChild(el("th", null, info.label + " (" + info.year_label + ")"));
}
table.appendChild(head);
for (const row of data.ranking) {
  const tr = el("tr", row.country === "BRA" ? "brazil" : null);
  tr.appendChild(el("td", null, row.name));
  for (const code of codes) {
    const value = data.indicators[code].values[row.country];
    let text = "—";
    if (value !== undefined) {
      text = code === "NY.GDP.MKTP.CD"
        ? (value / 1e12).toFixed(2) + " tri"
        : value.toFixed(1);
    }
    tr.appendChild(el("td", null, text));
  }
  table.appendChild(tr);
}
