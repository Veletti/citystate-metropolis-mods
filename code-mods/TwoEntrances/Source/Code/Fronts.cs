using System.Collections.Generic;
using UnityEngine;

namespace TwoEntrances
{
    // At the garage stretch the usual ground floor is still behind, and whatever sticks out of it (shutters, awnings, lamps)
    // shows in front. Each block is stored split: the flat wall on one side and, on the other, the relief of each facade.
    // At that stretch the wall is drawn with the relief of the other facades, but not the door's.
    // The same is used for the mod's door, which also has a wall panel around it that covers the windows.
    internal static class Garages
    {
        private const float Top = 3.05f;       // How far the garage door and its canopy reach

        private const float High = 2.9f;       // Height of the wall panel, up to the edge of the first floor

        private const float Tile = 6f;

        private class Piece
        {
            public int wall;

            public readonly Dictionary<int, int> panels = new Dictionary<int, int>();  // Facade -> flat wall panel up to the first floor

            public readonly Dictionary<int, int> reliefs = new Dictionary<int, int>(); // Facade (0 to 3) -> block with its relief
        }

        private static readonly Vector3[] Sides = { new Vector3(1f, 0f, 0f), new Vector3(0f, 0f, 1f), new Vector3(-1f, 0f, 0f), new Vector3(0f, 0f, -1f) };

        private static readonly Dictionary<int, Piece> pieces = new Dictionary<int, Piece>();

        public static void Clear()
        {
            pieces.Clear();
        }

        public static void Prepare(VPIGCatalog catalog, BuildingSets family, int index, Set set)
        {
            for (int row = 0; row < 2; row++)
            {
                foreach (Shape shape in new[] { Shape.U, Shape.L, Shape.H, Shape.I })
                {
                    if (set.GetSubSetOrNull(row, (int)shape) == null)
                    {
                        continue;
                    }
                    int id = catalog.GetPair(family, index, row, (int)shape).lod0GeometryId;
                    Windows.Glass(catalog, set, (byte)row, shape, out int pane);
                    Prepare(catalog, id, pane);
                }
            }
        }

        // pane: the glass mesh that goes with the block, or -1.
        public static void Prepare(VPIGCatalog catalog, int id, int pane)
        {
            if (pieces.ContainsKey(id))
            {
                return;
            }
            List<VPIGVertex> whole = Soup.Read(catalog, id);
            Split(whole, out List<VPIGVertex> wall, out List<VPIGVertex>[] reliefs, out float[] planes);
            if (pane >= 0 && !pieces.ContainsKey(pane))
            {
                PrepareGlass(catalog, pane, planes);
            }
            if (wall.Count == 0)
            {
                return;
            }
            Piece piece = new Piece { wall = Soup.Add(catalog, wall, (uint)catalog.weatherBrickGeometries.Count + 1) };
            catalog.weatherBrickGeometries.Add(piece.wall);
            for (int side = 0; side < 4; side++)
            {
                if (reliefs[side].Count > 0)
                {
                    piece.reliefs.Add(side, Soup.Add(catalog, reliefs[side], catalog.Geometry(piece.wall).weatherBrick));
                }
                List<VPIGVertex> panel = Panel(whole, side, planes[side]);
                if (panel != null)
                {
                    piece.panels.Add(side, Soup.Add(catalog, panel, catalog.Geometry(piece.wall).weatherBrick));
                }
            }
            pieces.Add(id, piece);
        }

        private static void PrepareGlass(VPIGCatalog catalog, int id, float[] planes)
        {
            Divide(Soup.Read(catalog, id), planes, out List<VPIGVertex> inside, out List<VPIGVertex>[] outside);
            uint brick = catalog.Geometry(id).weatherBrick;
            Piece piece = new Piece();
            for (int side = 0; side < 4; side++)
            {
                if (outside[side].Count > 0)
                {
                    piece.reliefs.Add(side, Soup.Add(catalog, outside[side], brick));
                }
            }
            if (piece.reliefs.Count == 0)
            {
                return;
            }
            if (inside.Count == 0)
            {
                VPIGVertex any = Soup.Read(catalog, id)[0];
                inside.AddRange(new[] { any, any, any }); // A triangle with no area: nothing is drawn
            }
            piece.wall = Soup.Add(catalog, inside, brick);
            pieces.Add(id, piece);
        }

