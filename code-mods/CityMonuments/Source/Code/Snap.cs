using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace CityMonuments
{
    // Encaja un monumento en los puntos de la calle de los que salen las parcelas: la fachada en la línea de los edificios
    // y una esquina en un punto. Así la parcela de al lado empieza justo donde acaba el monumento.
    public static class Snap
    {
        public struct Anchor
        {
            public Vector3 position;
            public Vector3 along;  // A lo largo de la calle
            public Vector3 inward; // Hacia dentro de la manzana
        }

        // Lo que mide el monumento desde su centro, tal como va a quedar: hacia la calle y hacia cada lado.
        public struct Size
        {
            public float front;
            public float left;  // Con la calle delante, hacia la izquierda de quien mira desde dentro de la manzana
            public float right;
        }

        private const float Pull = 14f;     // A esta distancia del cursor, el monumento salta a su sitio
        private const float Skew = 3.5f;    // En una curva, la otra esquina no cae exacta en un punto
        private const float Bulge = 4f;
        private const float Shrink = 0.4f;  // Tocar la acera o al vecino no es pisarlos
        private const int MostRings = 50;   // Los que tiene el juego

        private static readonly List<Anchor> anchors = new List<Anchor>();

        // El monumento que se está colocando está encajado en la calle.
        public static bool Active { get; private set; }

        public static void Release()
        {
            Active = false;
        }

        public static void Tighten(ref Bounds placement)
        {
            Vector3 extents = placement.extents;
            extents.x = Mathf.Max(0.1f, extents.x - Shrink);
            extents.z = Mathf.Max(0.1f, extents.z - Shrink);
            placement.extents = extents;
        }

        // rotation: lo que ha girado el jugador. Elige qué lado da a la calle, de 90 en 90 grados.
        public static bool Place(Bounds footprint, float front, float rotation, ref Vector3 cursor, out float turn)
        {
            float quarter = Mathf.Round(rotation / 90f) * 90f;
            float toStreet = front - quarter; // En el espacio del monumento
            Size size = new Size
            {
                front = PropTool.Reach(footprint, toStreet),
                left = PropTool.Reach(footprint, toStreet - 90f),
                right = PropTool.Reach(footprint, toStreet + 90f)
            };
            float around = Mathf.Max(size.left + size.right, size.front) + Pull + 12f;
            Gather(cursor, around);
            turn = 0f;
            Vector3 mouse = cursor;
            bool found = Find(anchors, mouse, size, out Vector3 position, out Vector3 inward, out Vector3 corner, out Vector3 other);
            int rings = 0;
            if (found)
            {
                cursor = new Vector3(position.x, Raycaster._.GetTerrainHeightAt(position), position.z);
                turn = Mathf.Atan2(-inward.x, -inward.z) * Mathf.Rad2Deg - front + quarter - rotation;
                Active = true;
                Ring(corner, true);
                Ring(other, true);
            }
            Vector3 center = cursor;
            anchors.Sort((a, b) => Flat(a.position - center).sqrMagnitude.CompareTo(Flat(b.position - center).sqrMagnitude));
            foreach (Anchor anchor in anchors)
            {
                if (!found || (Flat(anchor.position - corner).sqrMagnitude > 1f && Flat(anchor.position - other).sqrMagnitude > 1f))
                {
                    Ring(anchor.position, false);
                }
            }
            if (rings > 0)
            {
                ToolManager._.HideRings(rings);
            }
            return found;

            void Ring(Vector3 at, bool snapped)
            {
                if (rings < MostRings)
                {
                    ToolManager._.ShowRing(rings++, at, snapped);
                }
            }
        }

        private static void Gather(Vector3 center, float radius)
        {
            anchors.Clear();
            float limit = radius * radius;
            foreach (SplineComputer road in RoadManager._.GetGeoFilteredRoads(radius))
            {
                if (road == null || road.roadData == null || !LotManager.Zonable(road.roadData.RoadMesh()))
                {
                    continue;
                }
                AddSide(road.zoningPointsLeft);
                AddSide(road.zoningPointsRight);
            }
            // Los puntos de las esquinas no saben de qué calle son: valen si siguen la línea de una.
            int own = anchors.Count;
            foreach (RoadIntersection crossing in RoadManager._.GetGeoFilteredIntersections(radius))
            {
                if (crossing == null)
                {
                    continue;
                }
                foreach (BezierPoint point in crossing.zoningPoints)
                {
                    for (int i = 0; i < own; i++)
                    {
                        Vector3 to = Flat(point.position - anchors[i].position);
                        float distance = to.magnitude;
                        if (distance > 1f && distance < 9f && Mathf.Abs(Vector3.Dot(to, anchors[i].inward)) < 0.5f)
                        {
                            Anchor corner = anchors[i];
                            corner.position = point.position;
                            anchors.Add(corner);
                            break;
                        }
                    }
                }
            }

            void AddSide(BezierPoint[] points)
            {
                if (points == null)
                {
                    return;
                }
                foreach (BezierPoint point in points)
                {
                    if (point.code == (byte)LotCode.Green || Flat(point.position - center).sqrMagnitude > limit) // Verde: el juego no deja usarlo
                    {
                        continue;
                    }
                    Vector3 inside = LotManager._.PerpendicularOffset(!point.rightSide, 1f, point.position, point.tangent0) - point.position;
                    Vector3 inward = Flat(inside).normalized;
                    anchors.Add(new Anchor { position = point.position, along = Vector3.Cross(Vector3.up, inward), inward = inward });
                }
            }
        }

        // De todas las maneras de poner una esquina en un punto, la más cercana al cursor.
        public static bool Find(List<Anchor> anchors, Vector3 cursor, Size size, out Vector3 position, out Vector3 inward, out Vector3 corner, out Vector3 other)
        {
            position = inward = corner = other = Vector3.zero;
            float width = size.left + size.right;
            float nearest = Pull;
            foreach (Anchor anchor in anchors)
            {
                for (int side = -1; side <= 1; side += 2) // Hacia qué lado se extiende el monumento desde esta esquina
                {
                    Vector3 along = anchor.along * side;
                    Vector3 rough = Center(anchor.position, along, anchor.inward, side, 0f, size);
                    if (Flat(rough - cursor).magnitude > nearest + Skew)
                    {
                        continue;
                    }
                    // La otra esquina, en el punto que toque: en una calle curva la fachada va de punto a punto.
                    float best = Skew;
                    Vector3 end = anchor.position + along * width;
                    foreach (Anchor candidate in anchors)
                    {
                        Vector3 to = Flat(candidate.position - anchor.position);
                        float distance = to.magnitude;
                        if (Mathf.Abs(distance - width) < best && Vector3.Dot(to, along) > 0.9f * distance && Vector3.Dot(candidate.inward, anchor.inward) > 0.7f)
                        {
                            best = Mathf.Abs(distance - width);
                            end = candidate.position;
                        }
                    }
                    along = Flat(end - anchor.position).normalized;
                    Vector3 into = Vector3.Cross(along, Vector3.up) * side;
                    // Si la acera hace barriga entre las dos esquinas, el monumento se retira lo justo.
                    float back = 0f;
                    foreach (Anchor between in anchors)
                    {
                        Vector3 to = Flat(between.position - anchor.position);
                        float depth = Vector3.Dot(to, into);
                        float distance = Vector3.Dot(to, along);
                        if (distance > 0f && distance < width && depth > back && depth < Bulge)
                        {
                            back = depth;
                        }
                    }
                    Vector3 center = Center(anchor.position, along, into, side, back, size);
                    float score = Flat(center - cursor).magnitude;
                    if (score < nearest)
                    {
                        nearest = score;
                        position = center;
                        inward = into;
                        corner = anchor.position;
                        other = end;
                    }
                }
            }
            return nearest < Pull;
        }

        private static Vector3 Center(Vector3 corner, Vector3 along, Vector3 inward, int side, float back, Size size)
        {
            // "along" con side 1 va hacia la izquierda de quien mira a la calle desde dentro.
            return corner + along * (side > 0 ? size.right : size.left) + inward * (size.front + back);
        }

        private static Vector3 Flat(Vector3 vector)
        {
            return new Vector3(vector.x, 0f, vector.z);
        }
    }

    // El juego ya encaja los objetos en los caminos de los parques. Si no hay ninguno cerca, los monumentos encajan en la calle.
    // Con Mayús pulsada, libre.
    [HarmonyPatch(typeof(PropTool), "SnapToPaths")]
    internal static class SnapPatch
    {
        private static void Prefix(ref Vector3 cursor, out Vector3 __state)
        {
            __state = cursor;
            Snap.Release();
        }

        private static void Postfix(ref Vector3 cursor, Vector3 __state, int ___propTypeIndex, float ___rotation, Bounds ___ghostFootprint, ref float ___snapTurn)
        {
            try
            {
                if (cursor != __state || !CityMonumentsMod.Options.snap || Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift) || Catalog.At(___propTypeIndex) == null)
                {
                    return;
                }
                float front = PropsLibrary._.playerProps[___propTypeIndex].front;
                if (Snap.Place(___ghostFootprint, front, ___rotation, ref cursor, out float turn))
                {
                    ___snapTurn = turn;
                }
            }
            catch (System.Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    [HarmonyPatch(typeof(PropTool), nameof(PropTool.PropOverlapsBlocker))]
    internal static class SnapFitPatch
    {
        private static void Prefix(ref Bounds placement)
        {
            if (Snap.Active && PropTool._ != null && PropTool._.isActiveAndEnabled)
            {
                Snap.Tighten(ref placement);
            }
        }
    }
}
