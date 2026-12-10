// Kundeformular (ingen kundekonto). Kontrollen her hjælper kunden;
// backend validerer altid alle regler igen.
import { api, el } from "./api.js";

const MAX_SITES = 3;
const form = document.getElementById("inquiry-form");
const siteList = document.getElementById("site-list");
const siteCount = document.getElementById("site-count");
const filter = document.getElementById("site-filter");
const errorBox = document.getElementById("form-error");
const receipt = document.getElementById("receipt");

// UUID v4. crypto.randomUUID findes kun i sikre kontekster (HTTPS/localhost),
// så vi bygger den selv ud fra crypto.getRandomValues, der virker overalt.
function newUuid() {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

// Ny nøgle pr. bevidst indsendelse. Et teknisk gensend (fx dobbeltklik) genbruger nøglen.
let idempotencyKey = newUuid();

const ERROR_TEXT = {
  member_sites_count: "Vælg mellem 1 og 3 Danhostels.",
  member_sites_duplicate: "Det samme sted er valgt flere gange.",
  member_site_invalid: "Et af de valgte steder kan ikke vælges.",
  leaders_exceed_people: "Antal gruppeledere kan ikke være større end antal personer.",
  genders_exceed_people: "Mænd + kvinder kan ikke være flere end antal personer.",
  stay_requires_night: "Afrejse skal være mindst én dag efter ankomst.",
  alternative_dates_incomplete: "Angiv både alternativ ankomst og afrejse – eller ingen af dem.",
  alternative_stay_requires_night: "Alternativ afrejse skal være efter alternativ ankomst.",
  idempotency_key_reused: "Indsendelsen kunne ikke gentages. Genindlæs siden og prøv igen.",
  rate_limited: "For mange forsøg. Vent lidt og prøv igen.",
};

function selectedSites() {
  return [...siteList.querySelectorAll("input:checked")].map((i) => i.value);
}

function updateSiteState() {
  const count = selectedSites().length;
  siteCount.textContent = `${count} af ${MAX_SITES} valgt`;
  for (const box of siteList.querySelectorAll("input")) box.disabled = !box.checked && count >= MAX_SITES;
}

async function loadSites() {
  try {
    const sites = await api("/api/public/member-sites");
    siteList.replaceChildren(
      ...sites.map((s) =>
        el("label", { class: "site", "data-name": s.name.toLowerCase() }, el("input", { type: "checkbox", value: s.id }), ` ${s.name}`),
      ),
    );
  } catch {
    siteList.textContent = "Stederne kunne ikke hentes. Prøv at genindlæse siden.";
  }
}

function clientErrors(data) {
  const errors = [];
  if (!form.checkValidity()) errors.push("Udfyld alle obligatoriske felter (*) korrekt.");
  const sites = data.member_site_ids.length;
  if (sites < 1 || sites > MAX_SITES) errors.push(ERROR_TEXT.member_sites_count);
  if (data.group_leaders > data.people) errors.push(ERROR_TEXT.leaders_exceed_people);
  if (data.men + data.women > data.people) errors.push(ERROR_TEXT.genders_exceed_people);
  if (data.arrival && data.departure && data.departure <= data.arrival) errors.push(ERROR_TEXT.stay_requires_night);
  if (!!data.alternative_arrival !== !!data.alternative_departure) errors.push(ERROR_TEXT.alternative_dates_incomplete);
  return errors;
}

function collect() {
  const f = new FormData(form);
  const text = (name) => (f.get(name) || "").toString().trim();
  const data = {
    group_type: text("group_type"),
    group_name: text("group_name"),
    address: text("address"),
    postal_code: text("postal_code"),
    city: text("city"),
    country: text("country"),
    phone: text("phone"),
    leader_name: text("leader_name"),
    leader_mobile: text("leader_mobile"),
    leader_email: text("leader_email"),
    people: Number(f.get("people")),
    men: Number(f.get("men")),
    women: Number(f.get("women")),
    group_leaders: Number(f.get("group_leaders")),
    arrival: text("arrival"),
    departure: text("departure"),
    catering: text("catering"),
    member_site_ids: selectedSites(),
  };
  for (const optional of ["alternative_arrival", "alternative_departure", "ean", "comments"]) {
    if (text(optional)) data[optional] = text(optional);
  }
  return data;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = collect();
  const errors = clientErrors(data);
  errorBox.textContent = errors.join(" ");
  if (errors.length) return;

  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    const result = await api("/api/public/inquiries", {
      method: "POST",
      body: data,
      headers: { "Idempotency-Key": idempotencyKey },
    });
    form.hidden = true;
    receipt.hidden = false;
    document.getElementById("receipt-text").textContent =
      `Forespørgslen er sendt til ${result.ticket_count} ${result.ticket_count === 1 ? "sted" : "steder"}.`;
  } catch (err) {
    errorBox.textContent = ERROR_TEXT[err.code] || err.message || "Forespørgslen kunne ikke sendes.";
  } finally {
    button.disabled = false;
  }
});

document.getElementById("new-inquiry").addEventListener("click", () => {
  idempotencyKey = newUuid();
  form.reset();
  updateSiteState();
  errorBox.textContent = "";
  receipt.hidden = true;
  form.hidden = false;
});

siteList.addEventListener("change", updateSiteState);
filter.addEventListener("input", () => {
  const q = filter.value.trim().toLowerCase();
  for (const label of siteList.querySelectorAll(".site")) label.hidden = q && !label.dataset.name.includes(q);
});

loadSites();
