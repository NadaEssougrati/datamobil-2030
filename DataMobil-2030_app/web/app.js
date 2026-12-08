/* DataMobil-2030 — front-end (vues Visiteur et Habitant, écrans E0 à E6) */
const API = "/api";
let CFG = { google_maps_browser_key: "" };
let LIEUX = [], SCENARIOS = [], DEST = [];
const etat = { visite: null, zoneChoisie: null, trajetHabitant: null };

/* ---------------------------------------------------------------- traductions (V-05) */
const T = {
  fr: {},
  en: { titre: "2030 World Cup in Tangier: find a place to stay and get around without traffic jams", sous_titre: "Tanger-Tétouan-Al Hoceïma region",
        je_visite: "I'm visiting", j_habite: "I live here", methode: "Method, sources and limits", ma_visite: "My visit", destination: "Destination",
        jour: "Day", heure_arrivee: "Desired arrival time", budget_nuit: "Accommodation budget per night", budget_trajet: "Transport budget per trip",
        personnes: "People", nuits: "Nights", vient_de: "Coming from (city or place)", voiture: "I have a car", voir_logements: "See where to stay",
        ou_loger: "Where to stay", comment_aller: "How to get there", depart: "From", recalculer: "Recalculate", options: "All transport modes",
        alternatives: "Alternatives", mes_trajets: "My trips", heure: "Usual time", moyen: "Mode", enregistrer: "Save this trip",
        calendrier: "Match-day calendar", quand_partir: "When to leave", fenetre: "Departure window", carte_charge: "Congestion map",
        creneau: "Time slot", accueil: "Home", visiteur: "Visitor", habitant: "Resident", methode_court: "Method",
        accroche: "Stay and get around without traffic jams for the World Cup.", se_connecter: "Log in", creer_compte: "Create an account",
        creer_compte_btn: "Create my account", apropos: "About", carte: "Map" },
  es: { titre: "Mundial 2030 en Tánger: alojarse y moverse sin atascos", sous_titre: "Región Tánger-Tetuán-Alhucemas",
        je_visite: "Estoy de visita", j_habite: "Vivo aquí", methode: "Método, fuentes y límites", ma_visite: "Mi visita", destination: "Destino",
        jour: "Día", heure_arrivee: "Hora de llegada deseada", budget_nuit: "Presupuesto de alojamiento por noche", budget_trajet: "Presupuesto de transporte por trayecto",
        personnes: "Personas", nuits: "Noches", vient_de: "Llega desde (ciudad o lugar)", voiture: "Tengo coche", voir_logements: "Ver dónde alojarse",
        ou_loger: "Dónde alojarse", comment_aller: "Cómo llegar", depart: "Salida", recalculer: "Recalcular", options: "Todos los medios",
        alternatives: "Alternativas", mes_trajets: "Mis trayectos", heure: "Hora habitual", moyen: "Medio", enregistrer: "Guardar trayecto",
        calendrier: "Calendario de partidos", quand_partir: "Cuándo salir", fenetre: "Ventana de salida", carte_charge: "Mapa de carga",
        creneau: "Franja", accueil: "Inicio", visiteur: "Visitante", habitant: "Residente", methode_court: "Método" },
  ar: { titre: "كأس العالم 2030 في طنجة: السكن والتنقل بدون ازدحام", sous_titre: "جهة طنجة تطوان الحسيمة",
        je_visite: "أنا زائر", j_habite: "أسكن هنا", methode: "المنهجية والمصادر والحدود", ma_visite: "زيارتي", destination: "الوجهة",
        jour: "اليوم", heure_arrivee: "ساعة الوصول المرغوبة", budget_nuit: "ميزانية السكن لليلة", budget_trajet: "ميزانية النقل للرحلة",
        personnes: "الأشخاص", nuits: "الليالي", vient_de: "قادم من (مدينة أو مكان)", voiture: "لدي سيارة", voir_logements: "أين أسكن؟",
        ou_loger: "أين أسكن", comment_aller: "كيف أصل", depart: "الانطلاق", recalculer: "إعادة الحساب", options: "كل وسائل النقل",
        alternatives: "بدائل", mes_trajets: "رحلاتي", heure: "الساعة المعتادة", moyen: "الوسيلة", enregistrer: "حفظ الرحلة",
        calendrier: "رزنامة المباريات", quand_partir: "متى أنطلق", fenetre: "نافذة الانطلاق", carte_charge: "خريطة الازدحام",
        creneau: "الفترة", accueil: "الرئيسية", visiteur: "زائر", habitant: "ساكن", methode_court: "المنهجية" },
};
const MOTS = { fluide: { en: "smooth", es: "fluido", ar: "سلس" }, moyen: { en: "busy", es: "medio", ar: "متوسط" },
               "chargé": { en: "congested", es: "cargado", ar: "مزدحم" }, faible: { en: "low", es: "baja", ar: "ضعيف" },
               fort: { en: "high", es: "alta", ar: "مرتفع" } };
let LANGUE = "fr";
function mot(m) { return (MOTS[m] && MOTS[m][LANGUE]) || m; }
function traduire() {
  document.documentElement.lang = LANGUE;
  document.documentElement.dir = LANGUE === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-t]").forEach(el => {
    if (!el.dataset.fr) el.dataset.fr = el.textContent;
    const k = el.dataset.t;
    el.textContent = (T[LANGUE] && T[LANGUE][k]) || el.dataset.fr;
  });
}

