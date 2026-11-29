import { api, account, confirmLogout, requireAccount, session, refresh } from "./session.js";
import { engineFrame } from "./runtime.js";

const player = document.querySelector("#player"), stage = document.querySelector("#stage");
const gate = document.querySelector("#playGate"), help = document.querySelector("#playHelp");
const button = document.querySelector("#startGame"), full = document.querySelector("#full");
const slug = player.dataset.slug;
let running = false, launching = false, generation = 0, renewal;

function showGate(message = "Войди по почте, чтобы открыть игру.") {
  generation++; running = false;
  clearInterval(renewal);
  stage.replaceChildren(gate); help.textContent = message;
  button.disabled = false; button.textContent = "Войти и играть";
}
async function launch() {
  if (launching || running) return;
  launching = true;
  const started = generation;
  button.disabled = true; button.textContent = "Подожди…";
  try {
    if (!(await requireAccount()) || started !== generation) return;
    help.textContent = "Открываем игру…";
    const game = await api("/api/games/" + encodeURIComponent(slug));
    if (started !== generation) return;
    stage.replaceChildren(engineFrame(game.template, game.config, slug, game.title));
    running = true;
    renewal = setInterval(async () => {
      if (!document.hidden) {
        try { await refresh(); }
        catch (error) { if (error.status === 401 && running) showGate("Сессия завершена. Войди ещё раз, чтобы продолжить."); }
      }
    }, 7 * 60 * 1000);
  } catch (error) { help.textContent = error.message; }
  finally { launching = false; button.disabled = false; button.textContent = account ? "Играть" : "Войти и играть"; }
}
button.onclick = launch;
const exit = document.querySelector("#playerLogout");
document.addEventListener("studio-account", ({detail}) => { exit.hidden = !detail; });
exit.onclick = () => confirmLogout(running);
document.addEventListener("studio-signed-out", () => {
  const dialog = document.querySelector("#confirmDialog");
  if (dialog.open) dialog.close();
  showGate("Ты вышел из аккаунта. Для запуска игры войди снова.");
});
window.addEventListener("pageshow", async event => {
  if (event.persisted && running) {
    try { if (!(await session())) showGate(); } catch (error) { help.textContent = error.message; }
  }
});
full.hidden = !document.fullscreenEnabled;
full.onclick = async () => {
  try { if (document.fullscreenElement) await document.exitFullscreen(); else await player.requestFullscreen(); }
  catch { window.open("/play/" + encodeURIComponent(slug), "_blank", "noopener"); }
};
document.addEventListener("fullscreenchange", () => {
  full.setAttribute("aria-label", document.fullscreenElement ? "Выйти из полноэкранного режима" : "На весь экран");
});
try { if (await session()) await launch(); }
catch (error) { help.textContent = error.message; }
