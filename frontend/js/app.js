// Indgang for interne brugere: login → visning efter rolle.
// Rollen kommer fra backend-sessionen; brugerfladen giver ikke adgang i sig selv.
import { el } from "./api.js";
import { currentSession, login, logout } from "./auth.js";
import { renderCalendar } from "./calendar.js";
import { renderTicketDetail, renderTicketList } from "./tickets.js";

const main = document.querySelector("main");

function showLogin(message = "") {
  document.querySelector(".usernav")?.remove();
  const error = el("p", { class: "error", role: "alert" }, message);
  const form = el(
    "form",
    { class: "card narrow", "aria-label": "Login" },
    el("h1", {}, "Log ind"),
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
  main.replaceChildren(form);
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
    ? [el("a", { href: "#/tickets" }, "Tickets"), el("a", { href: "#/calendar" }, "Kalender")]
    : [];
  return el("nav", { class: "usernav" }, ...nav, el("span", {}, role), button);
}

async function route() {
  stopView?.();
  stopView = null;
  const session = currentSessionInfo;
  if (!session) return;
  document.querySelector(".usernav")?.remove();
  document.querySelector(".topbar").append(topbarUser(session));

  if (session.actor.role !== "member") {
    main.replaceChildren(
      el("section", { class: "card" }, el("h1", {}, "Logget ind: Hovedkontoret"),
        el("p", {}, "Hovedkontorets overblik og dashboard tilføjes i de næste faser.")),
    );
    return;
  }
  const [path, query = ""] = location.hash.replace(/^#/, "").split("?");
  const parts = path.split("/").filter(Boolean);
  try {
    if (parts[0] === "tickets" && parts[1]) stopView = await renderTicketDetail(main, parts[1]);
    else if (parts[0] === "calendar") stopView = await renderCalendar(main, new URLSearchParams(query).get("ticket"));
    else await renderTicketList(main);
  } catch (err) {
    if (err.status === 401) {
      currentSessionInfo = null;
      showLogin("Din session er udløbet. Log ind igen.");
      return;
    }
    main.replaceChildren(el("section", { class: "card" }, el("p", { class: "error" },
      err.status === 404 ? "Ticketen findes ikke." : `Fejl: ${err.message}`), el("a", { href: "#/tickets" }, "Til tickets")));
  }
}

function showHome(session) {
  currentSessionInfo = session;
  route();
}

window.addEventListener("hashchange", route);

const session = await currentSession();
session ? showHome(session) : showLogin();