        // A piece of texture placed on the facade: which point of the image falls on each meter.
        private class Paint
        {
            public Vector2 origin;

            public Vector2 along;

            public Vector2 up;

            public float area;

            public float left = float.MaxValue;

            public float right = float.MinValue;

            public float low = float.MaxValue;
        }

        // Flat wall in front of the windows of that facade. The texture continues that of the wall around it: the one that goes from
        // side to side and reaches the ground. If there is none like that (facades all of glass), it is not added.
        internal static List<VPIGVertex> Panel(List<VPIGVertex> piece, int side, float plane)
        {
            const float Out = 0.04f;
            if (plane <= 0f)
            {
                return null;
            }
            Vector3 n = Sides[side];
            Vector3 right = new Vector3(n.z, 0f, -n.x);
            List<Paint> paints = new List<Paint>();
            for (int i = 0; i < piece.Count; i += 3)
            {
                Vector3 a = piece[i].position, b = piece[i + 1].position, c = piece[i + 2].position;
                float depth = Soup.Dot(a, n);
                if (Soup.Dot(piece[i].normal, n) < 0.95f || depth > plane + 0.13f || depth < plane - 0.45f || Mathf.Min(a.y, Mathf.Min(b.y, c.y)) > Top - 0.1f)
                {
                    continue;
                }
                float ax = Soup.Dot(a, right), bx = Soup.Dot(b, right), cx = Soup.Dot(c, right);
                float twice = (bx - ax) * (c.y - a.y) - (cx - ax) * (b.y - a.y);
                if (Mathf.Abs(twice) < 0.04f)
                {
                    continue;
                }
                Vector2 ub = new Vector2(piece[i + 1].uv.x - piece[i].uv.x, piece[i + 1].uv.y - piece[i].uv.y);
                Vector2 uc = new Vector2(piece[i + 2].uv.x - piece[i].uv.x, piece[i + 2].uv.y - piece[i].uv.y);
                Vector2 along = new Vector2((ub.x * (c.y - a.y) - uc.x * (b.y - a.y)) / twice, (ub.y * (c.y - a.y) - uc.y * (b.y - a.y)) / twice);
                Vector2 up = new Vector2((uc.x * (bx - ax) - ub.x * (cx - ax)) / twice, (uc.y * (bx - ax) - ub.y * (cx - ax)) / twice);
                Vector2 origin = new Vector2(piece[i].uv.x - along.x * ax - up.x * a.y, piece[i].uv.y - along.y * ax - up.y * a.y);
                Paint paint = paints.Find(other => Near(other.origin, origin, 0.004f) && Near(other.along, along, 0.001f) && Near(other.up, up, 0.001f));
                if (paint == null)
                {
                    paint = new Paint { origin = origin, along = along, up = up };
                    paints.Add(paint);
                }
                paint.area += Mathf.Abs(twice) / 2f;
                paint.left = Mathf.Min(paint.left, Mathf.Min(ax, Mathf.Min(bx, cx)));
                paint.right = Mathf.Max(paint.right, Mathf.Max(ax, Mathf.Max(bx, cx)));
                paint.low = Mathf.Min(paint.low, Mathf.Min(a.y, Mathf.Min(b.y, c.y)));
            }
            Paint wall = null;
            foreach (Paint paint in paints)
            {
                if (paint.right - paint.left > 5.5f && paint.low < 0.3f && (wall == null || paint.area > wall.area))
                {
                    wall = paint;
                }
            }
            if (wall == null)
            {
                // Facades almost all of glass: the most visible piece of wall at the bottom is used, if its pattern covers the whole cell.
                foreach (Paint paint in paints)
                {
                    if (paint.low < 0.3f && paint.area > 0.4f && Whole(paint) && (wall == null || paint.area > wall.area))
                    {
                        wall = paint;
                    }
                }
                if (wall == null)
                {
                    return null;
                }
                wall.left = -Tile / 2f;
                wall.right = Tile / 2f;
            }
            List<VPIGVertex> panel = new List<VPIGVertex>();
            VPIGVertex At(float x, float y, float z, Vector3 normal)
            {
                Vector3 p = new Vector3(right.x * x + n.x * z, y, right.z * x + n.z * z);
                return new VPIGVertex(p, normal, new Vector4(right.x, 0f, right.z, 1f), new Vector2(wall.origin.x + wall.along.x * x + wall.up.x * y, wall.origin.y + wall.along.y * x + wall.up.y * y));
            }
            float front = plane + Out;
            float l = wall.left;
            float r = wall.right;
            Vector3 left = new Vector3(-right.x, 0f, -right.z);
            Soup.Quad(panel, At(l, 0f, front, n), At(r, 0f, front, n), At(r, High, front, n), At(l, High, front, n));
            Soup.Quad(panel, At(l, 0f, plane, left), At(l, 0f, front, left), At(l, High, front, left), At(l, High, plane, left));
            Soup.Quad(panel, At(r, 0f, front, right), At(r, 0f, plane, right), At(r, High, plane, right), At(r, High, front, right));
            Vector3 sky = new Vector3(0f, 1f, 0f);
            Soup.Quad(panel, At(l, High, front, sky), At(r, High, front, sky), At(r, High, plane, sky), At(l, High, plane, sky));
            return panel;
        }

