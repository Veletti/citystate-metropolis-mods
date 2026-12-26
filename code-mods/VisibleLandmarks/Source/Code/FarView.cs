using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;

namespace VisibleLandmarks
{
    // How it works:
    // - The game uses a single distance for all props of size 5 and 6. Here it is extended, and at the same time
    //   the usual limit is set on every model except the far models of the landmarks.
    // - When the camera moves away, the landmark becomes its far model, which does not have that limit.
    //   The change happens when the game is ALREADY drawing the far model, so there is no visible jump.
    // Up close nothing changes: neither models, nor shadows, nor distances.
    internal static class FarView
    {
        // Minimum side, in meters, to treat a modded prop as a landmark.
        public const float MinSize = 25f;

        // The game switches to the far model at 36-44% of its distance and starts fading it out at 80%.
        private const float GoFar = 0.6f;

        private const float GoNear = 0.55f;

        private class Landmark
        {
            public int near;

            public int far;

            public Vector3 center;

            public bool isFar;
        }

        private const BindingFlags Any = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;

        private static readonly FieldInfo Distance = Field("space5PlusDistance");

        private static readonly FieldInfo Records = Field("cullingRecords");

        private static readonly FieldInfo Geometries = Field("geometryCulling");

        private static readonly FieldInfo Slots = Field("slotGeometry");

        private static readonly FieldInfo Owners = Field("ownerInstances");

        private static readonly FieldInfo Jobs = Field("cullingJobs");

        private static readonly MethodInfo AddGeometry = typeof(VPIGPropManager).GetMethod("GetOrAddGeometry", Any)
            ?? throw new MissingMethodException("VPIGPropManager.GetOrAddGeometry");

        private static readonly Dictionary<int, Landmark> landmarks = new Dictionary<int, Landmark>();

        // Original limit of each model, to be able to recompute it or restore it.
        private static readonly List<float> originalLimits = new List<float>();

        // Far model of each landmark and the near one it belongs to.
        private static readonly Dictionary<int, int> farGeometries = new Dictionary<int, int>();

        private static readonly List<int> gone = new List<int>();

        private static VPIGPropManager manager;

        private static float gameDistance;

        // The last thing this mod wrote into the game.
        private static float writtenDistance;

        private static float wantedDistance = 6000f;

        private static bool enabled = true;

        private static bool dirty;

        public static int Count => landmarks.Count;

        public static void Configure(bool on, float distance)
        {
            enabled = on;
            wantedDistance = distance;
            dirty = true;
        }

        public static void SetGameDistance(VPIGPropManager current, float distance)
        {
            Use(current);
            gameDistance = distance;
            dirty = true;
        }

        public static void Add(VPIGPropManager current, object owner, Mesh mesh, Mesh farMesh, Vector3 center)
        {
            Use(current);
            List<int> slots = ((Dictionary<object, List<int>>)Owners.GetValue(current))[owner];
            int slot = slots[slots.Count - 1];
            int near = (int)AddGeometry.Invoke(current, new object[] { mesh, 0 });
            int far = (int)AddGeometry.Invoke(current, new object[] { farMesh, 0 });
            landmarks[slot] = new Landmark { near = near, far = far, center = center };
            if (near != far && !farGeometries.ContainsKey(far))
            {
                farGeometries.Add(far, near);
                dirty = true;
            }
        }

