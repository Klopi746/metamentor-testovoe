using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.AddressableAssets;
using UnityEditor.AddressableAssets.Build;
using UnityEditor.AddressableAssets.Settings;
using UnityEditor.AddressableAssets.Settings.GroupSchemas;
using UnityEditor.Build;
using UnityEngine.AddressableAssets;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
using UnityEditor.Build.Reporting;
using UnityEngine.SceneManagement;

public sealed class StudioRunnerScenes : IProcessSceneWithReport
{
    public int callbackOrder => 0;
    public void OnProcessScene(Scene scene, BuildReport report)
    {
        const string scenes = "Assets/UnityTechnologies/Endless Runner/Scenes/";
        if (scene.path == scenes + "Start.unity")
        {
            var roots = scene.GetRootGameObjects();
            var canvas = roots.Single(root => root.name == "Canvas").transform;
            UnityEngine.Object.DestroyImmediate(canvas.Find("UnityURLButton").gameObject);
            UnityEngine.Object.DestroyImmediate(canvas.Find("UnityURLBackground").gameObject);

            // The intro actor belongs to a cutscene FBX rather than the playable character prefab.
            var start = roots.SelectMany(r => r.GetComponentsInChildren<StartButton>(true)).Single();
            start.studioOpeningCat = roots.SelectMany(r => r.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                .Single(r => r.sharedMesh && r.sharedMesh.name == "CatMesh");
        }
        else if (scene.path == scenes + "Main.unity")
        {
            var camera = scene.GetRootGameObjects().Single(root => root.name == "UICamera");
            var panel = camera.transform.Find("Loadout/SettingPopup/AboutPopup/Background");
            var description = panel.Find("AboutUnityText");
            description.GetComponent<Text>().text = "MetaMentor Game Studio\n\nDodge obstacles, collect fishbones and see how far you can run!";
            UnityEngine.Object.DestroyImmediate(description.Find("VisitUnityButton").gameObject);
            panel.Find("AboutGameChangerText").GetComponent<Text>().text =
                "GameChanger is a charity that supports children facing serious illnesses.";
        }
    }
}

public static class StudioRunnerBuild
{
    private static void BuildTutorialCourse(string root)
    {
        var theme = AssetDatabase.LoadAssetAtPath<ThemeData>(root + "Prefabs/Tutorial/Tutorial.asset");
        string path = root + "Resources/Studio/TutorialCourse.asset";
        var course = AssetDatabase.LoadAssetAtPath<StudioTutorialCourse>(path);
        if (course == null)
        {
            course = ScriptableObject.CreateInstance<StudioTutorialCourse>();
            AssetDatabase.CreateAsset(course, path);
        }
        course.lessons = theme.zones.Select(zone =>
        {
            var layouts = zone.prefabList.Select(reference =>
                AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GUIDToAssetPath(reference.AssetGUID))
                    .GetComponent<TrackSegment>()).ToArray();
            var first = layouts.First();
            if (layouts.Any(layout => !layout.obstaclePositions.SequenceEqual(first.obstaclePositions) ||
                !layout.possibleObstacles.Select(a => a.AssetGUID).SequenceEqual(first.possibleObstacles.Select(a => a.AssetGUID))))
                throw new BuildFailedException("Tutorial scenery variants must share the layout for their lesson.");
            return new StudioTutorialCourse.Lesson { positions = first.obstaclePositions, obstacles = first.possibleObstacles };
        }).ToArray();
        EditorUtility.SetDirty(course);
    }

