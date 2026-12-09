// «Философия для детей» as a Telegram Mini App.
// Every lesson text comes ready from the bot (/api/lesson/<id>), built by the
// same functions as the chat: this file only lays the screens out.
"use strict";

const tg = window.Telegram && Telegram.WebApp;
const INIT = (tg && tg.initData) || "";
const DEMO = !INIT && new URLSearchParams(location.search).has("demo");
const $ = (s, el = document) => el.querySelector(s);
// The English bot serves this same app under /en/. Strings are written in
// Russian and looked up in i18n.js; missing ones stay Russian.
const LANG = /\/en\//.test(location.pathname) || new URLSearchParams(location.search).get("lang") === "en" ? "en" : "ru";
function T(s, vars) {
  let out = LANG === "en" ? ((window.I18N_EN || {})[s] ?? s) : s;
  if (vars) out = out.replace(/\{(\w+)\}/g, (m, k) => (k in vars ? vars[k] : m));
  return out;
}
const root = () => $("#root");
const store = {
  get: (k, d = null) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch (e) { return d; } },
  set: (k, v) => localStorage.setItem(k, JSON.stringify(v)),
  del: (k) => localStorage.removeItem(k),
};
let home = null, album = null, tab = "lessons", L = null; // L: the lesson in progress

if (tg) {
  tg.ready(); tg.expand();
  try { tg.setHeaderColor("#141B3F"); tg.setBackgroundColor("#141B3F"); tg.setBottomBarColor && tg.setBottomBarColor("#10163A"); } catch (e) {}
  try { tg.disableVerticalSwipes && tg.disableVerticalSwipes(); } catch (e) {}
}
const tap = (kind = "light") => { try { tg && tg.HapticFeedback.impactOccurred(kind); } catch (e) {} };
const buzz = (kind = "success") => { try { tg && tg.HapticFeedback.notificationOccurred(kind); } catch (e) {} };

// ── data ──────────────────────────────────────────────────────────────
async function api(path, body) {
  if (DEMO) return demoApi(path, body);
  const res = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "X-Init-Data": INIT, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) { const err = new Error(data.error || res.status); err.data = data; throw err; }
  return data;
}
const post = (path, body) => api(path, body || {});
function step(name, detail) {
  if (!L) return;
  post("api/step", { lesson_id: L.g.id, step: name, detail: detail || null }).catch(() => {});
}
function cardUrl(n, extra = "") {
  if (DEMO) return `demo/card${((n - 1) % 3) + 1}_${(album && album.style) || "dark"}.png`;
  return `api/card/${n}.png?auth=${encodeURIComponent(INIT)}&style=${(album && album.style) || "dark"}${extra}`;
}

// ── helpers ───────────────────────────────────────────────────────────
// The bot's texts are Telegram HTML, already escaped: only line breaks and
// the spoiler need translating.
function rich(html) {
  return (html || "")
    .replace(/<tg-spoiler>/g, '<span class="spoiler" onclick="this.classList.add(\'open\')">')
    .replace(/<\/tg-spoiler>/g, "</span>")
    .replace(/\n/g, "<br>");
}
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
function plural(n, one, few, many) {
  if (LANG === "en") return n === 1 ? one : many;
  const a = n % 10, b = n % 100;
  if (a === 1 && b !== 11) return one;
  if (a >= 2 && a <= 4 && (b < 12 || b > 14)) return few;
  return many;
}
function toast(text) {
  const t = document.createElement("div");
  t.className = "toast"; t.textContent = text;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 2600);
}
function h(html) { const d = document.createElement("div"); d.innerHTML = html.trim(); return d.firstElementChild; }
function on(el, sel, fn) { el.querySelectorAll(sel).forEach((b) => b.addEventListener("click", (e) => { tap(); fn(b, e); })); }
function setBack(fn) {
  if (!tg) return;
  tg.BackButton.offClick(setBack.prev || (() => {}));
  if (fn) { setBack.prev = fn; tg.BackButton.onClick(fn); tg.BackButton.show(); }
  else { setBack.prev = null; tg.BackButton.hide(); }
}

