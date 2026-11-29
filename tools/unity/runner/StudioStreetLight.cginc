#ifndef STUDIO_STREET_LIGHT_INCLUDED
#define STUDIO_STREET_LIGHT_INCLUDED
// Baked diffuse textures remain the base. A single vertex-light calculation adds
// a warm key and blue skylight to the original curved geometry.
half3 StudioStreetLight(half3 n)
{
    half key = smoothstep(-0.25h, 0.73h, dot(n, half3(-0.65h, 0.57h, 0.50h)));
    half sky = saturate(n.y * 0.5h + 0.5h);
    half3 shade = lerp(half3(0.76h, 0.73h, 0.86h), half3(0.79h, 0.90h, 1.07h), sky);
    return lerp(shade, half3(1.31h, 1.13h, 0.96h), key);
}
#endif
