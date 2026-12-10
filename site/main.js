// Site freMTPL2 : surface 3D âge du conducteur x bonus-malus, hauteur = fréquence ou prime pure (A ou B).
// Tous les chiffres affichés viennent de data/surface.json, produit par site/export.py. Rien n'est saisi à la main.
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { CSS2DRenderer, CSS2DObject } from "three/addons/renderers/CSS2DRenderer.js";

const COULEURS = { frequence: "#36C5F0", a: "#4C7DFF", b: "#FF4D4D", bas: "#121A27", filet: "#222A38" };
const HAUTEUR = 6;            // hauteur du point le plus haut, en unités de scène
const DUREE_MORPH = 1300;     // ms
const DUREE_INTRO = 4800;     // ms
const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
const html = document.documentElement;
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

// ---------- Données et polices, en parallèle ----------
// Le texte est masqué par font-display: block ; on n'affiche rien avant l'arrivée des deux polices (1,5 s au plus).
const attentePolices = Promise.race([
  Promise.all([document.fonts.load('700 1em "Sora"'), document.fonts.load('400 1em "Inter"'), document.fonts.load('600 1em "Inter"')]),
  new Promise((r) => setTimeout(r, 1500)),
]);
const [D] = await Promise.all([fetch("data/surface.json").then((r) => r.json()), attentePolices]);
const P = D.portefeuille, C = D.constats;
const NA = D.ages.length, NB = D.bonusmalus.length;

