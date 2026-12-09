// Standardtilbud: en fast tilbudstekst, der udfyldes med ticketens oplysninger og sendes med ét klik.
//
// Prissætning er uden for projektets scope (capability map) og spec'en har ingen tilbudsprismotor.
// Priserne nedenfor er derfor faste, tydeligt markerede EKSEMPELPRISER i teksten – de beregnes ikke.
// Tilbuddet er almindeligt mailindhold af typen »offer« og sendes via de eksisterende endpoints.
import { api } from "./api.js";

const EXAMPLE_PRICES = [
  "Overnatning i flersengsværelser inkl. sengelinned: 325 kr. pr. person pr. nat",
  "Helpension (morgenmad, frokost og aftensmad): 295 kr. pr. person pr. døgn",
  "Gruppeledere i eget værelse: 450 kr. pr. person pr. nat",
];

const danishDate = (iso) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString("da-DK", { day: "numeric", month: "long", year: "numeric" });

function nights(arrival, departure) {
  const ms = new Date(`${departure}T12:00:00`) - new Date(`${arrival}T12:00:00`);
  return Math.round(ms / 86_400_000);
}

export function standardOffer(ticket, siteName) {
  const q = ticket.inquiry;
  const n = nights(q.arrival, q.departure);
  const subject = `Tilbud på jeres ophold – ${q.group_name}`;
  const body = [
    `Kære ${q.leader_name}`,
    "",
    `Tak for jeres forespørgsel. Vi vil rigtig gerne byde ${q.group_name} velkommen hos ${siteName}.`,
    "",
    "Jeres ophold",
    `• Ankomst: ${danishDate(q.arrival)}`,
    `• Afrejse: ${danishDate(q.departure)} (${n} ${n === 1 ? "nat" : "nætter"})`,
    `• ${q.people} personer, heraf ${q.group_leaders} gruppeledere`,
    `• Forplejning: ${q.catering}`,
    "",
    "Standardtilbud (eksempelpriser)",
    ...EXAMPLE_PRICES.map((line) => `• ${line}`),
    "",
    "Priserne er vejledende eksempler. Den endelige pris afhænger af sæson, værelsesfordeling og forplejning,",
    "og vi sender gerne en præcis pris, når I har set tilbuddet igennem.",
    "",
    "Svar blot på denne mail, hvis I vil gå videre med opholdet, eller hvis I har spørgsmål.",
    "Vi glæder os til at høre fra jer.",
    "",
    "Venlig hilsen",
    siteName,
  ].join("\n");
  return { subject, body };
}

// Gem tilbuddet (teksten gemmes altid før afsendelse) og send det med det samme.
export async function sendStandardOffer(ticket, siteName) {
  const { subject, body } = standardOffer(ticket, siteName);
  const draft = await api(`/api/member/tickets/${ticket.id}/messages`, {
    method: "POST",
    body: { kind: "offer", subject, text_body: body },
  });
  return api(`/api/member/tickets/${ticket.id}/messages/${draft.id}/send`, { method: "POST" });
}