        public static void Tick(VPIGPropManager current, Vector3 camera)
        {
            Use(current);
            float inGame = (float)Distance.GetValue(current);
            if (gameDistance <= 0f || (!dirty && inGame != writtenDistance))
            {
                // The game (or another mod) has set the distance without going through the SetDistanceDefaults notice.
                gameDistance = inGame;
                dirty = true;
            }
            object geometries = Geometries.GetValue(current);
            int count = (int)geometries.GetType().GetProperty("Length").GetValue(geometries);
            if (dirty || count != originalLimits.Count)
            {
                ApplyLimits(current, geometries, count);
                dirty = false;
            }

            List<int> slotGeometry = (List<int>)Slots.GetValue(current);
            foreach (KeyValuePair<int, Landmark> pair in landmarks)
            {
                Landmark landmark = pair.Value;
                if (slotGeometry[pair.Key] != landmark.near)
                {
                    gone.Add(pair.Key); // Demolished: the game has already released that slot.
                    continue;
                }
                float share = Vector3.Distance(landmark.center, camera) / gameDistance;
                bool wantFar = enabled && landmark.near != landmark.far && share > (landmark.isFar ? GoNear : GoFar);
                if (wantFar != landmark.isFar && Swap(current, pair.Key, wantFar ? landmark.near : landmark.far, wantFar ? landmark.far : landmark.near))
                {
                    landmark.isFar = wantFar;
                }
            }
            foreach (int slot in gone)
            {
                landmarks.Remove(slot);
            }
            gone.Clear();
        }

        // Leaves the game as it was.
        public static void Stop()
        {
            enabled = false;
            try
            {
                if (manager != null && gameDistance > 0f)
                {
                    dirty = true;
                    Tick(manager, Vector3.zero);
                }
            }
            catch (Exception)
            {
                // The first failure has already been reported.
            }
        }

        private static void ApplyLimits(VPIGPropManager current, object geometries, int count)
        {
            Finish(current);
            PropertyInfo item = geometries.GetType().GetProperty("Item");
            FieldInfo limit = null;
            FieldInfo shadows = null;
            for (int i = 0; i < count; i++)
            {
                object[] index = { i };
                object value = item.GetValue(geometries, index);
                if (limit == null)
                {
                    limit = value.GetType().GetField("maxDistance", Any);
                    shadows = value.GetType().GetField("shadows", Any);
                }
                if (i == originalLimits.Count)
                {
                    originalLimits.Add((float)limit.GetValue(value));
                }
                float original = originalLimits[i];
                float result = original;
                if (farGeometries.TryGetValue(i, out int near))
                {
                    // A prop that casts no shadow up close casts none from afar either.
                    shadows.SetValue(value, shadows.GetValue(item.GetValue(geometries, new object[] { near })));
                }
                else if (enabled)
                {
                    result = (original > 0f) ? Mathf.Min(original, gameDistance) : gameDistance;
                }
                limit.SetValue(value, result);
                item.SetValue(geometries, value, index);
            }
            writtenDistance = enabled ? Mathf.Max(gameDistance, wantedDistance) : gameDistance;
            Distance.SetValue(current, writtenDistance);
        }

        // Changes the model an instance draws. Returns false if the game has not prepared it yet.
        private static bool Swap(VPIGPropManager current, int slot, int from, int to)
        {
            object records = Records.GetValue(current);
            PropertyInfo item = records.GetType().GetProperty("Item");
            object[] index = { slot };
            object record = item.GetValue(records, index);
            FieldInfo geometry = record.GetType().GetField("geometry", Any);
            if ((int)geometry.GetValue(record) != from)
            {
                return false;
            }
            Finish(current);
            geometry.SetValue(record, to);
            item.SetValue(records, record, index);
            return true;
        }

        // Waits for the previous frame's drawing to finish before touching its data.
        private static void Finish(VPIGPropManager current)
        {
            object jobs = Jobs.GetValue(current);
            jobs.GetType().GetMethod("Complete", Type.EmptyTypes).Invoke(jobs, null);
        }

        // Each loaded city creates a new manager: everything from the previous one is forgotten.
        private static void Use(VPIGPropManager current)
        {
            if (ReferenceEquals(manager, current))
            {
                return;
            }
            manager = current;
            gameDistance = 0f;
            landmarks.Clear();
            originalLimits.Clear();
            farGeometries.Clear();
            dirty = true;
        }

        private static FieldInfo Field(string name)
        {
            return typeof(VPIGPropManager).GetField(name, Any) ?? throw new MissingFieldException("VPIGPropManager." + name);
        }
    }
}
