"""Build the original Gem Hunter boards, menu and local economy without the UGS player hub."""
import json
from pathlib import Path
import re
import shutil


def prepare_web_gem(project, original, replace_once):
    assets = project / "Assets/GemHunterMatch"
    scripts = assets / "Scripts"
    shutil.copyfile(Path(__file__).parent / "unity/gem/StudioMatchSparkles.cs", scripts / "StudioMatchSparkles.cs")

    def patch(path, *edits):
        content = original(path)
        for before, after in edits:
            content = replace_once(content, before, after)
        path.write_text(content, encoding="utf-8")

    manifest = project / "Packages/manifest.json"
    modules = {k: v for k, v in json.loads(original(manifest))["dependencies"].items()
               if k.startswith("com.unity.modules.") and k.rsplit(".", 1)[1] not in {"vr", "subsystems", "uielementsnative"}}
    versions = {"2d.animation": "16.0.1", "2d.psdimporter": "15.0.1", "2d.sprite": "1.0.0", "2d.tilemap": "1.0.0",
                "2d.tilemap.extras": "9.0.1", "inputsystem": "1.20.1", "render-pipelines.universal": "17.6.0",
                "visualeffectgraph": "17.6.0", "ugui": "2.6.0"}
    packages = {**{"com.unity." + name: version for name, version in versions.items()}, **modules}
    manifest.write_text(json.dumps({"dependencies": packages}, indent=2) + "\n", encoding="utf-8")

    settings = project / "ProjectSettings/EditorBuildSettings.asset"
    scenes = []
    for name in ("Init", "Main", "Level1", "Level2", "Level3"):
        scene = assets / f"Scenes/{name}.unity"
        guid = re.search(r"^guid: (\w+)$", scene.with_suffix(".unity.meta").read_text(), re.M)[1]
        scenes.append(f"  - enabled: 1\n    path: {scene.relative_to(project).as_posix()}\n    guid: {guid}")
    settings.write_text(original(settings).split("  m_Scenes:")[0] + "  m_Scenes:\n" +
                        "\n".join(scenes) + "\n  m_configObjects: {}\n", encoding="utf-8")
    patch(assets / "Data/LevelList.asset", ("030000000400000005000000", "020000000300000004000000"))
    service_settings = project / "ProjectSettings/UnityConnectSettings.asset"
    service_settings.write_text(original(service_settings).replace("m_Enabled: 1", "m_Enabled: 0")
                                .replace("m_InitializeOnStartup: 1", "m_InitializeOnStartup: 0"), encoding="utf-8")
    project_settings = project / "ProjectSettings/ProjectSettings.asset"
    project_settings.write_text(re.sub(r"^(  (?:cloudProjectId|organizationId):).*$", r"\1",
                                       original(project_settings), flags=re.M), encoding="utf-8")
    layout = assets / "UI/MainUI.uxml"
    markup, count = re.subn(r'\n *<Bindings>\s*<ui:DataBinding [^>]+Unity.Services.CloudCode[^>]+/>\s*</Bindings>',
                            "", original(layout))
    if count != 3:
        raise ValueError("Gem Hunter end-screen bindings changed.")
    layout.write_text(markup.replace('name="RenderTarget" style="scale: 1.6 1.6; margin-bottom: 62px;"',
                                     'name="RenderTarget" style="position: absolute; width: 98%; height: 98%; left: 1%; top: 1%;"'),
                      encoding="utf-8")
    patch(assets / "UI/MainUI.uss",
          ("Curse%20Casual%20SDF.asset?fileID=11400000&guid=0a460f6750bafb142b0340a5e205adf4&type=2#Curse Casual SDF",
           "Curse%20Casual%20SDF%201.asset?fileID=11400000&guid=09026341ac107ec4baba5f3955745af6&type=2#Curse Casual SDF 1"))
    patch(scripts / "Authoring/GemPlacerTile.cs", ("using GemHunterUGS.Scripts;\n", ""),
          ("using UnityEngine.Rendering.UI;\n", ""))
    patch(scripts / "InitLoader.cs", ("SceneManager.LoadScene(1, LoadSceneMode.Single);",
          'int.TryParse(StudioLaunchConfig.Get("startLevel"), out int level);\n'
          '            SceneManager.LoadScene(1 + Mathf.Clamp(level, 0, 3), LoadSceneMode.Single);'))
    ui = scripts / "UI/UIHandler.cs"
    content = original(ui)
    content = re.sub(r"^using (?:GemHunterUGS\.[^;]+|Unity\.Services\.[^;]+|Unity\.Properties);\n", "", content, flags=re.M)
    start = content.index("            // We are doing a light integration")
    end = content.index("            m_BottomBarRoot =", start)
    content = content[:start] + "            UpdateTopBarData();\n\n" + content[end:]
    start = content.index("        private void SetupTopBarBindings(")
    end = content.index("        public void Init()", start)
    content = content[:start] + content[end:]
    content = replace_once(content, "GameManager.Instance.EndLevelContinueReturnToHub();\n                    // SceneManager.LoadScene(1, LoadSceneMode.Single);",
                           'SceneManager.LoadScene("Main", LoadSceneMode.Single);')
    content = replace_once(content, "SceneManager.LoadScene(6, LoadSceneMode.Single);", 'SceneManager.LoadScene("Main", LoadSceneMode.Single);')
    content = replace_once(content, "m_ReplayButton.clicked += () =>\n            {", """m_ReplayButton.clicked += () =>
            {
                if (GameManager.Instance.Lives <= 0) return;
                m_ReplayButton.SetEnabled(false);
                GameManager.Instance.LoseLife();""")
    content = replace_once(content, "                GameManager.Instance.TriggerReplayLevelLostEvent();\n", "")
    content = replace_once(content, "m_ReplayButton.style.display = DisplayStyle.Flex;",
                           "m_ReplayButton.SetEnabled(GameManager.Instance.Lives > 0);\n            m_ReplayButton.style.display = DisplayStyle.Flex;")
    content = replace_once(content, "        public void Init()", """        public Rect BoardViewport()
        {
            var root = m_Document.rootVisualElement;
            Rect panel = root.worldBound;
            Rect top = root.Q("TopBar").worldBound;
            Rect bottom = root.Q("BottomBar").worldBound;
            if (panel.height <= 0 || !(bottom.yMin > top.yMax))
                return Rect.MinMaxRect(0.02f, 0.12f, 0.98f, 0.79f);
            return Rect.MinMaxRect(0.02f, (panel.yMax - bottom.yMin) / panel.height,
                                   0.98f, (panel.yMax - top.yMax) / panel.height);
        }

        public void Init()""")
    content = replace_once(content, "m_LevelName.text = LevelData.Instance.LevelName;",
                           "m_LevelName.text = LevelData.Instance.LevelName;\n"
                           "            m_Document.rootVisualElement.schedule.Execute(() => GameManager.Instance.ComputeCamera());")
    ui.write_text(content, encoding="utf-8")
    camera = scripts / "GameManager.cs"
    content = original(camera)
    first = content.index("            //we offset of 1 up")
    last = content.index("Camera.main.orthographicSize = halfSize;", first) + len("Camera.main.orthographicSize = halfSize;")
    content = content[:first] + """            var camera = Camera.main;
            Rect area = UIHandler.Instance.BoardViewport();
            float padding = 2f * LevelData.Instance.BorderMargin;
            float halfSize = 0.5f * Mathf.Max((bounds.size.x + 1 + padding) / (camera.aspect * area.width),
                                              (bounds.size.y + 1 + padding) / area.height);
            camera.orthographicSize = halfSize;
            camera.transform.position = center + Vector3.back * 10f + Vector3.up * ((0.5f - area.center.y) * 2f * halfSize);""" + content[last:]
    camera.write_text(content, encoding="utf-8")

    # WebGL 2 cannot run the sample's GPU particle simulations. Detach those graphs in this checkout.
    for path in (*assets.rglob("*.prefab"), *assets.rglob("*.unity")):
        if b"\nVisualEffect:" not in path.read_bytes():
            continue
        content = original(path)
        content = re.sub(r"(\nVisualEffect:\n(?:(?!^---).)*?\n  m_Asset: )\{[^}]+\}",
                         r"\g<1>{fileID: 0}", content, flags=re.M | re.S)
        path.write_text(content, encoding="utf-8")
    patch(scripts / "VFXPoolSystem.cs",
          ("if (m_Lookup.ContainsKey(prefab))", "if (!SystemInfo.supportsComputeShaders || m_Lookup.ContainsKey(prefab))"),
          ("if (!m_Lookup.TryGetValue(prefab, out var vfxInstance))",
           "if (!SystemInfo.supportsComputeShaders) return null;\n            if (!m_Lookup.TryGetValue(prefab, out var vfxInstance))"))
    patch(scripts / "Board.cs", ("if (GemHoldPrefab != null)", "if (SystemInfo.supportsComputeShaders && GemHoldPrefab != null)"),
          ("if (HoldTrailPrefab != null)", "if (SystemInfo.supportsComputeShaders && HoldTrailPrefab != null)"),
          ("if (m_HoldTrailInstance.gameObject.activeSelf)", "if (m_HoldTrailInstance != null && m_HoldTrailInstance.gameObject.activeSelf)"))
    patch(scripts / "BonusGem/ColorClean.cs", ("m_PositionMap.filterMode = FilterMode.Point;",
          "if (!SystemInfo.supportsComputeShaders)\n            {\n                GameManager.Instance.PlaySFX(TriggerSound);\n"
          "                return;\n            }\n            m_PositionMap.filterMode = FilterMode.Point;"))
    patch(scripts / "LevelData.cs", ("Instance = this;", """Instance = this;
            if (!SystemInfo.supportsComputeShaders) webSparkles = gameObject.AddComponent<StudioMatchSparkles>();"""),
          ("GameManager.Instance.ComputeCamera();", """m_StartingWidth = Screen.width;
                m_StartingHeight = Screen.height;
                GameManager.Instance.ComputeCamera();"""),
          ("public bool Matched(Gem gem)\n        {", """private StudioMatchSparkles webSparkles;

        public bool Matched(Gem gem)
        {
            if (webSparkles != null) webSparkles.Play(gem);"""))
