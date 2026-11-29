import { bindFaceCamera } from "./face-camera.js";
import { catPicture, catPortrait } from "./cat-portrait.js";

const $ = id => document.getElementById(id);
const dialog = $("faceDialog"), canvas = $("faceCanvas"), ctx = canvas.getContext("2d");
const width = canvas.width, height = canvas.height;
const mask = document.createElement("canvas");
mask.width = width; mask.height = height;
const m = mask.getContext("2d");
m.translate(width / 2, height / 2);
m.scale(width / 2, height / 2);
const edge = m.createRadialGradient(0, 0, 0, 0, 0, 1);
edge.addColorStop(0, "#fff"); edge.addColorStop(0.9, "#fff"); edge.addColorStop(1, "transparent");
m.fillStyle = edge; m.fillRect(-1, -1, 2, 2);
let applied, draft, worker, serial = 0, timeout, detecting = false, touched = false, drag;
const clamp = (value, low, high) => Math.max(low, Math.min(high, value));
const scale = () => draft.fit * 2 ** (draft.zoom / 10);
const picture = () => draft.portrait ? draft.face : draft.source;
export const faceImage = () => applied?.png;

export async function restoreFace(png) {
  if (typeof png !== "string" || !png.startsWith("data:image/png;base64,") || png.length > 230000) return;
  const id = serial;
  const image = new Image();
  image.src = png;
  try { await image.decode(); } catch { return; }
  if (id !== serial || image.width !== width || image.height !== height || applied) return;
  applied = { png, crop: { source: image, x: width / 2, y: height / 2, fit: 1, zoom: 0, portrait: false } };
  updateApplied();
}

function stopDetection() {
  serial++;
  detecting = false;
  clearTimeout(timeout);
  worker?.terminate();
  worker = undefined;
}
function draw() {
  ctx.clearRect(0, 0, width, height);
  canvas.hidden = $("faceAdjust").hidden = !draft;
  $("applyFace").disabled = !draft || (detecting && !touched);
  const base = draft ? "/static/art/cat-fitting-skin.webp" : "/static/art/cat-fitting.webp";
  if ($("fittingBase").getAttribute("src") !== base) $("fittingBase").src = base;
  $("faceGuides").hidden = !draft || $("toggleGuides").getAttribute("aria-pressed") !== "true";
  if (!draft) return;
  $("faceModes").hidden = !draft.face;
  $("usePortrait").setAttribute("aria-pressed", String(draft.portrait));
  $("usePicture").setAttribute("aria-pressed", String(!draft.portrait));
  ctx.save();
  ctx.translate(width / 2, height / 2);
  ctx.scale(scale(), scale());
  ctx.drawImage(picture(), -draft.x, -draft.y);
  ctx.restore();
  ctx.globalCompositeOperation = "destination-in";
  ctx.drawImage(mask, 0, 0);
  ctx.globalCompositeOperation = "source-over";
  $("faceZoom").value = draft.zoom;
}
function move(dx, dy) {
  if (!draft) return;
  touched = true;
  draft.x = clamp(draft.x - dx / scale(), 0, picture().width);
  draft.y = clamp(draft.y - dy / scale(), 0, picture().height);
  draw();
}
function endDrag() {
  if (!drag) return;
  const { id } = drag;
  drag = undefined;
  if (canvas.hasPointerCapture(id)) canvas.releasePointerCapture(id);
}
function endPointerDrag(event) {
  if (drag?.id === event.pointerId) endDrag();
}
function status(message) { $("faceStatus").textContent = message; }
function chooseArea(portrait) {
  draft.portrait = portrait; draft.zoom = 0;
  if (portrait && draft.alignedFace) draft.face = draft.alignedFace;
  const image = picture();
  draft.x = image.width / 2; draft.y = image.height / 2;
  draft.fit = Math.min(width / image.width, height / image.height);
  draw();
}
$("usePortrait").onclick = () => { touched = true; chooseArea(true); };
$("usePicture").onclick = () => { touched = true; chooseArea(false); };

$("toggleGuides").onclick = () => {
  const show = $("faceGuides").hidden;
  $("toggleGuides").setAttribute("aria-pressed", String(show));
  $("faceGuides").hidden = !show;
  $("guideHint").hidden = !show;
};
function updateApplied() {
  $("editFace").textContent = applied ? "Изменить мордочку" : "Добавить фото или рисунок";
  $("removeFace").hidden = !applied;
}
export function clearFace() {
  if (dialog.open) dialog.close();
  stopDetection();
  applied = draft = undefined; updateApplied();
}
export function fittingPortrait() {
  const figure = document.createElement("div");
  figure.className = "cat-figure";
  const base = new Image(), decal = new Image();
  base.draggable = decal.draggable = false;
  base.className = "cat-base"; base.src = "/static/art/cat-fitting-skin.webp"; base.alt = "";
  decal.className = "cat-decal"; decal.src = applied.png; decal.alt = "Мордочка с выбранной картинкой";
  figure.append(base, decal);
  return figure;
}

