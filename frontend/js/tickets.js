// Medlemmets ticketliste og ticketdetalje. Backend afgør, hvilke tickets medlemmet må se.
import { api, el } from "./api.js";
import { renderMessages } from "./messages.js";
import { sendStandardOffer } from "./standard-offer.js";

export const GROUP_TYPES = {
  lejrskole: "Lejrskole",
  sport: "Sport",
  gruppe: "Gruppe",
  moede_og_kursus: "Møde og kursus",
};

export const TICKET_STATES = {
  open: "Åben",
  booked: "Booket",
  closed_without_booking: "Afsluttet uden booking",
  cancelled: "Aflyst",
};

// Medlemmets visning af status. Åbne tickets deles i »Ny« og »Sendt tilbud« ud fra om der er sendt et tilbud;
// ticketens egentlige tilstand (open/booked/…) er uændret, og hovedkontoret ser fortsat »Åben«.
export function displayStatus(t) {
  if (t.state === "open") return t.offer_sent ? { key: "offer_sent", label: "Sendt tilbud" } : { key: "new", label: "Ny" };
  return { key: t.state, label: TICKET_STATES[t.state] };
}

const statusBadge = (t) => {
  const s = displayStatus(t);
  return el("span", { class: `badge state-${s.key}` }, s.label);
};

// Filtervalg i medlemmets liste → forespørgselsparametre
const STATUS_FILTERS = {
  "": { label: "Alle", params: {} },
  new: { label: "Ny", params: { state: "open", offer_sent: "false" } },
  offer_sent: { label: "Sendt tilbud", params: { state: "open", offer_sent: "true" } },
  closed_without_booking: { label: "Afsluttet uden booking", params: { state: "closed_without_booking" } },
  booked: { label: "Booket", params: { state: "booked" } },
  cancelled: { label: "Aflyst", params: { state: "cancelled" } },
};

export const MAIL_STATUS = {
  draft: "Kladde",
  pending: "Afventer afsendelse",
  sending: "Sendes …",
  sent: "Sendt (modtaget af mailserveren)",
  failed: "Afsendelse fejlede",
  unknown: "Afsendelse uafklaret",
  received: "Modtaget",
};

const PAGE_SIZE = 25;

// Kort dansk dato til oversigten, fx 8.1.27 (detaljesiden viser den fulde dato).
const shortDate = (iso) => {
  const [y, m, d] = iso.split("-");
  return `${Number(d)}.${Number(m)}.${y.slice(2)}`;
};

// Farver til valgte tickets i kalenderen (designguidens accent- og sekundærfarver).
// Alternativ periode vises i samme farve, men lysere, så overlap mellem tickets er let at se.
const PICK_COLORS = ["#497d92", "#d98869", "#97957f", "#eaa6b0", "#b3c7e1"];
const LIGHT_TEXT = new Set(["#497d92", "#97957f"]);

let siteNames = null;
async function siteName(siteId) {
  siteNames ??= Object.fromEntries((await api("/api/public/member-sites")).map((s) => [s.id, s.name]));
  return siteNames[siteId] ?? "Medlemssted";
}

async function countFor(filterKey) {
  const params = new URLSearchParams({ ...STATUS_FILTERS[filterKey].params, page_size: 1 });
  return (await api(`/api/member/tickets?${params}`)).total;
}

function stat(label, value) {
  return el("div", { class: "stat" }, el("strong", {}, value), el("span", {}, label));
}

// Velkomst med stedets navn, et generisk billede og et par nøgletal (»dashboard-præg«).
async function memberHero(session) {
  const [name, fresh, offered, booked] = await Promise.all([
    siteName(session.actor.member_site_id),
    countFor("new"),
    countFor("offer_sent"),
    countFor("booked"),
  ]);
  return el(
    "section",
    { class: "member-hero" },
    el("img", { class: "hero-image", src: "assets/illustrations/landskab.svg", alt: "", width: "640", height: "360" }),
    el("div", { class: "hero-text" },
      el("p", { class: "hero-kicker" }, "Velkommen tilbage"),
      el("h1", {}, name),
      el("p", { class: "hint" }, "Jeres gruppeforespørgsler, dialog og bookinger samlet ét sted."),
    ),
    el("div", { class: "hero-stats" }, stat("Ny", fresh), stat("Sendt tilbud", offered), stat("Booket", booked)),
  );
}

