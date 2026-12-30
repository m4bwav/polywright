// Plays a soft_modes.py rig in Unity: springs on the CPU, shapes as blend shapes. See soft-modes.md.
// Put it on the object that has the SkinnedMeshRenderer with the soft_00, soft_01... shapes, parented to the bone.
// harvestwright: 1yx6z6k https://www.reddit.com/r/TopologyAI/comments/1yx6z6k/nextgen_body_physics_on_a_realtime_performance/ tier - 2026-12-30 (idea from the post, written fresh)
using System;
#if UNITY_5_3_OR_NEWER
using UnityEngine;
#endif

[Serializable] public class SoftMode { public string name; public double hz, damping; public double[] push, square; }
[Serializable] public class SoftRig { public double[] gravity, rest_push; public int lead; public SoftMode[] modes; }

/// The springs alone, no Unity types. Poses are in the rig's space: right-handed, z up, metres, seconds.
public class SoftSprings
{
    readonly SoftRig rig; readonly double[] y, v; readonly double[] kick = new double[6], w = new double[3], vel = new double[3], nv = new double[3], nw = new double[3], rel = new double[9], R = new double[9], p = new double[3];
    bool placed, moving;
    public readonly double[] weights;

    public SoftSprings(SoftRig rig) { this.rig = rig; y = new double[rig.modes.Length]; v = new double[y.Length]; weights = new double[y.Length]; }

    /// After a teleport or a cut: forget the motion and settle at once.
    public void Reset() { placed = false; moving = false; }

    /// r: rotation, row by row; pos: position; h: seconds since the last call.
    public void Step(double[] r, double[] pos, double h)
    {
        if (h <= 0) return;
        Array.Clear(kick, 0, 6);
        bool fresh = !placed;
        if (!fresh)
        {
            Array.Clear(rel, 0, 9);
            for (int i = 0; i < 3; i++) nv[i] = (pos[i] - p[i]) / h;
            for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) for (int k = 0; k < 3; k++) rel[3 * i + j] += R[3 * k + i] * r[3 * k + j];
            nw[0] = (rel[7] - rel[5]) / (2 * h); nw[1] = (rel[2] - rel[6]) / (2 * h); nw[2] = (rel[3] - rel[1]) / (2 * h);
            for (int i = 0; i < 3; i++)
            {
                for (int k = 0; k < 3; k++) kick[i] -= R[3 * k + i] * (nv[k] - (moving ? vel[k] : 0));
                kick[3 + i] = nw[i] - (moving ? w[i] : 0);
            }
            Array.Copy(nv, vel, 3); Array.Copy(nw, w, 3); moving = true;
        }
        Array.Copy(r, R, 9); Array.Copy(pos, p, 3); placed = true;
        for (int m = 0; m < y.Length; m++)
        {
            var q = rig.modes[m]; double steady = 0, hit = 0;
            for (int i = 0; i < 3; i++) steady += q.push[i] * (rig.gravity[0] * r[i] + rig.gravity[1] * r[3 + i] + rig.gravity[2] * r[6 + i] - rig.rest_push[i]);
            for (int i = 0; i < 6; i++) hit += q.push[i] * kick[i];
            if (fresh) { y[m] = steady; v[m] = 0; continue; }
            double o = 2 * Math.PI * q.hz, s = q.damping * o, d = o * Math.Sqrt(1 - q.damping * q.damping);
            double e = Math.Exp(-s * h), c = Math.Cos(d * h), n = Math.Sin(d * h) / d, v0 = v[m] + o * o * hit, x = y[m] - steady;
            y[m] = steady + e * (x * c + (v0 + s * x) * n);
            v[m] = e * (v0 * c - (s * v0 + o * o * x) * n);
        }
        for (int m = 0; m < y.Length; m++)
        {
            double t = y[m]; int z = 0;
            for (int i = 0; i < rig.lead; i++) for (int j = i; j < rig.lead; j++) t += rig.modes[m].square[z++] * Clamp1(y[i]) * Clamp1(y[j]);
            weights[m] = t;
        }
    }
    static double Clamp1(double a) { return a < -1 ? -1 : a > 1 ? 1 : a; }
}

#if UNITY_5_3_OR_NEWER
public class SoftModes : MonoBehaviour
{
    public TextAsset rigJson;
    [Tooltip("What moves the part. Empty: this object. On a skinned character: an empty under the bone, turned (90, 0, 0).")] public Transform frame;
    [Tooltip("Largest blend shape weight; 1 is the largest swing of the training clips.")] public float limit = 1.5f;
    [Tooltip("What a full shape is in this mesh: 100 for FBX, 1 for a glTFast import. Read it with Mesh.GetBlendShapeFrameWeight.")] public float full = 100;
    SkinnedMeshRenderer skin; SoftSprings springs; int[] slot;
    readonly double[] r = new double[9], p = new double[3];

    void Start()
    {
        skin = GetComponent<SkinnedMeshRenderer>();
        var rig = JsonUtility.FromJson<SoftRig>(rigJson.text);
        if (!frame) frame = transform;
        springs = new SoftSprings(rig); slot = new int[rig.modes.Length];
        for (int m = 0; m < slot.Length; m++) slot[m] = skin.sharedMesh.GetBlendShapeIndex(rig.modes[m].name);
    }

    public void Teleported() { springs.Reset(); }

    void LateUpdate()  // after the animation has moved the bone
    {
        Vector3 a = frame.position, x = frame.right, y = frame.up, z = frame.forward;
        // A glTF import has rig x, y, z along Unity -x, -z, +y.
        Put(0, -x); Put(1, -z); Put(2, y);
        p[0] = -a.x; p[1] = -a.z; p[2] = a.y;
        springs.Step(r, p, Time.deltaTime);
        for (int m = 0; m < slot.Length; m++)
            if (slot[m] >= 0) skin.SetBlendShapeWeight(slot[m], Mathf.Clamp((float)springs.weights[m], -limit, limit) * full);
    }
    void Put(int col, Vector3 v) { r[col] = -v.x; r[3 + col] = -v.z; r[6 + col] = v.y; }
}
#endif