// ---------- Formats français ----------
const nf = (d) => new Intl.NumberFormat("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = new Intl.NumberFormat("fr-FR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
const entier = nf(0), un = nf(1), deux = nf(2);
const fois = (v) => `×${un.format(v)}`;

// ---------- Textes ----------
const T = (id, contenu) => { $(id).innerHTML = contenu; };
$("#kicker").textContent = `freMTPL2 · ${entier.format(P.contrats)} contrats · responsabilité civile auto`;
T("#titre-hero", `Le risque monte avec le <span class="degrade">bonus-malus.</span>`);
T("#chapeau-hero",
  `Sur ${entier.format(P.contrats)} contrats, la fréquence de sinistres passe de ${pct.format(C.bonusmalus.frequence_50)} ` +
  `au bonus-malus 50 à ${pct.format(C.bonusmalus.frequence_plus_100)} au-delà de 100. Le relief montre où le risque se concentre.`);
T("#t-bm", `Une fréquence ${un.format(C.bonusmalus.ratio)} fois plus élevée au-delà de 100.`);
T("#p-bm",
  `${pct.format(C.bonusmalus.frequence_plus_100)} de sinistres par année d'exposition au-delà de 100, contre ` +
  `${pct.format(C.bonusmalus.frequence_50)} au bonus-malus 50. Sur la surface, la hauteur est cette fréquence.`);
T("#t-a", `La prime pure vaut <em class="va">${entier.format(P.prime_a)}</em> si les sinistres sans montant valent 0.`);
T("#p-a",
  `Pour ${pct.format(P.part_sans_montant)} des sinistres, aucun coût n'est connu. Les compter à 0 est l'hypothèse A, le plancher : ` +
  `${entier.format(P.prime_a)} par année d'exposition sur le portefeuille.`);
T("#t-b", `…ou <em class="vb">${entier.format(P.prime_b)}</em> s'ils coûtent comme les autres.`);
T("#p-b",
  `L'hypothèse B n'est pas démontrée : l'écart de ${entier.format(P.prime_b - P.prime_a)} est une incertitude sur les données, pas un aléa statistique. ` +
  `Elle se concentre sur les véhicules neufs, ${fois(C.neufs.ratio)}, dont ${pct.format(C.neufs.part_sans_montant)} des sinistres n'ont pas de montant.`);
T("#t-age", `Les 18-25 ans sinistrent ${un.format(C.jeunes.ratio)} fois plus que la moyenne.`);
T("#p-age",
  `${pct.format(C.jeunes.frequence)} contre ${pct.format(P.frequence)} pour le portefeuille. C'est un constat descriptif : ` +
  `il ne sépare pas l'effet de l'âge de celui du bonus-malus ou du véhicule.`);
const nTracees = D.cases.flat().filter((c) => c && c.tracee).length;
T("#m-donnees",
  `${entier.format(P.contrats)} contrats, ${entier.format(P.exposition)} années d'exposition (plafonnée à 1 an par contrat), ` +
  `${entier.format(P.sinistres)} sinistres (freMTPL2, OpenML). Le relief regroupe l'âge du conducteur en ${NA} tranches ` +
  `(de ${D.ages[0]} ans à ${D.ages[NA - 1]} ans) et le bonus-malus en ${NB} tranches (de ${D.bonusmalus[0]} à ${D.bonusmalus[NB - 1]}).`);
T("#m-montants",
  `Montants écrêtés au 99e centile par sinistre ; l'excédent est réparti à parts égales (${deux.format(D.charge_mutualisation)} ` +
  `par sinistre chiffré), ce qui conserve les primes du portefeuille. Unité monétaire de la source, hors chargements.`);
T("#m-limites",
  `Une case n'est tracée qu'à partir de ${entier.format(D.seuils.exposition_min)} années d'exposition et ${D.seuils.sinistres_chiffres_min} ` +
  `sinistres chiffrés (${nTracees} cases sur ${NA * NB}) : un trou signale une case trop peu fournie, pas une valeur nulle.`);
const HYPOTHESES = {
  a: "Hypothèse A : sinistres sans montant à 0, le plancher.",
  b: "Hypothèse B : ils coûtent comme les autres. Non démontrée.",
};

// Bande de chiffres : les valeurs animées sont des nombres, formatés à l'affichage.
const BANDE = [
  { nom: "Contrats", v: P.contrats, f: (v) => entier.format(v), sens: "contrats d'assurance auto" },
  { nom: "Fréquence", v: P.frequence, f: (v) => pct.format(v), sens: "sinistres par année d'exposition" },
  { nom: "Sans montant", v: P.part_sans_montant, f: (v) => pct.format(v), sens: "des sinistres, coût inconnu", cle: true },
  { nom: "Prime pure A", v: P.prime_a, f: (v) => entier.format(v), sens: "si les manquants valent 0", classe: "a", jauge: P.prime_a / P.prime_b },
  { nom: "Prime pure B", v: P.prime_b, f: (v) => entier.format(v), sens: `s'ils coûtent comme les autres, +${entier.format(P.prime_b - P.prime_a)}`, classe: "b", jauge: 1 },
];
$("#bande").innerHTML = BANDE.map((k, i) => `
  <li class="revele ${k.classe ?? ""} ${k.cle ? "cle" : ""}" style="--d:${i}">
    <span class="nom">${k.nom}</span>
    <span class="valeur" data-i="${i}">${k.f(reduit ? k.v : 0)}</span>
    <span class="sens">${k.sens}</span>
    ${k.jauge ? `<span class="jauge"><b style="--w:${k.jauge * 100}%"></b></span>` : ""}
  </li>`).join("");

// Mini-graphique : fréquence par âge du conducteur
const maxAge = Math.max(...C.ages.map((r) => r.frequence));
$("#barres").innerHTML = C.ages.map((r, i) => `
  <div class="rang ${i === 0 ? "cible" : ""}" style="--i:${i}">
    <span>${r.groupe}</span>
    <span class="piste"><span class="barre" style="--w:${(r.frequence / maxAge) * 100}%">${i === 0 ? `<span class="ratio">${fois(C.jeunes.ratio)}</span>` : ""}</span></span>
    <span class="val">${pct.format(r.frequence)}</span>
  </div>`).join("");

// Mini-graphique : haltères A -> B par âge du véhicule
const maxVeh = Math.max(...C.vehicules.map((r) => r.prime_b));
const echelleVeh = (v) => `${(v / maxVeh) * 92}%`;
$("#halteres").innerHTML =
  `<div class="entete"><span></span><span><span class="va">A</span> manquants à 0 · <span class="vb">B</span> au hasard</span><span>B ÷ A</span></div>` +
  C.vehicules.map((r, i) => `
  <div class="rang ${i === 0 ? "nouveau" : ""}" style="--i:${i}">
    <span>${r.groupe === "0" ? "Neuf" : `${r.groupe} ans`}</span>
    <span class="piste" style="--xa:${echelleVeh(r.prime_a)};--xb:${echelleVeh(r.prime_b)}"><span class="lien"></span><span class="pt a"></span><span class="pt b"></span></span>
    <span class="ratio">${fois(r.prime_b / r.prime_a)}</span>
  </div>`).join("");

// ---------- Scène ----------
const conteneur = $("#scene");
const petit = innerWidth < 860;
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
renderer.setClearColor(0x000000, 0);
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.VSMShadowMap;   // ombres floutées, plus douces que PCF
conteneur.appendChild(renderer.domElement);

const etiquettes = new CSS2DRenderer();
etiquettes.setSize(innerWidth, innerHeight);
Object.assign(etiquettes.domElement.style, { position: "absolute", inset: "0", pointerEvents: "none" });
conteneur.appendChild(etiquettes.domElement);

const scene = new THREE.Scene();
const monde = new THREE.Group();   // tout ce qui pivote avec le défilement et le curseur
scene.add(monde);

const camera = new THREE.PerspectiveCamera(34, innerWidth / innerHeight, 0.1, 200);
const CIBLE = new THREE.Vector3(0, 1.7, 0.4);
const POSE_FINALE = new THREE.Vector3(16, 16.5, 29);
const POSE_DEPART = new THREE.Vector3(-6, 52, 60);
camera.position.copy(reduit ? POSE_FINALE : POSE_DEPART);
camera.lookAt(CIBLE);

const controles = new OrbitControls(camera, renderer.domElement);
controles.target.copy(CIBLE);
controles.enableDamping = true;
controles.dampingFactor = 0.06;
controles.enablePan = false;
controles.enableZoom = false;                 // la molette sert à faire défiler la page
controles.minPolarAngle = 0.35;
controles.maxPolarAngle = Math.PI / 2 - 0.08;
controles.rotateSpeed = 0.55;
controles.enabled = reduit;
renderer.domElement.style.touchAction = "pan-y";   // défilement vertical conservé au doigt

// Cadrage : sur grand écran la surface est repoussée à droite du texte ; sur mobile, vers le bas.
function cadrer() {
  const W = innerWidth, H = innerHeight, ratio = W / H;
  renderer.setSize(W, H);
  etiquettes.setSize(W, H);
  camera.aspect = ratio;
  camera.fov = ratio >= 1.3 ? 34 : 34 + (1.3 - ratio) * 38;   // champ élargi sur écran étroit : la surface y tient
  decaler();
}
function decaler() {
  const W = innerWidth, H = innerHeight;
  if (W >= 1000) camera.setViewOffset(W, H, -W * 0.12, -H * 0.02, W, H);
  else {
    // petit écran : la surface est sous le texte dans le hero, puis remonte vers le haut quand les cartes (en bas d'écran) arrivent
    const t = Math.min(1, scrollY / (H * 0.8));
    const bas = W >= 700 ? -0.2 : -0.3, haut = W >= 700 ? 0.02 : 0.06;
    camera.setViewOffset(W, H, W >= 700 ? -W * 0.02 : 0, H * (bas + (haut - bas) * t), W, H);
  }
  camera.updateProjectionMatrix();
  sale = true;
}

// ---------- Lumières ----------
scene.add(new THREE.HemisphereLight(0xb8c6de, 0x0b0e13, 0.6));
const cle = new THREE.DirectionalLight(0xfff1e2, 2.6);
cle.position.set(-9, 18, 10);
cle.castShadow = true;
cle.shadow.mapSize.set(petit ? 1024 : 2048, petit ? 1024 : 2048);
Object.assign(cle.shadow.camera, { left: -17, right: 17, top: 17, bottom: -17, near: 1, far: 60 });
cle.shadow.radius = 9;
cle.shadow.blurSamples = 20;
cle.shadow.bias = -0.0004;
cle.shadow.normalBias = 0.03;
scene.add(cle);
const contre = new THREE.DirectionalLight(COULEURS.frequence, 1.1);   // liseré cyan par l'arrière
contre.position.set(10, 5, -14);
scene.add(contre);
const appoint = new THREE.DirectionalLight(0x8fa6c8, 0.4);
appoint.position.set(14, 6, 12);
scene.add(appoint);

// ---------- Sol : halo + receveur d'ombres, sans fond opaque ----------
const L = NA, P_ = NB;
const x0 = -L / 2, z0 = P_ / 2;
const xCoin = (ci) => x0 + ci;
const zCoin = (cj) => z0 - cj;

const toile = document.createElement("canvas");
toile.width = toile.height = 256;
const g2 = toile.getContext("2d");
const degrade = g2.createRadialGradient(128, 128, 0, 128, 128, 128);
degrade.addColorStop(0, "rgba(54,197,240,0.20)");
degrade.addColorStop(0.45, "rgba(54,197,240,0.07)");
degrade.addColorStop(1, "rgba(54,197,240,0)");
g2.fillStyle = degrade; g2.fillRect(0, 0, 256, 256);
const halo = new THREE.Mesh(
  new THREE.CircleGeometry(21, 64),
  new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(toile), transparent: true, depthWrite: false }),
);
halo.rotation.x = -Math.PI / 2; halo.position.y = -0.02;
monde.add(halo);

