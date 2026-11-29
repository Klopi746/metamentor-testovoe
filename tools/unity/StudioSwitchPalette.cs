using UnityEngine;

public static class StudioSwitchPalette
{
    // EnemyBall's isBlack flag is also the value used by the collision rules.
    private static readonly Color First = Read("ballOneColor", new Color32(59, 47, 49, 255));
    private static readonly Color Second = Read("ballTwoColor", new Color32(255, 0, 54, 255));

    private static Color Read(string key, Color fallback)
    {
        var hex = StudioLaunchConfig.Get(key);
        return hex != null && hex.Length == 6 && ColorUtility.TryParseHtmlString("#" + hex, out var color)
            ? color : fallback;
    }

    public static Color ForState(bool first) => first ? First : Second;
}
