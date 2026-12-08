// Indgang for interne brugere: login → visning efter rolle.
// Rollen kommer fra backend-sessionen; brugerfladen giver ikke adgang i sig selv.
import { el } from "./api.js";
import { currentSession, login, logout } from "./auth.js";

const main = document.querySelector("main");

function showLogin(message = "") {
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

function showHome(session) {
  const role = session.actor.role === "head_office" ? "Hovedkontoret" : "Medlemssted";
  const button = el("button", { type: "button", class: "secondary" }, "Log ud");
  button.addEventListener("click", async () => {
    await logout();
    showLogin();
  });
  main.replaceChildren(
    el(
      "section",
      { class: "card" },
      el("h1", {}, `Logget ind: ${role}`),
      el("p", {}, "Ticketoversigt, kalender og dashboard tilføjes i de næste faser."),
      button,
    ),
  );
}

const session = await currentSession();
session ? showHome(session) : showLogin();