const sol = new THREE.Mesh(new THREE.CircleGeometry(30, 48), new THREE.ShadowMaterial({ opacity: 0.6 }));
sol.rotation.x = -Math.PI / 2;
sol.receiveShadow = true;
monde.add(sol);

const traitsSol = [];
for (let ci = 0; ci <= NA; ci++) traitsSol.push(xCoin(ci), 0.002, zCoin(0), xCoin(ci), 0.002, zCoin(NB));
for (let cj = 0; cj <= NB; cj++) traitsSol.push(xCoin(0), 0.002, zCoin(cj), xCoin(NA), 0.002, zCoin(cj));
monde.add(new THREE.LineSegments(
  new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(traitsSol, 3)),
  new THREE.LineBasicMaterial({ color: COULEURS.filet, transparent: true, opacity: 0.9 }),
));

// ---------- Surface ----------
// Un sommet à chaque coin de case (moyenne des cases voisines tracées) et un au centre (valeur exacte de la case).
// Chaque case tracée = 4 triangles en éventail autour de son centre.
const tracee = (i, j) => i >= 0 && j >= 0 && i < NA && j < NB && D.cases[i][j] && D.cases[i][j].tracee;
const nCoins = (NA + 1) * (NB + 1);
const idCoin = (ci, cj) => ci * (NB + 1) + cj;
const idCentre = (i, j) => nCoins + i * NB + j;
const nSommets = nCoins + NA * NB;

