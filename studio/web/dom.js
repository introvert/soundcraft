// DOM helpers, the JSON API, toasts and the one modal dialog.

export const $ = (s, el = document) => el.querySelector(s);

// h("button", { class: "small", onclick }, "label", child…): attributes are set as
// attributes, children as text nodes, so program text never becomes markup.
export function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false)
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  return el;
}

export async function api(method, url, body) {
  const r = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.errors?.join("; ") || data.error || r.statusText), { data, status: r.status });
  return data;
}

export function toast(msg, kind = "ok") {
  const t = h("div", { class: `toast ${kind}` }, msg);
  ($("#toasts") || document.body).append(t);
  setTimeout(() => t.classList.add("gone"), 3200); setTimeout(() => t.remove(), 3800);
}

// Resolves true on OK, null on Cancel / Escape. Enter in a one-line field confirms.
export function dialog(title, body, okLabel = "OK") {
  const d = $("#dlg");
  if (d.open) return Promise.resolve(null);
  $("#dlgTitle").textContent = title; $("#dlgBody").replaceChildren(body); $("#dlgOk").textContent = okLabel;
  d.returnValue = "";                  // else Escape would report the previous dialog's answer
  d.showModal();
  return new Promise((res) => d.addEventListener("close", () => res(d.returnValue === "ok" ? true : null), { once: true }));
}

export function initDialog() {
  // The form's first button is Cancel, so the browser's implicit submit on Enter would cancel.
  $("#dlgForm").addEventListener("keydown", (e) => {
    const t = e.target;
    if (e.key === "Enter" && t.tagName === "INPUT" && !["checkbox", "radio", "button"].includes(t.type)) {
      e.preventDefault(); $("#dlg").close("ok");
    }
  });
}
