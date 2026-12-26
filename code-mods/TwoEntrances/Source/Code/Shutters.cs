using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace TwoEntrances
{
    // The Eixample blocks keep in their texture, always in the same place, the picture of the doorway and that of the shop shutter.
    // With that, each extra doorway is covered with a metal shutter of the same size and the ground floor is still their own.
    // The covers are added to the block catalog before the game uploads it to the graphics card: afterwards it is not possible.
    internal static class Shutters
    {
        private const float Atlas = 4096f;

        private const float Gap = 0.03f;       // How far forward the cover goes so it does not flicker with what is behind

        private static readonly Rect Portal = new Rect(2064f / Atlas, 2064f / Atlas, 360f / Atlas, 560f / Atlas);

        private static readonly Rect Shutter = new Rect(2448f / Atlas, 2064f / Atlas, 440f / Atlas, 520f / Atlas);

        private class Cover
        {
            public Vector3 normal;             // Towards the street, in the block's axes

            public int near;

            public int far = -1;
        }

        private class Piece
        {
            public List<Cover> portals;        // Shutters that cover a doorway

            public List<Cover> shutters;       // Doorways that cover a shutter
        }

        private static readonly Dictionary<int, Piece> pieces = new Dictionary<int, Piece>();

        private static readonly HashSet<Set> sets = new HashSet<Set>();

        public static bool Has(Set set)
        {
            return sets.Contains(set);
        }

        public static void Prepare(VPIGCatalog catalog, Assets assets)
        {
            pieces.Clear();
            sets.Clear();
            int covers = 0;
            foreach (BuildingSets family in assets.allBuildingSets)
            {
                for (int i = 0; i < family.lod0Sets.Length; i++)
                {
                    Set set = family.lod0Sets[i];
                    if (string.IsNullOrEmpty(set.contentID))
                    {
                        continue; // The game's buildings do not have this texture
                    }
                    for (int row = 0; row < 2; row++)
                    {
                        foreach (Shape shape in new[] { Shape.U, Shape.L, Shape.H, Shape.I })
                        {
                            if (set.GetSubSetOrNull(row, (int)shape) == null)
                            {
                                continue;
                            }
                            VPIGGeometryPair pair = catalog.GetPair(family, i, row, (int)shape);
                            if (pieces.ContainsKey(pair.lod0GeometryId))
                            {
                                continue;
                            }
                            Piece piece = new Piece { portals = Covers(catalog, pair, Portal, Shutter), shutters = Covers(catalog, pair, Shutter, Portal) };
                            if (piece.portals.Count + piece.shutters.Count > 0)
                            {
                                pieces.Add(pair.lod0GeometryId, piece);
                                sets.Add(set);
                                covers += piece.portals.Count + piece.shutters.Count;
                            }
                        }
                    }
                }
            }
            TwoEntrancesMod.Instance?.Log("Building styles with shutters: " + sets.Count + " (" + covers + " covers)");
        }

        // Covers the extra doorways; in the chosen cell it leaves the one on its facade, or puts one over the shutter if there is none.
        public static void Dress(LotUnit lot, Entrance entrance, VPIGCatalog catalog, VPIGLotRecord record)
        {
            float ground = Soup.Ground(record);
            Vector3 door = lot.GetTileAt(entrance.walkX, entrance.walkZ).position;
            Vector3 street = -Ramps.Inward(lot.data, entrance.walkSide);
            int count = record.blocks.Count;
            for (int i = 0; i < count; i++)
            {
                VPIGBlockRecord block = record.blocks[i];
                if (block.objectToWorld.m13 > ground + 1f || !pieces.TryGetValue(block.lod0GeometryId, out Piece piece))
                {
                    continue;
                }
                float x = block.objectToWorld.m03 - door.x;
                float z = block.objectToWorld.m23 - door.z;
                bool entry = x * x + z * z < 1f;
                bool open = false;
                foreach (Cover cover in piece.portals)
                {
                    if (entry && Faces(block, cover, street))
                    {
                        open = true;
                    }
                    else
                    {
                        Add(record, catalog, block, cover);
                    }
                }
                if (entry && !open)
                {
                    Cover cover = piece.shutters.Find(other => Faces(block, other, street));
                    if (cover != null)
                    {
                        Add(record, catalog, block, cover);
                    }
                }
            }
        }

        // The chamfer, at 45 degrees, works for both of its streets.
        private static bool Faces(VPIGBlockRecord block, Cover cover, Vector3 street)
        {
            Matrix4x4 m = block.objectToWorld;
            Vector3 n = cover.normal;
            float x = m.m00 * n.x + m.m01 * n.y + m.m02 * n.z;
            float z = m.m20 * n.x + m.m21 * n.y + m.m22 * n.z;
            return x * street.x + z * street.z > 0.6f;
        }

        private static void Add(VPIGLotRecord record, VPIGCatalog catalog, VPIGBlockRecord block, Cover cover)
        {
            int far = cover.far >= 0 ? cover.far : cover.near;
            record.blocks.Add(new VPIGBlockRecord
            {
                lod0GeometryId = cover.near,
                lod1GeometryId = far,
                lod0MaterialGroup = block.lod0MaterialGroup,
                lod1MaterialGroup = cover.far >= 0 ? block.lod1MaterialGroup : block.lod0MaterialGroup,
                lod0VertexCount = (int)catalog.Geometry(cover.near).vertexCount,
                lod1VertexCount = (int)catalog.Geometry(far).vertexCount,
                objectToWorld = block.objectToWorld
            });
        }

        private static List<Cover> Covers(VPIGCatalog catalog, VPIGGeometryPair pair, Rect from, Rect to)
        {
            List<Cover> covers = new List<Cover>();
            uint brick = catalog.Geometry(pair.lod0GeometryId).weatherBrick;
            foreach (VPIGVertex[] panel in Panels(catalog, pair.lod0GeometryId, from))
            {
                covers.Add(new Cover { normal = panel[0].normal, near = Register(catalog, panel, from, to, brick) });
            }
            if (covers.Count > 0 && pair.lod1GeometryId != pair.lod0GeometryId)
            {
                foreach (VPIGVertex[] panel in Panels(catalog, pair.lod1GeometryId, from))
                {
                    Cover cover = covers.Find(other => other.far < 0 && Soup.Dot(other.normal, panel[0].normal) > 0.9f);
                    if (cover != null)
                    {
                        cover.far = Register(catalog, panel, from, to, brick);
                    }
                }
            }
            return covers;
        }

        // The rectangles whose corners fall exactly on those of the picture: their triangles, grouped by facade.
        private static List<VPIGVertex[]> Panels(VPIGCatalog catalog, int id, Rect picture)
        {
            List<VPIGVertex> vertices = Soup.Read(catalog, id);
            List<List<VPIGVertex>> panels = new List<List<VPIGVertex>>();
            for (int i = 0; i < vertices.Count; i += 3)
            {
                if (!Corner(vertices[i].uv, picture) || !Corner(vertices[i + 1].uv, picture) || !Corner(vertices[i + 2].uv, picture))
                {
                    continue;
                }
                List<VPIGVertex> panel = panels.Find(other => Soup.Dot(other[0].normal, vertices[i].normal) > 0.99f);
                if (panel == null)
                {
                    panel = new List<VPIGVertex>();
                    panels.Add(panel);
                }
                panel.AddRange(vertices.GetRange(i, 3));
            }
            return panels.ConvertAll(panel => panel.ToArray());
        }

        private static bool Corner(Vector2 uv, Rect picture)
        {
            const float Near = 0.001f; // Four pixels: the next picture is 24 away
            return (Mathf.Abs(uv.x - picture.xMin) < Near || Mathf.Abs(uv.x - picture.xMax) < Near)
                && (Mathf.Abs(uv.y - picture.yMin) < Near || Mathf.Abs(uv.y - picture.yMax) < Near);
        }

        private static int Register(VPIGCatalog catalog, VPIGVertex[] panel, Rect from, Rect to, uint brick)
        {
            List<VPIGVertex> cover = new List<VPIGVertex>();
            foreach (VPIGVertex source in panel)
            {
                VPIGVertex vertex = source;
                vertex.position = new Vector3(source.position.x + source.normal.x * Gap, source.position.y, source.position.z + source.normal.z * Gap);
                vertex.uv = new Vector2(
                    to.xMin + (source.uv.x - from.xMin) / from.width * to.width,
                    to.yMin + (source.uv.y - from.yMin) / from.height * to.height);
                cover.Add(vertex);
            }
            return Soup.Add(catalog, cover, brick);
        }
    }

    [HarmonyPatch(typeof(VPIGCatalog), nameof(VPIGCatalog.Build))]
    internal static class CatalogPatch
    {
        private static void Postfix(VPIGCatalog __result, Assets assets)
        {
            try
            {
                Shutters.Prepare(__result, assets);
                Windows.Prepare(__result, assets);
                Portals.Prepare(__result, assets);
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }
    }

    [HarmonyPatch(typeof(VPIGBuildingRecordBuilder), nameof(VPIGBuildingRecordBuilder.Build))]
    internal static class RecordPatch
    {
        private static void Postfix(LotUnit lu, VPIGCatalog catalog, Func<Material, int> materialGroup, VPIGLotRecord __result)
        {
            try
            {
                if (Entrances.Get(lu) != null && !lu.isHouse && lu.RequireUndergroundParking())
                {
                    Garages.Dress(lu, catalog, __result);
                }
                if (!GroundFloorPatch.OneDoor(lu, out Entrance entrance))
                {
                    return;
                }
                if (Shutters.Has(GroundFloorPatch.Style(lu)))
                {
                    Shutters.Dress(lu, entrance, catalog, __result);
                }
                else
                {
                    Windows.Dress(catalog, __result);
                }
                if (Portals.Wanted(lu, entrance))
                {
                    Portals.Dress(lu, entrance, catalog, materialGroup, __result);
                }
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }
    }
}