const METRIQUES = ["frequence", "prime_a", "prime_b"];
const traces = D.cases.flat().filter((c) => c && c.tracee);
const maxPrime = Math.max(...traces.flatMap((c) => [c.prime_a, c.prime_b]));
const echelle = { frequence: Math.max(...traces.map((c) => c.frequence)), prime_a: maxPrime, prime_b: maxPrime };  // A et B partagent l'échelle

const hauteurs = {};
for (const m of METRIQUES) {
  const h = new Float32Array(nSommets);
  for (let ci = 0; ci <= NA; ci++) for (let cj = 0; cj <= NB; cj++) {
    let s = 0, n = 0;
    for (const [i, j] of [[ci - 1, cj - 1], [ci - 1, cj], [ci, cj - 1], [ci, cj]]) if (tracee(i, j)) { s += D.cases[i][j][m]; n++; }
    h[idCoin(ci, cj)] = n ? s / n / echelle[m] : 0;
  }
  for (let i = 0; i < NA; i++) for (let j = 0; j < NB; j++) h[idCentre(i, j)] = tracee(i, j) ? D.cases[i][j][m] / echelle[m] : 0;
  hauteurs[m] = h;
}

function rampe(teinte) {
  const bas = new THREE.Color(COULEURS.bas), haut = new THREE.Color(teinte), blanc = new THREE.Color("#ffffff");
  return (t) => {
    const c = bas.clone().lerp(haut, Math.min(1, t * 1.35));
    return t > 0.75 ? c.lerp(blanc, (t - 0.75) * 1.2) : c;
  };
}
const RAMPES = { frequence: rampe(COULEURS.frequence), prime_a: rampe(COULEURS.a), prime_b: rampe(COULEURS.b) };
const couleurs = {};
for (const m of METRIQUES) {
  const c = new Float32Array(nSommets * 3);
  for (let k = 0; k < nSommets; k++) RAMPES[m](hauteurs[m][k]).toArray(c, k * 3);
  couleurs[m] = c;
}

const positions = new Float32Array(nSommets * 3);
for (let ci = 0; ci <= NA; ci++) for (let cj = 0; cj <= NB; cj++) {
  const k = idCoin(ci, cj); positions[k * 3] = xCoin(ci); positions[k * 3 + 2] = zCoin(cj);
}
for (let i = 0; i < NA; i++) for (let j = 0; j < NB; j++) {
  const k = idCentre(i, j); positions[k * 3] = xCoin(i + 0.5); positions[k * 3 + 2] = zCoin(j + 0.5);
}