        // Walls take up half a texture in the game's buildings and a quarter in other mods' atlases: the whole panel has to
        // fit in its square, so the next one does not show. In the game's textures, one square is always the windows'.
        private static bool Whole(Paint paint)
        {
            float cell = Mathf.Abs(paint.along.x) > 0.045f ? 0.5f : 0.25f;
            float u0 = paint.origin.x - paint.along.x * Tile / 2f;
            float u1 = paint.origin.x + paint.along.x * Tile / 2f;
            float v0 = paint.origin.y;
            float v1 = paint.origin.y + paint.up.y * High;
            float u = (u0 + u1) / 2f;
            float v = (v0 + v1) / 2f;
            bool glass = cell > 0.3f && u - Mathf.Floor(u) >= 0.5f && v - Mathf.Floor(v) <= 0.5f;
            float edge = Mathf.Floor(u / cell) * cell - 0.004f;
            float bottom = Mathf.Floor(v / cell) * cell - 0.004f;
            bool inside = Mathf.Min(u0, u1) >= edge && Mathf.Max(u0, u1) <= edge + cell + 0.008f && Mathf.Min(v0, v1) >= bottom && Mathf.Max(v0, v1) <= bottom + cell + 0.008f;
            return inside && !glass;
        }

        private static bool Near(Vector2 a, Vector2 b, float gap)
        {
            return Mathf.Abs(a.x - b.x) < gap && Mathf.Abs(a.y - b.y) < gap;
        }

        internal static void Split(List<VPIGVertex> piece, out List<VPIGVertex> wall, out List<VPIGVertex>[] reliefs, out float[] planes)
        {
            planes = new float[4];
            foreach (Vector4 facade in Windows.Facades(piece))
            {
                for (int side = 0; side < 4; side++)
                {
                    if (facade.x * Sides[side].x + facade.z * Sides[side].z > 0.9f)
                    {
                        planes[side] = facade.w;
                    }
                }
            }
            Divide(piece, planes, out wall, out reliefs);
        }

        internal static void Divide(List<VPIGVertex> piece, float[] planes, out List<VPIGVertex> wall, out List<VPIGVertex>[] reliefs)
        {
            wall = new List<VPIGVertex>(piece.Count);
            reliefs = new[] { new List<VPIGVertex>(), new List<VPIGVertex>(), new List<VPIGVertex>(), new List<VPIGVertex>() };
            for (int i = 0; i < piece.Count; i += 3)
            {
                int side = Relief(piece, i, planes);
                (side < 0 ? wall : reliefs[side]).AddRange(piece.GetRange(i, 3));
            }
        }

        private static int Relief(List<VPIGVertex> piece, int i, float[] planes)
        {
            Vector3 a = piece[i].position;
            Vector3 b = piece[i + 1].position;
            Vector3 c = piece[i + 2].position;
            if (Mathf.Max(a.y, Mathf.Max(b.y, c.y)) > Top || Mathf.Min(a.y, Mathf.Min(b.y, c.y)) > Top - 0.3f)
            {
                return -1;
            }
            for (int side = 0; side < 4; side++)
            {
                float depth = Mathf.Max(Soup.Dot(a, Sides[side]), Mathf.Max(Soup.Dot(b, Sides[side]), Soup.Dot(c, Sides[side])));
                if (planes[side] > 0f && depth > planes[side] + 0.03f)
                {
                    return side;
                }
            }
            return -1;
        }