$("editFace").onclick = () => {
  draft = applied ? { ...applied.crop } : undefined;
  touched = false; draw();
  status(applied ? "Можно подогнать мордочку, сделать новое фото или выбрать файл." : "Подойдёт селфи анфас или картинка PNG, JPG, WebP до 12 МБ.");
  dialog.showModal();
};
$("closeFace").onclick = () => dialog.close();
dialog.addEventListener("close", () => {
  endDrag(); stopDetection(); draft = undefined; $("faceFile").value = ""; draw();
});
$("applyFace").onclick = () => {
  if (!draft) return;
  applied = { crop: { ...draft }, png: canvas.toDataURL("image/png") };
  updateApplied(); dialog.close(); document.dispatchEvent(new Event("studio-face-change"));
};
$("removeFace").onclick = () => { clearFace(); document.dispatchEvent(new Event("studio-face-change")); };

async function findFace(source, id) {
  const manual = "Автоподбор недоступен в этом браузере. Картинку можно подогнать вручную.";
  try {
    worker = new Worker(new URL("./face-detect-worker.js", import.meta.url));
    const fallback = () => { if (id === serial) { stopDetection(); draw(); status(manual); } };
    worker.onerror = fallback;
    timeout = setTimeout(fallback, 30000);
    worker.onmessage = ({ data }) => {
      if (id !== serial || data.id !== id) return;
      clearTimeout(timeout);
      detecting = false;
      if (data.failed) { draw(); status(manual); return; }
      if (!data.box) { draw(); status("Лицо не найдено. Подгони картинку вручную."); return; }
      draft.alignedFace = catPortrait(source, data.box, data.points);
      if (touched) { draw(); status("Лицо найдено. Сохранена твоя ручная подгонка."); return; }
      chooseArea(true); status("Лицо найдено. Глаза и рот совмещены с мордочкой.");
    };
    const bitmap = await createImageBitmap(source);
    if (id !== serial) { bitmap.close(); return; }
    worker.postMessage({ bitmap, id }, [bitmap]);
  } catch { if (id === serial) { stopDetection(); draw(); status(manual); } }
}
function fitPhoto(image, imageWidth, imageHeight) {
  const ratio = Math.min(1, 1200 / Math.max(imageWidth, imageHeight));
  const source = document.createElement("canvas");
  source.width = Math.max(1, Math.round(imageWidth * ratio));
  source.height = Math.max(1, Math.round(imageHeight * ratio));
  source.getContext("2d").drawImage(image, 0, 0, source.width, source.height);
  stopDetection();
  touched = false; detecting = true;
  draft = { source, face: catPicture(source) };
  chooseArea(true); status("Ищу лицо на устройстве…");
  findFace(source, serial);
}
bindFaceCamera(fitPhoto);

$("faceFile").onchange = async event => {
  const file = event.target.files[0];
  if (!file) return;
  event.target.value = "";
  $("cameraError").textContent = "";
  stopDetection(); const id = serial;
  if (!["image/png", "image/jpeg", "image/webp"].includes(file.type) || file.size > 12 * 1024 * 1024) {
    draw(); status("Выбери JPG, PNG или WebP до 12 МБ."); return;
  }
  draft = undefined; draw(); status("Открываю изображение…");
  const url = URL.createObjectURL(file);
  try {
    const image = new Image(); image.src = url; await image.decode();
    if (id !== serial) return;
    if (image.naturalWidth * image.naturalHeight > 50_000_000) throw Error();
    fitPhoto(image, image.naturalWidth, image.naturalHeight);
  } catch { if (id === serial) status("Не удалось открыть изображение. Попробуй другой файл."); }
  finally { URL.revokeObjectURL(url); }
};
$("faceZoom").oninput = event => { if (draft) { touched = true; draft.zoom = Number(event.target.value); draw(); } };
canvas.onpointerdown = e => {
  if (!draft || !e.isPrimary || e.button !== 0 || (drag && drag.id !== e.pointerId)) return;
  e.preventDefault();
  canvas.focus({ preventScroll: true });
  canvas.setPointerCapture(e.pointerId);
  drag = { id: e.pointerId, x: e.clientX, y: e.clientY };
};
canvas.onpointermove = e => {
  if (drag?.id !== e.pointerId) return;
  if (e.pointerType !== "touch" && !(e.buttons & 1)) { endDrag(); return; }
  const rect = canvas.getBoundingClientRect();
  if (!rect.width || !rect.height) { endDrag(); return; }
  move((e.clientX - drag.x) * width / rect.width, (e.clientY - drag.y) * height / rect.height);
  drag.x = e.clientX; drag.y = e.clientY;
};
window.addEventListener("pointerup", endPointerDrag, true);
window.addEventListener("pointercancel", endPointerDrag, true);
canvas.onlostpointercapture = endPointerDrag;
window.addEventListener("blur", endDrag);
document.addEventListener("visibilitychange", () => { if (document.hidden) endDrag(); });
canvas.onkeydown = e => {
  const step = e.shiftKey ? 10 : 2;
  const delta = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
  if (delta) { e.preventDefault(); move(...delta); }
};
