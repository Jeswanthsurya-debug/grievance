import {L, DIST, LANGS, SAMPLES, VOICE} from "/static/i18n.js";

const $ = (s) => document.querySelector(s);
const TABS = ["home", "demo", "causes", "map", "actions", "alerts", "metrics", "gov"];
const BAR = TABS.slice(0, 5);
const ICONS = {
  demo: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM10 8l6 4-6 4z",
  home: "M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
  causes: "M21 21l-4.3-4.3M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14z",
  map: "M12 21s7-6.2 7-11a7 7 0 1 0-14 0c0 4.8 7 11 7 11zM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  alerts: "M6 9a6 6 0 1 1 12 0c0 6 2 7 2 7H4s2-1 2-7zM10 20a2 2 0 0 0 4 0",
  actions: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM8 12l3 3 5-6",
};
const DEPT = {"PHED": "d_phed", "Energy": "d_energy", "Food & Civil Supplies": "d_food", "Municipal": "d_muni", "Health": "d_health", "Education": "d_edu", "Other": "d_other"};
const COLORS = ["pink", "orange", "green", "blue", "purple"];
const SIZES = [112.5, 125, 140, 160];
const NS = "http://www.w3.org/2000/svg";
const store = (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage unavailable */ } };
const load = (k) => { try { return localStorage.getItem(k); } catch { return null; } };

let lang = load("lang") in L ? load("lang") : (navigator.language || "en").slice(0, 2);
if (!(lang in L)) lang = "en";
let tab = "home";
let size = Number(load("size")) || 0;

const t = (k, v = {}) => Object.entries(v).reduce((s, [a, b]) => s.replace(`{${a}}`, b), L[lang][k] ?? L.en[k] ?? k);
const pct = (v) => (v == null ? "-" : Math.round(v * 100) + "%");
const dist = (d) => (DIST[lang] && DIST[lang][d]) || d;
const live = (m) => ($("#live").textContent = m);
const cause = (k) => t("cause_" + (k || "review"));

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v === true) el.setAttribute(k, "");
    else if (v !== false && v != null) el.setAttribute(k, v);
  }
  el.append(...kids.flat().filter((k) => k != null));
  return el;
}
function svg(tag, attrs = {}, ...kids) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  el.append(...kids);
  return el;
}
async function api(path, body) {
  const res = await fetch(path, body ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {});
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}
const card = (...kids) => h("section", {class: "card"}, ...kids);
const ct = (color, text) => h("div", {class: `ct ${color}`}, h("span", {class: "dot", "aria-hidden": "true"}), text);
const line = (a, b) => h("div", {class: "line"}, h("span", {}, a), h("span", {}, b));
const stat = (color, label, val) => card(ct(color, label), h("div", {class: "big"}, String(val)));
const table = (caption, heads, rows) => card(h("table", {}, h("caption", {}, caption),
  h("thead", {}, h("tr", {}, heads.map((x) => h("th", {scope: "col"}, x)))),
  h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c) => h("td", {}, c)))))));
function ring(v, color) {
  const C = 314;
  return h("div", {class: "ringbox"},
    svg("svg", {viewBox: "0 0 120 120", class: "ring", role: "img", "aria-label": pct(v)},
      svg("circle", {cx: 60, cy: 60, r: 50, fill: "none", "stroke-width": 14, class: "ring-bg"}),
      svg("circle", {cx: 60, cy: 60, r: 50, fill: "none", "stroke-width": 14, "stroke-linecap": "round", class: `ring-fg ${color}`,
        "stroke-dasharray": C, "stroke-dashoffset": C * (1 - Math.min(1, v || 0)), transform: "rotate(-90 60 60)"})),
    h("div", {class: "ringnum", "aria-hidden": "true"}, pct(v)));
}
function speak(text) {
  if (!("speechSynthesis" in window)) return live("Read aloud is not supported in this browser.");
  const u = new SpeechSynthesisUtterance(text);
  u.lang = VOICE[lang];
  speechSynthesis.cancel();
  speechSynthesis.speak(u);
}
async function vote(id, verdict) { await api("/api/feedback", {cluster_id: id, verdict}); live(t("done_accept")); }
async function plan(id, key) {
  await api("/api/interventions", {cluster_id: id, action: key, status: "planned", effective_week: 5});
  live(t("done_plan"));
}

