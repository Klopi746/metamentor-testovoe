using UnityEngine;
using UnityEngine.UI;

public static class StudioRunnerUI
{
    public static void SetTouchHints(Transform ui)
    {
        if (!StudioTouchStart.IsTouchBrowser) return;
        foreach (var label in ui.GetComponentsInChildren<Text>(true))
        {
            string original = string.Join(" ", label.text.Split((char[])null, System.StringSplitOptions.RemoveEmptyEntries));
            string hint = original switch
            {
                "Click to Start tutorial" => "Коснись RUN!",
                "Slide sideway to change lane" => "Свайп влево или вправо",
                "Slide up to jump" => "Свайп вверх — прыжок",
                "Slide down to slide" => "Свайп вниз — подкат",
                _ => null
            };
            if (hint == null) continue;
            label.font = Resources.Load<Font>("Studio/Title");
            label.text = hint;
            label.resizeTextForBestFit = true;
        }
    }

    public static void SetCampaignTitle()
    {
        string name = StudioLaunchConfig.Get("title")?.Trim();
        if (string.IsNullOrEmpty(name) || name == "Trash Dash") return;

        var logo = GameObject.Find("LogoImage").GetComponent<Image>();
        var title = new GameObject("Campaign Title", typeof(RectTransform)).AddComponent<Text>();
        title.rectTransform.SetParent(logo.transform, false);
        title.rectTransform.anchorMin = new Vector2(0.06f, 0.20f);
        title.rectTransform.anchorMax = new Vector2(0.94f, 0.92f);
        title.rectTransform.offsetMin = title.rectTransform.offsetMax = Vector2.zero;
        title.rectTransform.localRotation = Quaternion.Euler(0, 0, 3);
        title.font = Resources.Load<Font>("Studio/Title");
        title.supportRichText = false;
        title.raycastTarget = false;
        title.alignment = TextAnchor.MiddleCenter;
        title.resizeTextForBestFit = true;
        title.resizeTextMinSize = 16;
        title.resizeTextMaxSize = 130;
        title.color = new Color32(255, 222, 95, 255);
        title.text = name;
        var outline = title.gameObject.AddComponent<Outline>();
        outline.effectColor = new Color32(64, 37, 31, 255);
        outline.effectDistance = new Vector2(4, -5);
        logo.enabled = false;
    }

    public static void PrepareRevive(Transform popup)
    {
        if (popup.Find("Revive Illustration") != null) return;
        var art = new GameObject("Revive Illustration", typeof(RectTransform)).AddComponent<RawImage>();
        art.rectTransform.SetParent(popup, false);
        art.rectTransform.anchorMin = art.rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
        art.rectTransform.anchoredPosition = new Vector2(0, 325);
        var texture = Resources.Load<Texture2D>("Studio/Revive");
        art.texture = texture;
        art.rectTransform.sizeDelta = new Vector2(494, 494f * texture.height / texture.width);
        art.raycastTarget = false;
    }
}