        public static void Dress(LotUnit lot, VPIGCatalog catalog, VPIGLotRecord record)
        {
            for (int z = 0; z < lot.data.zSize; z++)
            {
                LotTile tile = lot.GetTileAt(lot.data.entranceX.Item1, z);
                if (!tile.exists || tile.type != (byte)TileType.Building)
                {
                    continue;
                }
                VPIGBlockRecord block = Soup.At(record, tile.position);
                if (block != null)
                {
                    Clean(catalog, record, block, -Ramps.Inward(lot.data, 0));
                }
                return;
            }
        }

        // Removes the relief of the facade facing that way, also in its glass (bay windows have it in front of the wall).
        // Returns the flat wall panel of that facade, or -1.
        public static int Clean(VPIGCatalog catalog, VPIGLotRecord record, VPIGBlockRecord block, Vector3 street)
        {
            int hidden = Side(Soup.Local(block, street));
            int panel = -1;
            int count = record.blocks.Count;
            for (int i = 0; i < count; i++)
            {
                VPIGBlockRecord part = record.blocks[i];
                float x = part.objectToWorld.m03 - block.objectToWorld.m03;
                float y = part.objectToWorld.m13 - block.objectToWorld.m13;
                float z = part.objectToWorld.m23 - block.objectToWorld.m23;
                if (x * x + y * y + z * z > 0.001f || !pieces.TryGetValue(part.lod0GeometryId, out Piece piece))
                {
                    continue;
                }
                bool same = part.lod1GeometryId == part.lod0GeometryId; // Without a far model of its own: the relief is also seen from afar
                part.lod0GeometryId = piece.wall;
                part.lod0VertexCount = (int)catalog.Geometry(piece.wall).vertexCount;
                if (same)
                {
                    part.lod1GeometryId = piece.wall;
                    part.lod1VertexCount = part.lod0VertexCount;
                }
                foreach (KeyValuePair<int, int> relief in piece.reliefs)
                {
                    if (relief.Key != hidden)
                    {
                        Soup.Append(record, catalog, relief.Value, part.lod0MaterialGroup, part.objectToWorld, part.lod0Only || !same);
                    }
                }
                if (piece.panels.TryGetValue(hidden, out int found))
                {
                    panel = found;
                }
            }
            return panel;
        }

        internal static int Side(Vector3 direction)
        {
            int best = 0;
            for (int side = 1; side < 4; side++)
            {
                if (Soup.Dot(direction, Sides[side]) > Soup.Dot(direction, Sides[best]))
                {
                    best = side;
                }
            }
            return best;
        }
    }

    // The mod's own door, for buildings whose author put none on the chosen side: a doorway of dark iron
    // and glass, with a canopy. It uses a texture that is always in the game.
    internal static class Portals
    {
        private const float Half = 1.05f;      // Half the width of the doorway

        private const float High = 2.6f;

        private static readonly Rect Iron = new Rect(0.62f, 0.008f, 0.02f, 0.006f);

        private static readonly Rect Steel = new Rect(0.562f, 0.028f, 0.006f, 0.006f);

        private static readonly Rect LeftGlass = new Rect(0.815f, 0.03f, 0.08f, 0.2f);

        private static readonly Rect RightGlass = new Rect(0.9f, 0.03f, 0.08f, 0.2f);

        private static int portal = -1;

        private static Material material;

        public static void Prepare(VPIGCatalog catalog, Assets assets)
        {
            portal = -1;
            foreach (BuildingSets family in assets.allBuildingSets)
            {
                if (family.service != ServiceType.None || family.estate != EstateType.UC || family.height != BuildingHeight.MidRise || family.lod0Sets.Length < 2)
                {
                    continue;
                }
                Set set = family.lod0Sets[1];
                if (string.IsNullOrEmpty(set.contentID) && set.material != null)
                {
                    material = set.material;
                    portal = Soup.Add(catalog, Build(), 0);
                }
                return;
            }
        }

