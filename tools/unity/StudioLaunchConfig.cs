using System;
using UnityEngine;

public static class StudioLaunchConfig
{
    // A launch URL contains public presentation settings only.
    public static string Get(string name)
    {
        if (!Uri.TryCreate(Application.absoluteURL, UriKind.Absolute, out var url)) return null;
        foreach (var pair in url.Query.TrimStart('?').Split('&'))
        {
            int separator = pair.IndexOf('=');
            if (separator > 0 && pair.Substring(0, separator) == name)
                return Uri.UnescapeDataString(pair.Substring(separator + 1));
        }
        return null;
    }
}
