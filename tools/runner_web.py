"""Apply the studio's rendering and pickup changes to the pinned Unity runner."""
import shutil
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "unity" / "runner"
TUTORIAL_CLEARS_PER_MOVE = 1


def prepare_web_runner(runtime, read_original, replace_once):
    root = runtime.parent
    shaders = root / "Art/Shaders"

    def patch(path, *edits):
        content = read_original(path)
        for before, after in edits:
            content = replace_once(content, before, after)
        path.write_text(content, encoding="utf-8")

    resources = root / "Resources" / "Studio"
    resources.mkdir(parents=True, exist_ok=True)
    editor = root.parents[1] / "StudioBuild/Editor"
    plugins = root.parents[1] / "Plugins/WebGL"
    plugins.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ASSETS / "StudioCatFaceCoordinates.cs", editor / "StudioCatFaceCoordinates.cs")
    shutil.copyfile(ASSETS / "StudioCatFace.jslib", plugins / "StudioCatFace.jslib")
    shutil.copyfile(ASSETS / "StudioTouchStart.jslib", plugins / "StudioTouchStart.jslib")
    shutil.copyfile(ASSETS / "StudioTouchStart.cs", runtime / "UI/StudioTouchStart.cs")
    shutil.copyfile(ASSETS / "StudioTutorialCourse.cs", runtime / "Tracks/StudioTutorialCourse.cs")
    shutil.copyfile(ASSETS / "StudioCatFace.cs", runtime / "Characters/StudioCatFace.cs")
    shutil.copyfile(ASSETS / "StudioCatFace.shader", resources / "CatFace.shader")
    patch(runtime / "Characters/Character.cs", ("    public string characterName;", "    void Awake() => StudioCatFace.Apply(this);\n\n    public string characterName;"))
    patch(runtime / "GameManager/LoadoutState.cs",
          ("tutorialBlocker.SetActive(!PlayerData.instance.tutorialDone);",
           "StudioRunnerUI.SetTouchHints(tutorialBlocker.transform.root);\n        tutorialBlocker.SetActive(!PlayerData.instance.tutorialDone);"),
          ("                    m_Character = newChar;", "                    m_Character = newChar;\n                    StudioCatFace.ShowInMenu(tutorialBlocker, newChar);"))
    shutil.copyfile(ASSETS / "StudioRevive.png", resources / "Revive.png")
    shutil.copyfile(ASSETS.parent / "common/RussoOne-Regular.ttf", resources / "Title.ttf")
    shutil.copyfile(ASSETS / "StudioRunnerUI.cs", runtime / "UI/StudioRunnerUI.cs")
    patch(runtime / "UI/StartButton.cs", ("    public void StartGame()",
          "    public SkinnedMeshRenderer studioOpeningCat;\n\n    void Start()\n    {\n        if (StudioTouchStart.IsTouchBrowser) gameObject.AddComponent<StudioTouchStart>();\n        StudioCatFace.ApplyOpening(studioOpeningCat);\n        StudioRunnerUI.SetCampaignTitle();\n    }\n\n    public void StartGame()"))
    patch(runtime / "GameManager/GameState.cs",
          ("trackManager.newSegmentCreated =", "trackManager.tutorialSegmentPrepared ="),
          ("int k_ObstacleToClear = 3;", f"int k_ObstacleToClear = {TUTORIAL_CLEARS_PER_MOVE};"),
          # Offer the same gesture again after a missed obstacle.
          ("            trackManager.characterController.characterCollider.tutorialHitObstacle = false;",
           "            m_DisplayTutorial = trackManager.characterController.characterCollider.tutorialHitObstacle;\n"
           "            trackManager.characterController.characterCollider.tutorialHitObstacle = false;"),
          # A collision on a queued section from the previous lesson belongs to that lesson.
          ("                    m_CountObstacles = true;",
           "                    m_CountObstacles = true;\n"
           "                    trackManager.characterController.characterCollider.tutorialHitObstacle = false;"),
          ("gameOverPopup.SetActive(false);",
           "StudioRunnerUI.PrepareRevive(gameOverPopup.transform);\n        gameOverPopup.SetActive(false);"))
    patch(runtime / "Characters/RestartRunning.cs", ("TrackManager.instance.StartMove();",
          "TrackManager.instance.RecoverFromHit();"))

    for name in ("StudioStreetLight.cginc", "StudioSky.shader", "StudioSky.shader.meta",
                 "CurvedCode.cginc", "UnlitBlinking.shader"):
        shutil.copyfile(ASSETS / name, shaders / name)
    for filename, variant in (("CurvedUnlit.shader", "STUDIO_OPAQUE"), ("CurvedUnlitCloud.shader", "STUDIO_CLOUD")):
        patch(shaders / filename, ('#include "CurvedCode.cginc"', f'#define {variant}\n\t\t\t#include "CurvedCode.cginc"'))
    patch(root / "Art/Materials/Sky.mat", ("guid: d63f5eb2904b2b346afd16ebb961ff06", "guid: ddb6937cb5884cee9409cdc71975fb84"))
    patch(shaders / "CurvedRotation.shader",
          ("float4 color : COLOR;", "float4 color : COLOR;\n            half3 normal : NORMAL;"),
          ("o.color = v.color;", """half3 objectNormal = v.normal;
            float2 sc = float2(sin(_Time.y * 3.14), cos(_Time.y * 3.14));
            objectNormal.xz = float2(dot(v.normal.xz, sc.yx), dot(v.normal.xz, float2(-sc.x, sc.y)));
            half3 n = UnityObjectToWorldNormal(objectNormal);
            half glint = saturate(dot(n, half3(-0.52h, 0.68h, -0.52h)));
            o.color = v.color;
            o.color.rgb *= lerp(half3(0.93h, 0.84h, 0.76h), half3(1.28h, 1.20h, 0.95h), glint);
            o.color.rgb += glint * glint * glint * half3(0.16h, 0.11h, 0.05h);"""))

    patch(root / "Audio/Mixers/MainMix.mixer",
          ("18e7de1653a5b4a5fa39da897d0087c7: 0", "18e7de1653a5b4a5fa39da897d0087c7: -10.457575"))
    patch(runtime / "Sounds/MusicPlayer.cs", ("Application.targetFrameRate = 30;", "Application.targetFrameRate = 60;"))
    shutil.copyfile(ASSETS / "StudioPickupAudio.cs", runtime / "Characters/StudioPickupAudio.cs")
    patch(runtime / "Characters/CharacterCollider.cs",
          ("protected AudioSource m_Audio;", "protected AudioSource m_Audio;\n    private StudioPickupAudio fishboneAudio;"),
          ("m_Audio = GetComponent<AudioSource>();",
           "m_Audio = GetComponent<AudioSource>();\n        fishboneAudio = new StudioPickupAudio(m_Audio, coinSound);"),
          ("if (magnetCoins.Contains(c.gameObject))\n\t\t\t\tmagnetCoins.Remove(c.gameObject);", "magnetCoins.Remove(c.gameObject);"),
          ("m_Audio.PlayOneShot(coinSound);", "fishboneAudio.Play();"))
    patch(runtime / "Pooler.cs",
          ("public GameObject Get(Vector3 pos, Quaternion quat)", "public GameObject Get(Vector3 pos, Quaternion quat, Transform parent = null)"),
          ("ret.SetActive(true);\n\t\tret.transform.position = pos;\n\t\tret.transform.rotation = quat;",
           "ret.transform.SetParent(parent, false);\n        ret.transform.SetPositionAndRotation(pos, quat);\n        ret.SetActive(true);"),
          ("obj.transform.SetParent(null);\n\t\tobj.SetActive(false);", "obj.SetActive(false);\n        obj.transform.SetParent(null, false);"))
    patch(runtime / "Tracks/TrackSegment.cs",
          ("public Transform pathParent;", "[System.NonSerialized] public bool tutorialObstaclesReady;\n    public Transform pathParent;"),
          ("\t\t\tt.SetParent(null);\n", ""))
    patch(runtime / "Tracks/TrackManager.cs",
          ("public System.Action<TrackSegment> newSegmentCreated;",
           "private StudioTutorialCourse tutorialCourse;\n    public System.Action<TrackSegment> tutorialSegmentPrepared;"),
          ("                m_CurrentThemeData = tutorialThemeData;",
           "            {\n                m_CurrentThemeData = tutorialThemeData;\n"
           "                tutorialCourse = Resources.Load<StudioTutorialCourse>(\"Studio/TutorialCourse\");\n            }"),
          ("(m_IsTutorial ? 4 : k_DesiredSegmentCount)", "k_DesiredSegmentCount"),
          ("        if (!m_IsMoving)\n            return;",
           "        if (m_IsTutorial) tutorialCourse.PrepareObstacles(this);\n\n        if (!m_IsMoving)\n            return;"),
          ("        if (m_SafeSegementLeft <= 0)\n", "        if (!m_IsTutorial && m_SafeSegementLeft <= 0)\n"),
          ("        else\n            m_SafeSegementLeft -= 1;", "        else if (!m_IsTutorial)\n            m_SafeSegementLeft -= 1;"),
          ("        if (newSegmentCreated != null) newSegmentCreated.Invoke(newSegment);", ""),
          ("protected float m_Speed;", """protected float m_Speed;
    private const float HitRecoverySeconds = 0.7f;
    private float hitRecoveryTarget;
    private float hitRecoveryRate;"""),
          ("if (isRestart)\n            m_Speed = minSpeed;", """if (isRestart)
        {
            m_Speed = minSpeed;
            hitRecoveryTarget = minSpeed;
        }"""),
          ("    public void StopMove()", """    public void RecoverFromHit()
    {
        float beforeImpact = Mathf.Clamp(m_Speed, minSpeed, maxSpeed);
        StartMove();
        hitRecoveryTarget = beforeImpact;
        hitRecoveryRate = (beforeImpact - minSpeed) / HitRecoverySeconds;
    }

    public void StopMove()"""),
          ("characterController.StartRunning();\n        StartMove();",
           "characterController.StartRunning();\n        if (m_Rerun) RecoverFromHit();\n        else StartMove();"),
          ("""if (m_Speed < maxSpeed)
                m_Speed += k_Acceleration * Time.deltaTime;
            else
                m_Speed = maxSpeed;""", """if (m_Speed < hitRecoveryTarget)
                m_Speed = Mathf.MoveTowards(m_Speed, hitRecoveryTarget, hitRecoveryRate * Time.deltaTime);
            else
                m_Speed = Mathf.MoveTowards(m_Speed, maxSpeed, k_Acceleration * Time.deltaTime);"""),
          ("RenderSettings.fogColor = m_CurrentThemeData.fogColor;", """bool daylight = m_CurrentThemeData == tutorialThemeData || m_CurrentThemeData.themeName == "Day";
            Shader.SetGlobalFloat("_StudioDaySky", daylight ? 1f : 0f);
            RenderSettings.fogColor = daylight ? new Color(0.94f, 0.78f, 0.72f) : m_CurrentThemeData.fogColor;"""),
          ("float currentWorldPos = 0.0f;", "float currentWorldPos = 0.0f;\n            int positionsThisFrame = 0;"),
          ("toUse = Coin.coinPool.Get(pos, rot);\n                        toUse.transform.SetParent(segment.collectibleTransform, true);",
           "toUse = Coin.coinPool.Get(pos, rot, segment.collectibleTransform);"),
          ("""                    if (toUse != null)
                    {
                        //TODO : remove that hack related to #issue7
                        Vector3 oldPos = toUse.transform.position;
                        toUse.transform.position += Vector3.back;
                        toUse.transform.position = oldPos;
                    }""", ""),
          ("currentWorldPos += increment;", """currentWorldPos += increment;
                if (++positionsThisFrame == 8 && currentWorldPos < segment.worldLength)
                {
                    positionsThisFrame = 0;
                    yield return null;
                    if (segment == null) yield break;
                }"""))
    patch(runtime / "Consumable/Consumable.cs",
          ("protected bool m_Active = true;", """private UnityEngine.ResourceManagement.AsyncOperations.AsyncOperationHandle<GameObject> warmEffect;

    private void Start()
    {
        if (ActivatedParticleReference != null && ActivatedParticleReference.RuntimeKeyIsValid())
            warmEffect = Addressables.LoadAssetAsync<GameObject>(ActivatedParticleReference.RuntimeKey);
    }

    private void OnDestroy()
    {
        if (warmEffect.IsValid()) Addressables.Release(warmEffect);
    }

    protected bool m_Active = true;"""))
