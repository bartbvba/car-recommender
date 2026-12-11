// Frontend voor de Car Recommender API.
// Alle verzoeken gaan naar /api/..., nginx stuurt die door naar de API-container.
const API = "/api";

const LABELS = {
  fuel_type: { Petrol: "Benzine", Diesel: "Diesel", Hybrid: "Hybride", Electric: "Elektrisch", "Plug-in Hybrid": "Plug-in hybride" },
  body_type: { Coupe: "Coupé", Convertible: "Cabrio", Van: "Bestelwagen" },
  price_segment: { Budget: "Budget", "Mid Range": "Middenklasse", Premium: "Premium", Luxury: "Luxe" },
  transmission_type: { Automatic: "Automaat", Manual: "Manueel", "Semi Automatic": "Semi-automaat", "Dual Clutch": "Dubbele koppeling", CVT: "CVT" },
};
const label = (field, value) => (LABELS[field] && LABELS[field][value]) || value;

const eur = new Intl.NumberFormat("nl-BE", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const num = new Intl.NumberFormat("nl-BE", { maximumFractionDigits: 0 });
const dec = new Intl.NumberFormat("nl-BE", { maximumFractionDigits: 1 });

const $ = (sel) => document.querySelector(sel);
const form = $("#search");

async function api(path, body) {
  const options = body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {};
  const res = await fetch(`${API}${path}`, options);
  if (!res.ok) throw new Error(`API gaf status ${res.status}`);
  return res.json();
}

// ---------- Favorieten (milestone 4) ----------
// Bewaard in de browser (localStorage): zo heeft elke bezoeker zijn eigen profiel, zonder login.
const LIKES_KEY = "automatch-likes";
let likes = loadLikes();

function loadLikes() {
  try { return JSON.parse(localStorage.getItem(LIKES_KEY)) || []; } catch { return []; }
}
function saveLikes() {
  try { localStorage.setItem(LIKES_KEY, JSON.stringify(likes)); } catch { /* privémodus */ }
}
function toggleLike(id) {
  likes = likes.includes(id) ? likes.filter((x) => x !== id) : [...likes, id];
  saveLikes();
  document.querySelectorAll(`[data-like="${id}"]`).forEach(updateLikeButton);
  compare();
}
function updateLikeButton(btn) {
  const on = likes.includes(btn.dataset.like);
  btn.classList.toggle("is-liked", on);
  btn.textContent = on ? "♥" : "♡";
}

// ---------- Foto's ----------
// Per model een foto van Wikimedia Commons (vrije licentie), gezocht met scripts/fetch_car_images.py
let photos = {};
const photoFor = (car) => photos[`${car.make} ${car.model}`];
const creditUrl = (file) => `https://commons.wikimedia.org/wiki/File:${encodeURIComponent(file)}`;

function setPhoto(img, car) {
  const photo = photoFor(car);
  if (!photo) { img.closest("figure, .mini-photo")?.classList.add("no-photo"); return null; }
  img.src = photo.src;
  img.alt = `${car.make} ${car.model}`;
  img.addEventListener("error", () => img.closest("figure, .mini-photo")?.classList.add("no-photo"), { once: true });
  return photo;
}

// ---------- Opstarten ----------
async function init() {
  try { photos = await (await fetch("car-images.json")).json(); } catch { /* zonder foto's */ }
  // Link naar de API-docs komt uit /config.js (lokaal localhost:8000, in Azure de publieke URL)
  if (window.APP_CONFIG?.docsUrl) $("#docs-link").href = window.APP_CONFIG.docsUrl;

  try {
    const health = await api("/health");
    setStatus("ok", `${num.format(health.cars_loaded)} advertenties`);
    $("#chat-toggle").hidden = !health.agent_enabled;
    $("#lead").textContent =
      `Zoek in ${num.format(health.cars_loaded)} advertenties. Markeer wat je bevalt, dan leren we wat bij je past.`;
  } catch {
    setStatus("error", "API niet bereikbaar");
  }

  try {
    const filters = await api("/filters");
    for (const name of ["body_type", "fuel_type", "price_segment", "make"]) {
      const select = form.elements[name];
      for (const value of filters[name] || []) {
        select.add(new Option(label(name, value), value));
      }
    }
  } catch { /* filters blijven op "Alle" */ }

  search();
}

function setStatus(kind, text) {
  const el = $("#status");
  el.className = `status status--${kind}`;
  el.querySelector(".status-text").textContent = text;
}

// ---------- Zoeken (populair) ----------
async function search() {
  const data = new FormData(form);
  const params = new URLSearchParams();
  for (const [key, value] of data) if (value) params.set(key, value);

  const grid = $("#results");
  showSkeletons(grid, Number(params.get("limit") || 12));
  $("#results-sub").textContent = describeFilters(params);

  try {
    const result = await api(`/recommendations/popular?${params}`);
    $("#results-title").textContent = result.count ? `Aanbod · ${result.count} auto's` : "Aanbod";
    renderCards(grid, result.items, "Geen auto's gevonden", "Probeer minder filters of een hogere maximumprijs.");
  } catch (err) {
    renderError(grid, err);
  }
  compare();
}

// ---------- Baseline vs. persoonlijk ----------
// Zelfde filters links en rechts; het enige verschil zijn je favorieten.
let compareRun = 0;
async function compare() {
  const run = ++compareRun; // snel na elkaar klikken: enkel het laatste antwoord tonen
  const data = Object.fromEntries([...new FormData(form)].filter(([, v]) => v));
  const prefs = { body_type: data.body_type, fuel_type: data.fuel_type, make: data.make,
                  max_price: data.max_price ? Number(data.max_price) : undefined };
  const params = new URLSearchParams({ limit: 6 });
  for (const [k, v] of Object.entries(data)) if (k !== "limit") params.set(k, v);

  $("#likes-count").textContent = `${likes.length} favoriet${likes.length === 1 ? "" : "en"}`;
  $("#likes-clear").hidden = !likes.length;
  try {
    const [base, personal] = await Promise.all([
      api(`/recommendations/popular?${params}`),
      api("/recommendations/personalized", { liked: likes, preferences: prefs, limit: 6 }),
    ]);
    if (run !== compareRun) return;
    renderMiniList($("#compare-baseline"), base.items, "popularity_score");
    // Nog geen favorieten: dan is "op maat" gelijk aan standaard en tonen we de interesse-score.
    renderMiniList($("#compare-personal"), personal.items, personal.profile.liked_count ? "match_score" : "popularity_score");
    $("#profile-text").textContent = describeProfile(personal.profile);
  } catch (err) {
    $("#profile-text").textContent = `Vergelijking niet beschikbaar: ${err.message}`;
  }
}

function describeProfile(p) {
  if (!p.liked_count) return "Markeer auto's met ♡ en de rechterlijst past zich aan.";
  const parts = [
    ...p.body_types.slice(0, 2).map((v) => label("body_type", cap(v))),
    ...p.fuel_types.slice(0, 2).map((v) => label("fuel_type", cap(v))),
    p.target_price ? `± ${eur.format(p.target_price)}` : null,
    p.target_power_hp ? `± ${p.target_power_hp} pk` : null,
  ].filter(Boolean);
  return `Op basis van ${p.liked_count} favoriet${p.liked_count === 1 ? "" : "en"}: ${parts.join(", ")}.`;
}
const cap = (v) => v.replace(/\b\w/g, (c) => c.toUpperCase()).replace("Suv", "SUV").replace("Plug-In", "Plug-in");

function renderMiniList(list, cars, scoreField) {
  list.replaceChildren(...cars.map((car) => miniItem(car, scoreField)));
  if (!cars.length) list.innerHTML = `<li class="muted">Geen auto's gevonden.</li>`;
}

function miniItem(car, scoreField = "match_score") {
  const li = document.createElement("li");
  li.className = "mini";
  li.dataset.fuel = car.fuel_type;
  const score = car[scoreField];
  const scoreLabel = scoreField === "match_score" ? "match" : "interesse";
  li.innerHTML = `
    <span class="mini-photo"><img alt="" loading="lazy" referrerpolicy="no-referrer"></span>
    <div class="mini-main">
      <strong>${escapeHtml(car.make)} ${escapeHtml(car.model)}</strong>
      <span class="muted">${car.model_year ?? ""} · ${label("fuel_type", car.fuel_type)} · ${label("body_type", car.body_type)}</span>
    </div>
    <div class="mini-side">
      <strong>${eur.format(car.listing_price)}</strong>
      ${score != null ? `<span class="muted">${Math.round(score * 100)}% ${scoreLabel}</span>` : ""}
    </div>
    <button class="like-btn like-btn--mini" type="button" data-like="${escapeHtml(car.vehicle_id)}" aria-label="Favoriet"></button>`;
  setPhoto(li.querySelector(".mini-photo img"), car);
  const btn = li.querySelector(".like-btn");
  updateLikeButton(btn);
  btn.addEventListener("click", () => toggleLike(car.vehicle_id));
  return li;
}

function describeFilters(params) {
  const parts = [];
  for (const key of ["body_type", "fuel_type", "price_segment", "make"]) {
    if (params.get(key)) parts.push(label(key, params.get(key)));
  }
  if (params.get("max_price")) parts.push(`max. ${eur.format(params.get("max_price"))}`);
  const filters = parts.length ? parts.join(", ") : "Alle auto's";
  return `${filters}. Meest bekeken eerst, één per model, enkel beschikbaar.`;
}

// ---------- Vergelijkbare auto's ----------
async function showSimilar(vehicleId) {
  const section = $("#similar-section");
  const grid = $("#similar-grid");
  section.hidden = false;
  showSkeletons(grid, 6);
  section.scrollIntoView({ behavior: "smooth", block: "start" });

  try {
    const [car, result] = await Promise.all([
      api(`/cars/${encodeURIComponent(vehicleId)}`),
      api(`/recommendations/similar/${encodeURIComponent(vehicleId)}?limit=6`),
    ]);
    $("#similar-title").textContent = `Vergelijkbaar met de ${car.make} ${car.model}`;
    $("#similar-sub").textContent =
      `Zelfde carrosserie (${label("body_type", car.body_type)}) en prijsklasse (${label("price_segment", car.price_segment).toLowerCase()}), ` +
      `${label("fuel_type", car.fuel_type).toLowerCase()} eerst.`;
    renderCards(grid, result.items, "Geen vergelijkbare auto's", "Er zijn geen andere beschikbare auto's in deze categorie.");
  } catch (err) {
    renderError(grid, err);
  }
}

// ---------- Weergave ----------
function renderCards(grid, cars, emptyTitle, emptyText) {
  grid.replaceChildren();
  if (!cars.length) {
    grid.innerHTML = `<div class="empty"><h3>${emptyTitle}</h3><p class="muted">${emptyText}</p></div>`;
    return;
  }
  cars.forEach((car, i) => grid.append(buildCard(car, i)));
  // Balkjes animeren nadat ze op de pagina staan
  requestAnimationFrame(() =>
    grid.querySelectorAll(".bar span").forEach((bar) => (bar.style.width = bar.dataset.width))
  );
}

function buildCard(car, index) {
  const node = $("#card-template").content.firstElementChild.cloneNode(true);
  node.dataset.fuel = car.fuel_type;
  node.style.animationDelay = `${Math.min(index, 12) * 40}ms`;

  const photo = setPhoto(node.querySelector(".card-photo img"), car);
  const credit = node.querySelector(".photo-credit");
  if (photo?.file) credit.href = creditUrl(photo.file); else credit.remove();

  node.querySelector(".badge--fuel").textContent = label("fuel_type", car.fuel_type);
  node.querySelector(".badge--grade").textContent = car.condition_grade || "";
  node.querySelector(".card-make").textContent = car.make;
  node.querySelector(".card-model").textContent = car.model;
  node.querySelector(".card-variant").textContent =
    [car.model_variant !== car.model ? car.model_variant : null, car.model_year].filter(Boolean).join(" · ");
  node.querySelector(".card-price").textContent = eur.format(car.listing_price);

  const isElectric = car.fuel_type === "Electric";
  const specs = [
    ["Kilometerstand", car.odometer_km != null ? `${num.format(car.odometer_km)} km` : "–"],
    ["Vermogen", car.engine_power_hp ? `${num.format(car.engine_power_hp)} pk` : "–"],
    isElectric
      ? ["Bereik", car.electric_range_km ? `${num.format(car.electric_range_km)} km` : "–"]
      : ["Verbruik", car.fuel_consumption_combined_l_100km ? `${dec.format(car.fuel_consumption_combined_l_100km)} l/100km` : "–"],
    ["Carrosserie", label("body_type", car.body_type)],
  ];
  node.querySelector(".specs").innerHTML = specs
    .map(([dt, dd]) => `<div><dt>${dt}</dt><dd>${escapeHtml(dd)}</dd></div>`)
    .join("");

  const pct = Math.round((car.popularity_score || 0) * 100);
  node.querySelector(".popularity-label strong").textContent = `${pct}%`;
  node.querySelector(".bar span").dataset.width = `${pct}%`;

  node.querySelector(".location").textContent = [car.city?.replace("City_", "Stad "), car.country].filter(Boolean).join(", ");
  node.querySelector(".similar-btn").addEventListener("click", () => showSimilar(car.vehicle_id));
  const like = node.querySelector(".like-btn");
  like.dataset.like = car.vehicle_id;
  updateLikeButton(like);
  like.addEventListener("click", () => toggleLike(car.vehicle_id));
  return node;
}

function showSkeletons(grid, count) {
  grid.innerHTML = Array.from({ length: Math.min(count, 12) }, () => `<div class="skeleton"></div>`).join("");
}

function renderError(grid, err) {
  grid.innerHTML = `<div class="empty"><h3>Er ging iets mis</h3><p class="muted">${escapeHtml(err.message)}. Draait de API?</p></div>`;
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

// ---------- AI-assistent ----------
const chatHistory = [];

async function sendChat(text) {
  const log = $("#chat-log");
  addMessage("user", text);
  chatHistory.push({ role: "user", content: text });
  const typing = addMessage("bot", "Bezig met zoeken…");
  typing.classList.add("msg--typing");
  $("#chat-form").elements.q.disabled = true;

  try {
    const res = await api("/agent/chat", { messages: chatHistory.slice(-12), liked: likes });
    typing.remove();
    chatHistory.push({ role: "assistant", content: res.reply });
    const msg = addMessage("bot", res.reply);
    if (res.cars.length) {
      const list = document.createElement("ol");
      list.className = "mini-list mini-list--chat";
      list.append(...res.cars.map((car) => miniItem(car)));
      msg.append(list);
    }
    if (res.tools_used.length) {
      const tools = document.createElement("small");
      tools.className = "msg-tools";
      tools.textContent = `Gebruikte tools: ${[...new Set(res.tools_used)].join(", ")}`;
      msg.append(tools);
    }
  } catch (err) {
    typing.remove();
    addMessage("bot", `Sorry, de assistent is even niet bereikbaar (${err.message}).`);
  } finally {
    $("#chat-form").elements.q.disabled = false;
    $("#chat-form").elements.q.focus();
    log.scrollTop = log.scrollHeight;
  }
}

function addMessage(who, text) {
  const div = document.createElement("div");
  div.className = `msg msg--${who}`;
  // **vet** en regeleinden uit het antwoord van het model netjes tonen
  div.innerHTML = escapeHtml(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>");
  $("#chat-log").append(div);
  $("#chat-log").scrollTop = $("#chat-log").scrollHeight;
  return div;
}

// ---------- Events ----------
form.addEventListener("submit", (e) => { e.preventDefault(); search(); });
form.addEventListener("change", (e) => { if (e.target.tagName === "SELECT") search(); });
$("#similar-close").addEventListener("click", () => { $("#similar-section").hidden = true; });
$("#likes-clear").addEventListener("click", () => {
  likes = []; saveLikes();
  document.querySelectorAll("[data-like]").forEach(updateLikeButton);
  compare();
});
$("#chat-toggle").addEventListener("click", () => {
  $("#chat").hidden = false; $("#chat-toggle").hidden = true; $("#chat-form").elements.q.focus();
});
$("#chat-close").addEventListener("click", () => { $("#chat").hidden = true; $("#chat-toggle").hidden = false; });
$("#chat-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = e.target.elements.q;
  const text = input.value.trim();
  if (text) { input.value = ""; sendChat(text); }
});

init();
