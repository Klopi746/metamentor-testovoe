const COLUMNS = 50;
const ROWS = 25;
const CELL_COUNT = COLUMNS * ROWS;
const REQUIRED = CELL_COUNT * 0.6;
const BRUSH = 90;

export function attachBreakableCover(card) {
  const art = card.querySelector(".format-art");
  const front = art.querySelector(".format-base");
  const surface = art.querySelector(".cover-surface");
  const debris = art.querySelector(".cover-debris");
  const progress = card.querySelector(".cover-progress");
  const hint = card.querySelector(".cover-hint");
  const status = document.getElementById("coverStatus");
  const texture = document.createElement("canvas");
  const ink = surface.getContext("2d");
  const fx = debris.getContext("2d");
  const source = texture.getContext("2d");
  const cleared = new Uint8Array(CELL_COUNT);
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  let count = 0, width = 0, height = 0, frame = 0;
  let x = .5, y = .5, previous = null, pressStartedReady = false;
  let touchTap = null, navigating = false;
  let particles = [];

  // Neighbouring cells share exact backing-pixel edges, even on fractional DPRs.
  function cellRect(index) {
    const col = index % COLUMNS, row = Math.floor(index / COLUMNS);
    const left = Math.round(col * surface.width / COLUMNS);
    const top = Math.round(row * surface.height / ROWS);
    return [left, top, Math.round((col + 1) * surface.width / COLUMNS) - left,
      Math.round((row + 1) * surface.height / ROWS) - top];
  }

  function fit() {
    const box = art.getBoundingClientRect();
    if (!box.width || !front.naturalWidth || !source || !ink || !fx) return;
    if (box.width === width && box.height === height && surface.width === Math.round(width * Math.min(devicePixelRatio, 2))) return;
    width = box.width; height = box.height;
    const ratio = Math.min(devicePixelRatio, 2);
    for (const canvas of [surface, debris, texture]) {
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(height * ratio);
    }
    const scale = Math.max(texture.width / front.naturalWidth, texture.height / front.naturalHeight);
    const iw = front.naturalWidth * scale, ih = front.naturalHeight * scale;
    source.drawImage(front, (texture.width - iw) / 2, (texture.height - ih) / 2, iw, ih);
    ink.drawImage(texture, 0, 0);
    cleared.forEach((gone, index) => { if (gone) ink.clearRect(...cellRect(index)); });
    particles = []; previous = null;
    art.classList.add("cover-loaded");
  }

  function animate(now) {
    fx.clearRect(0, 0, debris.width, debris.height);
    fx.save();
    fx.scale(debris.width / width, debris.height / height);
    particles = particles.filter(p => now < p.born + p.life);
    for (const p of particles) {
      const seconds = (now - p.born) / 1000;
      const fraction = Math.min(1, seconds * 1000 / p.life);
      fx.save();
      fx.translate(p.x + p.vx * seconds, p.y + p.vy * seconds + 530 * seconds * seconds);
      fx.rotate(p.spin * seconds);
      fx.globalAlpha = 1 - fraction * fraction;
      const size = 1 - fraction * .55;
      const w = width / COLUMNS * size, h = height / ROWS * size;
      fx.drawImage(texture, ...p.rect, -w / 2, -h / 2, w, h);
      fx.restore();
    }
    fx.restore();
    frame = particles.length ? requestAnimationFrame(animate) : 0;
  }

  function breakCell(index, cx, cy, brushX, now) {
    cleared[index] = 1; count++;
    const rect = cellRect(index);
    ink.clearRect(...rect);
    if (!reducedMotion.matches) {
      particles.push({rect, x: cx, y: cy, vx: (cx - brushX) * .65 + Math.random() * 54 - 27,
        vy: -40 - Math.random() * 68, spin: (Math.random() - .5) * 9,
        born: now, life: 350 + Math.random() * 190});
    }
  }

  function clearAt(nx, ny) {
    if (!width || !height) return;
    x = Math.max(0, Math.min(1, nx)); y = Math.max(0, Math.min(1, ny));
    const endX = x * width, endY = y * height;
    art.style.setProperty("--brush-x", (x * 100) + "%");
    art.style.setProperty("--brush-y", (y * 100) + "%");
    art.classList.add("exploring");
    const [startX, startY] = previous || [endX, endY];
    const dx = endX - startX, dy = endY - startY, length2 = dx * dx + dy * dy;
    const oldCount = count, now = performance.now();
    // Sweep the segment as well as its endpoint so quick swipes leave one continuous path.
    previous = [endX, endY];
    for (let i = 0; i < CELL_COUNT && count < CELL_COUNT; i++) {
      if (cleared[i]) continue;
      const cx = (i % COLUMNS + .5) * width / COLUMNS;
      const cy = (Math.floor(i / COLUMNS) + .5) * height / ROWS;
      const t = length2 ? Math.max(0, Math.min(1, ((cx - startX) * dx + (cy - startY) * dy) / length2)) : 0;
      const brushX = startX + t * dx, brushY = startY + t * dy;
      if ((cx - brushX) ** 2 + (cy - brushY) ** 2 <= BRUSH ** 2) breakCell(i, cx, cy, brushX, now);
    }
    if (oldCount === count) return;
    if (particles.length > 360) particles = particles.slice(-360);
    if (!frame && particles.length) frame = requestAnimationFrame(animate);
    const percent = Math.floor(count * 100 / CELL_COUNT);
    progress.textContent = percent + "%";
    card.style.setProperty("--cleared", percent + "%");
    card.classList.add("started");
    if (oldCount < REQUIRED && count >= REQUIRED) {
      card.classList.add("playable");
      card.setAttribute("aria-disabled", "false");
      card.setAttribute("aria-label", "Играть в One Million Breaks");
      hint.textContent = "Играть";
      card.querySelector(".cover-title").textContent = "One Million Breaks";
      status.textContent = "One Million Breaks открыта. Нажмите, чтобы играть.";
    }
  }

  function point(event) {
    if (!event.isPrimary) return;
    const box = art.getBoundingClientRect();
    if (box.width) clearAt((event.clientX - box.left) / box.width, (event.clientY - box.top) / box.height);
  }
  function lift() { previous = null; art.classList.remove("exploring"); }
  function play() {
    if (navigating) return;
    navigating = true;
    location.assign(card.dataset.playUrl);
  }
  window.addEventListener("pageshow", () => { navigating = false; });
  card.addEventListener("pointerdown", event => {
    if (!event.isPrimary) { touchTap = null; return; }
    pressStartedReady = count >= REQUIRED;
    touchTap = pressStartedReady && event.pointerType === "touch" ? [event.clientX, event.clientY] : null;
  }, true);
  card.addEventListener("pointermove", event => {
    if (touchTap && Math.hypot(event.clientX - touchTap[0], event.clientY - touchTap[1]) > 10) touchTap = null;
  });
  card.addEventListener("pointercancel", () => { touchTap = null; pressStartedReady = false; });
  card.addEventListener("pointerup", event => {
    if (event.pointerType !== "touch") return;
    if (touchTap && event.isPrimary && Math.hypot(event.clientX - touchTap[0], event.clientY - touchTap[1]) <= 10) play();
    touchTap = null;
    pressStartedReady = false;
  });
  art.addEventListener("pointerdown", event => {
    if (event.pointerType === "touch") previous = null;
    point(event);
  });
  art.addEventListener("pointermove", point);
  art.addEventListener("pointerenter", event => {
    if (event.pointerType === "mouse") { previous = null; point(event); }
  });
  art.addEventListener("pointerleave", lift);
  art.addEventListener("pointercancel", lift);
  art.addEventListener("pointerup", event => { if (event.pointerType === "touch") lift(); });
  card.addEventListener("blur", lift);
  card.addEventListener("keydown", event => {
    if (event.key === "Escape") { lift(); return; }
    const steps = {ArrowLeft: [-.08, 0], ArrowRight: [.08, 0], ArrowUp: [0, -.12], ArrowDown: [0, .12]};
    const step = steps[event.key];
    if (step) { event.preventDefault(); clearAt(x + step[0], y + step[1]); }
  });
  card.addEventListener("click", event => {
    if (count >= REQUIRED && (event.detail === 0 || pressStartedReady)) play();
  });
  front.addEventListener("load", fit);
  new ResizeObserver(fit).observe(art);
  fit();
}
