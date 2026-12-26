using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace TwoEntrances
{
    // The way between the sidewalk and the chosen door. The game spreads caravans, sofas, tables or clotheslines over the yard, and fences
    // along the edge, without knowing there is a door: whatever is on this strip is not placed, and fences get a gap.
    // The rest of the yard does not change. Parked cars and garbage bags belong to the simulation, not decoration: they are left alone.
    internal class ClearWay
    {
        private const float PropsHalf = 2.2f;   // Half the width free of objects

        private const float FenceHalf = 2.75f;  // The gap in the fences: almost the whole cell, without reaching the ones at the sides

        private const float Wall = 0.6f;        // Whatever is against the facade (mailboxes, lamps) stays

        private const float Headroom = 2.6f;    // Whatever hangs higher is not in the way

        private const float Beyond = 4f;        // From the edge of the lot to the curb

        private readonly LotUnit lot;

        private readonly Vector3 origin;

        private readonly Vector3 along;

        private readonly Vector3 outward;

        private readonly float length;

        internal ClearWay(LotUnit lot, Vector3 position, Vector3 edge, Vector3 inward)
        {
            this.lot = lot;
            origin = position;
            outward = new Vector3(-inward.x, 0f, -inward.z).normalized;
            along = new Vector3(outward.z, 0f, -outward.x);
            length = Vector3.Dot(edge - position, outward) + Beyond;
        }

        public static ClearWay Of(LotUnit lot)
        {
            if (Entrances.Count == 0 || lot == null || lot.isHouse)
            {
                return null;
            }
            Door door = Entrances.GetDoor(lot);
            return door == null ? null : new ClearWay(lot, door.position, door.edge, door.inward);
        }

        // x across the way, y height, z from the facade towards the street
        private Vector3 Local(Vector3 point)
        {
            Vector3 offset = point - origin;
            return new Vector3(Vector3.Dot(offset, along), point.y, Vector3.Dot(offset, outward));
        }

        public bool Has(Vector3 point, float margin)
        {
            Vector3 local = Local(point);
            return Mathf.Abs(local.x) < PropsHalf + margin && local.z > 0f && local.z < length + margin;
        }

        // ---------- Objects ----------

        public bool Blocks(Bounds bounds, Matrix4x4 matrix)
        {
            // On a sloping lot, the unpaved garden follows the terrain and not the height of the building.
            Vector3 center = matrix.MultiplyPoint3x4(bounds.center);
            return Blocks(bounds, matrix, Mathf.Max(lot.SurfaceHeight(center), Raycaster._.GetTerrainHeightAt(center)));
        }

        // Does the object overlap the strip? The two rectangles touch if no direction separates them.
        internal bool Blocks(Bounds bounds, Matrix4x4 matrix, float ground)
        {
            Vector3[] corners = new Vector3[8];
            float bottom = float.MaxValue;
            for (int i = 0; i < 8; i++)
            {
                Vector3 corner = new Vector3((i & 1) == 0 ? bounds.min.x : bounds.max.x, (i & 2) == 0 ? bounds.min.y : bounds.max.y,
                    (i & 4) == 0 ? bounds.min.z : bounds.max.z);
                corners[i] = Local(matrix.MultiplyPoint3x4(corner));
                bottom = Mathf.Min(bottom, corners[i].y);
            }
            if (bottom > ground + Headroom)
            {
                return false;
            }
            Vector3[] strip =
            {
                new Vector3(-PropsHalf, 0f, Wall), new Vector3(PropsHalf, 0f, Wall),
                new Vector3(-PropsHalf, 0f, length), new Vector3(PropsHalf, 0f, length)
            };
            if (Apart(corners, strip, Vector3.right) || Apart(corners, strip, Vector3.forward))
            {
                return false;
            }
            for (int i = 0; i < 3; i++)
            {
                Vector3 axis = matrix.GetColumn(i);
                axis = new Vector3(Vector3.Dot(axis, along), 0f, Vector3.Dot(axis, outward));
                if (axis.sqrMagnitude > 0.0001f && Apart(corners, strip, axis.normalized))
                {
                    return false;
                }
            }
            return true;
        }

        private static bool Apart(Vector3[] a, Vector3[] b, Vector3 axis)
        {
            Range(a, axis, out float minA, out float maxA);
            Range(b, axis, out float minB, out float maxB);
            return maxA <= minB || maxB <= minA;
        }

        private static void Range(Vector3[] points, Vector3 axis, out float min, out float max)
        {
            min = float.MaxValue;
            max = float.MinValue;
            foreach (Vector3 point in points)
            {
                float at = Vector3.Dot(point, axis);
                min = Mathf.Min(min, at);
                max = Mathf.Max(max, at);
            }
        }

        // ---------- Fences ----------

        internal struct Corner
        {
            public Vector3 position;

            public Vector3 normal;

            public Vector4 tangent;

            public Vector2 uv;

            public Color color;

            public Vector3 local;

            public static Corner Between(in Corner a, in Corner b, float t)
            {
                return new Corner
                {
                    position = Vector3.LerpUnclamped(a.position, b.position, t),
                    normal = Vector3.LerpUnclamped(a.normal, b.normal, t),
                    tangent = Vector4.LerpUnclamped(a.tangent, b.tangent, t),
                    uv = Vector2.LerpUnclamped(a.uv, b.uv, t),
                    color = Color.LerpUnclamped(a.color, b.color, t),
                    local = Vector3.LerpUnclamped(a.local, b.local, t)
                };
            }
        }

        // The mesh with the gap for the way, or null if it does not cross it.
        public Mesh Open(Mesh mesh, Matrix4x4 matrix)
        {
            if (mesh == null || !mesh.isReadable)
            {
                return null;
            }
            Vector3[] positions = mesh.vertices;
            Vector3[] normals = mesh.normals;
            Vector4[] tangents = mesh.tangents;
            Vector2[] uvs = mesh.uv;
            Color[] colors = mesh.colors;
            int count = positions.Length;
            Corner[] corners = new Corner[count];
            for (int i = 0; i < count; i++)
            {
                corners[i] = new Corner
                {
                    position = positions[i],
                    normal = normals.Length == count ? normals[i] : Vector3.up,
                    tangent = tangents.Length == count ? tangents[i] : new Vector4(1f, 0f, 0f, 1f),
                    uv = uvs.Length == count ? uvs[i] : Vector2.zero,
                    color = colors.Length == count ? colors[i] : Color.white,
                    local = Local(matrix.MultiplyPoint3x4(positions[i]))
                };
            }
            List<Corner> kept = Cut(corners, mesh.triangles, matrix.inverse);
            if (kept == null)
            {
                return null;
            }
            int[] order = new int[kept.Count];
            for (int i = 0; i < order.Length; i++)
            {
                order[i] = i;
            }
            Mesh open = new Mesh { indexFormat = UnityEngine.Rendering.IndexFormat.UInt32 };
            open.SetVertices(kept.ConvertAll(corner => corner.position));
            open.SetNormals(kept.ConvertAll(corner => corner.normal));
            open.SetTangents(kept.ConvertAll(corner => corner.tangent));
            open.SetUVs(0, kept.ConvertAll(corner => corner.uv));
            if (colors.Length == count)
            {
                open.SetColors(kept.ConvertAll(corner => corner.color));
            }
            open.SetTriangles(order, 0);
            return open;
        }

        internal List<Corner> Cut(Corner[] corners, int[] triangles, Matrix4x4 toMesh)
        {
            List<Corner> kept = new List<Corner>();
            List<Corner>[] ends = { new List<Corner>(), new List<Corner>() };
            bool changed = false;
            for (int i = 0; i < triangles.Length; i += 3)
            {
                Corner a = corners[triangles[i]];
                Corner b = corners[triangles[i + 1]];
                Corner c = corners[triangles[i + 2]];
                float near = Mathf.Min(a.local.z, Mathf.Min(b.local.z, c.local.z));
                float far = Mathf.Max(a.local.z, Mathf.Max(b.local.z, c.local.z));
                float left = Mathf.Min(a.local.x, Mathf.Min(b.local.x, c.local.x));
                float right = Mathf.Max(a.local.x, Mathf.Max(b.local.x, c.local.x));
                if (far < Wall || near > length || right <= -FenceHalf || left >= FenceHalf)
                {
                    kept.Add(a);
                    kept.Add(b);
                    kept.Add(c);
                    continue;
                }
                changed = true;
                Keep(a, b, c, -1f, kept, ends[0]);
                Keep(a, b, c, 1f, kept, ends[1]);
            }
            if (!changed)
            {
                return null;
            }
            Cap(ends[0], -1f, kept, toMesh);
            Cap(ends[1], 1f, kept, toMesh);
            return kept;
        }

        // The part of the triangle that is left on one side of the gap.
        private static void Keep(Corner a, Corner b, Corner c, float side, List<Corner> kept, List<Corner> end)
        {
            Corner[] corners = { a, b, c };
            List<Corner> piece = new List<Corner>(4);
            for (int i = 0; i < 3; i++)
            {
                Corner from = corners[i];
                Corner to = corners[(i + 1) % 3];
                float start = from.local.x * side - FenceHalf;
                float stop = to.local.x * side - FenceHalf;
                if (start >= 0f)
                {
                    piece.Add(from);
                }
                if (start >= 0f != stop >= 0f)
                {
                    Corner cut = Corner.Between(from, to, start / (start - stop));
                    piece.Add(cut);
                    end.Add(cut);
                }
            }
            for (int i = 2; i < piece.Count; i++)
            {
                kept.Add(piece[0]);
                kept.Add(piece[i - 1]);
                kept.Add(piece[i]);
            }
        }

        // The edge of the cut fence: without it, a low wall would look hollow.
        private void Cap(List<Corner> end, float side, List<Corner> kept, Matrix4x4 toMesh)
        {
            if (end.Count < 2)
            {
                return;
            }
            Vector3 min = end[0].local;
            Vector3 max = end[0].local;
            foreach (Corner corner in end)
            {
                min = Vector3.Min(min, corner.local);
                max = Vector3.Max(max, corner.local);
            }
            if (max.z - min.z > 0.7f || max.z - min.z < 0.01f || max.y - min.y < 0.01f)
            {
                return; // More than one fence at this cut, or a sheet with no thickness
            }
            Vector3 normal = toMesh.MultiplyVector(along * -side).normalized; // Faces the gap
            Corner[] quad = new Corner[4];
            for (int i = 0; i < 4; i++)
            {
                Vector3 local = new Vector3(side * FenceHalf, i < 2 ? min.y : max.y, i == 0 || i == 3 ? min.z : max.z);
                Corner nearest = end[0];
                foreach (Corner corner in end)
                {
                    if ((corner.local - local).sqrMagnitude < (nearest.local - local).sqrMagnitude)
                    {
                        nearest = corner;
                    }
                }
                Vector3 world = origin + along * local.x + outward * local.z;
                world.y = local.y;
                nearest.position = toMesh.MultiplyPoint3x4(world);
                nearest.normal = normal;
                nearest.local = local;
                quad[i] = nearest;
            }
            Vector3 facing = Vector3.Cross(quad[1].position - quad[0].position, quad[2].position - quad[0].position);
            int[] order = Vector3.Dot(facing, normal) > 0f ? new[] { 0, 1, 2, 0, 2, 3 } : new[] { 0, 2, 1, 0, 3, 2 };
            foreach (int index in order)
            {
                kept.Add(quad[index]);
            }
        }

        // ---------- Trees ----------

        // The ones already planted. The game keeps them in its own grid, which does not match the cells.
        public void ClearTrees()
        {
            for (float z = 0.5f; z < length - Beyond + 1f; z += 1f)
            {
                for (float x = -PropsHalf; x <= PropsHalf; x += PropsHalf / 2f)
                {
                    Vector3 point = origin + along * x + outward * z;
                    if (Ramps.TreeAt(point, out Vector3 tree) && Has(tree, 0f) && Local(tree).z < length - Beyond + 0.5f)
                    {
                        FloraMatrix._.ClearFloraAtWorldPosition(point);
                    }
                }
            }
        }
    }

    // All the objects of a lot go through here, both the ones on the ground and the ones from the blocks.
    [HarmonyPatch(typeof(LotProping), "PlaceProp")]
    internal static class PlacePropPatch
    {
        private static bool Prefix(LotUnit lu, GameObject prop, Matrix4x4 matrix)
        {
            if (Entrances.Count == 0)
            {
                return true;
            }
            try
            {
                ClearWay way = ClearWay.Of(lu);
                return way == null || !prop.TryGetComponent(out MeshFilter filter) || !way.Blocks(filter.sharedMesh.bounds, matrix);
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
                return true;
            }
        }
    }

    // The ground of the path: the game's plain tile with the same paving as the street's sidewalk, instead of the varied ones of the
    // yard (benches, flower beds, broken concrete). The cell that bends to join the street already has its own.
    [HarmonyPatch(typeof(LotParking), nameof(LotParking.GroundPrefab))]
    internal static class PavingPatch
    {
        private const float Skirt = 2.5f; // How far down the edge of the plain tile goes; the yard ones go further

        private static void Postfix(LotUnit lu, int x, int z, ref Quaternion rotation, ref GameObject __result)
        {
            if (__result == null || Entrances.Count == 0 || lu.isHouse || __result == Assets._.walkEntry)
            {
                return;
            }
            try
            {
                LotTile tile = lu.data.grid[x, z];
                if (tile.type != (byte)TileType.WalkingAccess || tile.position.y < lu.data.height - Skirt)
                {
                    return;
                }
                Door door = Entrances.GetDoor(lu);
                if (door != null && Ramps.OnPath(door, x, z))
                {
                    __result = Assets._.buildingWalk;
                    rotation = lu.data.lotRotation * Quaternion.Euler(0f, door.side < 2 ? 0f : 90f, 0f);
                }
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }
    }

    // The bushes of the ground tiles and the facade are not objects, and are removed from the list before they are planted.
    [HarmonyPatch(typeof(LotProping), nameof(LotProping.InstantiateProps))]
    internal static class ShrubsPatch
    {
        private static void Prefix(LotUnit lu)
        {
            try
            {
                ClearWay way = ClearWay.Of(lu);
                if (way != null)
                {
                    lu.pus.RemoveAll(prop => prop.propType == PropType.Flora && way.Has(prop.position, 0f)
                        && prop.position.y < lu.SurfaceHeight(prop.position) + 2f);
                }
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }
    }

    // It is the last thing the game adds before merging all the lot's fences into a single mesh.
    [HarmonyPatch(typeof(LotBuilding), nameof(LotBuilding.BuildParkingFence))]
    internal static class FencePatch
    {
        private static void Postfix(LotUnit lu)
        {
            try
            {
                ClearWay way = ClearWay.Of(lu);
                if (way == null)
                {
                    return;
                }
                foreach (GameObject fence in lu.propAtlas)
                {
                    MeshFilter filter = fence.GetComponent<MeshFilter>();
                    Mesh open = way.Open(filter.sharedMesh, filter.transform.localToWorldMatrix);
                    if (open != null)
                    {
                        filter.sharedMesh = open;
                        UnityEngine.Object.Destroy(open); // At the end of the frame: the game copies it before
                    }
                }
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }
    }
}