const views = {
  async home() {
    const o = await api("/api/overview");
    const box = h("textarea", {id: "txt", maxlength: "1000", "aria-label": t("own_h"), "aria-describedby": "hint"});
    const out = h("div", {"aria-live": "polite"});
    const consent = h("input", {type: "checkbox", id: "consent"});
    const check = async (text) => {
      try {
        const r = await api("/api/analyze", {text});
        const c = r.cause;
        const spoken = c ? `${cause(c)}. ${t("fix_" + c)}` : t("r_none");
        out.replaceChildren(card(
          ct("green", t("r_cause")), h("h3", {}, c ? cause(c) : t("r_none")),
          line(t("r_clean"), r.redacted), line(t("r_dept"), t(DEPT[r.department] || "d_other")), line(t("r_dup"), r.near_duplicates),
          c ? line(t("c_fix"), t("fix_" + c)) : null,
          h("p", {class: "muted"}, t("r_shadow")),
          h("div", {class: "row"},
            h("button", {type: "button", class: "chip", onclick: () => speak(spoken)}, t("read")),
            r.cluster ? h("button", {type: "button", class: "chip", onclick: () => vote(r.cluster, "accept")}, t("accept")) : null,
            r.cluster ? h("button", {type: "button", class: "chip", onclick: () => vote(r.cluster, "reject")}, t("reject")) : null,
            r.cluster ? h("button", {type: "button", class: "primary", onclick: () => plan(r.cluster, c)}, t("plan")) : null)));
        live(spoken);
      } catch { out.replaceChildren(h("p", {class: "alert", role: "alert"}, t("err"))); }
    };
    const voice = () => {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!consent.checked || !SR) return live(!SR ? "Voice input is not supported in this browser." : t("consent"));
      const r = new SR();
      r.lang = VOICE[lang];
      r.onresult = (e) => { box.value += e.results[0][0].transcript; };
      r.start();
    };
    return [
      h("h2", {}, t("home_h")), h("p", {class: "muted"}, t("home_p")),
      card(ct("green", t("dm_h")), h("p", {}, t("dm_p")), h("button", {type: "button", class: "primary", onclick: () => show("demo")}, t("dm_run"))),
      card(ct("pink", t("k_repeat")), h("div", {class: "ringrow"}, ring(o.repeat_rate, "pink"), h("div", {}, h("div", {class: "big"}, pct(o.repeat_rate)), h("span", {class: "muted"}, `${o.tickets} · ${t("k_tickets")}`)))),
      h("div", {class: "grid"}, stat("orange", t("k_causes"), o.clusters), stat("purple", t("k_alerts"), o.alerts)),
      h("h2", {}, t("demo_h")),
      card(h("p", {class: "muted"}, t("demo_p")),
        h("div", {class: "row"}, LANGS.map(([code, name]) => h("button", {type: "button", class: "chip", lang: code, onclick: () => { box.value = SAMPLES[code]; check(SAMPLES[code]); }}, name))),
        h("h3", {}, t("own_h")), box, h("p", {id: "hint", class: "muted"}, t("privacy")),
        h("div", {class: "row"},
          h("button", {type: "button", class: "primary", onclick: () => check(box.value)}, t("analyse")),
          h("button", {type: "button", class: "chip", onclick: voice}, t("dictate")),
          h("label", {}, consent, t("consent")))),
      out,
      card(h("button", {type: "button", class: "link", onclick: () => show("alerts")}, h("span", {}, t("al_h")), h("span", {"aria-hidden": "true"}, "›")),
        h("button", {type: "button", class: "link", onclick: () => show("metrics")}, h("span", {}, t("m_h")), h("span", {"aria-hidden": "true"}, "›")),
        h("button", {type: "button", class: "link", onclick: () => show("gov")}, h("span", {}, t("g_h")), h("span", {"aria-hidden": "true"}, "›"))),
    ];
  },
  async demo() {
    const out = h("div", {"aria-live": "polite"});
    const pause = () => new Promise((r) => setTimeout(r, 450));
    const btn = h("button", {type: "button", class: "primary"}, t("dm_run"));
    const run = async () => {
      btn.disabled = true;
      out.replaceChildren();
      try {
        const rows = [];
        let last = null;
        for (const [code, name] of LANGS) {
          last = await api("/api/analyze", {text: SAMPLES[code]});
          rows.push([name, last.redacted, cause(last.cause)]);
        }
        out.append(table(t("dm_s1"), [t("lang"), t("r_clean"), t("r_cause")], rows));
        await pause();
        const same = rows.every((r) => r[2] === rows[0][2]);
        out.append(card(ct("green", t("dm_s2")), h("h3", {}, same ? rows[0][2] : t("r_none")), line(t("r_dept"), t(DEPT[last.department] || "d_other")), line(t("r_dup"), last.near_duplicates)));
        await pause();
        const rec = await api("/api/interventions", {cluster_id: last.cluster, action: last.cause, status: "planned", effective_week: 5});
        out.append(card(ct("orange", t("dm_s3")), h("p", {}, t("fix_" + last.cause)), line(t("th_status"), t("s_planned"))));
        await pause();
        out.append(card(ct("blue", t("dm_s4")), line(t("th_before"), rec.before_per_week), line(t("th_after"), rec.after_per_week ?? "-"),
          h("p", {class: "muted"}, t("dm_done")), h("button", {type: "button", class: "chip", onclick: () => show("actions")}, t("nav_actions"))));
        live(t("dm_done"));
      } catch { out.replaceChildren(h("p", {class: "alert", role: "alert"}, t("err"))); }
      btn.textContent = t("dm_again");
      btn.disabled = false;
    };
    btn.addEventListener("click", run);
    return [h("h2", {}, t("dm_h")), h("p", {class: "muted"}, t("dm_p")), h("div", {class: "row"}, btn), out];
  },
  async causes() {
    const list = await api("/api/clusters");
    return [h("h2", {}, t("c_h")), ...list.map((c, i) => card(
      ct(COLORS[i % 5], t(DEPT[c.dept] || "d_other")), h("h3", {}, cause(c.cause)),
      line(t("c_tickets"), c.size), line(t("c_repeat"), pct(c.repeat_rate)), line(t("c_closure"), c.avg_closure_days),
      line(t("c_districts"), c.districts.map((d) => dist(d[0])).join(", ")), line(t("c_weekly"), c.weekly.join(", ")),
      h("p", {class: "muted"}, t("expl", {n: c.size, r: pct(c.repeat_rate), d: c.avg_closure_days, x: c.trend_ratio})),
      h("p", {}, h("b", {}, t("c_fix") + ": "), t("fix_" + c.intervention)),
      h("details", {}, h("summary", {}, t("c_evidence")), h("ul", {}, c.examples.map((e) => h("li", {lang: "und"}, e)))),
      h("div", {class: "row"},
        h("button", {type: "button", class: "chip", onclick: () => vote(c.id, "accept")}, t("accept")),
        h("button", {type: "button", class: "chip", onclick: () => vote(c.id, "reject")}, t("reject")),
        h("button", {type: "button", class: "primary", onclick: () => plan(c.id, c.intervention)}, t("plan")))))];
  },
  async map() {
    const m = await api("/api/map");
    const sorted = m.map((d) => d.repeat_rate).sort((a, b) => a - b);
    const lo = sorted[Math.floor(sorted.length / 3)], hi = sorted[Math.floor((2 * sorted.length) / 3)];
    const lvl = (v) => (v >= hi ? "hi" : v >= lo ? "med" : "lo");
    return [h("h2", {}, t("map_h")),
      h("div", {class: "map"}, m.map((d) => h("div", {class: `tile ${lvl(d.repeat_rate)}`}, dist(d.district), h("b", {}, pct(d.repeat_rate)), h("span", {}, `${t(lvl(d.repeat_rate))} · ${d.count}`)))),
      table(t("map_h"), [t("th_district"), t("th_tickets"), t("th_repeat")], m.map((d) => [dist(d.district), d.count, pct(d.repeat_rate)]))];
  },
  async alerts() {
    const a = await api("/api/alerts");
    return [h("h2", {}, t("al_h")), a.length ? table(t("al_h"), [t("th_cause"), t("th_growth"), t("c_districts")],
      a.map((x) => [cause(x.cause), `${x.ratio}×`, x.districts.map(dist).join(", ")])) : card(h("p", {}, t("al_none")))];
  },
  async actions() {
    const list = await api("/api/interventions");
    return [h("h2", {}, t("ac_h")), list.length ? table(t("ac_h"), [t("th_action"), t("th_status"), t("th_before"), t("th_after")],
      list.map((i) => [t("fix_" + i.action), t("s_" + i.status), i.before_per_week, i.after_per_week ?? "-"])) : card(h("p", {}, t("ac_none")))];
  },
  async metrics() {
    const m = await api("/api/metrics");
    return [h("h2", {}, t("m_h")),
      card(ct("pink", t("k_repeat")), h("div", {class: "ringrow"}, ring(m.repeat_complaint_rate, "pink"), h("div", {class: "big"}, pct(m.repeat_complaint_rate)))),
      h("div", {class: "grid"}, stat("blue", t("m_f1"), m.classification_f1), stat("green", t("m_acc"), pct(m.review_acceptance)),
        stat("orange", t("m_close"), pct(m.action_closure_rate)), stat("purple", t("m_emerg"), m.emerging_issues)),
      h("p", {class: "muted"}, t("m_note"))];
  },
  async gov() {
    const [a, o] = await Promise.all([api("/api/audit"), api("/api/overview")]);
    const sh = h("input", {type: "checkbox", id: "shadow", checked: o.shadow_mode, onchange: (e) => api("/api/shadow-mode", {enabled: e.target.checked})});
    return [h("h2", {}, t("g_h")),
      card(h("ul", {}, [t("g1"), t("g2"), t("g3")].map((x) => h("li", {}, x))), h("div", {class: "row"}, h("label", {}, sh, t("shadow")))),
      table(t("a_h"), ["#", t("th_action"), t("th_detail")], a.slice(-30).reverse().map((r) => [r.n, t("log_" + r.action), r.detail]))];
  },
};