/* ---------------------------------------------------------------- utilitaires */
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const mn = m => m == null ? "–" : (m >= 60 ? `${Math.floor(m / 60)} h ${String(Math.round(m % 60)).padStart(2, "0")}` : `${Math.round(m)} min`);
const badge = c => `<span class="badge ${esc(c)}">${esc(mot(c))}</span>`;
const SIM = `<span class="badge sim">simulation</span>`;
const COUL = { fluide: "#15803D", moyen: "#D97706", "chargé": "#B91C1C", gris: "#A8A29E" };
const COUL_MODE = { marche: "#777", bus: "#1565c0", navette: "#6a1b9a", car: "#00838f", train: "#c1272d", grand_taxi: "#ef6c00", taxi: "#f9a825", voiture: "#37474f", ferry: "#0277bd" };
const ORDRE = { fluide: 0, moyen: 1, "chargé": 2 };
function classeSegment(sg) {
  if (sg.mode === "marche") return "fluide";
  const ic = sg.temps_libre ? sg.temps / sg.temps_libre : 1;
  const cIc = ic >= 1.5 ? "chargé" : (ic >= 1.2 ? "moyen" : "fluide");
  const cOcc = sg.occ > 90 ? "chargé" : (sg.occ >= 70 ? "moyen" : "fluide");
  return ORDRE[cOcc] > ORDRE[cIc] ? cOcc : cIc;
}
let POLYGONES = null;
async function polygones() {
  if (!POLYGONES) { try { POLYGONES = await (await fetch(API + "/zones/polygones")).json(); } catch (e) { POLYGONES = { features: [] }; } }
  return POLYGONES;
}
function attente(on) { $("chargement").classList.toggle("on", on); }
async function api(chemin, corps) {
  attente(true);
  try {
    const r = await fetch(API + chemin, corps ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corps) } : {});
    if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
    return await r.json();
  } catch (e) { toast(e.message); throw e; }
  finally { attente(false); }
}
function store(cle, val) { try { if (val === undefined) return JSON.parse(localStorage.getItem(cle) || "null"); localStorage.setItem(cle, JSON.stringify(val)); } catch (e) { return null; } }
function idLieu(txt) {           // nom affiché -> id ; sinon le texte est envoyé tel quel (recherche approximative côté API)
  const t = (txt || "").trim();
  const l = LIEUX.find(x => x.nom.toLowerCase() === t.toLowerCase() || x.id === t);
  return l ? l.id : t;
}
function nomLieu(id) { const l = LIEUX.find(x => x.id === id); return l ? l.nom : id; }
function go(e) {
  if (!USER && !["A0", "A1", "A2"].includes(e)) e = "A0";
  document.querySelectorAll(".ecran").forEach(s => s.classList.remove("actif"));
  $(e).classList.add("actif");
  window.scrollTo(0, 0);
  if (e === "E0" && USER) ecranE0();
  if (e === "E4") ecranE4();
  if (e === "E6") ecranE6();
  if (e === "E7") ecranE7();
  if (e === "E8") ecranE8();
  majNav(e);
  setTimeout(() => Object.values(CARTES).forEach(c => c.invalider()), 50);
}