// ── sheets ────────────────────────────────────────────────────────────
function sheet(html, onReady) {
  closeSheet();
  const veil = h('<div class="veil"></div>');
  const box = h(`<div class="sheet"><div class="grab"></div>${html}</div>`);
  veil.onclick = closeSheet;
  document.body.append(veil, box);
  if (onReady) onReady(box);
  return box;
}
function closeSheet() { document.querySelectorAll(".veil,.sheet").forEach((x) => x.remove()); }
const richSheet = (html) => sheet(`<div class="rich">${rich(html)}</div>`);

// ── onboarding ────────────────────────────────────────────────────────
// First launch: one short screen. The long introduction waits behind
// «Как это устроено» for whoever wants it.
function showIntro() {
  setBack(null);
  root().innerHTML = `
    <div class="view onb">
      <div class="bigq" aria-hidden="true">?</div>
      <div class="body">
        <img class="hero" src="art/ship_of_theseus.svg" alt="">
        <div class="rich">${rich(home.intro)}</div>
        ${home.gift_line ? `<div class="gift-note">${rich(home.gift_line)}</div>` : ""}
      </div>
      <div class="foot">
        <button class="btn" id="go">${T("Выбрать возраст")}</button>
        <button class="btn ghost" id="more">${T("📖 Как это устроено")}</button>
      </div>
    </div>`;
  window.scrollTo(0, 0);
  on(root(), "#go", showAges);
  on(root(), "#more", () => showOnboarding(0));
}

function showOnboarding(i = 0) {
  setBack(i > 0 ? () => showOnboarding(i - 1) : () => (store.get("onboarded") ? render() : showIntro()));
  const n = home.onboarding.length;
  const last = i === n - 1;
  root().innerHTML = `
    <div class="view onb">
      <div class="dots">${Array.from({ length: n + 1 }, (_, k) => `<span class="${k <= i ? "on" : ""}"></span>`).join("")}</div>
      <div class="body">
        <div class="rich">${rich(home.onboarding[i])}</div>
        ${last && home.gift_line ? `<div class="gift-note">${rich(home.gift_line)}</div>` : ""}
      </div>
      <div class="foot">
        <button class="btn" id="next">${T(last ? (store.get("onboarded") ? "К урокам" : "Выбрать возраст") : "Дальше")}</button>
        <button class="btn ghost" id="skip">${T(store.get("onboarded") ? "К урокам" : "Хватит, к выбору возраста")}</button>
      </div>
    </div>`;
  window.scrollTo(0, 0);
  on(root(), "#next", () => (last ? (store.get("onboarded") ? render() : showAges()) : showOnboarding(i + 1)));
  on(root(), "#skip", () => (store.get("onboarded") ? render() : showAges()));
}

function showAges() {
  setBack(store.get("onboarded") ? () => render() : showIntro);
  const dots = home.onboarding.length + 1;
  root().innerHTML = `
    <div class="view onb">
      <div class="body">
        <span class="label">${T("Последний шаг")}</span>
        <h1 style="margin-top:8px">${T("Сколько лет ребёнку")}<i>?</i></h1>
        <div class="ages">
          <button class="age" data-age="5-8"><span class="q">?</span><b>${T("5–8 лет")}</b><span>${esc(home.ages["5-8"].name)} · ${T("{n} уроков", { n: home.ages["5-8"].lessons.length })}</span></button>
          <button class="age alt" data-age="9-12"><span class="q">?</span><b>${T("9–12 лет")}</b><span>${esc(home.ages["9-12"].name)} · ${T("{n} уроков", { n: home.ages["9-12"].lessons.length })}</span></button>
        </div>
      </div>
    </div>`;
  window.scrollTo(0, 0);
  on(root(), "[data-age]", (b) => { store.set("age", b.dataset.age); store.set("onboarded", true); tab = "lessons"; render(); });
}

// ── tabs ──────────────────────────────────────────────────────────────
const ICONS = {
  lessons: "M5 4h10l4 4v12H5z M9 12h6 M9 16h4",
  album: "M4 5h16v14H4z M4 9h16",
  gift: "M4 10h16v10H4z M12 10v10 M3 7h18v3H3z",
};
function tabsHtml() {
  const dot = album && album.seat && !album.joined;
  const t = (k, name) => `<button data-tab="${k}" class="${tab === k ? "on" : ""}"><svg viewBox="0 0 24 24"><path d="${ICONS[k]}"/></svg>${name}${k === "gift" && dot ? '<span class="dot"></span>' : ""}</button>`;
  return `<nav class="tabs">${t("lessons", T("Уроки"))}${t("album", T("Альбом"))}${home && home.gift === false ? "" : t("gift", T("Подарок"))}</nav>`;
}
function bindTabs() { on(root(), "[data-tab]", (b) => { tab = b.dataset.tab; render(); }); }

