import { attachBreakableCover } from "./cover-break.js";
import { confirmAction } from "./confirm.js";
import { api, account, authenticatedResponse, confirmLogout, notice, requireAccount, session } from "./session.js";
import { engineFrame } from "./runtime.js";
import { clearFace, faceImage, fittingPortrait, restoreFace } from "./cat-face.js";

const $ = id => document.getElementById(id);
const steps = ["dimensionStep", "templateStep", "editStep", "resultStep", "libraryStep"];
const runner = { id: "trash-dash", name: "Trash Dash", art: "/art/trash-dash", locked: ["Дрифт-клуб", "Башня облаков"] };
let previewActive = false;
const draftKey = "playkit.runner.draft.v1";
const newKey = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2, "0")).join("");
let visit = newKey(), publicationKey = newKey(), screen = "dimensionStep", currentResult, editing = null;
let dirty = false, restoringHistory = false, listRequest = 0, publishing = false, draftOwner = null;
let navigation = 0, editRequest = 0, changes = 0, needsDraftLogin = false;
const icon = name => '<svg class="icon" aria-hidden="true"><use href="/static/icons.svg#' + name + '"/></svg>';
function show(step) {
  navigation++;
  if ($("missingFace").open) $("missingFace").close();
  screen = step;
  if (step !== "editStep") { $("phone").replaceChildren(); previewActive = false; }
  for (const id of steps) $(id).hidden = id !== step;
  $("homeNav").classList.toggle("nav-on", step !== "libraryStep");
  $("libraryNav").classList.toggle("nav-on", step === "libraryStep");
  for (const nav of [$("homeNav"), $("libraryNav")]) {
    if (nav.classList.contains("nav-on")) nav.setAttribute("aria-current", "page");
    else nav.removeAttribute("aria-current");
  }
  const state = { visit, step, editSlug: step === "editStep" ? editing?.slug : null, result: step === "resultStep" ? currentResult : null };
  if (restoringHistory) history.replaceState(state, "");
  else if (history.state?.step !== step || history.state?.visit !== visit) history.pushState(state, "");
  const heading = $(step).querySelector("h1");
  heading.tabIndex = -1;
  heading.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}
