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

async function api(path) {
  const res = await fetch(`${API}${path}`);
  if (!res.ok) throw new Error(`API gaf status ${res.status}`);
  return res.json();
}

// ---------- Opstarten ----------
async function init() {
  // Link naar de API-docs komt uit /config.js (lokaal localhost:8000, in Azure de publieke URL)
  if (window.APP_CONFIG?.docsUrl) $("#docs-link").href = window.APP_CONFIG.docsUrl;

  try {
    const health = await api("/health");
    setStatus("ok", `${num.format(health.cars_loaded)} auto's`);
    $("#lead").textContent =
      `De populairste wagens uit ${num.format(health.cars_loaded)} advertenties, gefilterd op wat jij zoekt.`;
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
    $("#results-title").textContent = result.count ? `${result.count} populairste auto's` : "Populairste auto's";
    renderCards(grid, result.items, "Geen auto's gevonden", "Probeer minder filters of een hogere maximumprijs.");
  } catch (err) {
    renderError(grid, err);
  }
}

function describeFilters(params) {
  const parts = [];
  for (const key of ["body_type", "fuel_type", "price_segment", "make"]) {
    if (params.get(key)) parts.push(label(key, params.get(key)));
  }
  if (params.get("max_price")) parts.push(`max. ${eur.format(params.get("max_price"))}`);
  const filters = parts.length ? parts.join(" · ") : "Alle auto's";
  return `${filters} — gesorteerd op populariteit, één per model, enkel beschikbaar.`;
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
      `Zelfde carrosserie (${label("body_type", car.body_type)}) en prijsklasse (${label("price_segment", car.price_segment)}), ` +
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
    grid.innerHTML = `<div class="empty"><div class="icon">🔍</div><h3>${emptyTitle}</h3><p class="muted">${emptyText}</p></div>`;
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
  return node;
}

function showSkeletons(grid, count) {
  grid.innerHTML = Array.from({ length: Math.min(count, 12) }, () => `<div class="skeleton"></div>`).join("");
}

function renderError(grid, err) {
  grid.innerHTML = `<div class="empty"><div class="icon">⚠️</div><h3>Er ging iets mis</h3><p class="muted">${escapeHtml(err.message)}. Draait de API?</p></div>`;
}

function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

// ---------- Events ----------
form.addEventListener("submit", (e) => { e.preventDefault(); search(); });
form.addEventListener("change", (e) => { if (e.target.tagName === "SELECT") search(); });
$("#similar-close").addEventListener("click", () => { $("#similar-section").hidden = true; });

init();