async function render() {
  closeSheet();
  setBack(null);
  if (tab === "lessons") return showLessons();
  if (!album) album = await api("api/album").catch(() => null);
  if (!album) { toast(T("Не получилось загрузить альбом")); tab = "lessons"; return showLessons(); }
  return tab === "album" ? showAlbum() : showGift();
}

// ── lessons list ──────────────────────────────────────────────────────
function showLessons() {
  const age = store.get("age") || "5-8";
  const group = home.ages[age];
  const done = group.lessons.filter((l) => l.done).length;
  const saved = store.get("progress");
  const savedLesson = saved && Object.values(home.ages).flatMap((a) => a.lessons).find((l) => l.id === saved.id);
  const child = home.child;
  root().innerHTML = `
    <div class="view">
      <div class="bigq" aria-hidden="true">?</div>
      <div class="head"><img src="owl.jpg" alt=""><div><b>${T("Философия для детей")}</b><span>${child ? esc([child.name, child.age].filter(Boolean).join(", ")) : T("Разговоры с ребёнком")}</span></div></div>
      <div class="hello">
        <span class="label">${esc(group.name)}</span>
        <h1 style="margin-top:6px">${T("О чём поговорим сегодня")}<i>?</i></h1>
      </div>
      <div class="stats">
        <div class="stat"><b>${done} / ${group.lessons.length}</b><span>${T("уроков пройдено")}</span></div>
        <div class="stat"><b>${home.cards} / ${home.need}</b><span>${T(home.seat ? "место в группе ваше 🎁" : home.seats_left ? "открыток до подарка" : "открыток в альбоме")}</span></div>
      </div>
      <div class="seg">
        <button data-age="5-8" class="${age === "5-8" ? "on" : ""}">${T("5–8 лет")}</button>
        <button data-age="9-12" class="${age === "9-12" ? "on" : ""}">${T("9–12 лет")}</button>
      </div>
      ${savedLesson ? `<button class="resume" id="resume"><div><small>${T("Продолжить")}</small><b>${esc(savedLesson.title)}</b></div><span class="go">→</span></button>` : ""}
      ${!done ? `<p class="tip">${T("Если вы здесь впервые, лучше начать с первого урока: умения ведущего идут по порядку.")}</p>` : ""}
      <div class="list">
        ${group.lessons.map((l, i) => `
          <button class="lesson ${l.done ? "done" : ""}" data-lesson="${esc(l.id)}">
            <span class="pic"><img src="art/${esc(l.id)}.svg" alt="" loading="lazy"><i>${l.done ? "✓" : i + 1}</i></span>
            <div><b>${esc(l.title)}</b><span>${esc(l.theme)} · ${esc(l.duration)} ${T("мин")}</span></div>
            <span class="arrow">›</span>
          </button>`).join("")}
      </div>
      <p class="tip" style="text-align:center;margin-top:22px"><button id="howto" style="color:var(--teal);font-weight:800">${T("❓ Как это работает")}</button></p>
    </div>${tabsHtml()}`;
  bindTabs();
  on(root(), ".seg [data-age]", (b) => { store.set("age", b.dataset.age); showLessons(); });
  on(root(), "[data-lesson]", (b) => openLesson(b.dataset.lesson));
  on(root(), "#resume", () => openLesson(saved.id, saved));
  on(root(), "#howto", () => showOnboarding(0));
}

// ── a lesson ──────────────────────────────────────────────────────────
// phases: intro(i) → story → question → branch → follow → l3(i) → closing → after
async function openLesson(id, resume) {
  let g;
  try { g = await api(`api/lesson/${id}`); } catch (e) { return toast(T("Не получилось открыть урок")); }
  L = { g, phase: "intro", i: 0, branch: null, route: null };
  if (resume && resume.id === id) Object.assign(L, { phase: resume.phase, i: resume.i, branch: resume.branch, route: resume.route });
  else step("start");
  showLesson();
}
function saveProgress() {
  if (!L) return;
  if (L.phase === "after") return store.del("progress");
  store.set("progress", { id: L.g.id, phase: L.phase, i: L.i, branch: L.branch, route: L.route });
}
const branchOf = () => L.g.branches.find((b) => b.id === L.branch);
const routeOf = () => (branchOf() || { routes: [] }).routes[L.route];
function progressPct() {
  const order = ["intro", "story", "question", "branch", "follow", "l3", "closing", "after"];
  let p = order.indexOf(L.phase) / (order.length - 1);
  if (L.phase === "l3" && routeOf()) p += (L.i / routeOf().screens.length) * (1 / 7);
  return Math.round(Math.max(0.04, p) * 100);
}
function go(phase, i = 0) { tap(); L.phase = phase; L.i = i; saveProgress(); showLesson(); }