export async function renderTicketList(main, { page = 1, state = "" } = {}, session = null) {
  const query = new URLSearchParams({ page, page_size: PAGE_SIZE, ...(STATUS_FILTERS[state] ?? STATUS_FILTERS[""]).params });
  const [data, hero] = await Promise.all([
    api(`/api/member/tickets?${query}`),
    session ? memberHero(session) : Promise.resolve(""),
  ]);

  const selected = new Map(); // ticket-id → { color, reference, arrival }
  let calendar = null;

  const filter = el(
    "select",
    { "aria-label": "Filtrér efter status" },
    ...Object.entries(STATUS_FILTERS).map(([v, f]) => el("option", { value: v }, f.label)),
  );
  filter.value = state;
  filter.addEventListener("change", () => window.dispatchEvent(new CustomEvent("tickets:filter", { detail: filter.value })));

  function nextColor() {
    const used = new Set([...selected.values()].map((v) => v.color));
    return PICK_COLORS.find((c) => !used.has(c)) ?? PICK_COLORS[selected.size % PICK_COLORS.length];
  }

  function toggle(t, row, box, dot) {
    if (selected.has(t.id)) {
      selected.delete(t.id);
      row.classList.remove("selected");
      dot.style.removeProperty("background");
    } else {
      const color = nextColor();
      selected.set(t.id, { color, reference: t.reference });
      row.classList.add("selected");
      dot.style.background = color;
      calendar?.gotoDate(t.arrival);
    }
    box.checked = selected.has(t.id);
    calendar?.refetchEvents();
    hint.hidden = selected.size > 0;
  }

  const rows = data.items.map((t) => {
    const box = el("input", { type: "checkbox", "aria-label": `Vis ${t.reference} i kalenderen` });
    const dot = el("span", { class: "pick-dot", "aria-hidden": "true" });
    const row = el(
      "tr",
      { class: "pickable" },
      el("td", { class: "pick" }, box, dot),
      el("td", { class: "nowrap" }, el("a", { href: `#/tickets/${t.id}` }, t.reference)),
      el("td", {}, el("span", { class: "group-name" }, t.group_name), el("span", { class: "group-type" }, GROUP_TYPES[t.group_type])),
      el("td", { class: "num" }, t.people),
      el("td", { class: "nowrap" }, `${shortDate(t.arrival)} – ${shortDate(t.departure)}`),
      el("td", {}, statusBadge(t)),
    );
    box.addEventListener("change", () => toggle(t, row, box, dot));
    // Klik på rækken (men ikke på linket) vælger også ticketen.
    row.addEventListener("click", (event) => {
      if (event.target.closest("a, input")) return;
      toggle(t, row, box, dot);
    });
    return row;
  });

  const table = data.items.length
    ? el(
        "table",
        { class: "tickets" },
        el("thead", {}, el("tr", {},
          el("th", { class: "pick" }, el("span", { class: "visually-hidden" }, "Vis i kalender")),
          ...["Nr.", "Gruppe", "Pers.", "Ophold", "Status"].map((h) => el("th", {}, h)))),
        el("tbody", {}, ...rows),
      )
    : el("p", { class: "hint" }, "Ingen gruppeforespørgsler endnu.");

  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  const prev = el("button", { type: "button", class: "secondary" }, "Forrige");
  const next = el("button", { type: "button", class: "secondary" }, "Næste");
  prev.disabled = data.page <= 1;
  next.disabled = data.page >= pages;
  prev.addEventListener("click", () => window.dispatchEvent(new CustomEvent("tickets:page", { detail: { page: data.page - 1, state } })));
  next.addEventListener("click", () => window.dispatchEvent(new CustomEvent("tickets:page", { detail: { page: data.page + 1, state } })));

  const hint = el("p", { class: "hint" }, "Vælg en eller flere gruppeforespørgsler for at se deres perioder i kalenderen.");
  const calendarEl = el("div", { class: "calendar compact" });
  const legend = el("p", { class: "legend" },
    el("span", { class: "legend-item" }, el("span", { class: "swatch striped" }), "Valgt forespørgsel (lys = alternativ periode)"),
    el("span", { class: "legend-item" }, el("span", { class: "swatch", "data-source": "own_booking" }), "Egen booking"),
    el("span", { class: "legend-item" }, el("span", { class: "swatch", "data-source": "demo_calendar" }), "Fiktiv demodata"),
  );

  main.replaceChildren(
    hero,
    el("div", { class: "workspace" },
      el("section", { class: "card" },
        el("div", { class: "toolbar" }, el("h2", {}, "Gruppeforespørgsler"), el("label", { class: "inline" }, "Status ", filter)),
        table,
        el("div", { class: "pager" }, prev, el("span", {}, `Side ${data.page} af ${pages} · ${data.total} i alt`), next),
      ),
      el("section", { class: "card calendar-panel", "aria-label": "Kalender" },
        el("div", { class: "toolbar" }, el("h2", {}, "Kalender"), el("a", { href: "#/calendar" }, "Demokalender og kapacitet")),
        hint, legend, calendarEl,
      ),
    ),
  );

  // Kalenderen viser egne bookinger (og evt. fiktive demodata) samt perioderne for de valgte tickets.
  const { loadVendor, isoDate, COLORS } = await import("./calendar.js");
  await loadVendor();
  calendar = new window.FullCalendar.Calendar(calendarEl, {
    initialView: "dayGridMonth",
    locale: "da",
    height: "auto",
    headerToolbar: { start: "title", end: "today prev,next" },
    events: async (info, success, failure) => {
      const from = info.startStr ? info.startStr.slice(0, 10) : isoDate(info.start);
      const to = info.endStr ? info.endStr.slice(0, 10) : isoDate(info.end);
      try {
        const cal = await api(`/api/member/calendar?${new URLSearchParams({ from, to })}`);
        const events = [];
        for (const e of cal.events) {
          if (e.source === "requested_period" || e.source === "alternative_period") {
            const ticketId = e.id.slice(4); // "req-<id>" / "alt-<id>"
            const pick = selected.get(ticketId);
            if (!pick) continue;
            const alt = e.source === "alternative_period";
            events.push({
              id: e.id, title: e.title, start: e.arrival, end: e.departure, allDay: true,
              color: alt ? `${pick.color}80` : pick.color,
              contrastColor: !alt && LIGHT_TEXT.has(pick.color) ? "#ffffff" : "#323a38",
            });
          } else {
            const c = COLORS[e.source];
            events.push({ id: e.id, title: e.is_demo ? `DEMO: ${e.title}` : e.title, start: e.arrival, end: e.departure,
                          allDay: true, color: c.bg, contrastColor: c.text });
          }
        }
        success(events);
      } catch (err) {
        failure(err);
      }
    },
  });
  calendar.render();
  return () => calendar.destroy();
}

