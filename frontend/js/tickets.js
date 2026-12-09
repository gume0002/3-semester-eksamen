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
      el("td", {}, TICKET_STATES[t.state]),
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
  main.replaceChildren(
    el("p", {}, el("a", { href: "#/tickets" }, "← Alle tickets")),
    el(
      "section",
      { class: "card" },
      el(
        "div",
        { class: "toolbar" },
        el("h1", {}, `Ticket ${t.reference}`),
        el("span", { class: "badge" }, TICKET_STATES[t.state]),
      ),
      el("p", { class: "hint" }, `Formularmail til jeres indbakke: ${MAIL_STATUS[t.source_mail_status]}`),
      el("p", {}, el("a", { href: `#/calendar?ticket=${t.id}` }, "Vis i kalender og vurdér kapacitet")),
      details,
    ),
    history,
  );
  // Returnerer en stop-funktion til den automatiske opdatering af historikken.
  return renderMessages(history, t);
}