function showLesson() {
  const g = L.g;
  closeSheet();
  setBack(back);
  let body = "", actions = "", noteable = false, helps = true;
  const b = branchOf(), r = routeOf();
  switch (L.phase) {
    case "intro":
      body = `${L.i === 0 ? `<img class="hero" src="art/${esc(g.id)}.svg" alt="">` : ""}<span class="kicker">${T(L.i === 0 ? "Перед разговором" : "Для вас, до начала")}</span><div class="rich">${rich(g.intro[L.i])}</div>`;
      actions = `<button class="btn" data-go="next">${T(L.i + 1 < g.intro.length ? "Дальше" : "К истории")}</button>`;
      helps = false;
      break;
    case "story":
      body = `<div class="paper"><div class="rich">${rich(g.story)}</div></div>`;
      actions = `<button class="btn" data-go="question">${T("Прочитали — к вопросу")}</button>`;
      helps = false;
      break;
    case "question":
      body = `<span class="kicker">${T("Спросите ребёнка")}</span><div class="question">${rich(g.question).replace(/<br><br><i>/, "<i>")}</div>
        <div class="answers"><small class="label" style="margin-bottom:-2px">${T("Что он ответил?")}</small>${g.branches.map((x) => `<button class="answer" data-branch="${esc(x.id)}">${esc(x.label)}</button>`).join("")}</div>`;
      break;
    case "branch":
      body = `<span class="kicker">${esc(b.label)}</span><div class="steps">${stepCards(b.text)}</div>`;
      if (b.follow_up) actions = `<button class="btn" data-go="follow">${T("Следующий вопрос")}</button>`;
      else body += routesHtml(b);
      noteable = true;
      break;
    case "follow":
      body = `<span class="kicker">${T("Следующий вопрос")}</span><div class="say">${rich(b.follow_up)}</div>${routesHtml(b)}`;
      noteable = true;
      break;
    case "l3": {
      const s = r.screens[L.i];
      body = `<span class="kicker">${esc(r.label)}</span><div class="l3"><div class="rich">${rich(s.html)}</div></div>`;
      actions = s.next ? `<button class="btn" data-go="l3next">${esc(s.next.replace(" ➡️", ""))}</button>` : `<button class="btn" data-go="closing">${T("Завершить урок 🎯")}</button>`;
      noteable = true;
      break;
    }
    case "closing":
      body = `<div class="closing"><div class="rich">${rich(b ? b.closing : g.branches[0].closing)}</div></div>`;
      actions = `<button class="btn" data-go="after">${T("Прочитали")}</button>`;
      noteable = true; helps = false;
      break;
    case "after":
      return showAfter();
  }
  const noteBtn = noteable ? `<button class="btn ghost notebtn" id="note">✍️ ${T(g.has_card ? "Записать, что сказал ребёнок" : "Записать фразу ребёнка — будет открытка")}</button>` : "";
  root().innerHTML = `
    <div class="view" style="padding-bottom:${actions || noteable ? 210 : 120}px">
      <div class="lbar"><div class="top"><button class="x" id="exit">✕</button><span class="t">${esc(g.title)}</span><button class="more" id="more">···</button></div>
      <div class="progress"><span style="width:${progressPct()}%"></span></div></div>
      <div class="screen">${body}</div>
    </div>
    <div class="actions">${actions}${noteBtn}${helps ? `<div class="helps"><button id="probes">${T("🧭 Что спросить")}</button><button id="stuck">${T("🤷 Если «не знаю»")}</button></div>` : ""}</div>`;
  window.scrollTo(0, 0);
  on(root(), "[data-branch]", (x) => { L.branch = x.dataset.branch; step("branch", L.branch); go("branch"); });
  on(root(), "[data-route]", (x) => { L.route = +x.dataset.route; step("level3", routeOf().to); go("l3", 0); });
  on(root(), "[data-go]", (x) => {
    const t = x.dataset.go;
    if (t === "next") return L.i + 1 < g.intro.length ? go("intro", L.i + 1) : go("story");
    if (t === "question") { step("story"); return go("question"); }
    if (t === "l3next") return go("l3", L.i + 1);
    if (t === "closing") { step("done"); return go("closing"); }
    go(t);
  });
  on(root(), "#exit", exitLesson);
  on(root(), "#more", moreSheet);
  on(root(), "#probes", () => richSheet(home.probes));
  on(root(), "#stuck", () => richSheet(home.stuck));
  on(root(), "#note", noteSheet);
}
// "1️⃣ …\n\n2️⃣ …" → one card per step; anything before the first number stays on top.
function stepCards(text) {
  const parts = text.split(/\n\n(?=[1-5]️⃣)/);
  return parts.map((p) => `<div class="stepcard"><div class="rich">${rich(p)}</div></div>`).join("");
}
function routesHtml(b) {
  return `<div class="answers"><small class="label" style="margin-bottom:-2px">${T("Куда повёл разговор ребёнок?")}</small>${b.routes.map((r, k) => `<button class="answer" data-route="${k}">${esc(r.label)}</button>`).join("")}</div>`;
}
function back() {
  const b = branchOf();
  if (L.phase === "intro" && L.i > 0) return go("intro", L.i - 1);
  if (L.phase === "intro") return exitLesson();
  if (L.phase === "story") return go("intro", L.g.intro.length - 1);
  if (L.phase === "question") return go("story");
  if (L.phase === "branch") return go("question");
  if (L.phase === "follow") return go("branch");
  if (L.phase === "l3" && L.i > 0) return go("l3", L.i - 1);
  if (L.phase === "l3") return go(b && b.follow_up ? "follow" : "branch");
  if (L.phase === "closing") return go("l3", routeOf() ? routeOf().screens.length - 1 : 0);
  exitLesson();
}
function exitLesson() { saveProgress(); L = null; tab = "lessons"; refreshHome().then(render); }
function moreSheet() {
  const g = L.g;
  sheet(`<h2>${esc(g.title)}</h2><p class="muted" style="margin:6px 0 16px">${esc(g.theme)} · ${esc(g.duration)} ${T("мин")}</p>
    <div class="menu">
      ${g.method ? `<button class="btn ghost" id="m-method">${T("🎓 Подробнее о методе")}</button>` : ""}
      ${g.parent.length ? `<button class="btn ghost" id="m-parent">${T("📚 Подробнее для родителей")}</button>` : ""}
      <button class="btn ghost" id="m-origins">${T("📖 Откуда этот метод")}</button>
      <button class="btn ghost" id="m-restart">${T("↺ Начать урок заново")}</button>
    </div>`, (box) => {
    on(box, "#m-method", () => richSheet(g.method));
    on(box, "#m-parent", () => richSheet(T("📚 <b>Подробнее для родителей</b>") + "\n\n" + g.parent.join("\n\n")));
    on(box, "#m-origins", () => richSheet(home.origins));
    on(box, "#m-restart", () => { L.branch = null; L.route = null; step("start"); go("intro", 0); });
  });
}

