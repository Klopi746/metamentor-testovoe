export function engineFrame(template, config, slug, title) {
  const url = new URL("/engine/" + template, location.origin);
  const { catFace, ...parameters } = config;
  for (const [key, value] of Object.entries(parameters)) url.searchParams.set(key, value);
  if (slug && slug !== template) url.searchParams.set("campaign", slug);
  if (title) url.searchParams.set("title", title);
  // Unity decodes URI escapes. URLSearchParams uses form-style "+" for spaces.
  url.search = url.searchParams.toString().replaceAll("+", "%20");
  const frame = document.createElement("iframe");
  // The Unity frame is same-origin with its player, including inside a third-party embed.
  // Pass pixels directly so they never end up in a launch URL, history, or access log.
  if (template === "trash-dash" && parameters.character === "Trash Cat") frame.studioCatFace = catFace;
  frame.title = title || template;
  frame.allow = "autoplay; fullscreen; gamepad";
  frame.allowFullscreen = true;
  frame.src = url.href;
  return frame;
}
