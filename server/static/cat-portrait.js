const clamp = (v, low, high) => Math.max(low, Math.min(high, v));
const mix = (a, b, t) => a + (b - a) * t;
function fade(a, b, value) {
  const t = clamp((value - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
}

// Coordinates on the 256 × 160 face UV, shared with the fitting guides.
const eyeY = 65, eyeGap = 80, mouthY = 116;
const pigment = [[44,29,25], [101,55,34], [170,88,36], [224,132,53], [249,176,90], [255,221,164]];
function tintPixel(rgba, at, light, localColor) {
  const shade = clamp(light, 0, 1) * (pigment.length - 1);
  const band = Math.min(pigment.length - 2, Math.floor(shade));
  const blend = mix(shade - band, fade(0.25, 0.75, shade - band), 0.58);
  for (let channel = 0; channel < 3; channel++) {
    const ink = mix(pigment[band][channel], pigment[band + 1][channel], blend);
    rgba[at + channel] = mix(ink, rgba[at + channel], localColor);
  }
}

// A drawing or an unrecognised face still gets the fur palette. Keep its shape and alpha.
export function catPicture(source) {
  const image = document.createElement("canvas");
  const ratio = Math.min(1, 512 / Math.max(source.width, source.height));
  image.width = Math.max(1, Math.round(source.width * ratio));
  image.height = Math.max(1, Math.round(source.height * ratio));
  const context = image.getContext("2d", { willReadFrequently: true });
  context.drawImage(source, 0, 0, image.width, image.height);
  const pixels = context.getImageData(0, 0, image.width, image.height);
  const data = pixels.data;
  for (let i = 0; i < data.length; i += 4) {
    if (data[i + 3]) tintPixel(data, i, (0.25 * data[i] + 0.61 * data[i + 1] + 0.14 * data[i + 2]) / 255, 0.16);
  }
  context.putImageData(pixels, 0, 0);
  return image;
}
function brush(x, y, cx, cy, rx, ry) {
  return 1 - fade(0.48, 1.18, Math.hypot((x - cx) / rx, (y - cy) / ry));
}

function paintFeatures(context, width, height) {
  const image = context.getImageData(0, 0, width, height);
  const rgba = image.data;
  const luma = new Float32Array(width * height);
  const range = [];
  for (let i = 0; i < luma.length; i++) {
    const at = 4 * i, x = i % width, y = Math.floor(i / width);
    luma[i] = rgba[at] * 0.25 + rgba[at + 1] * 0.61 + rgba[at + 2] * 0.14;
    if (rgba[at + 3] > 192 && ((x - 128) / 61) ** 2 + ((y - 84) / 45) ** 2 < 1) range.push(luma[i]);
  }
  if (range.length === 0) return;
  range.sort((a, b) => a - b);
  const low = mix(15, range[Math.floor(range.length * 0.06)], 0.68);
  const high = Math.max(low + 70, mix(234, range[Math.floor(range.length * 0.94)], 0.68));

  for (let y = 2; y < height - 2; y++) for (let x = 2; x < width - 2; x++) {
    const i = y * width + x, at = 4 * i;
    if (rgba[at + 3] === 0) continue;
    const eyes = Math.max(brush(x, y, 88, 61, 35, 22), brush(x, y, 168, 61, 35, 22));
    const lips = brush(x, y, 128, mouthY, 40, 20);
    const nose = brush(x, y, 128, 85, 27, 35);
    const cheeks = brush(x, y, 128, 80, 82, 61);
    const coverage = Math.max(eyes, lips, nose, cheeks * 0.48);
    const alpha = rgba[at + 3];
    rgba[at + 3] = alpha * coverage;
    if (coverage < 0.005) continue;

    // An edge-preserving filter removes sensor noise without blurring eyes, brows or glasses.
    let total = luma[i] * 2, weight = 2;
    for (let dy = -2; dy <= 2; dy += 2) for (let dx = -2; dx <= 2; dx += 2) {
      const sample = luma[i + dy * width + dx];
      const w = Math.max(0, 1 - Math.abs(sample - luma[i]) / 27);
      total += sample * w; weight += w;
    }
    // Retain local colour in the irises, teeth and lips; the outer cheeks fade into actual fur.
    const localColor = 0.12 + 0.31 * Math.max(eyes, lips) + 0.08 * nose;
    tintPixel(rgba, at, (total / weight - low) / (high - low), localColor);
  }
  // The transform can reach the canvas border for close-ups. Keep its perimeter transparent.
  context.putImageData(image, 0, 0);
  context.clearRect(0, 0, width, 2); context.clearRect(0, height - 2, width, 2);
  context.clearRect(0, 0, 2, height); context.clearRect(width - 2, 0, 2, height);
}

// Use the detected nose as the tip of the cat's muzzle. The expression and glasses come from the portrait.
function paintMuzzle(c, x, y) {
  c.save(); c.translate(x, y);
  c.beginPath();
  c.moveTo(-7, -2); c.bezierCurveTo(-7, -5, 7, -5, 7, -2);
  c.bezierCurveTo(7, 0, 2, 5, 0, 5); c.bezierCurveTo(-2, 5, -7, 0, -7, -2);
  c.fillStyle = "#553426"; c.fill();
  c.beginPath(); c.ellipse(-1.5, -2.2, 3, 0.8, -0.08, 0, Math.PI * 2);
  c.fillStyle = "#bb8962"; c.fill();
  c.fillStyle = "rgba(99,48,20,0.63)";
  for (const side of [-1, 1]) for (const [dx, dy] of [[41, 6], [47, 4], [45, 10]]) {
    c.beginPath(); c.ellipse(side * dx, dy, 1.55, 1.1, side * -0.15, 0, Math.PI * 2); c.fill();
  }
  c.restore();
}

export function catPortrait(source, box, points) {
  const point = (i, fx, fy) => points?.[i] ?
    { x: points[i].x * source.width, y: points[i].y * source.height } :
    { x: box.originX + fx * box.width, y: box.originY + fy * box.height };
  let left = point(0, 0.30, 0.38), right = point(1, 0.70, 0.38);
  if (left.x > right.x) [left, right] = [right, left];
  const mouth = point(3, 0.5, 0.75);
  const mx = (left.x + right.x) / 2, my = (left.y + right.y) / 2;
  const dx = right.x - left.x, dy = right.y - left.y;
  const angle = Math.atan2(dy, dx), cos = Math.cos(angle), sin = Math.sin(angle);
  const sx = eyeGap / Math.max(Math.hypot(dx, dy), box.width * 0.22, 1);
  const eyeToMouth = -(mouth.x - mx) * sin + (mouth.y - my) * cos;
  const sy = clamp((mouthY - eyeY) / Math.max(eyeToMouth, 1), sx * 0.68, sx * 1.20);
  const result = document.createElement("canvas");
  result.width = 256; result.height = 160;
  const c = result.getContext("2d", { willReadFrequently: true });
  c.setTransform(sx * cos, -sy * sin, sx * sin, sy * cos,
    128 - sx * (cos * mx + sin * my), eyeY - sy * (-sin * mx + cos * my));
  c.drawImage(source, 0, 0);
  const tip = point(2, 0.5, 0.6);
  const muzzle = c.getTransform().transformPoint(tip);
  c.resetTransform();
  paintFeatures(c, result.width, result.height);
  paintMuzzle(c, clamp(muzzle.x, 101, 155), clamp(muzzle.y, 79, 104));
  return result;
}