const indices = [], faceVersCase = [], aretes = new Set();
for (let i = 0; i < NA; i++) for (let j = 0; j < NB; j++) {
  if (!tracee(i, j)) continue;
  const c = idCentre(i, j);
  const coins = [idCoin(i, j), idCoin(i + 1, j), idCoin(i + 1, j + 1), idCoin(i, j + 1)];
  for (let q = 0; q < 4; q++) {
    const a = coins[q], b = coins[(q + 1) % 4];
    indices.push(c, a, b);
    faceVersCase.push([i, j]);
    aretes.add(a < b ? `${a}-${b}` : `${b}-${a}`);
  }
}

const attrPos = new THREE.BufferAttribute(positions, 3);
const attrCouleur = new THREE.BufferAttribute(new Float32Array(nSommets * 3), 3);
const geo = new THREE.BufferGeometry();
geo.setAttribute("position", attrPos);
geo.setAttribute("color", attrCouleur);
geo.setIndex(indices);

const surface = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({
  vertexColors: true, roughness: 0.46, metalness: 0.1, side: THREE.DoubleSide,
  polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
}));
surface.castShadow = true;
surface.receiveShadow = true;
monde.add(surface);

const geoFilets = new THREE.BufferGeometry();
geoFilets.setAttribute("position", attrPos);
geoFilets.setIndex([...aretes].flatMap((s) => s.split("-").map(Number)));
monde.add(new THREE.LineSegments(geoFilets, new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.07, depthWrite: false })));

// ---------- Morphing ----------
let vue = "frequence";       // "frequence" | "prime"
let hypothese = "a";
const metriqueCourante = () => (vue === "frequence" ? "frequence" : `prime_${hypothese}`);
const hCourante = new Float32Array(hauteurs.frequence);
const cCourante = new Float32Array(couleurs.frequence);
let morph = null;
let sale = true;             // rendu à la demande : rien n'est dessiné tant que rien ne bouge

function appliquer(h, c) {
  for (let k = 0; k < nSommets; k++) positions[k * 3 + 1] = h[k] * HAUTEUR;
  attrCouleur.array.set(c);
  attrPos.needsUpdate = true;
  attrCouleur.needsUpdate = true;
  geo.computeVertexNormals();
  geo.computeBoundingSphere();
  sale = true;
}
appliquer(hCourante, cCourante);

function morpherVers(m) {
  if (reduit) { hCourante.set(hauteurs[m]); cCourante.set(couleurs[m]); appliquer(hCourante, cCourante); majEchelle(); return; }
  morph = { h0: new Float32Array(hCourante), c0: new Float32Array(cCourante), m1: m, debut: performance.now() };
  majEchelle();
}
const adoucir = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
function pasMorph(maintenant) {
  if (!morph) return;
  const t = Math.min(1, (maintenant - morph.debut) / DUREE_MORPH), e = adoucir(t);
  const h1 = hauteurs[morph.m1], c1 = couleurs[morph.m1];
  for (let k = 0; k < nSommets; k++) hCourante[k] = morph.h0[k] + (h1[k] - morph.h0[k]) * e;
  for (let k = 0; k < cCourante.length; k++) cCourante[k] = morph.c0[k] + (c1[k] - morph.c0[k]) * e;
  appliquer(hCourante, cCourante);
  if (t >= 1) morph = null;
}

// ---------- Étiquettes d'axes ----------
function etiquette(texte, classe, x, y, z) {
  const div = document.createElement("div");
  div.className = `etiquette ${classe}`;
  div.textContent = texte;
  const o = new CSS2DObject(div);
  o.position.set(x, y, z);
  monde.add(o);
  return div;
}
D.ages.forEach((a, i) => { if (i % (petit ? 4 : 2) === 0) etiquette(a, "age", xCoin(i + 0.5), 0, z0 + 0.9); });
etiquette("Âge du conducteur", "axe", 0, 0, z0 + 3.2);
D.bonusmalus.forEach((b, j) => etiquette(b, "bm", xCoin(NA) + 1.1, 0, zCoin(j + 0.5)));
etiquette("Bonus-malus", "axe", xCoin(NA) + 1.1, 0, zCoin(NB) - 1.3);