        // Does this building get the mod's door? By itself, if the author makes doors as separate parts and there is none on this side.
        // If they are painted on the wall there is no way to know: it goes on corners and ends, and the player adds or removes it with the button.
        public static bool Wanted(LotUnit lot, Entrance entrance)
        {
            if (portal < 0 || entrance.walkSide < 0)
            {
                return false;
            }
            if (entrance.portal != 0)
            {
                return entrance.portal == 1;
            }
            Set set = GroundFloorPatch.Style(lot);
            foreach (BlockData block in lot.data.blockData)
            {
                if (block.floorBLOCK != 0 || block.x != entrance.walkX || block.z != entrance.walkZ || block.shape > (byte)Shape.I)
                {
                    continue;
                }
                byte row = GroundFloorPatch.Original(lot, block);
                if (!HasLooseDoors(set, row))
                {
                    // Straight pieces have their door painted on; corners and ends do not always have one on the chosen side. The Eixample
                    // blocks have a doorway on every piece (Shutters.cs).
                    return block.shape != (byte)Shape.I && !Shutters.Has(set);
                }
                GameObject piece = set.GetSubSetOrNull(row, block.shape);
                SGBlockExtras extras = piece == null ? null : piece.GetComponent<SGBlockExtras>();
                if (extras == null || extras.doors == null)
                {
                    return true;
                }
                Quaternion turn = lot.data.lotRotation * Quaternion.Euler(0f, DataConverter.ByteToRotation(block.rotationY), 0f);
                Vector3 street = Quaternion.Inverse(turn) * -Ramps.Inward(lot.data, entrance.walkSide);
                for (int i = 0; i < extras.doors.Length; i++)
                {
                    if (Garages.Side(extras.hinges[i] + extras.doors[i].bounds.center) == Garages.Side(street))
                    {
                        return false;
                    }
                }
                return true;
            }
            return false;
        }

        private static bool HasLooseDoors(Set set, byte row)
        {
            for (int shape = 0; shape < 4; shape++)
            {
                GameObject piece = set.GetSubSetOrNull(row, shape);
                SGBlockExtras extras = piece == null ? null : piece.GetComponent<SGBlockExtras>();
                if (extras != null && extras.doors != null && extras.doors.Length > 0)
                {
                    return true;
                }
            }
            return false;
        }

        public static void Dress(LotUnit lot, Entrance entrance, VPIGCatalog catalog, System.Func<Material, int> materialGroup, VPIGLotRecord record)
        {
            VPIGBlockRecord block = Soup.At(record, lot.GetTileAt(entrance.walkX, entrance.walkZ).position);
            if (block == null)
            {
                return;
            }
            Vector3 street = -Ramps.Inward(lot.data, entrance.walkSide);
            float length = Mathf.Sqrt(street.x * street.x + street.z * street.z);
            float x = street.x / length;
            float z = street.z / length;
            int panel = Garages.Clean(catalog, record, block, street);
            Vector3 local = Soup.Local(block, new Vector3(x, 0f, z));
            float front = Front(Soup.Read(catalog, block.lod0GeometryId), local);
            if (panel >= 0)
            {
                foreach (VPIGVertex vertex in Soup.Read(catalog, panel))
                {
                    front = Mathf.Max(front, Soup.Dot(vertex.position, local));
                }
            }
            front += 0.04f;
            if (panel >= 0)
            {
                Soup.Append(record, catalog, panel, block.lod0MaterialGroup, block.objectToWorld, false);
            }
            Matrix4x4 at = default;
            at.m00 = z;
            at.m02 = x;
            at.m11 = 1f;
            at.m20 = -x;
            at.m22 = z;
            at.m33 = 1f;
            at.m03 = block.objectToWorld.m03 + x * front;
            at.m13 = block.objectToWorld.m13;
            at.m23 = block.objectToWorld.m23 + z * front;
            Soup.Append(record, catalog, portal, materialGroup(material), at, false);
        }

        // How far the facade sticks out in the doorway's opening, from the center of the cell.
        internal static float Front(List<VPIGVertex> piece, Vector3 street)
        {
            float front = 2f;
            for (int i = 0; i < piece.Count; i += 3)
            {
                float left = float.MaxValue, right = float.MinValue, low = float.MaxValue, depth = float.MinValue;
                for (int j = 0; j < 3; j++)
                {
                    Vector3 p = piece[i + j].position;
                    float across = street.z * p.x - street.x * p.z;
                    left = Mathf.Min(left, across);
                    right = Mathf.Max(right, across);
                    low = Mathf.Min(low, p.y);
                    depth = Mathf.Max(depth, Soup.Dot(p, street));
                }
                if (left < Half && right > -Half && low < 1.9f)
                {
                    front = Mathf.Max(front, depth);
                }
            }
            return Mathf.Min(front, 3.6f);
        }

