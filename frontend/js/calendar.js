// Medlemmets kalender (FullCalendar Standard, medleveret lokalt) og vejledende kapacitet.
// Demokilden er fiktiv og tydeligt markeret. Uden tilstrækkelige data vises kapaciteten som »ukendt«.
import { api, el } from "./api.js";

const VENDOR = "vendor/fullcalendar";
const STATE = { sufficient: "Nok plads hver nat", insufficient: "For få senge mindst én nat", unknown: "Ukendt" };
const REASON = {
  enough_each_night: "demodata viser nok frie senge hver nat",
  known_shortage: "demodata viser for få frie senge mindst én nat",
  not_connected: "ingen kalenderkilde er tilsluttet – sammenlign selv med jeres bookingsystem",
  missing_coverage: "demodata dækker ikke alle nætter",
  expired: "demodata er forældede",
  source_error: "demokilden kunne ikke hentes",
  no_capacity_data: "kilden har ingen sengetal",
};
// Designguidens farver: havblå/himmelblå til kundens perioder, svalesort til egne bookinger og
// varm ler til de fiktive demodata (altid mærket »DEMO«).
export const COLORS = {
  requested_period: { bg: "#497d92", text: "#ffffff" },
  alternative_period: { bg: "#b3c7e1", text: "#323a38" },
  own_booking: { bg: "#323a38", text: "#ffffff" },
  demo_calendar: { bg: "#d1b49e", text: "#323a38" },
};

let loading = null;
export function loadVendor() {
  if (window.FullCalendar) return Promise.resolve();
  if (loading) return loading;
  const css = ["skeleton.css", "theme-classic.css", "palette-classic.css"];
  for (const file of css) document.head.append(el("link", { rel: "stylesheet", href: `${VENDOR}/${file}` }));
  const script = (file) =>
    new Promise((resolve, reject) => {
      const s = el("script", { src: `${VENDOR}/${file}` });
      s.onload = resolve;
      s.onerror = reject;
      document.head.append(s);
    });
  loading = script("fullcalendar.global.js").then(() =>
    Promise.all([script("theme-classic.global.js"), script("locale-da.global.js")]),
  );
  return loading;
}

export const isoDate = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

function connectionText(c) {
  if (!c.connected) return "Ingen kalenderkilde tilsluttet.";
  const at = c.snapshot_at ? new Date(c.snapshot_at).toLocaleTimeString("da-DK") : "–";
  const until = c.valid_until ? new Date(c.valid_until).toLocaleTimeString("da-DK") : "–";
  const error = c.source_error ? ` Seneste opdatering fejlede (${c.source_error}).` : "";
  return `FIKTIV demokalender tilsluttet. Data hentet ${at}, gyldige til ${until}.${error}`;
}

export async function renderCalendar(main, ticketId) {
  await loadVendor();
  const banner = el("p", { class: "demo-note", role: "status" });
  const availability = el("div", { class: "availability" });
  const buttons = el("div", { class: "actions" });
  const error = el("p", { class: "error", role: "alert" });
  const calendarEl = el("div", { class: "calendar" });

  function showConnection(c) {
    banner.textContent = connectionText(c);
    banner.classList.toggle("connected", c.connected);
    const action = (label, method, path, cls = "secondary") =>
      el("button", {
        type: "button",
        class: cls,
        onclick: async () => {
          error.textContent = "";
          try {
            await api(`/api/member/calendar/demo-connection${path}`, { method });
            calendar.refetchEvents();
          } catch (err) {
            error.textContent = err.message;
          }
        },
      }, label);
    buttons.replaceChildren(
      ...(c.connected
        ? [action("Opdatér demodata", "POST", "/refresh"), action("Fjern demotilslutning", "DELETE", "")]
        : [action("Forbind demokalender (fiktive data)", "POST", "", "")]),
    );
  }

  function showAvailability(items) {
    if (!ticketId) {
      availability.replaceChildren(el("p", { class: "hint" }, "Åbn kalenderen fra en gruppeforespørgsel for at se kapacitetsvurderingen."));
      return;
    }
    availability.replaceChildren(
      el("h2", {}, "Vejledende kapacitet (ikke en reservation)"),
      ...items.map((a) =>
        el(
          "p",
          { class: `assessment ${a.state}` },
          el("strong", {}, `${a.period === "primary" ? "Ønsket" : "Alternativ"} periode ${a.arrival} – ${a.departure}: `),
          `${STATE[a.state]} (${REASON[a.reason]})`,
        ),
      ),
    );
  }

  const calendar = new window.FullCalendar.Calendar(calendarEl, {
    initialView: "dayGridMonth",
    locale: "da",
    height: "auto",
    headerToolbar: { start: "title", end: "today prev,next" },
    events: async (info, success, failure) => {
      const from = info.startStr ? info.startStr.slice(0, 10) : isoDate(info.start);
      const to = info.endStr ? info.endStr.slice(0, 10) : isoDate(info.end);
      const query = new URLSearchParams({ from, to });
      if (ticketId) query.set("ticket_id", ticketId);
      try {
        const data = await api(`/api/member/calendar?${query}`);
        showConnection(data.connection);
        showAvailability(data.availability);
        success(
          data.events.map((e) => ({
            id: e.id,
            title: e.is_demo ? `DEMO: ${e.title}` : e.title,
            start: e.arrival,
            end: e.departure, // afrejsedagen er eksklusiv: nætterne er [ankomst, afrejse)
            allDay: true,
            color: COLORS[e.source].bg, // FullCalendar 7: color/contrastColor pr. begivenhed
            contrastColor: COLORS[e.source].text,
          })),
        );
      } catch (err) {
        error.textContent = err.message;
        failure(err);
      }
    },
  });

  main.replaceChildren(
    ticketId ? el("p", {}, el("a", { href: `#/tickets/${ticketId}` }, "← Tilbage til gruppeforespørgslen")) : "",
    el(
      "section",
      { class: "card" },
      el("h1", {}, "Kalender"),
      banner,
      buttons,
      error,
      availability,
      el(
        "p",
        { class: "legend" },
        ...Object.entries({ requested_period: "Ønsket periode", alternative_period: "Alternativ periode", own_booking: "Egen booking", demo_calendar: "Fiktiv demobegivenhed" }).map(
          ([k, label]) => el("span", { class: "legend-item" }, el("span", { class: "swatch", "data-source": k }), label),
        ),
      ),
      calendarEl,
    ),
  );
  calendar.render();
  if (ticketId) {
    const t = await api(`/api/member/tickets/${ticketId}`);
    calendar.gotoDate(t.inquiry.arrival);
  }
  return () => calendar.destroy();
}
