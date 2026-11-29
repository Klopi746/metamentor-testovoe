using UnityEngine;

public class PlayerColorSwitcher : MonoBehaviour
{
    public bool isBlack;
    private SpriteRenderer platform;
    private Animator animator;

    private void Awake()
    {
        platform = GetComponent<SpriteRenderer>();
        animator = GetComponent<Animator>();
    }

    private void Start()
    {
        // Use the balls' sprite shader so both objects interpret the same RGB value identically.
        platform.sharedMaterial = BallSpawner.Instance.enemyBallType1.GetComponent<SpriteRenderer>().sharedMaterial;
        isBlack = PlayerPrefs.GetInt("PlayerColor", 0) == 1;
        platform.color = StudioSwitchPalette.ForState(isBlack);
    }

    private void Update()
    {
        if (!Input.GetMouseButtonDown(0)) return;
        animator.SetTrigger("Clicked");
        isBlack = !isBlack;
        platform.color = StudioSwitchPalette.ForState(isBlack);
        PlayerPrefs.SetInt("PlayerColor", isBlack ? 1 : 0);
    }
}
