using UnityEngine;

namespace Match3
{
    // Lightweight feedback for WebGL 2, using the original gem art.
    public sealed class StudioMatchSparkles : MonoBehaviour
    {
        const int Capacity = 48;
        const float Lifetime = 0.34f;
        readonly SpriteRenderer[] sparks = new SpriteRenderer[Capacity];
        readonly Vector3[] velocities = new Vector3[Capacity];
        readonly float[] ages = new float[Capacity];
        int next;

        void Awake()
        {
            for (int i = 0; i < Capacity; ++i)
            {
                var spark = new GameObject("Gem glint").AddComponent<SpriteRenderer>();
                spark.transform.SetParent(transform, false);
                spark.enabled = false;
                sparks[i] = spark;
            }
        }

        public void Play(Gem gem)
        {
            if (gem.UISprite == null) return;
            var source = gem.GetComponentInChildren<SpriteRenderer>();
            for (int i = 0; i < 4; ++i)
            {
                int slot = next;
                next = (next + 1) % Capacity;
                var spark = sparks[slot];
                spark.sprite = gem.UISprite;
                spark.sortingLayerID = source ? source.sortingLayerID : 0;
                spark.sortingOrder = source ? source.sortingOrder + 4 : 4;
                float angle = (38 + i * 90) * Mathf.Deg2Rad;
                velocities[slot] = new Vector3(Mathf.Cos(angle), Mathf.Sin(angle) + .4f) * 2.25f;
                ages[slot] = 0;
                spark.transform.position = gem.transform.position;
                spark.transform.localScale = Vector3.one * .23f / Mathf.Max(.01f, spark.sprite.bounds.size.x);
                spark.color = Color.white;
                spark.enabled = true;
            }
        }

        void Update()
        {
            float dt = Time.deltaTime;
            for (int i = 0; i < Capacity; ++i)
            {
                var spark = sparks[i];
                if (!spark.enabled) continue;
                ages[i] += dt;
                if (ages[i] >= Lifetime) { spark.enabled = false; continue; }
                spark.transform.position += velocities[i] * dt;
                spark.color = new Color(1f, 1f, 1f, 1f - ages[i] / Lifetime);
            }
        }
    }
}
