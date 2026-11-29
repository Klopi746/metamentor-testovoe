using System;
using UnityEngine;
using UnityEngine.AddressableAssets;

public sealed class StudioTutorialCourse : ScriptableObject
{
    [Serializable]
    public class Lesson
    {
        public AssetReference[] obstacles;
        public float[] positions;
    }

    public Lesson[] lessons;

    public void PrepareObstacles(TrackManager track)
    {
        // Only the current section and its neighbour commit to a gesture. The rest
        // of the street is already visible and can serve whichever lesson comes next.
        int count = Mathf.Min(2, track.segments.Count);
        for (int i = 0; i < count; i++)
        {
            var segment = track.segments[i];
            if (segment.tutorialObstaclesReady) continue;
            var lesson = lessons[track.currentZone];
            segment.obstaclePositions = lesson.positions;
            segment.possibleObstacles = lesson.obstacles;
            segment.tutorialObstaclesReady = true;
            track.SpawnObstacle(segment);
            track.tutorialSegmentPrepared?.Invoke(segment);
        }
    }
}