function showAfter() {
  const g = L.g;
  setBack(exitLesson);
  root().innerHTML = `
    <div class="view">
      <div class="bigq" aria-hidden="true">?</div>
      <div class="screen" style="padding-top:24px">
        <img class="hero" src="art/${esc(g.id)}.svg" alt="">
        <span class="label">${T("Урок пройден")}</span>
        <h1 style="margin-top:8px">${esc(g.title)}</h1>
        <p class="rich" style="margin-top:22px">${esc(home.rate_prompt)}</p>
        <div class="answers" id="rates">${Object.entries(home.ratings).map(([k, v]) => `<button class="answer" data-rate="${k}">${esc(v)}</button>`).join("")}</div>
        <div id="rateReply"></div>
        <div class="answers" style="margin-top:26px">
          ${!g.has_card ? `<button class="btn ghost notebtn" id="note">✍️ ${T("Записать фразу ребёнка — будет открытка")}</button>` : ""}
          ${g.next ? `<button class="btn" id="nextLesson">${T("Следующий урок: {title}", { title: esc(g.next.title) })}</button>` : ""}
          <button class="btn ghost" id="toList">${T("Все уроки")}</button>
        </div>
      </div>
    </div>`;
  window.scrollTo(0, 0);
  on(root(), "[data-rate]", async (x) => {
    try {
      const r = await post("api/rate", { lesson_id: g.id, rating: x.dataset.rate });
      $("#rates").innerHTML = `<div class="stepcard"><div class="rich"><b>${esc(home.ratings[x.dataset.rate])}</b><br><br>${rich(r.text)}</div></div>`;
      buzz();
    } catch (e) { toast(T("Не получилось сохранить")); }
  });
  on(root(), "#note", noteSheet);
  on(root(), "#nextLesson", () => { store.del("progress"); openLesson(g.next.id); });
  on(root(), "#toList", exitLesson);
}

