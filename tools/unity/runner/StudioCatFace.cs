using System;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.UI;

public static class StudioCatFace
{
#if UNITY_WEBGL && !UNITY_EDITOR
    [DllImport("__Internal")] private static extern string StudioGetCatFace();
    private static Texture2D image;
    private static Material face;
    private static bool loaded;

    private static void ApplySkin(SkinnedMeshRenderer renderer, string skin)
    {
        if (!loaded)
        {
            loaded = true;
            var encoded = StudioGetCatFace();
            if (string.IsNullOrEmpty(encoded)) return;
            var candidate = new Texture2D(2, 2, TextureFormat.RGBA32, false);
            if (!ImageConversion.LoadImage(candidate, Convert.FromBase64String(encoded), true))
            {
                UnityEngine.Object.Destroy(candidate);
                return;
            }
            candidate.wrapMode = TextureWrapMode.Clamp;
            image = candidate;
        }
        if (!image || !renderer) return;
        var body = renderer.sharedMaterial;
        if (!face)
        {
            face = new Material(Resources.Load<Shader>("Studio/CatFace")) { mainTexture = body.mainTexture };
            face.SetTexture("_StudioFace", image);
        }
        renderer.sharedMesh = Resources.Load<Mesh>("Studio/" + skin);
        renderer.sharedMaterials = new[] { body, face };
    }
#endif

    public static void Apply(Character hero)
    {
#if UNITY_WEBGL && !UNITY_EDITOR
        if (hero.characterName == "Trash Cat")
            ApplySkin(hero.transform.Find("CatMesh").GetComponent<SkinnedMeshRenderer>(), "RunnerSkin");
#endif
    }

    public static void ApplyOpening(SkinnedMeshRenderer actor)
    {
#if UNITY_WEBGL && !UNITY_EDITOR
        // Start.unity animates its own CatMesh inside MenuActors without a Character component.
        if (actor) ApplySkin(actor, "OpeningSkin");
#endif
    }

    public static void ShowInMenu(GameObject tutorialOverlay, GameObject hero)
    {
#if UNITY_WEBGL && !UNITY_EDITOR
        if (face == null) return;
        // Let a first-time player see the personalized face. The tutorial still handles input.
        var top = tutorialOverlay.transform.Find("BlockerTop").GetComponent<Image>();
        var character = hero.GetComponent<Character>();
        bool customCat = character.characterName == "Trash Cat";
        top.canvasRenderer.SetAlpha(customCat ? 0f : 1f);
        if (customCat) character.animator.Play("Base Layer.Idle.Cat_Idle1", 0, 0f);
#endif
    }
}