/* ---------------------------------------------------------------- cartes : Google Maps + couche trafic si clé, sinon OpenStreetMap */
let gmapsPret = null;
function chargerGoogle() {
  if (!CFG.google_maps_browser_key) return Promise.resolve(false);
  if (!gmapsPret) gmapsPret = new Promise(res => {
    window.__gm = () => res(true);
    const s = document.createElement("script");
    s.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(CFG.google_maps_browser_key)}&callback=__gm`;
    s.async = true; s.onerror = () => res(false);
    document.head.appendChild(s);
  });
  return gmapsPret;
}
const CARTES = {};
class Carte {
  constructor(id) { this.id = id; this.objs = []; this.pret = this.init(); }
  async init() {
    const centre = [35.70, -5.75];
    this.google = await chargerGoogle();
    if (this.google) {
      this.m = new google.maps.Map($(this.id), { center: { lat: centre[0], lng: centre[1] }, zoom: 9, mapTypeControl: false, streetViewControl: false });
      new google.maps.TrafficLayer().setMap(this.m);                       // V-24 couche trafic
      this.info = new google.maps.InfoWindow();
    } else {
      this.m = L.map(this.id).setView(centre, 9);
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap contributors" }).addTo(this.m);
    }
  }
  vider() { this.jeton = (this.jeton || 0) + 1; this.objs.forEach(o => this.google ? o.setMap(null) : this.m.removeLayer(o)); this.objs = []; }
  invalider() { if (!this.google && this.m) this.m.invalidateSize(); }
  cercle(lat, lon, r, couleur, html, clic) {
    let o;
    if (this.google) {
      o = new google.maps.Circle({ map: this.m, center: { lat, lng: lon }, radius: r, fillColor: couleur, fillOpacity: .55, strokeColor: couleur, strokeWeight: 1 });
      o.addListener("click", () => { this.info.setContent(html); this.info.setPosition({ lat, lng: lon }); this.info.open(this.m); if (clic) clic(); });
    } else {
      o = L.circle([lat, lon], { radius: r, color: couleur, fillColor: couleur, fillOpacity: .55, weight: 1 }).addTo(this.m).bindPopup(html);
      if (clic) o.on("click", clic);
    }
    this.objs.push(o);
  }
  ligne(pts, couleur, ep = 5, html = "", tirets = false) {
    let o;
    if (this.google) {
      o = new google.maps.Polyline({ map: this.m, path: pts.map(p => ({ lat: p[0], lng: p[1] })), strokeColor: couleur, strokeWeight: ep, strokeOpacity: .9,
        icons: tirets ? [{ icon: { path: "M 0,-1 0,1", strokeOpacity: 1, scale: 3 }, offset: "0", repeat: "12px" }] : null });
      if (tirets) o.setOptions({ strokeOpacity: 0 });
      if (html) o.addListener("click", e => { this.info.setContent(html); this.info.setPosition(e.latLng); this.info.open(this.m); });
    } else {
      o = L.polyline(pts, { color: couleur, weight: ep, opacity: .9, dashArray: tirets ? "6 8" : null }).addTo(this.m);
      if (html) o.bindPopup(html);
    }
    this.objs.push(o);
  }
  anim(pts, couleur, ep = 6, html = "", tirets = false, ms = 1100) {      // trace progressive + point qui avance
    return new Promise(res => {
      if (this.google || pts.length < 2) { this.ligne(pts, couleur, ep, html, tirets); return res(); }
      const j = this.jeton, d = [];
      for (let i = 0; i < pts.length - 1; i++) for (let t = 0; t < 1; t += 0.05)
        d.push([pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t]);
      d.push(pts[pts.length - 1]);
      const o = L.polyline([d[0]], { color: couleur, weight: ep, opacity: .95, dashArray: tirets ? "6 8" : null }).addTo(this.m);
      this.objs.push(o); if (html) o.bindPopup(html);
      if (!this.bille || !this.m.hasLayer(this.bille)) { this.bille = L.circleMarker(d[0], { radius: 9, color: "#fff", weight: 3, fillColor: "#0F766E", fillOpacity: 1 }).addTo(this.m); this.objs.push(this.bille); }
      const pas = Math.max(1, Math.ceil(d.length / (ms / 30))); let i = 1;
      const tm = setInterval(() => {
        if (j !== this.jeton) { clearInterval(tm); return res(); }
        i = Math.min(d.length, i + pas); o.setLatLngs(d.slice(0, i)); this.bille.setLatLng(d[i - 1]);
        if (i >= d.length) { clearInterval(tm); res(); }
      }, 30);
    });
  }
  polygone(feature, couleur, html, clic) {
    let o;
    if (this.google) {
      o = new google.maps.Data({ map: this.m }); o.addGeoJson(feature);
      o.setStyle({ fillColor: couleur, fillOpacity: .35, strokeColor: couleur, strokeWeight: 1.5 });
      o.addListener("click", e => { this.info.setContent(html); this.info.setPosition(e.latLng); this.info.open(this.m); if (clic) clic(); });
    } else {
      o = L.geoJSON(feature, { style: { color: couleur, weight: 1.5, fillColor: couleur, fillOpacity: .35 } }).addTo(this.m).bindPopup(html);
      if (clic) o.on("click", clic);
    }
    this.objs.push(o);
  }
  point(lat, lon, html) {
    let o;
    if (this.google) o = new google.maps.Marker({ map: this.m, position: { lat, lng: lon }, title: html.replace(/<[^>]+>/g, "") });
    else o = L.marker([lat, lon]).addTo(this.m).bindPopup(html);
    this.objs.push(o);
  }
  cadrer(pts) {
    if (!pts.length) return;
    if (this.google) { const b = new google.maps.LatLngBounds(); pts.forEach(p => b.extend({ lat: p[0], lng: p[1] })); this.m.fitBounds(b); }
    else this.m.fitBounds(L.latLngBounds(pts), { padding: [25, 25] });
  }
}
async function carte(id) { if (!CARTES[id]) CARTES[id] = new Carte(id); await CARTES[id].pret; CARTES[id].vider(); return CARTES[id]; }

/* ---------------------------------------------------------------- démarrage */
async function demarrer() {
  try { CFG = await (await fetch(API + "/config")).json(); } catch (e) {}
  LIEUX = await (await fetch(API + "/lieux")).json();
  SCENARIOS = (await (await fetch(API + "/scenarios")).json()).scenarios;
  $("liste_lieux").innerHTML = LIEUX.map(l => `<option value="${esc(l.nom)}">`).join("");
  DEST = LIEUX.filter(l => !["centroide", "ville"].includes(l.type));
  $("v_dest").innerHTML = DEST.map(l => `<option value="${esc(l.id)}">${esc(l.nom)}</option>`).join("");
  const jours = SCENARIOS.map(s => `<option value="${s.date}">${s.date} · ${esc(s.nom)} (${s.heure_coup_envoi})</option>`).join("") +
                `<option value="2030-06-10">2030-06-10 · jour normal</option>`;
  $("v_date").innerHTML = jours; $("h_date").innerHTML = jours;
  if (SCENARIOS.length) {
    const s = SCENARIOS[0];
    const h = s.heure_coup_envoi.split(":").map(Number); const a = h[0] * 60 + h[1] - 90;
    $("v_heure").value = `${String(Math.floor(a / 60)).padStart(2, "0")}:${String(a % 60).padStart(2, "0")}`;
  }
  $("v_bn").oninput = () => $("v_bn_val").textContent = $("v_bn").value;
  $("v_bt").oninput = () => $("v_bt_val").textContent = $("v_bt").value;
  $("e5_cr").oninput = () => { $("e5_cr_val").textContent = creneau($("e5_cr").value); };
  $("e5_cr").onchange = () => carteCharge();
  $("langue").onchange = () => { LANGUE = $("langue").value; store("langue", LANGUE); traduire(); };
  LANGUE = store("langue") || "fr"; $("langue").value = LANGUE; traduire();
}
const creneau = k => { const m = 360 + 30 * Number(k); return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; };

/* ---------------------------------------------------------------- E2 Où loger */
async function ecranE2() {
  etat.visite = { destination: $("v_dest").value, date: $("v_date").value, heure_arrivee: $("v_heure").value,
                  budget_nuit: +$("v_bn").value, budget_transport: +$("v_bt").value, personnes: +$("v_pers").value,
                  nuits: +$("v_nuits").value, origine: idLieu($("v_orig").value), voiture: $("v_voiture").checked };
  const v = etat.visite;
  if (USER) auth("/moi/preferences", "PUT", { budget_nuit: v.budget_nuit, budget_trajet: v.budget_transport, ville_depart: $("v_orig").value || null, personnes: v.personnes, nuits: v.nuits }).catch(() => {});
  const r = await api("/visiteur/logements", { destination: v.destination, date: v.date, heure_arrivee: v.heure_arrivee,
                                               budget_nuit: v.budget_nuit, personnes: v.personnes, nuits: v.nuits });
  go("E2");
  $("e2_alerte").innerHTML = (r.alerte ? `<div class="alerte">⚠️ ${esc(r.alerte.message)}</div>` : "") + (r.message ? `<div class="alerte">${esc(r.message)}</div>` : "") +
    (r.simulation ? `<div class="info">${SIM} Affluence simulée</div>` : "");
  $("e2_liste").innerHTML = r.zones.map((z, i) => `
    <div class="opt ${z.dans_budget ? (i === 0 ? "reco" : "") : "gris"}">
      <div class="tete"><span class="nom">${i === 0 && z.dans_budget ? "★ " : ""}${esc(z.nom)}</span>${z.dans_budget ? badge(z.niveau_tension) : `<span class="badge gris">hors budget</span>`}</div>
      <div class="chiffres"><span><b>${z.prix_median_nuit ?? "–"}</b> MAD/nuit</span><span>${v.nuits} nuits : <b>${z.prix_sejour ?? "–"}</b> MAD</span></div>
      <div class="chiffres">🚌 ${mn(z.temps_min.transport_collectif)} · 🚕 ${mn(z.temps_min.taxi)} · 🚗 ${mn(z.temps_min.voiture)}</div>
      ${z.dans_budget ? `<button class="petitbtn" onclick="choisirZone('${esc(z.id)}')">Loger ici</button>` : ""}
      ${z.nb_annonces ? `<button class="petitbtn" onclick="voirAnnonces('${esc(z.id)}')">Annonces (${z.nb_annonces})</button>` : ""}
      <div id="ann_${esc(z.id)}"></div>
    </div>`).join("");
  $("e2_source").textContent = "Prix : Booking.com";
  try {
  const c = await carte("carte2");
  const POLY = await polygones();
  const scores = r.zones.filter(z => z.score != null).map(z => z.score);
  const smax = Math.max(...scores), smin = Math.min(...scores);
  const pts = [];
  r.zones.forEach(z => {
    let col = COUL.gris;
    if (z.score != null) { const q = (z.score - smin) / ((smax - smin) || 1); col = q > .66 ? COUL.fluide : (q > .33 ? COUL.moyen : COUL["chargé"]); }
    const html = `<b>${esc(z.nom)}</b><br>${z.prix_median_nuit ?? "–"} MAD/nuit · tension ${esc(mot(z.niveau_tension))}`;
    const poly = (POLY.features || []).find(f => f.properties.id_zone === z.id);
    if (poly) c.polygone(poly, col, html, () => choisirZone(z.id));
    else c.cercle(z.lat, z.lon, 1800, col, html, () => choisirZone(z.id));
    pts.push([z.lat, z.lon]);
  });
  const d = LIEUX.find(l => l.id === v.destination); if (d) c.point(d.lat, d.lon, `<b>${esc(d.nom)}</b>`);
  c.cadrer(pts);
  } catch (e) { console.warn("carte indisponible", e); }
}
const NOM_TYPE = { hotel: "Hôtel", appartement: "Appartement", maison_vacances: "Maison de vacances", maison_hotes: "Maison d'hôtes",
                   riad_chambre_hotes: "Riad / chambre d'hôtes", villa: "Villa" };
async function voirAnnonces(zone, type) {
  const div = $("ann_" + zone);
  if (div.dataset.ouvert === "1" && type === undefined) { div.innerHTML = ""; div.dataset.ouvert = "0"; return; }
  const r = await api(`/annonces?zone=${encodeURIComponent(zone)}&limite=10${type ? "&type_logement=" + encodeURIComponent(type) : ""}`);
  div.dataset.ouvert = "1";
  const filtres = [`<button class="filtre ${!type ? "on" : ""}" onclick="voirAnnonces('${esc(zone)}','')">Tous</button>`]
    .concat(r.types.map(t => `<button class="filtre ${type === t ? "on" : ""}" onclick="voirAnnonces('${esc(zone)}','${esc(t)}')">${esc(NOM_TYPE[t] || t)}</button>`)).join("");
  div.innerHTML = `<div class="annonces"><div class="filtres">${filtres}</div>` +
    r.annonces.map(a => `<div class="annonce"><span><b>${esc(NOM_TYPE[a.type_logement] || a.type_logement)}</b><br><small>${a.prix_nuit_mad} MAD / nuit</small></span>
      <a class="lien" href="${esc(a.url)}" target="_blank" rel="noopener noreferrer">Booking ↗</a></div>`).join("") +
    (r.total > r.annonces.length ? `<p class="petit">+ ${r.total - r.annonces.length} autres annonces</p>` : "") +
    `<p class="petit">Prix relevés le ${esc(r.annonces[0]?.date_collecte || "")}.</p></div>`;
}
function choisirZone(id) {
  etat.zoneChoisie = id;
  $("t_orig").value = nomLieu(id);
  $("t_dest").value = nomLieu(etat.visite.destination);
  ecranE3();
}

/* ---------------------------------------------------------------- E3 Comment y aller */
const ICO_MODE = { marche: "🚶", bus: "🚌", navette: "🚐", car: "🚍", train: "🚆", grand_taxi: "🚕", taxi: "🚖", voiture: "🚗", ferry: "⛴️" };
const court = n => String(n || "").replace(/\s*\(.*?\)/g, "").replace(/^Centre (de |d')/, "").replace(/^Grand Stade de Tanger/, "Stade").replace(/^Gare routière de /, "Gare routière ").trim();
function carteOption(o, reco = false) {
  if (o.statut === "indisponible")
    return `<div class="opt gris"><div class="tete"><span class="nom">${esc(o.nom)}</span></div><div class="petit">${esc(o.raison || "Indisponible")}</div></div>`;
  const segs = (o.segments || []).map(sg => {
    const k = classeSegment(sg);
    const num = sg.mode === "bus" && sg.ligne ? " " + esc((sg.ligne.match(/^Bus\s+(\S+)/) || [, ""])[1]) : "";
    return `<li style="border-color:${COUL[k]}"><span class="mi">${ICO_MODE[sg.mode] || "•"}</span> <b>${esc(sg.nom_mode)}${num}</b> · ${mn(sg.temps)}${sg.cout ? " · " + sg.cout + " MAD" : ""}<br><small>${esc(court(sg.nom_de))} → ${esc(court(sg.nom_vers))}</small></li>`;
  }).join("");
  const hb = o.statut === "hors_budget" ? ` <span class="badge gris">hors budget</span>` : "";
  return `<div class="opt ${reco ? "reco" : ""}">
    <div class="tete"><span class="nom">${reco ? "★ " : ""}${esc(o.titre || o.nom)}</span><span>${badge(o.classe)}${hb}</span></div>
    <div class="chiffres"><span>⏱ <b>${mn(o.duree_min)}</b></span><span>💰 <b>${o.cout_mad}</b> MAD</span>${o.heure_depart ? `<span>🕒 départ <b>${o.heure_depart}</b></span>` : ""}${o.retard_min >= 5 ? `<span class="retard">+${mn(o.retard_min)} bouchon</span>` : ""}</div>
    <ul class="segs">${segs}</ul></div>`;
}
function tracerCharge(c, r, ep = 4) {            // seulement les axes locaux moyens/chargés (plus de lignes droites interurbaines)
  const pts = [];
  r.features.filter(f => f.properties.type === "route").forEach(f => {
    const k = f.properties.classe; if (k === "fluide") return;
    const p = f.geometry.coordinates.map(x => [x[1], x[0]]);
    const a = p[0], z = p[p.length - 1];
    if (Math.abs(a[0] - z[0]) + Math.abs(a[1] - z[1]) > 0.5) return;
    pts.push(...p);
    c.ligne(p, COUL[k], ep, `${esc(court(nomLieu(f.properties.de)))} → ${esc(court(nomLieu(f.properties.vers)))} · ${esc(mot(k))}`);
  });
  return pts;
}
async function ecranE3() {
  const v = etat.visite || { destination: "stade_tanger", date: SCENARIOS[0]?.date, heure_arrivee: "18:30", budget_transport: 60, voiture: false, personnes: 1 };
  const orig = idLieu($("t_orig").value) || etat.zoneChoisie;
  const dest = idLieu($("t_dest").value) || v.destination;
  const r = await api("/visiteur/transport", { origine: orig, destination: dest, date: v.date, heure_arrivee: v.heure_arrivee,
                                               budget_transport: v.budget_transport, voiture: v.voiture, personnes: v.personnes });
  go("E3");
  const s = r.simulation ? SIM : "";
  $("e3_reco").innerHTML = r.recommande ? `<h3>Meilleur trajet ${s}</h3>` + carteOption(r.recommande, true) : `<div class="alerte">Aucun itinéraire trouvé.</div>`;
  const h = r.meilleur_horaire;
  $("e3_horaire").innerHTML = h ? `<div class="info">🕒 Partez à <b>${h.heure_depart}</b> · arrivée ${h.heure_arrivee_prevue}${h.gain_min > 0 ? ` · <b>−${mn(h.gain_min)}</b>` : ""}</div>` : "";
  $("e3_options").innerHTML = r.options.map(o => carteOption(o)).join("");
  $("e3_alts").innerHTML = r.alternatives.length ? r.alternatives.map(o => carteOption(o)).join("") : `<p class="petit">Pas d'alternative nécessaire.</p>`;
  $("e3_retour").innerHTML = r.retour ? `<h3>Retour après le match ${SIM}</h3><div class="opt">${r.retour.options.map(o => `<div class="chiffres"><span>Départ <b>${o.depart}</b></span><span>${mn(o.duree_min)}</span>${badge(o.classe)}</div>`).join("")}<p><b>${esc(r.retour.conseil)}</b></p></div>` : "";
  $("e3_source").textContent = "Données : OpenStreetMap, Google, ONCF, CTM.";
  try {
  const c = await carte("carte3");
  if (r.recommande) {
    const tr = r.recommande.trace.map(p => [p.lat, p.lon]);
    const parId = Object.fromEntries(r.recommande.trace.map(p => [nomLieu(p.id), [p.lat, p.lon]]));
    r.recommande.segments.forEach(sg => {
      const pts = sg.arrets.map(n => parId[n]).filter(Boolean);
      const k = classeSegment(sg);
      if (pts.length > 1) c.ligne(pts, COUL[k], 7, `<b>${esc(sg.nom_mode)}</b> ${esc(sg.ligne)}<br>${mn(sg.temps)} (${mn(sg.temps_libre)} sans trafic) · ${esc(mot(k))}`, sg.mode === "marche");
    });
    const a = r.recommande.trace[0], b = r.recommande.trace[r.recommande.trace.length - 1];
    c.point(a.lat, a.lon, `Départ : ${esc(r.origine)}`); c.point(b.lat, b.lon, `Arrivée : ${esc(r.destination)}`);
    c.cadrer(tr);
    etat.carte3 = { date: v.date, depart: r.recommande.heure_depart || v.heure_arrivee, trace: tr };
    $("e3_trafic").checked = false;
  }
  } catch (e) { console.warn("carte indisponible", e); }
}
async function traficE3() {
  const e = etat.carte3; if (!e) return;
  const c = CARTES["carte3"]; if (!c) return;
  if (!$("e3_trafic").checked) { (c.trafic || []).forEach(o => c.google ? o.setMap(null) : c.m.removeLayer(o)); c.trafic = []; return; }
  const h = e.depart.split(":").map(Number); const cr = `${String(h[0]).padStart(2, "0")}:${h[1] >= 30 ? "30" : "00"}`;
  const r = await api(`/charge?date=${encodeURIComponent(e.date)}&creneau=${cr}`);
  const avant = c.objs.length;
  tracerCharge(c, r, 4);
  c.trafic = c.objs.splice(avant);
}

/* ---------------------------------------------------------------- E4 Mes trajets (stockés dans le navigateur, NF-06) */
function trajets() { return TRAJETS; }
async function ajouterTrajet() {
  const t = { origine: $("h_orig").value.trim() || "Bni Makada", destination: $("h_dest").value.trim() || "Aéroport Tanger Ibn Battouta",
              heure: $("h_heure").value, mode: $("h_mode").value };
  try { TRAJETS.push(await auth("/moi/trajets", "POST", t)); $("h_orig").value = ""; $("h_dest").value = ""; toast("Trajet enregistré"); ecranE4(); }
  catch (e) { toast(e.message); }
}
async function supprimerTrajet(i) {
  try { await auth("/moi/trajets/" + TRAJETS[i].id, "DELETE"); TRAJETS.splice(i, 1); ecranE4(); } catch (e) { toast(e.message); }
}
async function ecranE4() {
  const l = trajets();
  $("e4_trajets").innerHTML = l.length ? l.map((t, i) => `
    <div class="opt"><div class="trajet"><span><b>${esc(t.origine)} → ${esc(t.destination)}</b><br><small>${esc(t.heure)} · ${esc(t.mode)}</small> <span id="touche_${i}"></span></span>
      <span><button class="petitbtn" onclick="voirTrajet(${i})">Quand partir ?</button> <button class="x" onclick="supprimerTrajet(${i})">✕</button></span></div></div>`).join("")
    : `<div class="vide">${ICO.trajets}<p>Aucun trajet pour l'instant</p></div>`;
  $("e4_calendrier").innerHTML = SCENARIOS.map(s => `<div class="opt"><div class="tete"><span class="nom">${s.date} · ${esc(s.nom)}</span>${SIM}</div>
     <ul class="segs">${s.evenements.map(e => `<li><b>${e.heure}</b> ${esc(e.titre)}</li>`).join("")}</ul>
     <div class="petit">Affluence ${s.affluence.toLocaleString("fr")} spectateurs</div></div>`).join("") +
     `<p class="petit">Calendrier hypothétique.</p>`;
  // trajets touchés un jour de match (comparaison normal / match à l'heure habituelle)
  for (let i = 0; i < l.length; i++) {
    try {
      const t = l[i];
      const r = await fetch(API + "/habitant/creneaux", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ origine: idLieu(t.origine), destination: idLieu(t.destination), date: SCENARIOS[0]?.date, fenetre_debut: t.heure, fenetre_fin: t.heure, heure_souhaitee: t.heure, mode: t.mode }) }).then(x => x.json());
      const c = r.courbe.find(x => x.creneau === r.heure_souhaitee.slice(0, 3) + (Number(r.heure_souhaitee.slice(3)) >= 30 ? "30" : "00"));
      const delta = c && c.match != null && c.normal != null ? c.match - c.normal : 0;
      $("touche_" + i).innerHTML = delta >= 3 ? `<span class="badge chargé">touché : +${Math.round(delta)} min</span>` : `<span class="badge fluide">peu touché</span>`;
    } catch (e) {}
  }
}
function voirTrajet(i) { etat.trajetHabitant = trajets()[i]; ecranE5(); }

