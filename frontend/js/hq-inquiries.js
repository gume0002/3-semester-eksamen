// Hovedkontorets overblik: forespørgsler, status pr. sted og bookingudfald på tværs.
// API'et leverer bevidst ingen gruppenavne, kontaktoplysninger, mails, tilbud eller kalender.
import { api, el } from "./api.js";
import { GROUP_TYPES, TICKET_STATES } from "./tickets.js";

const OUTCOME = {
  open: "Åben",
  converted: "Booket",
  closed_without_booking: "Afsluttet uden booking",
  unknown: "Ukendt udfald",
};
const CLOSE_REASON = {
  no_booking: "ingen booking",
  declined: "afslag",
  customer_withdrew: "kunden trak sig",
  booked_elsewhere: "booket andetsteds",
};
const PAGE_SIZE = 25;

let siteNames = null;
async function sites() {
  // Stednavne er offentlige (samme liste som kundeformularen).
  siteNames ??= Object.fromEntries((await api("/api/public/member-sites")).map((s) => [s.id, s.name]));
  return siteNames;
}

function ticketStatus(t, names) {
  const reason = t.close_reason ? ` (${CLOSE_REASON[t.close_reason]})` : "";
  return `${names[t.member_site_id] ?? "Ukendt sted"}: ${TICKET_STATES[t.state]}${reason}`;
}

function bookingText(b, names) {
  if (!b) return "–";
  const status = b.status === "confirmed" ? "Bekræftet" : "Aflyst";
  return `${status} hos ${names[b.member_site_id] ?? "ukendt sted"}, ${b.arrival} – ${b.departure}`;
}

export async function renderHqInquiries(main, filters = {}) {
  const names = await sites();
  const page = filters.page ?? 1;
  const query = new URLSearchParams({ page, page_size: PAGE_SIZE });
  for (const key of ["group_type", "received_from", "received_to"]) if (filters[key]) query.set(key, filters[key]);
  const data = await api(`/api/hq/inquiries?${query}`);

  const type = el("select", { name: "group_type" }, el("option", { value: "" }, "Alle typer"),
    ...Object.entries(GROUP_TYPES).map(([v, label]) => el("option", { value: v }, label)));
  type.value = filters.group_type ?? "";
  const from = el("input", { type: "date", name: "received_from", value: filters.received_from ?? "" });
  const to = el("input", { type: "date", name: "received_to", value: filters.received_to ?? "" });
  const filterForm = el("form", { class: "filters" },
    el("label", {}, "Gruppetype", type),
    el("label", {}, "Modtaget fra", from),
    el("label", {}, "Modtaget til (ikke inkl.)", to),
    el("button", { type: "submit", class: "secondary" }, "Filtrér"));
  const error = el("p", { class: "error", role: "alert" });
  filterForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await renderHqInquiries(main, { group_type: type.value, received_from: from.value, received_to: to.value });
    } catch (err) {
      error.textContent = err.message;
    }
  });

  const rows = data.items.map((q) =>
    el("tr", {},
      el("td", {}, el("a", { href: `#/hq/inquiries/${q.id}` }, new Date(q.received_at).toLocaleString("da-DK"))),
      el("td", {}, GROUP_TYPES[q.group_type]),
      el("td", { class: "num" }, q.people),
      el("td", {}, `${q.arrival} – ${q.departure}`),
      el("td", {}, OUTCOME[q.outcome]),
      el("td", {}, el("ul", { class: "plain" }, ...q.tickets.map((t) => el("li", {}, ticketStatus(t, names))))),
      el("td", {}, bookingText(q.booking, names)),
    ));
  const pages = Math.max(1, Math.ceil(data.total / data.page_size));
  const prev = el("button", { type: "button", class: "secondary" }, "Forrige");
  const next = el("button", { type: "button", class: "secondary" }, "Næste");
  prev.disabled = data.page <= 1;
  next.disabled = data.page >= pages;
  prev.addEventListener("click", () => renderHqInquiries(main, { ...filters, page: data.page - 1 }));
  next.addEventListener("click", () => renderHqInquiries(main, { ...filters, page: data.page + 1 }));

  main.replaceChildren(el("section", { class: "card" },
    el("h1", {}, "Forespørgsler på tværs af medlemssteder"),
    el("p", { class: "hint" }, "Status og bookingudfald. Tilbud, maildialog og medlemmernes kalendere er kun synlige for det enkelte sted."),
    filterForm, error,
    data.items.length
      ? el("table", { class: "tickets" },
          el("thead", {}, el("tr", {}, ...["Modtaget", "Type", "Personer", "Ønsket ophold", "Udfald", "Status pr. sted", "Booking"].map((h) => el("th", {}, h)))),
          el("tbody", {}, ...rows))
      : el("p", { class: "hint" }, "Ingen forespørgsler matcher filteret."),
    el("div", { class: "pager" }, prev, el("span", {}, `Side ${data.page} af ${pages} · ${data.total} i alt`), next),
  ));
}

export async function renderHqInquiry(main, inquiryId) {
  const names = await sites();
  const q = await api(`/api/hq/inquiries/${inquiryId}`);
  const field = (label, value) => [el("dt", {}, label), el("dd", {}, value)];
  main.replaceChildren(
    el("p", {}, el("a", { href: "#/hq" }, "← Alle forespørgsler")),
    el("section", { class: "card" },
      el("h1", {}, "Forespørgsel"),
      el("dl", { class: "fields" },
        ...field("Modtaget", new Date(q.received_at).toLocaleString("da-DK")),
        ...field("Gruppetype", GROUP_TYPES[q.group_type]),
        ...field("Personer", q.people),
        ...field("Ønsket ophold", `${q.arrival} – ${q.departure}`),
        ...field("Udfald", OUTCOME[q.outcome]),
        ...field("Booking", bookingText(q.booking, names)),
      ),
      el("h2", {}, "Status pr. medlemssted"),
      el("ul", { class: "plain" }, ...q.tickets.map((t) => el("li", {}, ticketStatus(t, names)))),
    ),
  );
}