function saveDraft() {
  changes++;
  dirty = true;
  cacheDraft();
}
function cacheDraft() {
  const title = $("gameTitle").value;
  $("draftName").textContent = title.trim() || runner.name;
  $("draftLabel").textContent = dirty ? "Черновик в этой вкладке" : "Опубликованная игра";
  $("draftBar").hidden = !dirty && !editing;
  try {
    if (dirty) sessionStorage.setItem(draftKey, JSON.stringify({ owner: draftOwner, title, character: settings().character, face: faceImage(), publicationKey, editing }));
    else sessionStorage.removeItem(draftKey);
  } catch { /* The draft remains editable in memory when storage is unavailable. */ }
}
function resetDraft() {
  dirty = false; editing = null; needsDraftLogin = false; publicationKey = newKey();
  clearFace(); $("settings").reset(); $("gameTitle").value = runner.name;
  $("gameTitle").setCustomValidity(""); cacheDraft();
}
async function recoverDraft() {
  let draft;
  try { draft = JSON.parse(sessionStorage.getItem(draftKey)); } catch { return; }
  if (!draft || dirty) return;
  if (draft.owner && !account) {
    needsDraftLogin = true; $("draftBar").hidden = false;
    $("draftName").textContent = "Войди, чтобы продолжить работу";
    return;
  }
  needsDraftLogin = false;
  if (draft.owner && draft.owner !== account) { resetDraft(); return; }
  $("gameTitle").value = typeof draft.title === "string" ? draft.title.slice(0, 80) : runner.name;
  const hero = draft.character === "Rubbish Raccoon" ? draft.character : "Trash Cat";
  document.querySelector('input[name="character"][value="' + hero + '"]').checked = true;
  dirty = true;
  if (draft.owner === account && account && typeof draft.editing?.slug === "string" && typeof draft.editing.revision === "string") editing = draft.editing;
  publicationKey = /^[0-9a-f]{32}$/.test(draft.publicationKey) ? draft.publicationKey : newKey();
  await restoreFace(draft.face);
  if (dirty) { cacheDraft(); if (screen === "editStep") staticPreview(); }
}
async function library() {
  show("libraryStep");
  const list = $("libraryList");
  const id = ++listRequest;
  list.textContent = "Загружаем игры…"; list.setAttribute("aria-busy", "true");
  try {
    const { games } = await api("/api/games");
    if (id !== listRequest || screen !== "libraryStep") return;
    list.replaceChildren();
    if (!games.length) {
      const empty = document.createElement("p"); empty.className = "empty";
      empty.textContent = "Пока нет опубликованных игр. Нажми «Новая игра», чтобы собрать первую."; list.append(empty); return;
    }
    for (const game of games) {
      const row = document.createElement("div"); row.className = "game-row";
      const info = document.createElement("div"), name = document.createElement("strong"), type = document.createElement("small");
      name.textContent = game.title;
      type.textContent = {"trash-dash": "Trash Dash · 3D", "gem-hunter-match": "Gem Hunter Match · 2D", "color-switch": "Color Switch · 2D"}[game.template];
      info.append(name, type);
      const link = document.createElement("a"); link.className = "secondary"; link.href = "/play/" + game.slug; link.target = "_blank"; link.rel = "noopener"; link.textContent = "Играть";
      const share = document.createElement("button"); share.className = "quiet"; share.textContent = "Ссылки";
      share.onclick = () => result(game.slug, game.title, false);
      row.append(info);
      if (game.template === runner.id) {
        const edit = document.createElement("button"); edit.className = "quiet"; edit.textContent = "Редактировать";
        edit.onclick = async () => {
          edit.disabled = true; edit.textContent = "Открываем…";
          try { await requestEdit(game.slug); }
          finally { edit.disabled = false; edit.textContent = "Редактировать"; }
        };
        row.append(edit);
      }
      row.append(share, link); list.append(row);
    }
  } catch (err) {
    if (id !== listRequest || screen !== "libraryStep") return;
    const box = document.createElement("div"), text = document.createElement("p"), retry = document.createElement("button");
    box.className = "library-state"; text.textContent = err.message;
    retry.className = "secondary"; retry.textContent = "Попробовать снова";
    retry.onclick = openLibrary; box.append(text, retry); list.replaceChildren(box);
  } finally { if (id === listRequest) list.removeAttribute("aria-busy"); }
}
async function openLibrary() { if (await requireAccount()) await library(); }
function templates() {
  const def = runner;
  const posterClass = "poster-3d";
  $("templateCards").innerHTML = '<button class="choice selected" type="button" aria-pressed="true"><span class="poster ' + posterClass + '"><img src="' + def.art + '" alt=""><span class="tick">' + icon("check") + '</span></span><span class="card-title">' + def.name + '</span></button>' +
    def.locked.map((name, i) => '<button type="button" class="choice locked" disabled aria-label="' + name + ', закрыто"><span class="poster locked-art style-' + i + '"><span>' + icon("lock") + '</span></span><span class="card-title">' + name + '</span></button>').join("");
  $("templateCards").querySelector("button").onclick = editor;
  show("templateStep");
}
function settings() {
  const character = document.querySelector('input[name="character"]:checked').value;
  const config = { character };
  if (character === "Trash Cat" && faceImage()) config.catFace = faceImage();
  return config;
}
function staticPreview() {
  const phone = $("phone");
  previewActive = false;
  $("previewBtn").innerHTML = icon("play") + " Запустить";
  phone.replaceChildren();
  $("faceFields").hidden = settings().character !== "Trash Cat";
  const hero = settings().character;
  const portrait = document.createElement("div"); portrait.className = "hero-portrait";
  const image = new Image(); image.src = "/static/art/" + (hero === "Trash Cat" ? "trash-cat.png" : "rubbish-raccoon.png"); image.alt = hero;
  const label = document.createElement("span"); label.className = "preview-hero-name"; label.textContent = hero;
  portrait.append(hero === "Trash Cat" && faceImage() ? fittingPortrait() : image); phone.append(portrait, label);
}
function editor() {
  const def = runner;
  $("editTitle").textContent = editing ? "Редактирование игры" : def.name;
  $("editContext").hidden = !editing;
  $("backTemplates").innerHTML = icon("back") + (editing ? " Мои игры" : " Шаблоны");
  $("publishGame").textContent = editing ? "Сохранить изменения" : "Опубликовать";
  $("reloadGame").hidden = true;
  $("runnerFields").hidden = false;
  $("editStatus").textContent = "";
  show("editStep"); staticPreview();
}
async function loadPublished(slug) {
  const started = visit, origin = navigation, id = ++editRequest;
  if (!(await requireAccount())) return;
  const game = await api("/api/games/" + encodeURIComponent(slug) + "/edit");
  if (started !== visit || origin !== navigation || id !== editRequest) return;
  resetDraft(); visit = newKey();
  editing = { slug: game.slug, revision: game.revision };
  $("gameTitle").value = game.title;
  const hero = game.config.character === "Rubbish Raccoon" ? "Rubbish Raccoon" : "Trash Cat";
  document.querySelector('input[name="character"][value="' + hero + '"]').checked = true;
  await restoreFace(game.config.catFace);
  if (editing?.slug === slug && origin === navigation) { cacheDraft(); editor(); }
}
function requestEdit(slug) {
  if (dirty && editing?.slug === slug) { editor(); return; }
  if (dirty) confirmAction("Открыть другую игру?", "Текущий черновик в этой вкладке будет заменён.", "Открыть игру", () => loadPublished(slug));
  else return loadPublished(slug).catch(error => notice(error.message));
}
$("reloadGame").onclick = () => {
  if (editing) confirmAction("Загрузить изменения?", "Правки из этой вкладки будут заменены последней сохранённой версией.", "Загрузить", () => loadPublished(editing.slug));
};
function result(slug, title, fromEditor = true, updated = false) {
  currentResult = { slug, title, fromEditor, updated };
  $("resultHeading").textContent = fromEditor ? (updated ? "Изменения сохранены" : "Игра опубликована") : "Ссылки на игру";
  $("resultTitle").textContent = title;
  const target = location.origin + "/play/" + slug;
  $("playNow").href = target; $("shareUrl").value = target;
  $("downloadGame").href = "/api/games/" + slug + "/export";
  $("embedCode").value = '<iframe src="' + location.origin + '/embed/' + slug + '" title="Игра" width="420" height="780" style="border:0;max-width:100%" allow="autoplay; fullscreen; gamepad" allowfullscreen></iframe>';
  $("copyStatus").textContent = "";
  $("againEdit").innerHTML = icon("back") + (fromEditor ? " В редактор" : " Мои игры");
  $("againEdit").onclick = () => {
    if (!fromEditor) return openLibrary();
    if (editing?.slug === slug) editor();
    else requestEdit(slug);
  };
  show("resultStep");
}
attachBreakableCover($("lockedFormat"));
$("toTemplates").onclick = templates;
$("toEdit").onclick = editor;
$("homeNav").onclick = () => show("dimensionStep");
$("resumeDraft").onclick = async () => {
  if (needsDraftLogin) {
    if (!(await requireAccount())) return;
    await recoverDraft();
    if (!dirty) return;
  }
  editor();
};
$("newFromHome").onclick = $("anotherGame").onclick = $("newGame").onclick = () => {
  const start = () => { resetDraft(); visit = newKey(); show("dimensionStep"); };
  if (dirty || needsDraftLogin) confirmAction("Начать новую игру?", "Текущий черновик в этой вкладке будет удалён.", "Начать новую", start);
  else start();
};
$("backDimension").onclick = () => show("dimensionStep");
$("backTemplates").onclick = () => editing ? openLibrary() : templates();
$("libraryNav").onclick = openLibrary;
$("account").onclick = async () => {
  if (account) confirmLogout();
  else await requireAccount();
};
document.addEventListener("studio-signed-out", () => {
  listRequest++; visit = newKey(); currentResult = null; draftOwner = null;
  resetDraft(); $("libraryList").replaceChildren();
  if ($("confirmDialog").open) $("confirmDialog").close();
  show("dimensionStep"); notice("Ты вышел из аккаунта.");
});
document.addEventListener("studio-account", ({detail}) => {
  $("account").querySelector("span").textContent = detail ? "Выйти" : "Войти";
  $("account").title = detail || "";
  if (detail && draftOwner && detail !== draftOwner) {
    listRequest++; visit = newKey(); currentResult = null;
    resetDraft(); $("libraryList").replaceChildren(); show("dimensionStep");
  }
  if (detail) { draftOwner = detail; if (dirty) cacheDraft(); }
});
$("settings").oninput = event => {
  $("gameTitle").setCustomValidity(""); $("editStatus").textContent = "";
  saveDraft(); if (event.target.id !== "gameTitle" || previewActive) staticPreview();
};
document.addEventListener("studio-face-change", () => { saveDraft(); staticPreview(); });
$("previewBtn").onclick = async () => {
  if (previewActive) { staticPreview(); return; }
  $("previewBtn").disabled = true;
  try {
    if (!(await requireAccount()) || screen !== "editStep") return;
    $("phone").replaceChildren(engineFrame(runner.id, settings(), "preview-" + runner.id, $("gameTitle").value.trim() || runner.name));
    previewActive = true; $("previewBtn").innerHTML = icon("close") + " Закрыть";
  } finally { $("previewBtn").disabled = false; }
};
const missingFace = $("missingFace");
$("closeMissingFace").onclick = () => missingFace.close();
function askForFace() {
  missingFace.returnValue = "";
  const choice = new Promise(resolve => missingFace.addEventListener("close", () => resolve(missingFace.returnValue), { once: true }));
  missingFace.showModal();
  return choice;
}
$("settings").onsubmit = async event => {
  event.preventDefault();
  const title = $("gameTitle").value.trim(), submit = $("publishGame");
  if (!title) { $("gameTitle").setCustomValidity("Введи название игры."); $("gameTitle").reportValidity(); return; }
  if (publishing) return;
  publishing = true;
  const started = visit, version = changes, key = publicationKey, target = editing;
  try {
    if (!target && settings().character === "Trash Cat" && !faceImage()) {
      const choice = await askForFace();
      if (started !== visit || screen !== "editStep" || version !== changes) return;
      if (choice === "photo") { $("editFace").click(); return; }
      if (choice !== "publish") return;
    }
    submit.disabled = true; submit.textContent = target ? "Сохраняем…" : "Публикуем…"; $("editStatus").textContent = "";
    if (!(await requireAccount()) || started !== visit || screen !== "editStep" || version !== changes) return;
    if (!target && !dirty) { dirty = true; cacheDraft(); }
    const payload = { title, config: settings() };
    const response = target
      ? await api("/api/games/" + encodeURIComponent(target.slug) + "/edit", { ...payload, revision: target.revision })
      : await api("/api/games", { ...payload, template: runner.id, publicationKey: key });
    if (started !== visit) return;
    editing = { slug: response.slug, revision: response.revision };
    if (version === changes) dirty = false;
    cacheDraft();
    if (screen === "editStep" && version === changes) result(response.slug, title, true, Boolean(target));
    else notice("Игра «" + title + "» сохранена в «Мои игры».");
  } catch (err) {
    if (started !== visit) return;
    if (!target && err.status === 409 && err.publication) {
      editing = err.publication; dirty = true; cacheDraft();
      if (screen === "editStep") editor();
    }
    $("editStatus").textContent = err.message;
    $("reloadGame").hidden = err.status !== 409 || !editing;
  }
  finally { publishing = false; submit.disabled = false; submit.textContent = editing ? "Сохранить изменения" : "Опубликовать"; }
};
$("downloadGame").onclick = async event => {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  const link = $("downloadGame"), url = link.href, slug = currentResult.slug;
  if (link.getAttribute("aria-busy") === "true") return;
  link.setAttribute("aria-busy", "true"); $("copyStatus").textContent = "Готовим архив…";
  try {
    if (!(await requireAccount())) { $("copyStatus").textContent = ""; return; }
    const response = await authenticatedResponse(url);
    const blobUrl = URL.createObjectURL(await response.blob());
    const download = document.createElement("a"); download.href = blobUrl; download.download = slug + ".zip";
    document.body.append(download); download.click(); download.remove();
    setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
    $("copyStatus").textContent = "Архив готов. Скачивание началось.";
  } catch (err) { $("copyStatus").textContent = err.message; }
  finally { link.removeAttribute("aria-busy"); }
};
document.querySelectorAll("[data-copy]").forEach(button => { button.onclick = async () => {
  const field = $(button.dataset.copy);
  try { await navigator.clipboard.writeText(field.value); $("copyStatus").textContent = "Скопировано."; }
  catch { field.focus(); field.select(); $("copyStatus").textContent = "Текст выделен. Нажми Ctrl+C или выбери «Копировать»."; }
}; });
const reloaded = performance.getEntriesByType("navigation")[0]?.type === "reload" ? history.state : null;
history.replaceState({ visit, step: "dimensionStep" }, "");
$("gameTitle").value = runner.name;
window.addEventListener("popstate", () => {
  const state = history.state;
  restoringHistory = true;
  try {
    if (state?.visit !== visit) show("dimensionStep");
    else if (state.step === "templateStep") templates();
    else if (state.step === "editStep") editor();
    else if (state.step === "libraryStep" && account) library();
    else if (state.step === "resultStep" && account && state.result) result(state.result.slug, state.result.title, state.result.fromEditor, state.result.updated);
    else show("dimensionStep");
  } finally { restoringHistory = false; }
});
try {
  await session(); await recoverDraft();
  if (navigation === 0 && reloaded) {
    restoringHistory = true;
    if (reloaded.step === "editStep") {
      if (!needsDraftLogin && (dirty || !reloaded.editSlug)) editor();
      else if (account) await loadPublished(reloaded.editSlug);
    } else if (reloaded.step === "templateStep") templates();
    else if (reloaded.step === "libraryStep" && account) await library();
    else if (reloaded.step === "resultStep" && account && reloaded.result) {
      const { games } = await api("/api/games");
      const own = games.find(game => game.slug === reloaded.result.slug);
      if (own && navigation === 0) result(own.slug, own.title, reloaded.result.fromEditor, reloaded.result.updated);
    }
  }
} catch (error) { notice(error.message); }
finally { restoringHistory = false; }