const xE = xCoin(NA), zE = zCoin(NB), crans = [0.25, 0.5, 0.75, 1];
const traitsEchelle = [xE, 0, zE, xE, HAUTEUR, zE];
for (const f of crans) traitsEchelle.push(xE, f * HAUTEUR, zE, xE - 0.35, f * HAUTEUR, zE);
monde.add(new THREE.LineSegments(
  new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(traitsEchelle, 3)),
  new THREE.LineBasicMaterial({ color: "#2F3849" }),
));
const divsEchelle = crans.map((f) => etiquette("", "echelle", xE + 0.9, f * HAUTEUR, zE));
function majEchelle() {
  const m = metriqueCourante();
  crans.forEach((f, k) => { divsEchelle[k].textContent = m === "frequence" ? pct.format(f * echelle[m]) : entier.format(f * echelle[m]); });
}
majEchelle();

// ---------- Survol ----------
const infobulle = $("#infobulle");
const rayon = new THREE.Raycaster();
const souris = new THREE.Vector2();
let caseSurvolee = null, pointeur = null;

const contour = new THREE.LineLoop(
  new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(new Float32Array(12), 3)),
  new THREE.LineBasicMaterial({ color: COULEURS.frequence, depthTest: false, transparent: true }),
);
const aplomb = new THREE.Line(
  new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(new Float32Array(6), 3)),
  new THREE.LineDashedMaterial({ color: COULEURS.frequence, dashSize: 0.15, gapSize: 0.12, transparent: true, opacity: 0.7 }),
);
const point = new THREE.Mesh(new THREE.SphereGeometry(0.09, 16, 12), new THREE.MeshBasicMaterial({ color: "#ffffff" }));
contour.renderOrder = aplomb.renderOrder = 2;
contour.visible = aplomb.visible = point.visible = false;
monde.add(contour, aplomb, point);

function majSurlignage() {
  sale = true;
  if (!caseSurvolee) { contour.visible = aplomb.visible = point.visible = false; return; }
  const [i, j] = caseSurvolee;
  const cp = contour.geometry.attributes.position;
  [idCoin(i, j), idCoin(i + 1, j), idCoin(i + 1, j + 1), idCoin(i, j + 1)].forEach((k, q) => cp.setXYZ(q, positions[k * 3], positions[k * 3 + 1] + 0.02, positions[k * 3 + 2]));
  cp.needsUpdate = true;
  const c = idCentre(i, j), x = positions[c * 3], y = positions[c * 3 + 1], z = positions[c * 3 + 2];
  aplomb.geometry.attributes.position.setXYZ(0, x, y, z);
  aplomb.geometry.attributes.position.setXYZ(1, x, 0, z);
  aplomb.geometry.attributes.position.needsUpdate = true;
  aplomb.computeLineDistances();
  point.position.set(x, y, z);
  const teinte = vue === "frequence" ? COULEURS.frequence : COULEURS[hypothese];
  contour.material.color.set(teinte); aplomb.material.color.set(teinte);
  contour.visible = aplomb.visible = point.visible = true;
}

