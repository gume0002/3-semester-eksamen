// API-klient: al kommunikation med backend går gennem REST-API'et.
// CSRF-token hentes fra login/session og sendes på tilstandsændrende kald.

let csrfToken = null;

export class ApiError extends Error {
  constructor(status, body) {
    super(body?.message || `Fejl ${status}`);
    this.status = status;
    this.code = body?.code;
    this.requestId = body?.request_id;
  }
}

export async function api(path, { method = "GET", body, headers = {} } = {}) {
  const opts = { method, headers: { Accept: "application/json", ...headers }, credentials: "same-origin" };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  if (method !== "GET" && csrfToken) opts.headers["X-CSRF-Token"] = csrfToken;
  const res = await fetch(path, opts);
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

export function setCsrfToken(token) {
  csrfToken = token;
}

// Sætter tekst sikkert (ingen HTML-fortolkning af data fra serveren).
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children) node.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return node;
}