function field(label, value) {
  return [el("dt", {}, label), el("dd", {}, value ?? "–")];
}

export async function renderTicketDetail(main, ticketId, session = null) {
  const t = await api(`/api/member/tickets/${ticketId}`);
  const name = session ? await siteName(session.actor.member_site_id) : "Danhostel";
  const q = t.inquiry;
  const alt = q.alternative_arrival ? `${q.alternative_arrival} – ${q.alternative_departure}` : "Ikke angivet";

  const details = el(
    "dl",
    { class: "fields" },
    ...field("Gruppetype", GROUP_TYPES[q.group_type]),
    ...field("Gruppenavn", q.group_name),
    ...field("Adresse", `${q.address}, ${q.postal_code} ${q.city}, ${q.country}`),
    ...field("Telefon", q.phone),
    ...field("Gruppeleder", `${q.leader_name}, mobil ${q.leader_mobile}`),
    ...field("Kundens e-mail", q.leader_email),
    ...field("Personer i alt (inkl. ledere)", `${q.people} (mænd ${q.men}, kvinder ${q.women}, ledere ${q.group_leaders})`),
    ...field("Ønsket ophold", `${q.arrival} – ${q.departure}`),
    ...field("Alternativt ophold", alt),
    ...field("Forplejning", q.catering),
    ...field("EAN", q.ean),
    ...field("Bemærkninger", q.comments),
    ...field("Modtaget", new Date(q.received_at).toLocaleString("da-DK")),
  );

  const history = el("section", { class: "card", "aria-label": "Mailhistorik" });
  const outcome = renderOutcome(t);

  // Hurtige handlinger: skriv selv til kunden, eller send standardtilbuddet med ét klik.
  const actionStatus = el("p", { class: "action-status", role: "status" });
  const writeButton = el("button", { type: "button", class: "secondary" }, "Skriv til kunden");
  writeButton.addEventListener("click", () => {
    const compose = history.querySelector("form.compose");
    compose?.scrollIntoView({ behavior: "smooth", block: "start" });
    compose?.querySelector("[name=subject]")?.focus({ preventScroll: true });
  });
  const offerButton = el("button", { type: "button" }, "Send standardtilbud");
  offerButton.addEventListener("click", async () => {
    offerButton.disabled = true;
    actionStatus.className = "action-status";
    actionStatus.textContent = "Sender standardtilbud …";
    try {
      const sent = await sendStandardOffer(t, name);
      if (sent.status === "sent") {
        actionStatus.textContent = `Standardtilbuddet er sendt til ${t.inquiry.leader_email}.`;
        main.querySelector(".card .toolbar .badge")?.replaceWith(statusBadge({ ...t, offer_sent: true }));
      } else {
        actionStatus.classList.add("error");
        actionStatus.textContent = `Standardtilbuddet er gemt, men afsendelsen gik ikke igennem: ${MAIL_STATUS[sent.status]}. Se mailhistorikken.`;
      }
    } catch (err) {
      actionStatus.className = "action-status error";
      actionStatus.textContent = `Standardtilbuddet kunne ikke sendes: ${err.message}`;
    } finally {
      offerButton.disabled = false;
    }
  });
  main.replaceChildren(
    el("p", {}, el("a", { href: "#/tickets" }, "← Alle gruppeforespørgsler")),
    el(
      "section",
      { class: "card" },
      el(
        "div",
        { class: "toolbar" },
        el("h1", {}, `Gruppeforespørgsel ${t.reference}`),
        statusBadge(t),
      ),
      el("div", { class: "ticket-actions" }, offerButton, writeButton),
      actionStatus,
      el("p", { class: "hint" }, `Formularmail til jeres indbakke: ${MAIL_STATUS[t.source_mail_status]}`),
      el("p", {}, el("a", { href: `#/calendar?ticket=${t.id}` }, "Vis i kalender og vurdér kapacitet")),
      details,
    ),
    outcome,
    history,
  );
  // Returnerer en stop-funktion til den automatiske opdatering af historikken.
  return renderMessages(history, t);
}