        // Facing +Z, with the ground at 0 and the facade at Z = 0. It goes one meter into the wall to cover whatever is behind.
        internal static List<VPIGVertex> Build()
        {
            List<VPIGVertex> mesh = new List<VPIGVertex>();
            Box(mesh, -Half, Half, 0f, High, -1f, 0f, Iron);
            Face(mesh, -Half + 0.12f, -0.05f, 0.25f, High - 0.14f, 0.005f, LeftGlass);
            Face(mesh, 0.05f, Half - 0.12f, 0.25f, High - 0.14f, 0.005f, RightGlass);
            Box(mesh, -Half, -Half + 0.12f, 0f, High, 0f, 0.07f, Iron);
            Box(mesh, Half - 0.12f, Half, 0f, High, 0f, 0.07f, Iron);
            Box(mesh, -Half + 0.12f, Half - 0.12f, High - 0.14f, High, 0f, 0.07f, Iron);
            Box(mesh, -Half + 0.12f, Half - 0.12f, 0f, 0.25f, 0f, 0.05f, Iron);
            Box(mesh, -0.05f, 0.05f, 0.25f, High - 0.14f, 0f, 0.05f, Iron);
            Box(mesh, -Half + 0.12f, Half - 0.12f, 2.02f, 2.09f, 0f, 0.04f, Iron);
            Box(mesh, -0.15f, -0.115f, 0.9f, 1.35f, 0.06f, 0.095f, Steel);
            Box(mesh, 0.115f, 0.15f, 0.9f, 1.35f, 0.06f, 0.095f, Steel);
            Box(mesh, -Half - 0.2f, Half + 0.2f, High, High + 0.12f, -1f, 0.85f, Iron);
            return mesh;
        }

        private static void Face(List<VPIGVertex> mesh, float x0, float x1, float y0, float y1, float z, Rect picture)
        {
            Quad(mesh, new Vector3(x0, y0, z), new Vector3(x1, y0, z), new Vector3(x1, y1, z), new Vector3(x0, y1, z), new Vector3(0f, 0f, 1f), picture);
        }

        private static void Box(List<VPIGVertex> mesh, float x0, float x1, float y0, float y1, float z0, float z1, Rect picture)
        {
            Quad(mesh, new Vector3(x0, y0, z1), new Vector3(x1, y0, z1), new Vector3(x1, y1, z1), new Vector3(x0, y1, z1), new Vector3(0f, 0f, 1f), picture);
            Quad(mesh, new Vector3(x0, y0, z0), new Vector3(x0, y0, z1), new Vector3(x0, y1, z1), new Vector3(x0, y1, z0), new Vector3(-1f, 0f, 0f), picture);
            Quad(mesh, new Vector3(x1, y0, z1), new Vector3(x1, y0, z0), new Vector3(x1, y1, z0), new Vector3(x1, y1, z1), new Vector3(1f, 0f, 0f), picture);
            Quad(mesh, new Vector3(x0, y1, z1), new Vector3(x1, y1, z1), new Vector3(x1, y1, z0), new Vector3(x0, y1, z0), new Vector3(0f, 1f, 0f), picture);
            Quad(mesh, new Vector3(x0, y0, z0), new Vector3(x1, y0, z0), new Vector3(x1, y0, z1), new Vector3(x0, y0, z1), new Vector3(0f, -1f, 0f), picture);
        }

        private static void Quad(List<VPIGVertex> mesh, Vector3 a, Vector3 b, Vector3 c, Vector3 d, Vector3 normal, Rect picture)
        {
            Vector4 along = Mathf.Abs(normal.x) > 0.5f ? new Vector4(0f, 0f, 1f, 1f) : new Vector4(1f, 0f, 0f, 1f);
            VPIGVertex A = new VPIGVertex(a, normal, along, new Vector2(picture.xMin, picture.yMin));
            VPIGVertex B = new VPIGVertex(b, normal, along, new Vector2(picture.xMax, picture.yMin));
            VPIGVertex C = new VPIGVertex(c, normal, along, new Vector2(picture.xMax, picture.yMax));
            VPIGVertex D = new VPIGVertex(d, normal, along, new Vector2(picture.xMin, picture.yMax));
            Soup.Quad(mesh, A, B, C, D);
        }
    }
}