// ── the child's words → a postcard ────────────────────────────────────
function noteSheet() {
  sheet(`<h2>${T("Что сказал ребёнок")}<i>?</i></h2>
    <p class="muted" style="margin:8px 0 0;line-height:1.5">${T("Лучше дословно — дословные ответы и есть самое интересное.")}${L && !L.g.has_card ? " " + T("Бот сделает открытку с этой мыслью.") : ""}</p>
    <textarea id="noteText" maxlength="1000" placeholder="${T("«Корабль тот же, потому что…»")}"></textarea>
    <button class="btn" id="saveNote">${T("Сохранить")}</button>`, (box) => {
    setTimeout(() => $("#noteText", box).focus(), 300);
    on(box, "#saveNote", async () => {
      const text = $("#noteText", box).value.trim();
      if (!text) return;
      try {
        const r = await post("api/note", { lesson_id: L.g.id, branch: L.branch, text });
        if (r.needs_child) return childSheet();
        closeSheet();
        if (r.card) return revealCard(r.card);
        toast(T("Записала ✍️"));
      } catch (e) { toast(T("Не получилось сохранить")); }
    });
  });
}
function childSheet() {
  sheet(`<h2>${T("Как зовут ребёнка")}<i>?</i></h2>
    <p class="muted" style="margin:8px 0 0;line-height:1.5">${T("И сколько ему лет — это будет на открытке. Например: «Миша, 7».")}</p>
    <input id="childText" maxlength="40" placeholder="${T("Миша, 7")}" autocomplete="off">
    <button class="btn" id="saveChild">${T("Сделать открытку")}</button>`, (box) => {
    setTimeout(() => $("#childText", box).focus(), 300);
    on(box, "#saveChild", async () => {
      try {
        const r = await post("api/child", { text: $("#childText", box).value });
        home.child = r.child;
        closeSheet();
        if (r.card) revealCard(r.card);
      } catch (e) { toast(T("Не поняла имя — напишите, например, «Миша, 7»")); }
    });
  });
}
async function revealCard(card) {
  if (L) L.g.has_card = true;
  home.cards = card.n;
  album = null; // stale now
  if (card.seat) home.seat = card.seat;
  buzz();
  const left = home.need - card.n;
  const text = card.seat
    ? T("<b>Пять мыслей собраны!</b><br>Как и обещала, дарю вам место в мини-группе — № {seat}. Загляните во вкладку «Подарок».", { seat: card.seat })
    : left > 0 && home.seats_left
      ? T("Открытка {n} из {need}. Ещё {left} — и место в мини-группе со мной ваше.", { n: card.n, need: home.need, left })
      : T("Открытка № {n} — уже в альбоме.", { n: card.n });
  const el = h(`<div class="reveal"><img src="${cardUrl(card.n, "&t=" + Date.now())}" alt=""><p>${text}</p><button class="btn">${T(card.seat ? "К подарку" : "Дальше")}</button></div>`);
  document.body.appendChild(el);
  sparks();
  el.querySelector(".btn").onclick = () => { el.remove(); if (card.seat) { L = null; tab = "gift"; render(); } else if (L) showLesson(); };
}
function sparks() {
  const colors = ["#C9335F", "#5FC7BF", "#FBEFD9"];
  for (let k = 0; k < 28; k++) {
    const s = document.createElement("i");
    s.className = "spark";
    s.style.left = "50%"; s.style.top = "42%";
    s.style.background = colors[k % 3];
    s.style.setProperty("--dx", `${(Math.random() - 0.5) * 420}px`);
    s.style.setProperty("--dy", `${(Math.random() - 0.7) * 520}px`);
    document.body.appendChild(s);
    setTimeout(() => s.remove(), 1500);
  }
}

