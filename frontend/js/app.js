// Indgang for interne brugere: login → visning efter rolle.
// Rollen kommer fra backend-sessionen; brugerfladen giver ikke adgang i sig selv.
import { el } from "./api.js";
import { currentSession, login, logout } from "./auth.js";
import { renderCalendar } from "./calendar.js";
import { renderHqDashboard } from "./hq-dashboard.js";
import { renderHqInquiries, renderHqInquiry } from "./hq-inquiries.js";
import { renderTicketDetail, renderTicketList } from "./tickets.js";

const main = document.querySelector("main");

function showLogin(message = "") {
  document.querySelector(".usernav")?.remove();
  const error = el("p", { class: "error", role: "alert" }, message);
  const form = el(
    "form",
    { "aria-label": "Login" },
    el("h1", {}, "Log ind"),
    el("p", { class: "hint" }, "For medlemssteder og hovedkontoret."),
    el("label", {}, "Login", el("input", { name: "login", type: "text", autocomplete: "username", required: "" })),
    el("label", {}, "Adgangskode", el("input", { name: "password", type: "password", autocomplete: "current-password", required: "" })),
    error,
    el("button", { type: "submit" }, "Log ind"),
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = new FormData(form);
    try {
      const session = await login(data.get("login"), data.get("password"));
      showHome(session);
    } catch (err) {
      error.textContent = err.status === 401 ? "Forkert login eller adgangskode" : err.message;
    }
  });
  // Svalesort brandpanel med hvidt primærlogo (designguiden: lyst logo på mørk baggrund).
  const brand = el(
    "div",
    { class: "login-brand" },
    el("img", { src: "assets/brand/logo-primaer-hvid.svg", alt: "Danhostel", width: "200", height: "75" }),
    el("div", {},
      el("h2", {}, "Gruppeforespørgsler"),
      el("p", {}, "Ét sted til forespørgsler, dialog med gæsterne og bookinger – for værterne og hovedkontoret sammen."),
    ),
  );
  main.replaceChildren(el("div", { class: "login-layout" }, brand, form));
}

let stopView = null; // stopper automatisk opdatering/kalender, når man skifter visning
let currentSessionInfo = null;

function topbarUser(session) {
  const role = session.actor.role === "head_office" ? "Hovedkontoret" : "Medlemssted";
  const button = el("button", { type: "button", class: "secondary" }, "Log ud");
  button.addEventListener("click", async () => {
    await logout();
    currentSessionInfo = null;
    stopView?.();
    location.hash = "";
    showLogin();
  });
  const nav = session.actor.role === "member"
    ? [el("a", { href: "#/tickets" }, "Gruppeforespørgsler"), el("a", { href: "#/calendar" }, "Kalender")]
    : [el("a", { href: "#/hq" }, "Forespørgsler"), el("a", { href: "#/hq/dashboard" }, "Dashboard")];
  // Markér den aktive side i menuen.
  const fallback = session.actor.role === "member" ? "#/tickets" : "#/hq";
  const current = ["", "#", "#/"].includes(location.hash) ? fallback : location.hash;
  for (const link of nav) {
    const href = link.getAttribute("href");
    const active = href === "#/hq" ? current === "#/hq" || current.startsWith("#/hq/inquiries") : current.startsWith(href);
    if (active) link.setAttribute("aria-current", "page");
  }
  return el("nav", { class: "usernav" }, ...nav, el("span", {}, role), button);
}

async function route() {
  stopView?.();
  stopView = null;
  const session = currentSessionInfo;
  if (!session) return;
  document.querySelector(".usernav")?.remove();
  document.querySelector(".topbar").append(topbarUser(session));

  const [path, query = ""] = location.hash.replace(/^#/, "").split("?");
  const parts = path.split("/").filter(Boolean);
  try {
    // Hovedkontoret har kun sit eget overblik; medlemmets skærme findes ikke for HQ (og API'et afviser dem).
    if (session.actor.role === "head_office") {
      if (parts[0] === "hq" && parts[1] === "dashboard") stopView = renderHqDashboard(main);
      else if (parts[0] === "hq" && parts[1] === "inquiries" && parts[2]) await renderHqInquiry(main, parts[2]);
      else await renderHqInquiries(main);
      return;
    }
    if (parts[0] === "tickets" && parts[1]) stopView = await renderTicketDetail(main, parts[1], session);
    else if (parts[0] === "calendar") stopView = await renderCalendar(main, new URLSearchParams(query).get("ticket"));
    else stopView = await renderTicketList(main, {}, session);
  } catch (err) {
    if (err.status === 401) {
      currentSessionInfo = null;
      showLogin("Din session er udløbet. Log ind igen.");
      return;
    }
    main.replaceChildren(el("section", { class: "card" }, el("p", { class: "error" },
      err.status === 404 ? (session.actor.role === "head_office" ? "Forespørgslen findes ikke." : "Gruppeforespørgslen findes ikke.") : `Fejl: ${err.message}`),
      el("a", { href: session.actor.role === "head_office" ? "#/hq" : "#/tickets" }, "Til oversigten")));
  }
}

function showHome(session) {
  currentSessionInfo = session;
  route();
}

window.addEventListener("hashchange", route);

// Filter og sidebladring i ticketoversigten genindlæser listen (og stopper den gamle kalender).
async function showTicketList(options) {
  if (!currentSessionInfo) return;
  stopView?.();
  stopView = await renderTicketList(main, options, currentSessionInfo);
}
window.addEventListener("tickets:filter", (event) => showTicketList({ page: 1, state: event.detail }));
window.addEventListener("tickets:page", (event) => showTicketList(event.detail));

const session = await currentSession();
session ? showHome(session) : showLogin();
