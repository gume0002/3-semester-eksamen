// Mailhistorik, kladder og afsendelse på én ticket.
// Al tekst indsættes som tekst (textContent) – mailindhold fortolkes aldrig som HTML.
import { api, el } from "./api.js";
import { MAIL_STATUS } from "./tickets.js";

const POLL_MS = 2000; // planen: åben historik genhentes hvert andet sekund
const MEMBER_KINDS = ["offer", "rejection", "dialogue"];
const KIND = {
  form_notification: "Formularmail",
  offer: "Tilbud",
  rejection: "Afslag",
  dialogue: "Dialog",
  booking_confirmation: "Bookingbekræftelse",
};
const ERROR_TEXT = {
  message_sending: "Beskeden er allerede ved at blive sendt.",
  message_unknown: "Afsendelsen er uafklaret og kan ikke sendes igen automatisk. Undersøg testpostkassen.",
  message_sent: "Beskeden er allerede sendt.",
  message_not_editable: "Beskeden kan ikke længere redigeres.",
  stale_booking: "Bekræftelsen vedrører en ændret eller aflyst booking og kan ikke sendes.",
};

export function renderMessages(container, ticket) {
  const list = el("div", { class: "messages", "aria-live": "polite" });
  const status = el("p", { class: "error", role: "alert" });
  let editingId = null;
  let stopped = false;
  let timer = null;

  const kind = el(
    "select",
    { name: "kind" },
    ...MEMBER_KINDS.map((k) => el("option", { value: k }, KIND[k])),
  );
  const subject = el("input", { name: "subject", maxlength: "200", required: "" });
  const body = el("textarea", { name: "text_body", rows: "8", maxlength: "32000", required: "" });
  const formTitle = el("h2", {}, "Skriv til kunden");
  const cancelEdit = el("button", { type: "button", class: "secondary", hidden: "" }, "Annullér redigering");
  const saveButton = el("button", { type: "submit", value: "save", class: "secondary" }, "Gem kladde");
  const sendButton = el("button", { type: "submit", value: "send" }, "Gem og send");
  const form = el(
    "form",
    { class: "compose" },
    formTitle,
    el("p", { class: "hint" }, `Sendes fra jeres postkasse til kundens e-mail (${ticket.inquiry.leader_email}). Forespørgslens nummer tilføjes emnet.`),
    el("label", {}, "Type", kind),
    el("label", {}, "Emne", subject),
    el("label", {}, "Tekst", body),
    status,
    el("div", { class: "actions" }, saveButton, sendButton, cancelEdit),
  );

  function resetForm() {
    editingId = null;
    form.reset();
    kind.disabled = false;
    formTitle.textContent = "Skriv til kunden";
    cancelEdit.hidden = true;
  }
  cancelEdit.addEventListener("click", resetForm);

  function startEdit(m) {
    editingId = m.id;
    kind.value = m.kind;
    kind.disabled = true;
    subject.value = m.subject;
    body.value = m.text_body;
    formTitle.textContent = `Ret ${KIND[m.kind].toLowerCase()}`;
    cancelEdit.hidden = false;
    subject.focus();
  }

  function explain(err) {
    status.textContent = ERROR_TEXT[err.code] || err.message;
  }

  async function send(messageId) {
    status.textContent = "";
    try {
      const m = await api(`/api/member/tickets/${ticket.id}/messages/${messageId}/send`, { method: "POST" });
      if (m.status !== "sent") status.textContent = `Status: ${MAIL_STATUS[m.status]}`;
    } catch (err) {
      explain(err);
    }
    await refresh();
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    status.textContent = "";
    const andSend = event.submitter?.value === "send";
    saveButton.disabled = sendButton.disabled = true;
    try {
      const payload = { subject: subject.value, text_body: body.value };
      const m = editingId
        ? await api(`/api/member/tickets/${ticket.id}/messages/${editingId}`, { method: "PATCH", body: payload })
        : await api(`/api/member/tickets/${ticket.id}/messages`, { method: "POST", body: { kind: kind.value, ...payload } });
      resetForm();
      if (andSend) await send(m.id);
      else await refresh();
    } catch (err) {
      explain(err); // teksten bliver stående i formularen
    } finally {
      saveButton.disabled = sendButton.disabled = false;
    }
  });

  function messageCard(m) {
    const outgoing = m.direction === "outgoing";
    const actions = [];
    const editable = outgoing && MEMBER_KINDS.includes(m.kind) && ["draft", "failed"].includes(m.status);
    if (editable) actions.push(el("button", { type: "button", class: "secondary", onclick: () => startEdit(m) }, "Ret"));
    const stale = m.error_code === "stale_booking";
    if (outgoing && !stale && (m.status === "draft" || m.status === "failed")) {
      const label = m.status === "failed" ? "Prøv at sende igen" : "Send";
      actions.push(el("button", { type: "button", onclick: () => send(m.id) }, label));
    }
    return el(
      "article",
      { class: `message ${outgoing ? "out" : "in"} status-${m.status}` },
      el(
        "header",
        {},
        el("strong", {}, outgoing ? `${KIND[m.kind]} → ${m.to_address}` : `Svar fra ${m.from_address}`),
        el("span", { class: "badge" }, MAIL_STATUS[m.status]),
        el("time", {}, new Date(m.created_at).toLocaleString("da-DK")),
      ),
      el("p", { class: "subject" }, m.subject),
      el("pre", { class: "body" }, m.text_body),
      m.error_code ? el("p", { class: "error" }, `Fejlkode: ${m.error_code}`) : "",
      stale
        ? el("p", { class: "hint" }, "Bookingen er ændret eller aflyst, før bekræftelsen blev sendt. Skriv i stedet en ny besked med de korrekte oplysninger.")
        : "",
      m.status === "unknown"
        ? el("p", { class: "hint" }, "Det kan ikke afgøres, om mailen nåede frem. Den sendes ikke igen automatisk.")
        : "",
      actions.length ? el("div", { class: "actions" }, ...actions) : "",
    );
  }

  async function refresh() {
    const data = await api(`/api/member/tickets/${ticket.id}/messages?page_size=100`);
    list.replaceChildren(...(data.items.length ? data.items.map(messageCard) : [el("p", { class: "hint" }, "Ingen mails endnu.")]));
  }

  // Genhent uden overlappende kald: næste hentning planlægges først, når den forrige er færdig.
  async function loop() {
    if (stopped) return;
    try {
      await refresh();
    } catch {
      /* midlertidig fejl: prøv igen ved næste interval */
    }
    if (!stopped) timer = setTimeout(loop, POLL_MS);
  }

  container.replaceChildren(el("h2", {}, "Mailhistorik"), list, form);
  loop();
  return () => {
    stopped = true;
    clearTimeout(timer);
  };
}
