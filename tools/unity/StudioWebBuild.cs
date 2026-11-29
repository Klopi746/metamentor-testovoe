using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

public static class StudioWebBuild
{
    public static void Build()
    {
        string output = Environment.GetEnvironmentVariable("STUDIO_BUILD_PATH");
        if (string.IsNullOrEmpty(output)) throw new BuildFailedException("Set STUDIO_BUILD_PATH.");
        string[] scenes = Environment.GetEnvironmentVariable("STUDIO_GAME") == "color-switch"
            ? new[] { "Assets/Scenes/ColorSwitch Game 1.unity" }
            : EditorBuildSettings.scenes.Where(scene => scene.enabled).Select(scene => scene.path).ToArray();
        if (scenes.Length == 0 || scenes.Any(scene => !File.Exists(scene)))
            throw new BuildFailedException("Game scenes are missing.");

        PlayerSettings.SplashScreen.showUnityLogo = false;
        PlayerSettings.SplashScreen.show = false;
        PlayerSettings.WebGL.template = "PROJECT:MetaMentor";
        PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Brotli;
        PlayerSettings.WebGL.decompressionFallback = false;
        PlayerSettings.WebGL.dataCaching = false;
        PlayerSettings.defaultWebScreenWidth = 450;
        PlayerSettings.defaultWebScreenHeight = 800;
        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions {
            scenes = scenes, locationPathName = output, target = BuildTarget.WebGL,
            options = BuildOptions.None
        });
        if (report.summary.result != BuildResult.Succeeded)
            throw new BuildFailedException($"Web build failed with {report.summary.totalErrors} errors.");
        Debug.Log($"Studio Web build: {report.summary.totalSize} bytes in {output}.");
    }
}
