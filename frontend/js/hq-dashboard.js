// Hovedkontorets dashboard: efterspørgsel og konvertering pr. modtagelsesmåned og gruppetype.
// Samme beregning som CSV-eksporten til Tableau. Henter nye data hvert 30. sekund uden overlappende kald.
import { api, el } from "./api.js";
import { completeMonths, conversionBars, conversionLine, demandSmallMultiples } from "./charts.js";
import { GROUP_TYPES } from "./tickets.js";

const POLL_MS = 30_000;
const COLUMNS = [
  ["demand", "Forespørgsler"],
  ["converted", "Booket"],
  ["closed_without_booking", "Afsluttet uden booking"],
  ["open", "Åbne"],
  ["unknown", "Ukendt udfald"],
  ["conversion_rate", "Konvertering"],
  ["active_bookings", "Aktive bookinger"],
  ["cancelled_bookings", "Aflyste bookinger"],
];

export const rateText = (rate) =>
  rate === null ? "Kan ikke beregnes" : `${(rate * 100).toLocaleString("da-DK", { maximumFractionDigits: 1 })} %`;
const time = (d) => d.toLocaleTimeString("da-DK");
const monthText = (iso) => new Date(`${iso}T12:00:00`).toLocaleDateString("da-DK", { month: "long", year: "numeric" });

const num = (n) => n.toLocaleString("da-DK");

function tile(label, value, hint = "", secondary = false) {
  return el("div", { class: secondary ? "tile secondary" : "tile" }, el("span", { class: "tile-label" }, label),
    el("strong", {}, value), hint ? el("span", { class: "tile-hint" }, hint) : "");
}

// Et grafkort: overskrift + SVG, eller en forklaring når perioden ikke har data til grafen.
function chartCard(title, chart, empty, extraClass = "") {
  return el("figure", { class: `chart ${extraClass}`.trim() }, el("figcaption", {}, title),
    chart ?? el("p", { class: "hint" }, empty));
}

export function renderHqDashboard(main) {
  const filters = { group_type: "", received_from: "", received_to: "" };
  const status = el("p", { class: "freshness", role: "status" });
  const content = el("div", { class: "dashboard" });
  const csvLink = el("a", { class: "button secondary", download: "" }, "Hent CSV til Tableau");
  let lastSuccess = null;
  let lastData = null;
  // Rækker uden forespørgsler skjules som standard i tabellen (CSV'en indeholder altid alle).
  const showEmpty = el("input", { type: "checkbox", name: "show_empty" });
  showEmpty.addEventListener("change", () => lastData && render(lastData));
  let stopped = false;
  let timer = null;

  const query = () => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(filters)) if (v) q.set(k, v);
    return q.toString();
  };

  function render(data) {
    lastData = data;
    const t = data.totals;
    const visible = showEmpty.checked ? data.buckets : data.buckets.filter((b) => b.demand > 0);
    const rows = visible.map((b) =>
      el("tr", {}, el("td", {}, monthText(b.received_month)), el("td", {}, GROUP_TYPES[b.group_type]),
        ...COLUMNS.map(([key]) => el("td", { class: "num" }, key === "conversion_rate" ? rateText(b[key]) : b[key]))));
    const months = completeMonths(data.buckets, data.generated_at);
    content.replaceChildren(
      el("div", { class: "tiles" },
        tile("Forespørgsler i alt", num(t.demand), "Én pr. forespørgsel"),
        tile("Konvertering", rateText(t.conversion_rate), `${num(t.converted)} booket af ${num(t.denominator)} afgjorte`),
        tile("Åbne forespørgsler", num(t.open), "Ikke i konverteringen"),
        tile("Ukendt udfald", num(t.unknown), "Ikke i konverteringen"),
      ),
      el("div", { class: "tiles secondary-tiles" },
        tile("Afsluttet uden booking", num(t.closed_without_booking), "", true),
        tile("Aktive bookinger", num(t.active_bookings), "", true),
        tile("Aflyste bookinger", num(t.cancelled_bookings), "Tæller stadig som konverteret", true),
      ),
      el("div", { class: "charts" },
        chartCard("Efterspørgsel pr. måned og gruppetype", demandSmallMultiples(data.buckets, months, GROUP_TYPES),
          "Ingen afsluttede måneder med forespørgsler i perioden.", "tall"),
        chartCard("Konvertering pr. gruppetype", conversionBars(data.buckets, t.conversion_rate, GROUP_TYPES),
          "Ingen forespørgsler i perioden."),
        chartCard("Konvertering pr. modtagelsesmåned",
          conversionLine(data.buckets.filter((b) => months.includes(b.received_month)), months, t.conversion_rate),
          "Ingen afsluttede måneder med afgjorte forespørgsler i perioden."),
      ),
      el("h2", { class: "table-title" }, "Tal pr. måned og gruppetype"),
      el("label", { class: "check" }, showEmpty, "Vis måneder og typer uden forespørgsler (de er altid med i CSV'en)"),
      rows.length
        ? el("div", { class: "table-wrap" }, el("table", { class: "tickets" },
            el("thead", {}, el("tr", {}, el("th", {}, "Modtaget"), el("th", {}, "Type"), ...COLUMNS.map(([, h]) => el("th", { class: "num" }, h)))),
            el("tbody", {}, ...rows)))
        : el("p", { class: "hint" }, "Ingen forespørgsler i perioden."),
    );
  }

  async function load() {
    try {
      const data = await api(`/api/hq/dashboard?${query()}`);
      lastSuccess = new Date();
      render(data);
      content.classList.remove("stale");
      status.className = "freshness";
      status.textContent = `Opdateret kl. ${time(lastSuccess)} · beregnet ${time(new Date(data.generated_at))} · fiktive driftsdata (demo) · opdateres hvert 30. sekund`;
    } catch (err) {
      // Gamle tal må ikke se friske ud: marker dem tydeligt.
      content.classList.add("stale");
      status.className = "freshness error";
      status.textContent = lastSuccess
        ? `Opdatering fejlede (${err.message}). Viste tal er fra kl. ${time(lastSuccess)}.`
        : `Data kunne ikke hentes (${err.message}).`;
    }
  }

  async function loop() {
    if (stopped) return;
    await load();
    if (!stopped) timer = setTimeout(loop, POLL_MS);
  }

  const type = el("select", { name: "group_type" }, el("option", { value: "" }, "Alle typer"),
    ...Object.entries(GROUP_TYPES).map(([v, label]) => el("option", { value: v }, label)));
  const from = el("input", { type: "date", name: "received_from" });
  const to = el("input", { type: "date", name: "received_to" });
  const form = el("form", { class: "filters" },
    el("label", {}, "Gruppetype", type), el("label", {}, "Modtaget fra", from),
    el("label", {}, "Modtaget til (ikke inkl.)", to), el("button", { type: "submit", class: "secondary" }, "Opdatér"), csvLink);
  const updateLink = () => csvLink.setAttribute("href", `/api/hq/analytics.csv?${query()}`);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    Object.assign(filters, { group_type: type.value, received_from: from.value, received_to: to.value });
    updateLink();
    clearTimeout(timer);
    loop();
  });
  updateLink();

  main.replaceChildren(el("section", { class: "card" }, el("h1", {}, "Gruppeforespørgsler – efterspørgsel og konvertering"),
    form, status, content));
  loop();
  return () => {
    stopped = true;
    clearTimeout(timer);
  };
}
