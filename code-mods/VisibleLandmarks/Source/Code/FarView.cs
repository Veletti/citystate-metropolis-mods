using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;

namespace VisibleLandmarks
{
    // Cómo funciona:
    // - El juego usa una sola distancia para todos los props de tamaño 5 y 6. Aquí se alarga, y a la vez se
    //   pone el límite de siempre a cada modelo, menos a los modelos lejanos de los monumentos.
    // - Cuando la cámara se aleja, el monumento pasa a ser su modelo lejano, que no tiene ese límite.
    //   El cambio ocurre cuando el juego YA dibuja el modelo lejano, así que no se ve ningún salto.
    // De cerca no cambia nada: ni modelos, ni sombras, ni distancias.
    internal static class FarView
    {
        // Lado mínimo, en metros, para tratar un prop de mod como monumento.
        public const float MinSize = 25f;

        // El juego pasa al modelo lejano al 36-44 % de su distancia y empieza a borrarlo al 80 %.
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

        // Límite original de cada modelo, para poder recalcularlo o devolverlo.
        private static readonly List<float> originalLimits = new List<float>();

        // Modelo lejano de cada monumento y el cercano al que pertenece.
        private static readonly Dictionary<int, int> farGeometries = new Dictionary<int, int>();

        private static readonly List<int> gone = new List<int>();

        private static VPIGPropManager manager;

        private static float gameDistance;

        // Lo último que este mod escribió en el juego.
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
                // El juego (u otro mod) ha fijado la distancia sin pasar por el aviso de SetDistanceDefaults.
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
                    gone.Add(pair.Key); // Demolido: el juego ya ha soltado ese hueco.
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

        // Deja el juego como estaba.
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
                // Ya se ha avisado del primer fallo.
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
                    // Un prop que no da sombra de cerca tampoco la da de lejos.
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

        // Cambia el modelo que dibuja una instancia. Devuelve false si el juego aún no la ha preparado.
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

        // Espera a que acabe el dibujo del fotograma anterior antes de tocar sus datos.
        private static void Finish(VPIGPropManager current)
        {
            object jobs = Jobs.GetValue(current);
            jobs.GetType().GetMethod("Complete", Type.EmptyTypes).Invoke(jobs, null);
        }

        // Cada partida cargada crea un gestor nuevo: se olvida todo lo del anterior.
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
