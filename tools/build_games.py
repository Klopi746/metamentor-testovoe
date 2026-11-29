"""Prepare pinned upstream projects in .work and build their original Unity scenes."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
from runner_web import prepare_web_runner
from gem_web import prepare_web_gem

ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = ROOT / "tools" / "unity"
SOURCES = {
    "trash-dash": ("Unity-Technologies/EndlessRunnerSampleGame", "6.3", "08f48818e94f7f1559f61693125ce7640486d4eb"),
    "color-switch": ("Klopi746/MTS_Hack20", "main", "909a71156b2775ad9cca533f7718200150274d52"),
    "gem-hunter-match": ("Unity-Technologies/com.unity.services.samples.use-cases", "main", "a30d3466675a8f759e3f6e7c3f5005620e121612"),
}


def replace_once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f"Upstream source does not match the adapter: {before[:70]}")
    return text.replace(before, after, 1)


def checkout(game):
    remote, branch, revision = SOURCES[game]
    repo = ROOT / ".work" / game
    repo.parent.mkdir(exist_ok=True)
    if not repo.exists():
        origin = f"https://github.com/{remote}.git"
        sibling = ROOT.parent / "MTS_Hack20"
        if game == "color-switch" and (sibling / ".git").exists():
            origin = str(sibling)
        subprocess.run(["git", "clone", "--filter=blob:none", "--branch", branch, "--no-checkout", origin, str(repo)], check=True)
        if game == "color-switch":
            subprocess.run(["git", "sparse-checkout", "set", "GameDev"], cwd=repo, check=True)
        if game == "gem-hunter-match":
            subprocess.run(["git", "sparse-checkout", "set", "GemHunterMatch3/Assets/GemHunterMatch",
                            "GemHunterMatch3/Packages", "GemHunterMatch3/ProjectSettings"], cwd=repo, check=True)
        subprocess.run(["git", "checkout", "--detach", revision], cwd=repo, check=True)
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    if actual != revision:
        raise RuntimeError(f"{repo} is at {actual}. Expected {revision}.")
    return repo, repo / {"color-switch": "GameDev", "gem-hunter-match": "GemHunterMatch3"}.get(game, "")


def source(repo, path):
    rel = path.relative_to(repo).as_posix()
    return subprocess.check_output(["git", "show", f"HEAD:{rel}"], cwd=repo).decode("utf-8-sig").replace("\r\n", "\n")


def prepare(game):
    repo, project = checkout(game)
    editor = project / "Assets" / "StudioBuild" / "Editor"
    editor.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ADAPTERS / "StudioWebBuild.cs", editor / "StudioWebBuild.cs")
    template = project / "Assets/WebGLTemplates/MetaMentor"
    template.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ADAPTERS / "web/index.html", template / "index.html")
    for name in ("mark.svg", "engine.css", "engine.js"):
        shutil.copyfile(ROOT / "server/static" / name, template / name)
    if game == "trash-dash":
        shutil.copyfile(ADAPTERS / "StudioRunnerBuild.cs", editor / "StudioRunnerBuild.cs")
        runtime = project / "Assets" / "UnityTechnologies" / "Endless Runner" / "Runtime"
        prepare_web_runner(runtime, lambda path: source(repo, path), replace_once)
        covers = ROOT / "builds" / "art"
        covers.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(runtime.parent / "UI" / "StoreIcon.png", covers / "trash-dash.png")
        controller = runtime / "Characters" / "CharacterInputController.cs"
        controls = source(repo, controller)
        controls = replace_once(controls, "#if UNITY_EDITOR || UNITY_STANDALONE", "#if UNITY_EDITOR || UNITY_STANDALONE || UNITY_WEBGL")
        controls = replace_once(controls, "#else\n        // Use touch input on mobile", "#endif\n#if !UNITY_EDITOR && !UNITY_STANDALONE\n        // Touch remains available on mobile browsers.")
        controls = replace_once(controls, "TutorialMoveCheck(2) && diff.y < 0", "diff.y < 0 && TutorialMoveCheck(2)")
        controls = replace_once(controls, "else if(TutorialMoveCheck(1))", "else if(diff.y > 0 && TutorialMoveCheck(1))")
        controller.write_text(controls, encoding="utf-8")
        data = runtime / "PlayerData.cs"
        player = replace_once(source(repo, data), 'm_Instance.saveFile = Application.persistentDataPath + "/save.bin";',
            'var campaign = StudioLaunchConfig.Get("campaign");\n'
            '        var filename = string.IsNullOrEmpty(campaign) ? "save.bin" : "studio-" + Hash128.Compute(campaign) + ".bin";\n'
            '        m_Instance.saveFile = Application.persistentDataPath + "/" + filename;')
        player = replace_once(player, 'm_Instance.CheckMissionsCount();\n    }\n\n\tstatic public void NewSave()',
            'var selected = StudioLaunchConfig.Get("character");\n'
            '        if (selected == "Trash Cat" || selected == "Rubbish Raccoon")\n'
            '        {\n            if (!m_Instance.characters.Contains(selected)) m_Instance.AddCharacter(selected);\n'
            '            m_Instance.usedCharacter = m_Instance.characters.IndexOf(selected);\n        }\n'
            '        m_Instance.CheckMissionsCount();\n    }\n\n\tstatic public void NewSave()')
        # Older saves stored the untouched 0 dB mixer default as an explicit value.
        player = replace_once(player, "static int s_Version = 12;", "static int s_Version = 13;")
        player = replace_once(player, "masterVolume = r.ReadSingle ();",
            "masterVolume = r.ReadSingle ();\n"
            "            if (ver < 13 && Mathf.Approximately(masterVolume, 0f)) masterVolume = 20f * Mathf.Log10(0.30f);")
        data.write_text(player, encoding="utf-8")
    elif game == "gem-hunter-match":
        runtime = project / "Assets/GemHunterMatch/Scripts"
        prepare_web_gem(project, lambda path: source(repo, path), replace_once)
    else:
        runtime = project / "Assets" / "Scripts"
        game_scripts = runtime / "Game 1 Scripts"
        shutil.copyfile(ADAPTERS / "StudioSwitchPalette.cs", game_scripts / "StudioSwitchPalette.cs")
        shutil.copyfile(ADAPTERS / "PlayerColorSwitcher.cs", game_scripts / "PlayerColorSwitcher.cs")
        enemy = game_scripts / "EnemyBall.cs"
        enemy.write_text(replace_once(source(repo, enemy), "player = FindAnyObjectByType<PlayerColorSwitcher>();",
            "player = FindAnyObjectByType<PlayerColorSwitcher>();\n"
            "        GetComponent<SpriteRenderer>().color = StudioSwitchPalette.ForState(isBlack);"), encoding="utf-8")
        loader = runtime / "DataLoaderSCRIPT.cs"
        original = source(repo, loader)
        adapted = replace_once(original, "if (isDataImporter) GetData();", """if (isDataImporter)
        {
            var background = StudioLaunchConfig.Get("backgroundColor") ?? "F4F4F4";
            if (background.Length == 6 && ColorUtility.TryParseHtmlString("#" + background, out _))
                DataToUse["backgroundColor"] = background;
            if (int.TryParse(StudioLaunchConfig.Get("difficulty"), out var difficulty))
                DataToUse["difficulty"] = Mathf.Clamp(difficulty, 1, 3).ToString();
            SetDataSCRIPT.Invoke("SetData", 0f);
        }""")
        loader.write_text(adapted, encoding="utf-8")
    shutil.copyfile(ADAPTERS / "StudioLaunchConfig.cs", runtime / "StudioLaunchConfig.cs")
    return project


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", choices=SOURCES)
    parser.add_argument("--editor", default="6000.6.7f1")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--output", type=Path, help="Build into a staging directory before replacing the live game.")
    args = parser.parse_args()
    project = prepare(args.game)
    if not args.prepare_only:
        target = (args.output or ROOT / "builds" / args.game).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        env = {**os.environ, "STUDIO_GAME": args.game, "STUDIO_BUILD_PATH": str(target)}
        subprocess.run(["unity", "build", str(project), "--target", "WebGL", "--editor-version", args.editor,
                        "--execute-method", "StudioRunnerBuild.Build" if args.game == "trash-dash" else "StudioWebBuild.Build",
                        "--log-file", str(ROOT / ".work" / f"{args.game}.log"),
                        "--args=-accept-apiupdate", "--no-tail", "--non-interactive"], env=env, check=True)
