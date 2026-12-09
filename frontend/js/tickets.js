// Medlemmets ticketliste og ticketdetalje. Backend afgør, hvilke tickets medlemmet må se.
import { api, el } from "./api.js";
import { renderMessages } from "./messages.js";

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

export async function renderTicketList(main, { page = 1, state = "" } = {}) {
  const query = new URLSearchParams({ page, page_size: PAGE_SIZE });
  if (state) query.set("state", state);
  const data = await api(`/api/member/tickets?${query}`);

  const filter = el(
    "select",
    { "aria-label": "Filtrér efter status" },
    el("option", { value: "" }, "Alle"),
    ...Object.entries(TICKET_STATES).map(([v, label]) => el("option", { value: v }, label)),
  );
  filter.value = state;
  filter.addEventListener("change", () => renderTicketList(main, { page: 1, state: filter.value }));

  const rows = data.items.map((t) =>
    el(
      "tr",
      {},
      el("td", {}, el("a", { href: `#/tickets/${t.id}` }, t.reference)),
      el("td", {}, GROUP_TYPES[t.group_type]),
      el("td", {}, t.group_name),
      el("td", { class: "num" }, t.people),
      el("td", {}, `${t.arrival} – ${t.departure}`),
      el("td", {}, el("span", { class: `badge state-${t.state}` }, TICKET_STATES[t.state])),
      el("td", {}, new Date(t.received_at).toLocaleString("da-DK")),
    ),
  );
  const table = data.items.length
    ? el(
        "table",
        { class: "tickets" },
        el(
          "thead",
          {},
          el("tr", {}, ...["Ticket", "Type", "Gruppe", "Personer", "Ophold", "Status", "Modtaget"].map((h) => el("th", {}, h))),
        ),
        el("tbody", {}, ...rows),
      )
    : el("p", { class: "hint" }, "Ingen tickets endnu.");

  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  const prev = el("button", { type: "button", class: "secondary" }, "Forrige");
  const next = el("button", { type: "button", class: "secondary" }, "Næste");
  prev.disabled = data.page <= 1;
  next.disabled = data.page >= pages;
  prev.addEventListener("click", () => renderTicketList(main, { page: data.page - 1, state }));
  next.addEventListener("click", () => renderTicketList(main, { page: data.page + 1, state }));

  main.replaceChildren(
    el(
      "section",
      { class: "card" },
      el("div", { class: "toolbar" }, el("h1", {}, "Mine tickets"), el("label", { class: "inline" }, "Status ", filter)),
      table,
      el("div", { class: "pager" }, prev, el("span", {}, `Side ${data.page} af ${pages} · ${data.total} i alt`), next),
    ),
  );
}

function field(label, value) {
  return [el("dt", {}, label), el("dd", {}, value ?? "–")];
}

export async function renderTicketDetail(main, ticketId) {
  const t = await api(`/api/member/tickets/${ticketId}`);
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
  main.replaceChildren(
    el("p", {}, el("a", { href: "#/tickets" }, "← Alle tickets")),
    el(
      "section",
      { class: "card" },
      el(
        "div",
        { class: "toolbar" },
        el("h1", {}, `Ticket ${t.reference}`),
        el("span", { class: `badge state-${t.state}` }, TICKET_STATES[t.state]),
      ),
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
  version_conflict: "Ticketen er ændret i mellemtiden. Siden er genindlæst – prøv igen.",
  booking_exists: "Forespørgslen er allerede booket hos et andet sted eller på en anden ticket.",
  ticket_not_open: "Ticketen er ikke længere åben.",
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
            el("p", { class: "hint" }, "Søstertickets genåbnes ikke, og forespørgslen tæller fortsat som booket."),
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
      "Når I registrerer den her, får kunden en bekræftelse, og de andre steders tickets på forespørgslen lukkes."),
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