const ligne = (libelle, valeur, classe = "") => `<div class="ligne ${classe}"><span>${libelle}</span><span>${valeur}</span></div>`;
function remplirInfobulle() {
  const [i, j] = caseSurvolee, c = D.cases[i][j], m = metriqueCourante();
  const ratio = c[m] / (m === "frequence" ? P.frequence : P[m]);
  infobulle.innerHTML =
    `<div class="entete">${D.ages[i]} ans · bonus-malus ${D.bonusmalus[j]}</div>` +
    ligne("Fréquence", pct.format(c.frequence), m === "frequence" ? "actif" : "") +
    ligne("Prime pure A", deux.format(c.prime_a), m === "prime_a" ? "va actif" : "va") +
    ligne("Prime pure B", deux.format(c.prime_b), m === "prime_b" ? "vb actif" : "vb") +
    ligne("Écart au portefeuille", fois(ratio)) + "<hr>" +
    ligne("Exposition", `${entier.format(c.exposition)} années`) +
    ligne("Sinistres", `${entier.format(c.sinistres)} dont ${entier.format(c.sinistres_chiffres)} chiffrés`);
}
function placerInfobulle() {
  if (!pointeur) return;
  const w = infobulle.offsetWidth, h = infobulle.offsetHeight;
  let x = pointeur.x + 18, y = pointeur.y + 18;
  if (x + w > innerWidth - 12) x = pointeur.x - w - 18;
  if (y + h > innerHeight - 12) y = pointeur.y - h - 18;
  infobulle.style.left = `${Math.max(8, x)}px`; infobulle.style.top = `${Math.max(8, y)}px`;
}
function survoler(ev) {
  pointeur = { x: ev.clientX, y: ev.clientY };
  souris.set((ev.clientX / innerWidth) * 2 - 1, -(ev.clientY / innerHeight) * 2 + 1);
  rayon.setFromCamera(souris, camera);
  const touche = rayon.intersectObject(surface, false)[0];
  const nouvelle = touche ? faceVersCase[touche.faceIndex] : null;
  if (nouvelle?.[0] !== caseSurvolee?.[0] || nouvelle?.[1] !== caseSurvolee?.[1]) {
    caseSurvolee = nouvelle;
    if (caseSurvolee) remplirInfobulle();
    majSurlignage();
  }
  infobulle.hidden = !caseSurvolee;
  renderer.domElement.style.cursor = caseSurvolee ? "crosshair" : "grab";
  if (caseSurvolee) placerInfobulle();
}
function oublier() { caseSurvolee = null; infobulle.hidden = true; majSurlignage(); }
infobulle.hidden = true;
renderer.domElement.addEventListener("pointermove", survoler);
renderer.domElement.addEventListener("pointerdown", (ev) => { if (ev.pointerType === "touch") survoler(ev); });
renderer.domElement.addEventListener("pointerleave", oublier);

// ---------- État partagé : défilement narratif et barre d'outils ----------
const barre = $("#barre-outils"), boutonAB = $("#ab"), texteHyp = $("#hypothese");
const boutonsVue = $$("[data-vue-btn]");
barre.inert = true;

function majBarre() {
  boutonAB.hidden = texteHyp.hidden = vue !== "prime";
  boutonAB.dataset.etat = hypothese;
  boutonAB.setAttribute("aria-label", hypothese === "a" ? "Passer à l'hypothèse B" : "Revenir à l'hypothèse A");
  texteHyp.textContent = HYPOTHESES[hypothese];
  boutonsVue.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.vueBtn === vue)));
}
function setEtat(v, h = "a") {
  if (v === vue && (v === "frequence" || h === hypothese)) return;
  vue = v; hypothese = h;
  majBarre();
  morpherVers(metriqueCourante());
  if (caseSurvolee) remplirInfobulle();
}
boutonsVue.forEach((b) => b.addEventListener("click", () => setEtat(b.dataset.vueBtn, "a")));
boutonAB.addEventListener("click", () => setEtat("prime", hypothese === "a" ? "b" : "a"));
majBarre();

// vue initiale partageable : ?vue=prime&h=b
const parametres = new URLSearchParams(location.search);
if (parametres.get("vue") === "prime") {
  vue = "prime"; hypothese = parametres.get("h") === "b" ? "b" : "a";
  hCourante.set(hauteurs[metriqueCourante()]); cCourante.set(couleurs[metriqueCourante()]);
  appliquer(hCourante, cCourante); majEchelle(); majBarre();
}

// la section au centre de l'écran décide de la vue
const ioVues = new IntersectionObserver((entrees) => {
  for (const e of entrees) if (e.isIntersecting) setEtat(e.target.dataset.vue, e.target.dataset.h ?? "a");
}, { rootMargin: "-50% 0px -50% 0px" });
$$("[data-vue]").forEach((s) => ioVues.observe(s));

// la barre d'outils n'apparaît que dans la section « Explorer »
new IntersectionObserver(([e]) => {
  barre.classList.toggle("visible", e.isIntersecting);
  barre.inert = !e.isIntersecting;
  barre.setAttribute("aria-hidden", String(!e.isIntersecting));
}, { rootMargin: "-55% 0px 0px 0px" }).observe($("[data-explorer]"));

