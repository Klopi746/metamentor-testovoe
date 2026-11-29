function cameraErrorMessage(error) {
  switch (error.name) {
    case "NotAllowedError":
    case "SecurityError":
      return "Доступ к камере закрыт. Разреши камеру в настройках сайта или выбери файл.";
    case "NotFoundError":
      return "Камера не найдена. Подключи камеру или выбери файл.";
    case "NotReadableError":
      return "Не удалось включить камеру. Закрой приложения, которые её используют, и попробуй ещё раз.";
    default:
      return "Не удалось открыть камеру. Попробуй ещё раз или выбери файл.";
  }
}

export function bindFaceCamera(onCapture) {
  const $ = id => document.getElementById(id);
  const dialog = $("faceDialog"), fitting = $("faceFitting"), camera = $("faceCamera");
  const video = $("cameraPreview"), shutter = $("takePhoto"), start = $("startCamera");
  const heading = $("faceHeading"), message = $("cameraStatus"), error = $("cameraError");
  const fittingTitle = heading.textContent;
  let attempt = 0;

  function stopCamera() {
    attempt++;
    video.srcObject?.getTracks().forEach(track => track.stop());
    video.pause();
    video.srcObject = null;
    shutter.disabled = true;
    camera.hidden = true;
    fitting.hidden = false;
    heading.textContent = fittingTitle;
    message.textContent = "";
  }

  function back(reason = "") {
    stopCamera();
    error.textContent = reason;
    if (dialog.open) start.focus();
  }

  function frameReady() {
    return video.srcObject?.active && video.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA &&
      video.videoWidth > 0 && video.videoHeight > 0;
  }
  function enableShutter() {
    if (camera.hidden || !frameReady()) return;
    message.textContent = "";
    shutter.disabled = false;
  }
  video.addEventListener("loadeddata", enableShutter);
  video.addEventListener("playing", enableShutter);

  start.onclick = async () => {
    error.textContent = "";
    if (!navigator.mediaDevices?.getUserMedia) {
      error.textContent = window.isSecureContext ? "Этот браузер не поддерживает камеру. Можно выбрать файл." :
        "Для доступа к камере открой конструктор по HTTPS или на localhost. Можно также выбрать файл.";
      return;
    }
    const id = ++attempt;
    const current = () => id === attempt && dialog.open;
    fitting.hidden = true;
    camera.hidden = false;
    heading.textContent = "Снимок с камеры";
    message.textContent = "Разреши браузеру доступ к камере.";
    $("cameraBack").focus();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "user" }, width: { ideal: 960 }, height: { ideal: 720 } }, audio: false
      });
      if (!current()) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      message.textContent = "Включаю камеру…";
      video.srcObject = stream;
      stream.getVideoTracks()[0].addEventListener("ended", () => {
        if (current()) back("Камера отключилась. Включи её снова или выбери файл.");
      }, { once: true });
      await video.play();
      if (current()) enableShutter();
    } catch (err) {
      if (current()) back(cameraErrorMessage(err));
    }
  };

  shutter.onclick = () => {
    if (!frameReady()) return;
    try {
      onCapture(video, video.videoWidth, video.videoHeight);
    } catch {
      back("Не удалось сделать фото. Попробуй ещё раз или выбери файл.");
      return;
    }
    stopCamera();
    ($("applyFace").disabled ? $("faceCanvas") : $("applyFace")).focus();
  };
  $("cameraBack").onclick = () => back();
  dialog.addEventListener("close", () => { stopCamera(); error.textContent = ""; });
  window.addEventListener("pagehide", stopCamera);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && video.srcObject) back();
  });
}