    private static void ConfigureWebAssets()
    {
        const string root = "Assets/UnityTechnologies/Endless Runner/";
        BuildTutorialCourse(root);
        foreach (var folder in new[] { "Audio/Stems", "Audio/Music" })
        {
            foreach (var guid in AssetDatabase.FindAssets("t:AudioClip", new[] { root + folder }))
            {
                var importer = (AudioImporter)AssetImporter.GetAtPath(AssetDatabase.GUIDToAssetPath(guid));
                var sample = importer.defaultSampleSettings;
                sample.quality = folder == "Audio/Stems" ? 0.22f : 0.35f;
                sample.sampleRateSetting = AudioSampleRateSetting.OverrideSampleRate;
                sample.sampleRateOverride = folder == "Audio/Stems" ? 24000u : 32000u;
                // Unity's Web audio importer uses the default settings in this Web-only checkout.
                importer.defaultSampleSettings = sample;
                importer.SaveAndReimport();
            }
        }
        var atlas = (TextureImporter)AssetImporter.GetAtPath(root + "UI/UISpritesheet.png");
        var webAtlas = atlas.GetPlatformTextureSettings("WebGL");
        webAtlas.overridden = true;
        webAtlas.maxTextureSize = 1024;
        atlas.SetPlatformTextureSettings(webAtlas);
        atlas.SaveAndReimport();
        StudioCatFaceCoordinates.Prepare();
        var illustration = (TextureImporter)AssetImporter.GetAtPath(root + "Resources/Studio/Revive.png");
        illustration.textureType = TextureImporterType.Default;
        illustration.npotScale = TextureImporterNPOTScale.None;
        illustration.alphaIsTransparency = true;
        illustration.mipmapEnabled = false;
        illustration.SaveAndReimport();
        var pipeline = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(root + "Settings/RenderingPipeline.asset");
        pipeline.msaaSampleCount = 2;
        EditorUtility.SetDirty(pipeline);
        foreach (string sound in new[] { "FishboneCollection", "PremiumCurrency", "PowerUp" })
        {
            var importer = (AudioImporter)AssetImporter.GetAtPath(root + "Audio/SFX/" + sound + ".ogg");
            var sample = importer.defaultSampleSettings;
            sample.loadType = AudioClipLoadType.DecompressOnLoad;
            sample.preloadAudioData = true;
            // This staged project builds only Web. These original clips have no platform overrides.
            importer.defaultSampleSettings = sample;
            importer.SaveAndReimport();
            if (importer.defaultSampleSettings.loadType != AudioClipLoadType.DecompressOnLoad)
                throw new BuildFailedException("Could not preload pickup audio: " + sound);
        }
    }

    public static void Build()
    {
        UnityEditor.WebGL.UserBuildSettings.codeOptimization = UnityEditor.WebGL.WasmCodeOptimization.DiskSize;
        ConfigureWebAssets();
        const string path = "Assets/UnityTechnologies/Endless Runner/AddressableAssetsData/AddressableAssetSettings.asset";
        var settings = AssetDatabase.LoadAssetAtPath<AddressableAssetSettings>(path);
        if (settings == null) throw new BuildFailedException("The upstream Addressables settings are missing.");
        AddressableAssetSettingsDefaultObject.Settings = settings;
        var profiles = settings.profileSettings;
        profiles.CreateValue(AddressableAssetSettings.kLocalBuildPath, AddressableAssetSettings.kLocalBuildPathValue);
        profiles.CreateValue(AddressableAssetSettings.kLocalLoadPath, AddressableAssetSettings.kLocalLoadPathValue);
        foreach (var group in settings.groups)
        {
            var schema = group != null ? group.GetSchema<BundledAssetGroupSchema>() : null;
            if (schema == null) continue;
            schema.BuildPath.SetVariableByName(settings, AddressableAssetSettings.kLocalBuildPath);
            schema.LoadPath.SetVariableByName(settings, AddressableAssetSettings.kLocalLoadPath);
            EditorUtility.SetDirty(schema);
        }
        settings.BuildAddressablesWithPlayerBuild = AddressableAssetSettings.PlayerBuildOption.DoNotBuildWithPlayer;
        EditorUtility.SetDirty(settings);
        AssetDatabase.SaveAssets();
        AddressableAssetSettings.BuildPlayerContent(out AddressablesPlayerBuildResult content);
        if (!string.IsNullOrEmpty(content.Error)) throw new BuildFailedException(content.Error);
        StudioWebBuild.Build();
        // Some Web profiles pack streaming assets into data. Serve complete, relative HTTP paths as well.
        var target = Path.Combine(Environment.GetEnvironmentVariable("STUDIO_BUILD_PATH"), "StreamingAssets", "aa");
        var root = Addressables.BuildPath;
        if (!Directory.Exists(root)) throw new BuildFailedException("No Addressables build output.");
        foreach (var file in Directory.GetFiles(root, "*", SearchOption.AllDirectories))
        {
            if (file.EndsWith(".meta")) continue;
            string destination = Path.Combine(target, Path.GetRelativePath(root, file));
            Directory.CreateDirectory(Path.GetDirectoryName(destination));
            File.Copy(file, destination, true);
        }
        if (!File.Exists(Path.Combine(target, "settings.json")))
            throw new BuildFailedException("Addressables settings.json was not staged.");
    }
}
