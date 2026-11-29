const config = JSON.parse(document.querySelector("#manifest").textContent);
const loading = document.querySelector("#loading");
const canvas = document.querySelector("#unity");
const loader = document.createElement("script");
loader.src = config.loaderUrl;
delete config.loaderUrl;
config.devicePixelRatio = Math.min(window.devicePixelRatio || 1, 1.75);
config.autoSyncPersistentDataPath = true;
function failed(error, message = "Не удалось запустить игру. Попробуй ещё раз.") {
  console.error(error);
  loading.hidden = false;
  loading.setAttribute("role", "alert");
  loading.querySelector("progress").hidden = true;
  loading.querySelector("small").textContent = message;
  if (!loading.querySelector("button")) {
    const retry = document.createElement("button");
    retry.textContent = "Повторить загрузку";
    retry.onclick = () => location.reload();
    loading.append(retry);
  }
}
config.showBanner = (message, type) => {
  if (type === "error") failed(message);
  else if (type === "warning") console.warn(message);
  else console.info(message);
};
config.errorHandler = message => { failed(message); return true; };
loader.onerror = () => failed(loader.src, "Не удалось скачать игру. Проверь соединение и повтори загрузку.");
loader.onload = async () => {
  try {
    await createUnityInstance(canvas, config, value => {
      if (loading.getAttribute("role") === "alert") return;
      loading.querySelector("progress").value = value;
      const label = value >= .9 ? "Запускаем игру…" : "Загрузка игры · " + Math.round(value * 100) + "%";
      const caption = loading.querySelector("small");
      if (caption.textContent !== label) caption.textContent = label;
    });
    if (loading.getAttribute("role") !== "alert") {
      loading.hidden = true;
      canvas.focus({ preventScroll: true });
    }
  } catch (error) { failed(error); }
};
document.head.append(loader);
