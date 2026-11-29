export function attachCoverLens(card) {
  const art = card.querySelector(".format-art");
  let x = 0.5, y = 0.56;
  const place = (nx, ny) => {
    x = Math.max(0, Math.min(1, nx));
    y = Math.max(0, Math.min(1, ny));
    art.style.setProperty("--lens-x", (100 * x) + "%");
    art.style.setProperty("--lens-y", (100 * y) + "%");
    art.classList.add("exploring");
  };
  const atPointer = event => {
    const box = art.getBoundingClientRect();
    place((event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height);
  };
  const close = () => art.classList.remove("exploring");
  for (const name of ["pointerenter", "pointermove", "pointerdown"]) {
    art.addEventListener(name, atPointer);
  }
  art.addEventListener("pointerleave", event => { if (event.pointerType !== "touch") close(); });
  art.addEventListener("pointercancel", close);
  card.addEventListener("focus", () => { if (card.matches(":focus-visible")) place(.60, .45); });
  card.addEventListener("blur", close);
  card.addEventListener("keydown", event => {
    if (event.key === "Escape") { close(); return; }
    const steps = { ArrowLeft: [-.07,0], ArrowRight: [.07,0], ArrowUp: [0,-.1], ArrowDown: [0,.1] };
    const step = steps[event.key];
    if (step) { event.preventDefault(); place(x + step[0], y + step[1]); }
  });
  document.addEventListener("pointerdown", event => { if (!art.contains(event.target)) close(); });
}
