using UnityEngine;

// Ordinary fishbones are very short and the magnet can collect several in one physics step.
public sealed class StudioPickupAudio
{
    private readonly AudioSource source;
    private double nextChime;

    public StudioPickupAudio(AudioSource original, AudioClip clip)
    {
        source = original.gameObject.AddComponent<AudioSource>();
        source.playOnAwake = false;
        source.outputAudioMixerGroup = original.outputAudioMixerGroup;
        source.volume = original.volume;
        source.spatialBlend = original.spatialBlend;
        source.priority = original.priority;
        source.clip = clip;
        if (clip != null && clip.loadState == AudioDataLoadState.Unloaded) clip.LoadAudioData();
    }

    public void Play()
    {
        double now = AudioSettings.dspTime;
        if (now < nextChime) return;
        nextChime = now + 0.045;
        source.Play();
    }
}
