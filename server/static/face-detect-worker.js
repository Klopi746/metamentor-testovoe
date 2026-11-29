// A classic worker lets the MediaPipe Emscripten loader use importScripts for its local WASM runtime.
let detector;
async function loadDetector() {
  const base = new URL("./vendor/mediapipe/", self.location.href).href;
  const { FaceDetector } = await import(base + "vision_bundle.mjs");
  return FaceDetector.createFromOptions({
    wasmLoaderPath: base + "wasm/vision_wasm_nosimd_internal.js",
    wasmBinaryPath: base + "wasm/vision_wasm_nosimd_internal.wasm.gz"
  }, {
    baseOptions: { modelAssetPath: base + "blaze_face_short_range.tflite", delegate: "CPU" },
    runningMode: "IMAGE", minDetectionConfidence: 0.55
  });
}
self.onmessage = async ({ data: { bitmap, id } }) => {
  try {
    detector ??= loadDetector();
    const candidates = (await detector).detect(bitmap).detections;
    // For group shots, start with the largest face. The editor can reposition the crop.
    const face = candidates.sort((a, b) => b.boundingBox.width * b.boundingBox.height -
      a.boundingBox.width * a.boundingBox.height)[0];
    self.postMessage({ id, box: face?.boundingBox, points: face?.keypoints.slice(0, 4) });
  } catch {
    detector = undefined;
    self.postMessage({ id, failed: true });
  } finally {
    bitmap.close();
  }
};
