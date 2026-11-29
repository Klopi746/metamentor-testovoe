import { confirmAction } from "./confirm.js";
const $ = id => document.getElementById(id);
const dialog = $("login"), form = $("loginForm");
const emailStepTitle = $("authTitle").textContent;
const cooldowns = new Map();
let pendingLogin, refreshRequest, timer, noticeTimer;
let busy = false, codeStep = false, revision = 0;
export let account = null;

export function notice(text) {
  clearTimeout(noticeTimer);
  $("siteNotice").textContent = text;
  noticeTimer = setTimeout(() => { $("siteNotice").textContent = ""; }, 6500);
}

async function fetchResponse(url, data) {
  const options = data === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data)
  };
  let response;
  try { response = await fetch(url, { ...options, credentials: "same-origin" }); }
  catch { throw new Error("Нет связи с сервером. Проверь соединение и попробуй ещё раз."); }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw Object.assign(new Error(body.error || "Не удалось выполнить запрос. Попробуй ещё раз."), {
      status: response.status, retryAfter: Number(response.headers.get("Retry-After")) || 0,
      publication: body.publication
    });
  }
  return response;
}
async function request(url, data) { return (await fetchResponse(url, data)).json(); }

export async function refresh() {
  refreshRequest ??= request("/api/auth/refresh", {}).finally(() => { refreshRequest = null; });
  return refreshRequest;
}
export async function authenticatedResponse(url, data) {
  try { return await fetchResponse(url, data); }
  catch (error) {
    if (error.status !== 401) throw error;
    await refresh();
    return fetchResponse(url, data);
  }
}
export async function api(url, data) { return (await authenticatedResponse(url, data)).json(); }

function setAccount(email) {
  if (account === email) return;
  account = email;
  document.dispatchEvent(new CustomEvent("studio-account", { detail: email }));
}
export async function session() {
  const started = revision;
  try {
    const result = await api("/api/me");
    if (started === revision) setAccount(result.email);
  } catch (error) {
    if (error.status !== 401) throw error;
    if (started === revision) setAccount(null);
  }
  return account;
}
export async function requireAccount() {
  try { return (await session()) || signIn(); }
  catch (error) { notice(error.message); return null; }
}
function signedOut() {
  revision++;
  setAccount(null);
  document.dispatchEvent(new Event("studio-signed-out"));
}
export async function logout() {
  await request("/api/auth/logout", {});
  signedOut();
  try { localStorage.setItem("playkit.signed-out", String(Date.now())); } catch { /* Storage can be blocked in embeds. */ }
}
export function confirmLogout(playing = false) {
  const details = (playing ? "Текущая игра закроется. " : "") +
    "Опубликованные игры останутся в аккаунте. Черновики в открытых вкладках этого браузера будут удалены.";
  confirmAction("Выйти из аккаунта?", details, "Выйти", logout, account);
}
window.addEventListener("storage", event => {
  if (event.key === "playkit.signed-out" && event.newValue) signedOut();
});

function waitSeconds() {
  const deadline = cooldowns.get(form.email.value.trim().toLowerCase()) || 0;
  return Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
}
function duration(seconds) {
  return seconds < 60 ? seconds + " с" : Math.ceil(seconds / 60) + " мин";
}
function updateControls() {
  const wait = waitSeconds();
  $("authTitle").textContent = codeStep ? "Проверь почту" : emailStepTitle;
  form.email.disabled = codeStep || busy;
  form.code.required = codeStep;
  $("codeLabel").hidden = !codeStep;
  $("authChange").hidden = $("authAgain").hidden = !codeStep;
  $("authHaveCode").hidden = codeStep;
  $("authHaveCode").disabled = busy;
  $("authAgain").disabled = busy || wait > 0;
  $("authAgain").textContent = wait ? "Новый код через " + duration(wait) : "Отправить код ещё раз";
  $("authChange").disabled = $("loginClose").disabled = busy;
  $("authSubmit").disabled = busy || (!codeStep && wait > 0);
  $("authSubmit").textContent = busy ? "Подожди…" : codeStep ? "Продолжить" : wait ? "Новый код через " + duration(wait) : "Получить код";
}
function enterEmail() {
  codeStep = false;
  form.code.value = "";
  $("authMessage").textContent = "";
  updateControls();
  form.email.focus();
}
export function signIn() {
  if (pendingLogin) return pendingLogin.promise;
  form.reset();
  let finish;
  const promise = new Promise(resolve => { finish = resolve; });
  pendingLogin = { promise, finish };
  dialog.showModal();
  enterEmail();
  timer = setInterval(updateControls, 1000);
  return promise;
}
dialog.addEventListener("cancel", event => { if (busy) event.preventDefault(); });
dialog.addEventListener("close", () => {
  clearInterval(timer);
  pendingLogin?.finish(account); pendingLogin = null;
});
$("loginClose").onclick = () => dialog.close();
$("authChange").onclick = enterEmail;
$("authHaveCode").onclick = () => {
  if (!form.email.reportValidity()) return;
  codeStep = true;
  $("authMessage").textContent = "Введи последний код из письма на " + form.email.value.trim() + ".";
  updateControls(); form.code.focus();
};
form.email.addEventListener("input", updateControls);
async function submitLogin(sendCode) {
  const email = form.email.value.trim().toLowerCase();
  if (busy || (sendCode && waitSeconds())) return;
  busy = true;
  updateControls();
  const message = $("authMessage");
  message.textContent = sendCode ? "Отправляем письмо…" : "Проверяем код…";
  try {
    if (sendCode) {
      await request("/api/auth/code", { email });
      cooldowns.set(email, Date.now() + 60000);
      codeStep = true;
      form.code.value = "";
      message.textContent = "Письмо отправлено на " + email + ". Код действует 10 минут.";
    } else {
      const result = await request("/api/auth/verify", { email, code: form.code.value.trim() });
      revision++;
      setAccount(result.email);
      dialog.close();
    }
  } catch (error) {
    if (sendCode && error.retryAfter) cooldowns.set(email, Date.now() + error.retryAfter * 1000);
    message.textContent = error.message;
    if (!sendCode) form.code.select();
  } finally {
    busy = false;
    updateControls();
    if (codeStep && dialog.open) form.code.focus();
  }
}
$("authAgain").onclick = () => submitLogin(true);
form.onsubmit = event => { event.preventDefault(); submitLogin(!codeStep); };