// ---------- Révélations et compteurs ----------
function compter(li) {
  const el = $(".valeur", li), k = BANDE[+el.dataset.i];
  if (reduit) { el.textContent = k.f(k.v); return; }
  const debut = performance.now(), duree = 1700;
  const pas = (t) => {
    const p = Math.min(1, (t - debut) / duree), e = p === 1 ? 1 : 1 - Math.pow(2, -10 * p);   // sortie exponentielle
    el.textContent = k.f(k.v * e);
    if (p < 1) requestAnimationFrame(pas);
  };
  requestAnimationFrame(pas);
}
const ioRevele = new IntersectionObserver((entrees) => {
  for (const e of entrees) {
    if (!e.isIntersecting) continue;
    e.target.classList.add("vu");
    if (e.target.closest("#bande")) compter(e.target);
    ioRevele.unobserve(e.target);
  }
}, { threshold: 0.25, rootMargin: "0px 0px -6% 0px" });
$$(".revele, .barres, .halteres").forEach((el) => ioRevele.observe(el));

// halo qui suit le curseur sur les cartes
$$(".carte").forEach((c) => c.addEventListener("pointermove", (ev) => {
  const r = c.getBoundingClientRect();
  c.style.setProperty("--mx", `${ev.clientX - r.left}px`); c.style.setProperty("--my", `${ev.clientY - r.top}px`);
}));

// ---------- Réactions au défilement et au curseur ----------
const cible = { yaw: 0, tx: 0, ty: 0 }, courant = { yaw: 0, tx: 0, ty: 0 };
const progression = $("#progression");
function surDefilement() {
  const max = document.documentElement.scrollHeight - innerHeight;
  const p = max > 0 ? Math.min(1, Math.max(0, scrollY / max)) : 0;
  progression.style.setProperty("--p", p.toFixed(4));
  if (innerWidth < 1000) decaler();   // le cadrage des petits écrans suit le défilement du hero
  cible.yaw = -0.2 + p * 0.7;              // la surface pivote lentement pendant la lecture (limitée : vue de côté, les étiquettes se chevauchent)
  if (!reduit) { if (caseSurvolee) oublier(); sale = true; }
}
addEventListener("scroll", surDefilement, { passive: true });
if (!reduit) addEventListener("pointermove", (ev) => {
  if (ev.pointerType !== "mouse") return;
  cible.tx = (ev.clientX / innerWidth - 0.5) * 0.16;    // inclinaison très légère vers le curseur
  cible.ty = (ev.clientY / innerHeight - 0.5) * 0.07;
});
surDefilement();
courant.yaw = cible.yaw;
monde.rotation.y = courant.yaw;

// ---------- Arrivée de caméra ----------
let intro = reduit ? null : { debut: null };
const finirIntro = () => { intro = null; controles.enabled = true; };
renderer.domElement.addEventListener("pointerdown", () => { if (intro) finirIntro(); });
function pasIntro(maintenant) {
  if (!intro) return;
  if (intro.debut === null) intro.debut = maintenant;
  const t = Math.min(1, (maintenant - intro.debut) / DUREE_INTRO);
  const e = 1 - Math.pow(1 - t, 4);                       // décélération longue
  camera.position.lerpVectors(POSE_DEPART, POSE_FINALE, e);
  camera.position.x += Math.sin(e * Math.PI) * -6;        // léger arc autour de la surface
  camera.lookAt(CIBLE);
  if (t >= 1) finirIntro();
}

// ---------- Boucle : on ne dessine que si quelque chose a changé ----------
controles.addEventListener("change", () => { sale = true; });
addEventListener("resize", cadrer);
cadrer();

renderer.setAnimationLoop((maintenant) => {
  pasIntro(maintenant);
  pasMorph(maintenant);
  const ressort = reduit ? 1 : 0.07;
  for (const k of ["yaw", "tx", "ty"]) {
    const ecart = cible[k] - courant[k];
    if (Math.abs(ecart) > 1e-4) { courant[k] += ecart * ressort; sale = true; } else courant[k] = cible[k];
  }
  monde.rotation.set(courant.ty, courant.yaw + courant.tx, 0);
  if (!intro) controles.update();
  if (intro || morph) sale = true;
  if (morph && caseSurvolee) majSurlignage();
  if (!sale) return;
  sale = false;
  renderer.render(scene, camera);
  etiquettes.render(scene, camera);
});

// ---------- Prêt : le hero se révèle une fois polices et scène en place ----------
html.classList.add("pret");
requestAnimationFrame(() => requestAnimationFrame(() => {
  $$(".hero .revele").forEach((el) => el.classList.add("vu"));
}));