function icon(name) {
  return svg("svg", {viewBox: "0 0 24 24", "aria-hidden": "true"}, svg("path", {d: ICONS[name]}));
}
function shell() {
  document.documentElement.lang = lang;
  document.title = t("title");
  $("#nav").setAttribute("aria-label", t("title"));
  $("#title").textContent = t("title");
  $("#langlabel").textContent = t("lang");
  $("#langsel").setAttribute("aria-label", t("lang"));
  $("#sizelabel").textContent = t("size");
  $("#skip").textContent = t("skip");
  $("#langsel").replaceChildren(...LANGS.map(([c, n]) => h("option", {value: c, lang: c, selected: c === lang}, n)));
  $("#nav").replaceChildren(...BAR.map((k) => h("button", {type: "button", "aria-label": t("nav_" + k), "aria-current": k === tab ? "page" : null, onclick: () => show(k)}, icon(k), h("span", {}, t("nav_" + k)))));
}
async function show(next = tab) {
  tab = next;
  shell();
  try { $("#main").replaceChildren(...(await views[tab]())); window.scrollTo(0, 0); }
  catch { $("#main").replaceChildren(h("p", {class: "alert", role: "alert"}, t("err"))); }
}
function setSize(i) {
  size = Math.max(0, Math.min(SIZES.length - 1, i));
  document.documentElement.style.fontSize = SIZES[size] + "%";
  store("size", String(size));
}
$("#langsel").addEventListener("change", (e) => { lang = e.target.value; store("lang", lang); show(); });
$("#smaller").addEventListener("click", () => setSize(size - 1));
$("#bigger").addEventListener("click", () => setSize(size + 1));
setSize(size);
show("home");
