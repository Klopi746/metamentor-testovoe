using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.UI;

[RequireComponent(typeof(Button))]
public class StudioTouchStart : MonoBehaviour
{
    [DllImport("__Internal")] private static extern int StudioHasTouch();
    [DllImport("__Internal")] private static extern int StudioStartHitArea(float x, float y, float width, float height);
    [DllImport("__Internal")] private static extern void StudioRemoveStartHitArea();

    public static bool IsTouchBrowser
    {
        get
        {
#if UNITY_WEBGL && !UNITY_EDITOR
            return StudioHasTouch() != 0;
#else
            return false;
#endif
        }
    }

    private Button button;
    private readonly Vector3[] corners = new Vector3[4];

    private void Awake()
    {
        button = GetComponent<Button>();
        enabled = IsTouchBrowser;
    }

    private void LateUpdate()
    {
#if UNITY_WEBGL && !UNITY_EDITOR
        if (!button.IsInteractable() || Screen.width <= 0 || Screen.height <= 0)
        {
            StudioRemoveStartHitArea();
            return;
        }

        // The opening scene uses a screen-space overlay Canvas. Pass fractions of its
        // render surface so the browser maps them into the iframe's own CSS pixels.
        ((RectTransform)transform).GetWorldCorners(corners);
        var min = corners[0];
        var max = corners[2];
        if (StudioStartHitArea(min.x / Screen.width, 1f - max.y / Screen.height,
            (max.x - min.x) / Screen.width, (max.y - min.y) / Screen.height) != 0)
        {
            enabled = false;
            button.onClick.Invoke();
        }
#endif
    }

    private void OnDisable()
    {
#if UNITY_WEBGL && !UNITY_EDITOR
        StudioRemoveStartHitArea();
#endif
    }
}
