using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace CityMonuments
{
    // Snaps a monument to the street points that lots start from: the facade on the building line
    // and a corner on a point. That way the next lot starts right where the monument ends.
    public static class Snap
    {
        public struct Anchor
        {
            public Vector3 position;
            public Vector3 along;  // Along the street
            public Vector3 inward; // Into the block
        }

        // The monument's size from its center, as it will be placed: towards the street and towards each side.
        public struct Size
        {
            public float front;
            public float left;  // Facing the street, to the left of someone looking from inside the block
            public float right;
        }

        private const float Pull = 14f;     // Within this distance of the cursor, the monument jumps into place
        private const float Skew = 3.5f;    // On a curve, the other corner does not fall exactly on a point
        private const float Bulge = 4f;
        private const float Shrink = 0.4f;  // Touching the sidewalk or the neighbor is not overlapping them
        private const int MostRings = 50;   // The ones the game has

        private static readonly List<Anchor> anchors = new List<Anchor>();

        // The monument being placed is snapped to the street.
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

        // rotation: how much the player has turned it. Chooses which side faces the street, in steps of 90 degrees.
        public static bool Place(Bounds footprint, float front, float rotation, ref Vector3 cursor, out float turn)
        {
            float quarter = Mathf.Round(rotation / 90f) * 90f;
            float toStreet = front - quarter; // In the monument's space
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
            // The corner points do not know which street they belong to: they are valid if they follow the line of one.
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
                    if (point.code == (byte)LotCode.Green || Flat(point.position - center).sqrMagnitude > limit) // Green: the game does not allow using it
                    {
                        continue;
                    }
                    Vector3 inside = LotManager._.PerpendicularOffset(!point.rightSide, 1f, point.position, point.tangent0) - point.position;
                    Vector3 inward = Flat(inside).normalized;
                    anchors.Add(new Anchor { position = point.position, along = Vector3.Cross(Vector3.up, inward), inward = inward });
                }
            }
        }

        // Of all the ways to put a corner on a point, the one closest to the cursor.
        public static bool Find(List<Anchor> anchors, Vector3 cursor, Size size, out Vector3 position, out Vector3 inward, out Vector3 corner, out Vector3 other)
        {
            position = inward = corner = other = Vector3.zero;
            float width = size.left + size.right;
            float nearest = Pull;
            foreach (Anchor anchor in anchors)
            {
                for (int side = -1; side <= 1; side += 2) // Which way the monument extends from this corner
                {
                    Vector3 along = anchor.along * side;
                    Vector3 rough = Center(anchor.position, along, anchor.inward, side, 0f, size);
                    if (Flat(rough - cursor).magnitude > nearest + Skew)
                    {
                        continue;
                    }
                    // The other corner, on whichever point fits: on a curved street the facade goes from point to point.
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
                    // If the sidewalk bulges between the two corners, the monument moves back just enough.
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
            // "along" with side 1 goes to the left of someone looking at the street from inside.
            return corner + along * (side > 0 ? size.right : size.left) + inward * (size.front + back);
        }

        private static Vector3 Flat(Vector3 vector)
        {
            return new Vector3(vector.x, 0f, vector.z);
        }
    }

    // The game already snaps objects to park paths. If there are none close, monuments snap to the street.
    // With Shift held down, free.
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
