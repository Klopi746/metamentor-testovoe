using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEngine;

// Bake a second skin for each native rig. The stock FBXs retain their eyes and animations.
public static class StudioCatFaceCoordinates
{
    const string Root = "Assets/UnityTechnologies/Endless Runner/";
    const string Runner = Root + "Art/Models/Cat.fbx";
    const string Opening = Root + "Art/Animations/MenuActors.fbx";
    const int Rings = 10;

    static SkinnedMeshRenderer Cat(string path) =>
        AssetDatabase.LoadAssetAtPath<GameObject>(path).GetComponentsInChildren<SkinnedMeshRenderer>(true)
            .Single(r => r.name == "CatMesh");

    public static void Prepare()
    {
        // Older local checkouts imported an extra overlay into the runner FBX.
        if (Cat(Runner).sharedMesh.subMeshCount != 1)
            AssetDatabase.ImportAsset(Runner, ImportAssetOptions.ForceUpdate | ImportAssetOptions.ForceSynchronousImport);
        var opening = Cat(Opening);
        var names = opening.bones.Select(b => b.name).ToArray();
        Bake(opening.sharedMesh, names, "OpeningSkin");
        var runner = Cat(Runner).sharedMesh;
        var bind = runner.bindposes;
        var reference = opening.sharedMesh.bindposes;
        if (bind.Length != names.Length || bind.Where((m,i) =>
                (m.inverse.GetColumn(3) - reference[i].inverse.GetColumn(3)).sqrMagnitude > 0.000001f).Any())
            throw new BuildFailedException("The optimized runner rig no longer matches the named opening rig.");
        Bake(runner, names, "RunnerSkin");
    }

    static void Bake(Mesh original, string[] bones, string name)
    {
        if (original.subMeshCount != 1) throw new BuildFailedException("Expected the stock cat mesh.");
        var points = original.vertices.ToList();
        var normals = original.normals.ToList();
        var uv = original.uv.ToList();
        var weights = original.boneWeights.ToList();
        var faceUV = points.ConvertAll(_ => Vector3.zero);
        int head = System.Array.IndexOf(bones, "Head");
        var eye = bones.Select(b => b == "LeftEye" || b == "RightEye").ToArray();
        var skull = bones.Select(b => b == "Head" || b.EndsWith("Lid") || b.EndsWith("LidEnd")).ToArray();
        if (head < 0 || eye.Count(v => v) != 2) throw new BuildFailedException("Missing head or eye bones.");

        // UV seams duplicate vertices. Weld their positions only to find the open rim.
        var welded = new Dictionary<Vector3Int,int>();
        var vertex = new int[points.Count];
        for (int i = 0; i < points.Count; i++)
        {
            var key = Vector3Int.RoundToInt(points[i] * 100000);
            if (!welded.TryGetValue(key, out vertex[i])) welded.Add(key, vertex[i] = i);
        }
        var body = new List<int>();
        var boundary = new HashSet<(int a, int b)>();
        void Edge(int a, int b)
        {
            a = vertex[a]; b = vertex[b];
            if (a != b && !boundary.Remove((b,a))) boundary.Add((a,b));
        }
        var tris = original.triangles;
        for (int i = 0; i < tris.Length; i += 3)
        {
            int a = tris[i], b = tris[i + 1], c = tris[i + 2];
            int ba = weights[a].boneIndex0, bb = weights[b].boneIndex0, bc = weights[c].boneIndex0;
            if (eye[ba] || eye[bb] || eye[bc]) continue;
            if (skull[ba] && skull[bb] && skull[bc] && (points[a].z + points[b].z + points[c].z) / 3f > 0.018f)
            {
                Edge(a,b); Edge(b,c); Edge(c,a);
            }
            else { body.Add(a); body.Add(b); body.Add(c); }
        }
        // The two eye sockets and muzzle have been cut out together, leaving one skull outline.
        var rim = boundary.OrderBy(edge => edge.a).ToArray();
        if (rim.Length != 28 || rim.Select(e => e.a).Distinct().Count() != rim.Length ||
            !rim.Select(e => e.a).ToHashSet().SetEquals(rim.Select(e => e.b)))
            throw new BuildFailedException("Unexpected boundary around the cat's face.");
        var headWeight = new BoneWeight {boneIndex0 = head, weight0 = 1f};
        bool AnimatedEye(int bone) => eye[bone] || bones[bone].Contains("Lid");
        foreach (int i in body.Distinct())
        {
            var w = weights[i];
            if (AnimatedEye(w.boneIndex0) || (w.weight1 > 0 && AnimatedEye(w.boneIndex1)) ||
                (w.weight2 > 0 && AnimatedEye(w.boneIndex2)) || (w.weight3 > 0 && AnimatedEye(w.boneIndex3)))
                weights[i] = headWeight;
        }

        var centre = new Vector3(0, 0.907f, 0.212f);
        var surface = new List<int>();
        int Add(Vector3 p, Vector3 n, Vector2 fur, float radius, BoneWeight weight)
        {
            int index = points.Count;
            points.Add(p); normals.Add(n); uv.Add(fur); weights.Add(weight);
            faceUV.Add(new Vector3(0.5f - p.x / 0.615f, (p.y - 0.72f) / 0.365f, radius));
            return index;
        }
        int pole = Add(centre, Vector3.forward, Vector2.zero, 0, headWeight);
        var indices = new Dictionary<int,int[]>();
        foreach (var e in rim)
        {
            int id = e.a;
            var edge = points[id];
            var row = indices[id] = new int[Rings + 1];
            row[0] = pole;
            for (int i = 1; i <= Rings; i++)
            {
                float angle = i * Mathf.PI / (2 * Rings);
                float radius = Mathf.Sin(angle), depth = Mathf.Cos(angle);
                var p = Vector3.Lerp(centre, edge, radius);
                p.z = Mathf.Lerp(edge.z, centre.z, depth);
                var n = new Vector3(p.x / (0.307f * 0.307f), (p.y - centre.y) / (0.203f * 0.203f), depth / 0.212f).normalized;
                n = Vector3.Slerp(n, normals[id], Mathf.SmoothStep(0, 1, Mathf.InverseLerp(0.84f, 1f, radius)));
                row[i] = Add(i == Rings ? edge : p, n, uv[id], radius, i == Rings ? weights[id] : headWeight);
            }
        }
        foreach (var e in rim)
        {
            var a = indices[e.a]; var b = indices[e.b];
            surface.AddRange(new[] {pole, a[1], b[1]});
            for (int r = 2; r <= Rings; r++)
                surface.AddRange(new[] {a[r-1], a[r], b[r], a[r-1], b[r], b[r-1]});
        }
        var mesh = Object.Instantiate(original);
        mesh.name = name;
        mesh.SetVertices(points); mesh.SetNormals(normals); mesh.SetUVs(0, uv); mesh.SetUVs(1, faceUV);
        mesh.boneWeights = weights.ToArray();
        mesh.subMeshCount = 2; mesh.SetTriangles(body, 0); mesh.SetTriangles(surface, 1); mesh.RecalculateBounds();
        var path = Root + "Resources/Studio/" + name + ".asset";
        var previous = AssetDatabase.LoadAssetAtPath<Mesh>(path);
        if (previous == null) AssetDatabase.CreateAsset(mesh, path);
        else { EditorUtility.CopySerialized(mesh, previous); Object.DestroyImmediate(mesh); EditorUtility.SetDirty(previous); }
    }
}