// ── album ─────────────────────────────────────────────────────────────
const ROT = [-3, 2, 1.5, -2, 3, -1.5];
function thumb(c, i, isNew) {
  const b = document.createElement("button");
  b.className = "thumb" + (isNew ? " new" : "");
  b.style.transform = `rotate(${ROT[i % ROT.length]}deg)`;
  if (isNew) b.style.animationDelay = `${0.15 + i * 0.12}s`;
  b.innerHTML = `<img src="${cardUrl(c.n)}" alt="${esc(c.quote)}" loading="lazy">`;
  b.onclick = () => { tap(); openCard(c); };
  return b;
}
function showAlbum() {
  const k = album.cards.length, need = album.need, child = album.child;
  let hint = "";
  if (album.seat) hint = T(album.joined ? "Место в мини-группе ваше — я напишу вам лично" : "Место в мини-группе ваше — загляните во вкладку «Подарок»");
  else if (album.seats_left && k < need) hint = T("Ещё {left} — и место в мини-группе ваше", { left: need - k });
  root().innerHTML = `
    <div class="view">
      <div class="bigq" aria-hidden="true">?</div>
      <div class="head"><img src="owl.jpg" alt=""><div><b>${T("Философия для детей")}</b><span>${T("Альбом мыслей")}</span></div></div>
      <div class="intro">
        <span class="label">${child ? esc([child.name, child.age].filter(Boolean).join(", ")) : T("Альбом мыслей")}</span>
        <h1 style="margin-top:6px">${k ? `${k} ${plural(k, T("мысль"), T("мысли"), T("мыслей"))}${k < need ? `<br>${T("из {need}", { need })}` : ""}<i>?</i>` : `${T("Здесь будут<br>мысли")}<i>?</i>`}</h1>
        <div class="bar">${Array.from({ length: need }, (_, i) => `<span class="${i < k ? "on" : ""}"></span>`).join("")}</div>
        <span class="hint">${hint}</span>
      </div>
      <div class="grid" id="grid"></div>
      ${k ? "" : `<div class="zero">${T("Во время урока нажмите «✍️ Записать фразу ребёнка» — и здесь появится первая открытка с его мыслью.")}</div>`}
    </div>${tabsHtml()}`;
  bindTabs();
  const seen = +(store.get("seen") || 0);
  const grid = $("#grid");
  album.cards.forEach((c, i) => grid.appendChild(thumb(c, i, c.n > seen)));
  for (let n = k + 1; n <= need && k > 0; n++) {
    grid.appendChild(h(`<div class="empty" style="transform:rotate(${ROT[(n - 1) % ROT.length] / 2}deg)"><b>?</b><span>${T("мысль № {n}", { n })}</span></div>`));
  }
  store.set("seen", Math.max(seen, ...album.cards.map((c) => c.n), 0));
}
function openCard(c) {
  setBack(() => render());
  root().innerHTML = `
    <div class="view" style="background:radial-gradient(120% 70% at 50% 35%,#24306A 0%,var(--navy) 65%)">
      <div class="lbar"><div class="top"><button class="x" id="exit">←</button><span class="t">${T("Мысль № {n}", { n: c.n })} · ${esc(c.title || "")}</span></div></div>
      <div class="big"><img id="cardImg" src="${cardUrl(c.n)}" alt=""></div>
      <div class="toggle"><div>${Object.entries(album.styles).map(([key, name]) => `<button data-style="${key}" class="${key === album.style ? "on" : ""}">${esc(name)}</button>`).join("")}</div></div>
      <div class="row pad" style="margin-top:20px"><button class="btn" id="save">${T("Сохранить")}</button><button class="btn ghost" id="send">${T("Переслать")}</button></div>
    </div>`;
  on(root(), "#exit", () => render());
  on(root(), "[data-style]", async (b) => {
    if (b.dataset.style === album.style) return;
    album.style = b.dataset.style;
    $("#cardImg").style.opacity = 0.3;
    try { await post("api/style", { style: album.style }); } catch (e) { toast(T("Не получилось сменить стиль")); }
    $("#cardImg").onload = () => ($("#cardImg").style.opacity = 1);
    $("#cardImg").src = cardUrl(c.n);
    root().querySelectorAll("[data-style]").forEach((x) => x.classList.toggle("on", x.dataset.style === album.style));
  });
  on(root(), "#save", () => {
    if (DEMO) return toast(T("Сохранено (демо)"));
    const url = location.origin + location.pathname.replace(/[^/]*$/, "") + cardUrl(c.n, "&download=1");
    if (tg && tg.downloadFile) { try { return tg.downloadFile({ url, file_name: `mysl-${c.n}.png` }); } catch (e) {} }
    tg ? tg.openLink(url) : window.open(url);
  });
  on(root(), "#send", async () => {
    try {
      await post(`api/send/${c.n}`, {});
      if (tg) tg.showAlert(T("Открытка пришла в чат с ботом — её можно переслать бабушке."));
      else toast(T("Открытка в чате"));
    } catch (e) { toast(T("Не получилось отправить")); }
  });
}
function showGift() {
  const k = album.cards.length;
  let text;
  if (album.seat) text = `<h1>Пять мыслей собраны</h1><p class="rich" style="margin-top:10px">Как и обещала, дарю вам место в мини-группе: живое философское занятие со мной онлайн.</p>`;
  else if (album.seats_left) text = `<h1>Пять открыток — место в мини-группе</h1><p class="rich" style="margin-top:10px">Первым ${album.seats} семьям, которые соберут ${album.need} открыток, я дарю бесплатное место в мини-группе — живое философское занятие со мной онлайн. У вас ${k} из ${album.need}, свободных мест: ${album.seats_left}.</p>`;
  else text = `<h1>Места разобраны</h1><p class="rich" style="margin-top:10px">Все ${album.seats} мест в мини-группе уже нашли своих хозяев. Открытки продолжают собираться в альбом.</p>`;
  root().innerHTML = `
    <div class="view">
      <div class="head"><img src="owl.jpg" alt=""><div><b>Философия для детей</b><span>Подарок</span></div></div>
      <div class="fan closed" id="fan"></div>
      <div class="pad" style="margin-top:16px">${text}</div>
      ${album.seat ? `<div class="giftbox"><div><small>Ваше место</small><b>№ ${album.seat} из ${album.seats}</b></div><button id="join" ${album.joined ? "disabled" : ""}>${album.joined ? "Вы записаны" : "Записаться"}</button></div>` : ""}
    </div>${tabsHtml()}`;
  bindTabs();
  const fan = $("#fan"), last = album.cards.slice(-3), spots = [[-115, -12], [0, -2], [115, 10]];
  last.forEach((c, i) => {
    const t = thumb(c, i, false);
    const [x, r] = spots[i + (3 - last.length)];
    t.style.transform = `translateX(calc(-50% + ${x}px)) rotate(${r}deg)`;
    t.style.zIndex = i === 1 ? 2 : 1;
    fan.appendChild(t);
  });
  if (!last.length) fan.innerHTML = '<div class="bigq" style="position:static;text-align:center;font-size:220px;opacity:.5">?</div>';
  requestAnimationFrame(() => setTimeout(() => fan.classList.remove("closed"), 80));
  on(root(), "#join", async () => {
    if (album.joined) return;
    try {
      await post("api/join", {});
      if (tg) tg.showAlert("Бот задал вопрос в чате — ответьте там одним сообщением.", () => tg.close());
      else toast("Вопрос пришёл в чат");
    } catch (e) { toast("Не получилось, попробуйте кнопку в чате"); }
  });
}

// ── start ─────────────────────────────────────────────────────────────
async function refreshHome() { home = await api("api/home"); }
(async () => {
  try { await refreshHome(); }
  catch (e) {
    root().innerHTML = `<div class="view"><div class="bigq">?</div><div class="intro"><h1>${T("Откройте приложение<br>из бота")}<i>?</i></h1><span class="hint">${T("Оно открывается кнопкой «Открыть» в чате с ботом.")}</span></div></div>`;
    return;
  }
  const want = new URLSearchParams(location.search).get("open") || (tg && tg.initDataUnsafe && tg.initDataUnsafe.start_param) || "";
  if (want === "album" || want === "gift") { store.set("onboarded", true); tab = want; return render(); }
  if (!store.get("onboarded")) return showIntro();
  render();
})();