/* ---------------------------------------------------------------- E5 Quand partir */
let graphique = null;
async function ecranE5() {
  const t = etat.trajetHabitant; if (!t) return go("E4");
  const r = await api("/habitant/creneaux", { origine: idLieu(t.origine), destination: idLieu(t.destination), date: $("h_date").value,
                                              fenetre_debut: $("h_f1").value, fenetre_fin: $("h_f2").value, heure_souhaitee: t.heure, mode: t.mode });
  go("E5");
  $("e5_titre").textContent = `${r.origine} → ${r.destination} · ${t.mode} · départ souhaité ${r.heure_souhaitee}`;
  const b = r.meilleur_creneau;
  $("e5_best").innerHTML = b ? `<div class="info">🕒 <b>Meilleur départ : ${b.creneau}</b> (${mn(r.jour !== "normal" ? b.match : b.normal)})
      ${r.gain_min > 0 ? ` — <b>${mn(r.gain_min)} gagnées</b> par rapport à ${r.heure_souhaitee}` : " — pas besoin de décaler"} ${r.jour !== "normal" ? SIM : ""}</div>` : "";
  const lab = r.courbe.map(c => c.creneau);
  try {
  if (graphique) graphique.destroy();
  graphique = new Chart($("courbe"), { type: "line",
    data: { labels: lab, datasets: [
      { label: "Jour normal", data: r.courbe.map(c => c.normal), borderColor: "#2e8b57", backgroundColor: "#2e8b5733", tension: .3, pointRadius: 0 },
      { label: `Jour de match (simulation, ${r.scenario_compare ? r.scenario_compare.heure_coup_envoi : ""})`, data: r.courbe.map(c => c.match), borderColor: "#c62828", backgroundColor: "#c6282833", tension: .3, pointRadius: 0 }] },
    options: { maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
      scales: { y: { title: { display: true, text: "durée (min)" } } }, plugins: { legend: { labels: { boxWidth: 12 } } } } });
  } catch (e) { console.warn("graphique indisponible", e); }
  $("e5_alts").innerHTML = r.alternatives.map(a => `<div class="opt"><div class="tete"><span class="nom">${esc(a.titre)}</span>${a.classe ? badge(a.classe) : ""}</div>
     <div class="chiffres">${a.duree_min != null ? `<span>⏱ <b>${mn(a.duree_min)}</b></span><span>💰 ${a.cout_mad} MAD</span>` : `<span>${esc(a.detail || "")}</span>`}</div></div>`).join("");
  const k = Math.max(0, Math.min(35, Math.round(((+r.heure_souhaitee.slice(0, 2)) * 60 + (+r.heure_souhaitee.slice(3)) - 360) / 30)));
  $("e5_cr").value = k; $("e5_cr_val").textContent = creneau(k);
  etat.itineraireHabitant = r.itineraire;
  await carteCharge();
  $("e5_source").innerHTML = `Sources : ${esc(r.sources.trafic_normal)} ; ${esc(r.sources.trafic_match)}.`;
}
async function carteCharge() {
  const r = await api(`/charge?date=${encodeURIComponent($("h_date").value)}&creneau=${creneau($("e5_cr").value)}`);
  $("e5_eviter").innerHTML = r.axes_a_eviter.length ? `<div class="alerte"><b>À éviter à ${r.creneau}</b> ${r.simulation ? SIM : ""}<ul class="segs">${r.axes_a_eviter.map(a =>
      `<li>${esc(a.de)} → ${esc(a.vers)} ${a.ligne ? "(" + esc(a.ligne) + ", occupation " + Math.round(a.occupation * 100) + " %)" : "(Ic " + a.indice_charge + ")"}</li>`).join("")}</ul></div>` : `<div class="info">Aucun axe chargé à ${r.creneau}.</div>`;
  try {
  const c = await carte("carte5");
  const pts = tracerCharge(c, r, 4);
  if (etat.itineraireHabitant) c.ligne(etat.itineraireHabitant.trace.map(p => [p.lat, p.lon]), "#1565c0", 3, "Mon trajet", true);
  c.cadrer(pts.filter(p => p[1] < -5.2));   // cadrage sur Tanger-Tétouan
  } catch (e) { console.warn("carte indisponible", e); }
}