// --- Udfald (US3): booking, datoændring, aflysning og afslutning uden booking -------------------

const CLOSE_REASONS = {
  no_booking: "Ingen booking",
  declined: "Vi har givet afslag",
  customer_withdrew: "Kunden har trukket forespørgslen tilbage",
};
const OUTCOME_ERRORS = {
  version_conflict: "Gruppeforespørgslen er ændret i mellemtiden. Siden er genindlæst – prøv igen.",
  booking_exists: "Forespørgslen er allerede booket hos et andet sted.",
  ticket_not_open: "Gruppeforespørgslen er ikke længere åben.",
  booking_cancelled: "Bookingen er aflyst og kan ikke ændres.",
  stay_requires_night: "Afrejse skal være efter ankomst.",
};

function reloadView() {
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}

function officialCheckbox() {
  return el(
    "label",
    { class: "check" },
    el("input", { type: "checkbox", name: "official", required: "" }),
    "Ændringen er allerede registreret i vores officielle bookingsystem",
  );
}

function actionForm(title, fields, buttonLabel, submit, buttonClass = "") {
  const error = el("p", { class: "error", role: "alert" });
  const form = el("form", { class: "outcome-form" }, el("h3", {}, title), ...fields, error,
    el("button", { type: "submit", class: buttonClass }, buttonLabel));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.textContent = "";
    const data = new FormData(form);
    try {
      await submit(data);
      reloadView();
    } catch (err) {
      error.textContent = OUTCOME_ERRORS[err.code] || err.message;
      if (err.code === "version_conflict") setTimeout(reloadView, 1500);
    }
  });
  return form;
}

