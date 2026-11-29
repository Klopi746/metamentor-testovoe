mergeInto(LibraryManager.library, {
  StudioHasTouch: function () {
    return navigator.maxTouchPoints > 0 || window.matchMedia("(any-pointer: coarse)").matches ? 1 : 0;
  },

  StudioStartHitArea: function (x, y, w, h) {
    var canvas = Module.canvas;
    var button = canvas.studioStartButton;
    if (!button) {
      button = document.createElement("button");
      button.type = "button";
      button.setAttribute("aria-label", "Начать игру");
      button.style.cssText = "position:absolute;background:transparent;border:0;margin:0;padding:0;touch-action:manipulation;-webkit-appearance:none;appearance:none;";
      button.onclick = function () { button.studioPressed = true; };
      canvas.insertAdjacentElement("afterend", button);
      canvas.studioStartButton = button;
    }
    if (button.studioX !== x || button.studioY !== y || button.studioW !== w || button.studioH !== h) {
      button.studioX = x; button.studioY = y; button.studioW = w; button.studioH = h;
      button.style.left = (100 * x) + "%";
      button.style.top = (100 * y) + "%";
      button.style.width = (100 * w) + "%";
      button.style.height = (100 * h) + "%";
    }
    return button.studioPressed ? 1 : 0;
  },

  StudioRemoveStartHitArea: function () {
    var button = Module.canvas.studioStartButton;
    if (button) {
      button.remove();
      delete Module.canvas.studioStartButton;
    }
  }
});