/* ---------------------------------------------------------------- E6 Méthode */
async function ecranE6() {
  try {
    const e = await (await fetch(API + "/etat")).json();
    $("e6_etat").innerHTML = `<h3>État des données</h3><p>${e.noeuds} lieux, ${e.troncons} tronçons routiers, ${e.lignes} lignes, ${e.scenarios} scénarios ; durées Google calées : ${e.calage_google}.</p>` +
      (e.avertissements.length ? `<div class="alerte">${e.avertissements.map(esc).join("<br>")}</div>` : "") +
      `<p class="petit">Code : GitHub (lien à ajouter) · © OpenStreetMap contributors · Google · HCP (direction régionale TTA).</p>`;
  } catch (x) {}
}

/* ---------------------------------------------------------------- session, comptes et nouveaux écrans */
const svg = p => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;
const ICO = {
  accueil: svg('<path d="M4 11l8-7 8 7"/><path d="M6 10v9h12v-9"/>'),
  loger: svg('<path d="M3 18v-8"/><path d="M3 14h18v4"/><path d="M21 14v-2a3 3 0 0 0-3-3h-7v5"/><circle cx="7" cy="11" r="1.5"/>'),
  trajets: svg('<circle cx="6" cy="18" r="2"/><circle cx="18" cy="6" r="2"/><path d="M8 18h6a3 3 0 0 0 0-6H10a3 3 0 0 1 0-6h6"/>'),
  carte: svg('<path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2-6-2z"/><path d="M9 4v14M15 6v14"/>'),
  profil: svg('<circle cx="12" cy="8" r="4"/><path d="M4 20c1-4 4-6 8-6s7 2 8 6"/>'),
};
let USER = null, TRAJETS = [], PREFS = null, roleInscription = "visiteur", roleProfil = "visiteur";
const token = () => { try { return localStorage.getItem("dm_token"); } catch (e) { return null; } };
let tToast = null;
function toast(m) { const t = $("toast"); t.textContent = m; t.classList.add("on"); clearTimeout(tToast); tToast = setTimeout(() => t.classList.remove("on"), 3200); }
async function auth(chemin, methode = "GET", corps) {
  const r = await fetch(API + chemin, { method: methode, headers: { "Content-Type": "application/json", ...(token() ? { Authorization: "Bearer " + token() } : {}) },
                                        body: corps ? JSON.stringify(corps) : undefined });
  let d = {}; try { d = await r.json(); } catch (e) {}
  if (r.status === 401 && token() && !chemin.startsWith("/auth/")) sortir();
  if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : "Vérifiez les champs saisis");
  return d;
}
function construireNav() {
  const v = USER && USER.role === "visiteur";
  const items = [["E0", "accueil", "Accueil"], [v ? "E1" : "E4", v ? "loger" : "trajets", v ? "Loger" : "Trajets"], ["E7", "carte", "Carte"], ["E8", "profil", "Profil"]];
  $("barre").innerHTML = items.map(([e, i, t]) => `<button data-e="${e}" onclick="go('${e}')">${ICO[i]}<span>${t}</span></button>`).join("");
}
function majNav(e) {
  const v = USER && USER.role === "visiteur";
  const groupe = { E1: "E1", E2: "E1", E3: "E1", E4: "E4", E5: "E4", E6: "E8" }[e] || e;
  const cible = (groupe === "E1" || groupe === "E4") ? (v ? "E1" : "E4") : groupe;
  document.querySelectorAll("#barre button").forEach(b => b.classList.toggle("on", b.dataset.e === cible));
}
function appliquerPrefs() {
  if (!PREFS) return;
  if (PREFS.budget_nuit != null) { $("v_bn").value = PREFS.budget_nuit; $("v_bn_val").textContent = PREFS.budget_nuit; }
  if (PREFS.budget_trajet != null) { $("v_bt").value = PREFS.budget_trajet; $("v_bt_val").textContent = PREFS.budget_trajet; }
  if (PREFS.ville_depart) $("v_orig").value = PREFS.ville_depart;
  if (PREFS.personnes) $("v_pers").value = PREFS.personnes;
  if (PREFS.nuits) $("v_nuits").value = PREFS.nuits;
}
async function ouvrirSession(anime) {
  const u = await auth("/moi");
  USER = { id: u.id, nom: u.nom, email: u.email, role: u.role }; PREFS = u.preferences;
  document.body.classList.add("connecte");
  $("avatar").textContent = u.nom.trim().charAt(0).toUpperCase();
  construireNav();
  try { TRAJETS = await auth("/moi/trajets"); } catch (e) { TRAJETS = []; }
  appliquerPrefs();
  if (anime) {
    const b = $("bienvenue"); b.innerHTML = `Bienvenue, ${esc(u.nom.split(" ")[0])}<small>${u.role === "visiteur" ? "Préparons votre visite" : "Évitons les bouchons"}</small>`;
    b.classList.add("on"); setTimeout(() => b.classList.remove("on"), 1300);
  }
  go("E0");
}
async function initSession() {
  if (!token()) return go("A0");
  try { await ouvrirSession(false); } catch (e) { sortir(); }
}
function sortir() {
  try { localStorage.removeItem("dm_token"); } catch (e) {}
  USER = null; TRAJETS = []; PREFS = null; document.body.classList.remove("connecte"); go("A0");
}
async function deconnexion() { try { await auth("/auth/deconnexion", "POST"); } catch (e) {} $("menu_avatar").classList.remove("on"); sortir(); }
function menuAvatar() { $("menu_avatar").classList.toggle("on"); }
document.addEventListener("click", ev => { if (!ev.target.closest("#avatar") && !ev.target.closest("#menu_avatar")) $("menu_avatar").classList.remove("on"); });
function oeil(id, btn) { const i = $(id); i.type = i.type === "password" ? "text" : "password"; btn.textContent = i.type === "password" ? "Voir" : "Cacher"; }
function mdpOublie() { toast("Réinitialisation par e-mail bientôt disponible"); }
function erreurs(m) { Object.entries(m).forEach(([k, v]) => { $(k).textContent = v || ""; }); return Object.values(m).every(v => !v); }
async function inscription(ev) {
  ev.preventDefault();
  const nom = $("i_nom").value.trim(), email = $("i_email").value.trim(), mdp = $("i_mdp").value;
  if (!erreurs({ i_nom_err: nom.length < 2 ? "Entrez votre nom" : "", i_email_err: /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) ? "" : "E-mail invalide",
                 i_mdp_err: mdp.length < 8 ? "8 caractères minimum" : "" })) return false;
  try {
    const r = await auth("/auth/inscription", "POST", { nom, email, mot_de_passe: mdp, role: roleInscription });
    localStorage.setItem("dm_token", r.token); await ouvrirSession(true);
  } catch (e) { erreurs({ i_email_err: e.message }); }
  return false;
}
async function connexion(ev) {
  ev.preventDefault();
  const email = $("c_email").value.trim(), mdp = $("c_mdp").value;
  if (!erreurs({ c_email_err: email ? "" : "Entrez votre e-mail", c_mdp_err: mdp ? "" : "Entrez votre mot de passe" })) return false;
  try {
    const r = await auth("/auth/connexion", "POST", { email, mot_de_passe: mdp });
    localStorage.setItem("dm_token", r.token); await ouvrirSession(true);
  } catch (e) { erreurs({ c_mdp_err: e.message }); }
  return false;
}
$("roles").addEventListener("click", ev => {
  const b = ev.target.closest(".role"); if (!b) return;
  roleInscription = b.dataset.role; document.querySelectorAll("#roles .role").forEach(x => x.classList.toggle("on", x === b));
});
$("p_role").addEventListener("click", ev => {
  const b = ev.target.closest("button"); if (!b) return; roleProfil = b.dataset.role; majRoleProfil();
});
function majRoleProfil() {
  document.querySelectorAll("#p_role button").forEach(x => x.classList.toggle("on", x.dataset.role === roleProfil));
  $("p_prefs").style.display = roleProfil === "visiteur" ? "block" : "none";
}
function ecranE8() {
  $("p_avatar").textContent = USER.nom.trim().charAt(0).toUpperCase(); $("p_nom").textContent = USER.nom; $("p_email").textContent = USER.email;
  roleProfil = USER.role; majRoleProfil();
  $("p_bn").value = PREFS?.budget_nuit ?? ""; $("p_bt").value = PREFS?.budget_trajet ?? ""; $("p_ville").value = PREFS?.ville_depart ?? "";
}
async function sauverProfil() {
  try {
    await auth("/moi", "PUT", { role: roleProfil });
    if (roleProfil === "visiteur") {
      const p = { budget_nuit: $("p_bn").value === "" ? null : +$("p_bn").value, budget_trajet: $("p_bt").value === "" ? null : +$("p_bt").value,
                  ville_depart: $("p_ville").value || null, personnes: PREFS?.personnes ?? null, nuits: PREFS?.nuits ?? null };
      await auth("/moi/preferences", "PUT", p); PREFS = p; appliquerPrefs();
    }
    USER.role = roleProfil; construireNav(); toast("Enregistré"); go("E0");
  } catch (e) { toast(e.message); }
}
const jourCourt = d => new Date(d + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "long" });
const decaler = (h, d) => { const m = Math.max(360, Math.min(1410, (+h.slice(0, 2)) * 60 + (+h.slice(3)) + d)); return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; };
async function ecranE0() {
  const box = $("e0_contenu"), s = SCENARIOS[0], prenom = esc(USER.nom.split(" ")[0]);
  const bonjour = `<h2>Bonjour ${prenom}</h2>`;
  if (USER.role === "visiteur") {
    box.innerHTML = bonjour + (s ? `<div class="hero"><div class="etiq">Prochain match</div><div class="grand">${jourCourt(s.date)} <span class="jaune">${s.heure_coup_envoi}</span></div>
      <div class="ligne">Grand Stade de Tanger</div><button onclick="go('E1')">Planifier ma visite</button></div>` : "") +
      `<button class="secondaire-btn" onclick="go('E7')">Voir un trajet sur la carte</button>`;
    return;
  }
  const t = TRAJETS[0];
  if (!t) { box.innerHTML = bonjour + `<div class="vide">${ICO.trajets}<p>Ajoutez un trajet pour savoir quand partir</p></div><button class="principal" onclick="go('E4')">Ajouter un trajet</button>`; return; }
  box.innerHTML = bonjour + `<div class="squelette"></div>`;
  try {
    const r = await fetch(API + "/habitant/creneaux", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ origine: idLieu(t.origine), destination: idLieu(t.destination), date: s?.date, fenetre_debut: decaler(t.heure, -120), fenetre_fin: decaler(t.heure, 120),
                             heure_souhaitee: t.heure, mode: t.mode }) }).then(x => x.json());
    const b = r.meilleur_creneau;
    if (!document.querySelector("#E0.actif")) return;
    box.innerHTML = bonjour + `<div class="hero"><div class="etiq">Jour de match${s ? " · " + jourCourt(s.date) : ""}</div>
      <div class="grand">${b ? `Partez à <span class="jaune">${b.creneau}</span>` : "Départ inchangé"}</div>
      <div class="ligne">${esc(t.origine)} → ${esc(t.destination)}</div>
      <div class="ligne">${r.gain_min > 0 ? `${mn(r.gain_min)} gagnées` : "Pas besoin de décaler"}</div>
      <button onclick="voirTrajet(0)">Voir le détail</button></div>
      <button class="secondaire-btn" onclick="go('E4')">Mes trajets</button>`;
  } catch (e) { box.innerHTML = bonjour + `<div class="vide"><p>Calcul indisponible</p></div><button class="principal" onclick="go('E4')">Mes trajets</button>`; }
}
async function ecranE7() {
  const v = etat.visite;
  if (!$("m_dest").value) $("m_dest").value = nomLieu(v ? v.destination : "stade_tanger");
  c7vide();
  if ($("v_orig").value.trim()) trajetCarte();
}
async function c7vide() { try { const c = await carte("carte7"); c.cadrer([[35.80, -5.95], [35.55, -5.30]]); } catch (e) {} $("e7_resume").innerHTML = ""; $("e7_trafic").checked = false; }
async function trajetCarte() {
  const orig = idLieu($("v_orig").value), dest = idLieu($("m_dest").value) || "stade_tanger";
  if (!orig) { toast("Dites d'où vous partez"); return; }
  const v = etat.visite || { date: SCENARIOS[0]?.date, heure_arrivee: $("v_heure").value || "18:30", budget_transport: 60, voiture: false, personnes: 1 };
  const r = await api("/visiteur/transport", { origine: orig, destination: dest, date: v.date, heure_arrivee: v.heure_arrivee,
                                               budget_transport: v.budget_transport, voiture: v.voiture, personnes: v.personnes });
  const reco = r.recommande;
  $("e7_resume").innerHTML = reco ? carteOption(reco, true) : `<div class="alerte">Aucun trajet trouvé.</div>`;
  $("e7_trafic").checked = false;
  const c = await carte("carte7"); const j = c.jeton;
  if (!reco) return;
  const tr = reco.trace.map(p => [p.lat, p.lon]);
  const parId = Object.fromEntries(reco.trace.map(p => [nomLieu(p.id), [p.lat, p.lon]]));
  c.cadrer(tr);
  c.point(tr[0][0], tr[0][1], `Départ : ${esc(r.origine)}`); c.point(tr[tr.length - 1][0], tr[tr.length - 1][1], `Arrivée : ${esc(r.destination)}`);
  etat.carte7 = { date: v.date, depart: reco.heure_depart || v.heure_arrivee };
  for (const sg of reco.segments) {
    if (c.jeton !== j) break;
    const pts = sg.arrets.map(n => parId[n]).filter(Boolean); if (pts.length < 2) continue;
    await c.anim(pts, COUL[classeSegment(sg)], 7, `<b>${esc(sg.nom_mode)}</b> · ${mn(sg.temps)}`, sg.mode === "marche");
  }
}
async function traficE7() {
  const c = CARTES["carte7"]; if (!c) return;
  (c.trafic || []).forEach(o => c.google ? o.setMap(null) : c.m.removeLayer(o)); c.trafic = [];
  if (!$("e7_trafic").checked) return;
  const e = etat.carte7 || { date: SCENARIOS[0]?.date, depart: "18:00" };
  const h = e.depart.split(":").map(Number); const cr = `${String(h[0]).padStart(2, "0")}:${h[1] >= 30 ? "30" : "00"}`;
  const r = await api(`/charge?date=${encodeURIComponent(e.date)}&creneau=${cr}`);
  const avant = c.objs.length; tracerCharge(c, r, 4); c.trafic = c.objs.splice(avant);
  if (!c.trafic.length) toast("Pas de bouchon à cette heure");
}

demarrer().then(initSession).catch(e => { console.error(e); go("A0"); });