const dateInput = (name, value) => el("input", { type: "date", name, value, required: "" });

function renderOutcome(t) {
  const q = t.inquiry;
  const section = el("section", { class: "card", "aria-label": "Udfald" }, el("h2", {}, "Udfald"));
  const b = t.booking;

  if (b) {
    section.append(
      el("dl", { class: "fields" },
        ...field("Booking", b.status === "confirmed" ? "Bekræftet" : "Aflyst"),
        ...field("Ophold", `${b.arrival} – ${b.departure}`),
        ...field("Bekræftelse til kunden", MAIL_STATUS[b.confirmation_mail_status]),
        ...(b.cancelled_at ? field("Aflyst", new Date(b.cancelled_at).toLocaleString("da-DK")) : []),
      ),
    );
    if (b.status === "confirmed") {
      section.append(
        el("div", { class: "outcome-grid" },
          actionForm("Ret datoer", [
            el("label", {}, "Ankomst", dateInput("arrival", b.arrival)),
            el("label", {}, "Afrejse", dateInput("departure", b.departure)),
            officialCheckbox(),
          ], "Gem nye datoer", (d) => api(`/api/member/bookings/${b.id}`, {
            method: "PATCH",
            body: { arrival: d.get("arrival"), departure: d.get("departure"), official_registration_confirmed: true, expected_version: t.version },
          }), "secondary"),
          actionForm("Aflys booking", [
            el("p", { class: "hint" }, "De andre steders forespørgsler genåbnes ikke, og forespørgslen tæller fortsat som booket."),
            officialCheckbox(),
          ], "Registrér aflysning", (d) => api(`/api/member/bookings/${b.id}/cancel`, {
            method: "POST", body: { official_registration_confirmed: true, expected_version: t.version },
          }), "danger"),
        ),
      );
    }
    return section;
  }

  if (t.state !== "open") {
    section.append(el("p", {}, TICKET_STATES[t.state] + "."));
    return section;
  }

  section.append(
    el("p", { class: "hint" },
      "Et tilbud eller kundens accept registrerer ikke en booking. Registrér først bookingen i jeres officielle bookingsystem. " +
      "Når I registrerer den her, får kunden en bekræftelse, og forespørgslen lukkes hos de andre steder, kunden har skrevet til."),
    el("div", { class: "outcome-grid" },
      actionForm("Registrér booking", [
        el("label", {}, "Ankomst", dateInput("arrival", q.arrival)),
        el("label", {}, "Afrejse", dateInput("departure", q.departure)),
        officialCheckbox(),
      ], "Registrér booking", (d) => api(`/api/member/tickets/${t.id}/booking`, {
        method: "PUT",
        body: { arrival: d.get("arrival"), departure: d.get("departure"), official_registration_confirmed: true, expected_version: t.version },
      })),
      actionForm("Afslut uden booking", [
        el("label", {}, "Årsag", el("select", { name: "reason" },
          ...Object.entries(CLOSE_REASONS).map(([v, label]) => el("option", { value: v }, label)))),
      ], "Afslut uden booking", (d) => api(`/api/member/tickets/${t.id}/close`, {
        method: "POST", body: { reason: d.get("reason"), expected_version: t.version },
      }), "secondary"),
    ),
  );
  return section;
}
