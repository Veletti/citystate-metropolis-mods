using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace TwoEntrances
{
    // Los edificios del juego traen puerta en casi todas las piezas de la planta baja. En las casillas que no son la entrada se usa
    // una pieza de un piso de arriba, adaptada a la calle: sin balcones ni barandillas, y con un murete hasta el alféizar donde el
    // cristal llegaba al suelo. Las piezas adaptadas se añaden al catálogo antes de que el juego lo suba a la gráfica.
    internal static class Windows
    {
        private const float Sill = 0.9f;       // Altura del murete bajo las ventanas

        private const float Rail = 1.7f;       // Un balcón, con su barandilla, no pasa de aquí

        private const float Floor = 3f;        // Altura de un piso; cada pieza tiene dos

        private const float Relief = 0.12f;    // Lo que puede sobresalir una moldura

        private const float Tile = 6f;         // Metros que cubre cada cuarto de la textura del juego

        private static readonly AccessTools.FieldRef<VPIGCatalog, Dictionary<Material, Vector2Int>> Far = AccessTools.FieldRefAccess<VPIGCatalog, Dictionary<Material, Vector2Int>>("lod1AtlasMappings");

        private static readonly Shape[] Shapes = { Shape.U, Shape.L, Shape.H, Shape.I };

        private static readonly Dictionary<int, int> street = new Dictionary<int, int>(); // Pieza de arriba -> la misma, adaptada

        private static readonly Dictionary<Set, byte[]> rows = new Dictionary<Set, byte[]>();

        private static readonly HashSet<GameObject> adapted = new HashSet<GameObject>();

        private static readonly List<VPIGVertex> None = new List<VPIGVertex>();

        public static bool Has(Set set)
        {
            return rows.ContainsKey(set);
        }

        // La fila de arriba que sustituye a esa planta baja (0 o 1) en ese estilo; 0 = ninguna: se deja como la hizo su autor.
        public static byte Row(Set set, byte ground)
        {
            return ground < 2 && rows.TryGetValue(set, out byte[] row) ? row[ground] : (byte)0;
        }

        public static void Prepare(VPIGCatalog catalog, Assets assets)
        {
            street.Clear();
            rows.Clear();
            adapted.Clear();
            Garages.Clear();
            int skipped = 0;
            HashSet<Set> seen = new HashSet<Set>();
            int first = Soup.Geometries(catalog).Count;
            // Texturas del juego: solo en ellas se sabe dónde están las ventanas y el muro. Otros mods pueden traer las suyas.
            HashSet<Material> known = new HashSet<Material>();
            foreach (BuildingSets family in assets.allBuildingSets)
            {
                foreach (Set set in family.lod0Sets)
                {
                    if (string.IsNullOrEmpty(set.contentID) && set.material != null)
                    {
                        known.Add(set.material);
                    }
                }
            }
            foreach (BuildingSets family in assets.allBuildingSets)
            {
                bool lived = family.estate <= EstateType.AO; // Viviendas y oficinas
                if (family.service != ServiceType.None || !lived || family.height == BuildingHeight.House)
                {
                    continue;
                }
                for (int i = 0; i < family.lod0Sets.Length; i++)
                {
                    Set set = family.lod0Sets[i];
                    if (Shutters.Has(set) || !seen.Add(set))
                    {
                        continue;
                    }
                    try
                    {
                        Garages.Prepare(catalog, family, i, set);
                        bool usual = known.Contains(set.material);
                        byte[] best = { Best(catalog, family, i, set, usual, 0), Best(catalog, family, i, set, usual, 1) };
                        foreach (byte row in new HashSet<byte>(best))
                        {
                            if (row > 0)
                            {
                                Prepare(catalog, assets, family, i, set, usual, row);
                            }
                        }
                        if (best[0] + best[1] > 0)
                        {
                            rows.Add(set, best);
                        }
                        else
                        {
                            skipped++;
                        }
                    }
                    catch (Exception exception) // Un edificio raro no puede dejar a los demás sin arreglar
                    {
                        skipped++;
                        TwoEntrancesMod.Report(exception);
                    }
                }
            }
            TwoEntrancesMod.Instance?.Log("Building styles with street windows: " + rows.Count + " (" + (Soup.Geometries(catalog).Count - first) + " pieces), left as they are: " + skipped);
        }

        // La mejor fila de arriba para esa planta baja. Con texturas del juego, la que menos retoques pide; con las de otros mods,
        // la que más se parece en color, porque un mismo estilo mezcla fachadas distintas. 0 si ninguna se entiende bien.
        private static byte Best(VPIGCatalog catalog, BuildingSets family, int index, Set set, bool known, byte ground)
        {
            byte best = 0;
            float least = float.MaxValue;
            for (byte row = 2; row <= 5; row++)
            {
                float score = 0f;
                bool clear = true;
                foreach (Shape shape in Shapes)
                {
                    if (set.GetSubSetOrNull(row, (int)shape) == null || set.GetSubSetOrNull(ground, (int)shape) == null)
                    {
                        clear = false;
                        break;
                    }
                    List<VPIGVertex> piece = Soup.Read(catalog, catalog.GetPair(family, index, row, (int)shape).lod0GeometryId);
                    List<VPIGVertex> glass = Glass(catalog, set, row, shape, out _);
                    clear &= known || Clear(piece, glass, shape);
                    score += Changes(piece, glass, known);
                    score += known ? 0f : 1000f * Unlike(piece, Soup.Read(catalog, catalog.GetPair(family, index, ground, (int)shape).lod0GeometryId));
                }
                if (clear && score < least - 0.01f)
                {
                    least = score;
                    best = row;
                }
            }
            return best;
        }

        // Se entiende si hay una fachada por cada lado que da a la calle y no hay que quitar media planta.
        internal static bool Clear(List<VPIGVertex> piece, List<VPIGVertex> glass, Shape shape)
        {
            List<VPIGVertex> all = new List<VPIGVertex>(piece);
            all.AddRange(glass);
            int sides = Facades(all).FindAll(facade => Mathf.Abs(facade.x) > 0.9f || Mathf.Abs(facade.z) > 0.9f).Count;
            int needed = shape == Shape.U ? 3 : shape == Shape.I ? 1 : 2;
            if (sides < needed)
            {
                return false;
            }
            bool[] drop = Balconies(piece, glass);
            float gone = 0f;
            float front = 0f;
            for (int i = 0; i < all.Count; i += 3)
            {
                bool steep = Mathf.Abs(all[i].normal.y) < 0.3f;
                gone += drop[i / 3] && steep ? Soup.Area(all, i) : 0f;
                front += !drop[i / 3] && steep ? Soup.Area(all, i) : 0f;
            }
            return gone < front;
        }

        // De 0 (los mismos trozos de textura en las paredes) a 1 (ninguno en común).
        internal static float Unlike(List<VPIGVertex> a, List<VPIGVertex> b)
        {
            float[] first = Colours(a);
            float[] second = Colours(b);
            float shared = 0f;
            for (int i = 0; i < first.Length; i++)
            {
                shared += Mathf.Min(first[i], second[i]);
            }
            return 1f - shared;
        }

        private static float[] Colours(List<VPIGVertex> piece)
        {
            const int Side = 16;
            float[] cells = new float[Side * Side];
            float total = 0.001f;
            for (int i = 0; i < piece.Count; i += 3)
            {
                if (Mathf.Abs(piece[i].normal.y) > 0.3f)
                {
                    continue;
                }
                float u = (piece[i].uv.x + piece[i + 1].uv.x + piece[i + 2].uv.x) / 3f;
                float v = (piece[i].uv.y + piece[i + 1].uv.y + piece[i + 2].uv.y) / 3f;
                int x = Mathf.Clamp((int)((u - Mathf.Floor(u)) * Side), 0, Side - 1);
                int y = Mathf.Clamp((int)((v - Mathf.Floor(v)) * Side), 0, Side - 1);
                float area = Soup.Area(piece, i);
                cells[y * Side + x] += area;
                total += area;
            }
            for (int i = 0; i < cells.Length; i++)
            {
                cells[i] /= total;
            }
            return cells;
        }

        private static void Prepare(VPIGCatalog catalog, Assets assets, BuildingSets family, int index, Set set, bool known, byte best)
        {
            Vector2 wall = default;
            float most = 0f;
            foreach (Shape shape in Shapes)
            {
                Wall(Soup.Read(catalog, catalog.GetPair(family, index, best, (int)shape).lod0GeometryId), ref wall, ref most);
            }
            foreach (Shape shape in Shapes)
            {
                VPIGGeometryPair pair = catalog.GetPair(family, index, best, (int)shape);
                adapted.Add(set.GetSubSet(best, (int)shape));
                VPIGGeometryGPU near = catalog.Geometry(pair.lod0GeometryId);
                Vector2 own = wall;
                float area = 0f;
                List<VPIGVertex> piece = Soup.Read(catalog, pair.lod0GeometryId);
                Wall(piece, ref own, ref area);
                List<VPIGVertex> glass = Glass(catalog, set, best, shape, out int pane);
                if (glass.Count > 0 && !street.ContainsKey(pane) && Trim(piece, glass, out List<VPIGVertex> clear))
                {
                    street.Add(pane, Soup.Add(catalog, clear, catalog.Geometry(pane).weatherBrick));
                }
                if (!street.ContainsKey(pair.lod0GeometryId) && Adapt(piece, glass, known, own, default, 1f, out List<VPIGVertex> close))
                {
                    int id = Soup.Add(catalog, close, (uint)catalog.weatherBrickGeometries.Count + 1);
                    catalog.weatherBrickGeometries.Add(id);
                    near = catalog.Geometry(id);
                    street.Add(pair.lod0GeometryId, id);
                }
                Garages.Prepare(catalog, street.TryGetValue(pair.lod0GeometryId, out int final) ? final : pair.lod0GeometryId, street.TryGetValue(pane, out int clean) ? clean : pane);
                if (pair.lod1GeometryId == pair.lod0GeometryId || street.ContainsKey(pair.lod1GeometryId))
                {
                    continue;
                }
                // De lejos el juego usa una textura reducida: un octavo de lado, en la casilla de este material.
                Vector2Int cell = default;
                bool reduced = pair.lod1ResolvedMaterial == assets.lod1Atlas && Far(catalog).TryGetValue(set.material, out cell);
                float scale = reduced ? 0.125f : 1f;
                Vector2 origin = reduced ? new Vector2(cell.x * scale, cell.y * scale) : default;
                if (Adapt(Soup.Read(catalog, pair.lod1GeometryId), None, known, own, origin, scale, out List<VPIGVertex> far))
                {
                    street.Add(pair.lod1GeometryId, Soup.Add(catalog, far, near.weatherBrick));
                }
            }
        }

        public static void Dress(VPIGCatalog catalog, VPIGLotRecord record)
        {
            float ground = Soup.Ground(record);
            foreach (VPIGBlockRecord block in record.blocks)
            {
                if (block.objectToWorld.m13 > ground + 1f)
                {
                    continue;
                }
                if (street.TryGetValue(block.lod0GeometryId, out int near))
                {
                    block.lod0GeometryId = near;
                    block.lod0VertexCount = (int)catalog.Geometry(near).vertexCount;
                }
                if (street.TryGetValue(block.lod1GeometryId, out int far))
                {
                    block.lod1GeometryId = far;
                    block.lod1VertexCount = (int)catalog.Geometry(far).vertexCount;
                }
            }
        }

        // Macetas, sillas y ropa que el juego pone en los balcones: fuera también los que estaban en los que se han quitado.
        public static bool OnBalcony(GameObject block, PropUnit prop)
        {
            return prop.position.y < Rail && adapted.Contains(block);
        }

        // El cristal de los edificios de otros mods puede venir en una malla aparte.
        internal static List<VPIGVertex> Glass(VPIGCatalog catalog, Set set, byte row, Shape shape, out int id)
        {
            id = -1;
            GameObject piece = set.GetSubSetOrNull(row, (int)shape);
            SGBlockExtras extras = piece == null ? null : piece.GetComponent<SGBlockExtras>();
            return extras != null && extras.glass != null && catalog.TryGetGeometryId(extras.glass, out id) ? Soup.Read(catalog, id) : None;
        }

        // Quita del cristal las barandillas de vidrio.
        internal static bool Trim(List<VPIGVertex> piece, List<VPIGVertex> glass, out List<VPIGVertex> result)
        {
            bool[] drop = Balconies(piece, glass);
            result = new List<VPIGVertex>(glass.Count);
            for (int i = 0; i < glass.Count; i += 3)
            {
                if (!drop[(piece.Count + i) / 3])
                {
                    result.AddRange(glass.GetRange(i, 3));
                }
            }
            bool changed = result.Count < glass.Count;
            if (result.Count == 0)
            {
                result.AddRange(new[] { glass[0], glass[0], glass[0] }); // Un triángulo sin superficie: no se dibuja nada
            }
            return changed;
        }

        // Metros cuadrados que habría que quitar o tapar en la planta de la calle.
        internal static float Changes(List<VPIGVertex> piece, List<VPIGVertex> glass, bool known)
        {
            bool[] drop = Balconies(piece, glass);
            float area = 0f;
            for (int i = 0; i < piece.Count; i += 3)
            {
                if (drop[i / 3] || (known && Door(piece, i, default, 1f)))
                {
                    area += Soup.Area(piece, i);
                }
            }
            for (int i = 0; i < glass.Count; i += 3)
            {
                area += drop[(piece.Count + i) / 3] ? Soup.Area(glass, i) : 0f;
            }
            return area;
        }

        internal static bool Adapt(List<VPIGVertex> piece, List<VPIGVertex> glass, bool known, Vector2 wall, Vector2 origin, float scale, out List<VPIGVertex> result)
        {
            bool[] drop = Balconies(piece, glass);
            result = new List<VPIGVertex>(piece.Count);
            bool changed = false;
            for (int i = 0; i < piece.Count; i += 3)
            {
                if (drop[i / 3])
                {
                    changed = true;
                    continue;
                }
                result.AddRange(piece.GetRange(i, 3));
                if (known && Door(piece, i, origin, scale))
                {
                    Fill(piece, i, wall, origin, scale, result);
                    changed = true;
                }
            }
            return changed;
        }

        // Cristal que llega al suelo. En las texturas del juego las ventanas están siempre en el mismo cuarto.
        private static bool Door(List<VPIGVertex> piece, int i, Vector2 origin, float scale)
        {
            float low = Mathf.Min(piece[i].position.y, Mathf.Min(piece[i + 1].position.y, piece[i + 2].position.y));
            float high = Mathf.Max(piece[i].position.y, Mathf.Max(piece[i + 1].position.y, piece[i + 2].position.y));
            if (low > Sill - 0.2f || high < Sill || Mathf.Abs(piece[i].normal.y) > 0.3f)
            {
                return false;
            }
            float u = ((piece[i].uv.x + piece[i + 1].uv.x + piece[i + 2].uv.x) / 3f - origin.x) / scale;
            float v = ((piece[i].uv.y + piece[i + 1].uv.y + piece[i + 2].uv.y) / 3f - origin.y) / scale;
            return u - Mathf.Floor(u) >= 0.5f && v - Mathf.Floor(v) <= 0.5f;
        }

        // Murete delante de la parte baja del cristal, con la textura del muro, y su repisa.
        private static void Fill(List<VPIGVertex> piece, int start, Vector2 wall, Vector2 origin, float scale, List<VPIGVertex> result)
        {
            const float Out = 0.06f;
            List<Vector3> shape = new List<Vector3>();
            for (int j = 0; j < 3; j++)
            {
                Vector3 a = piece[start + j].position;
                Vector3 b = piece[start + (j + 1) % 3].position;
                if (a.y <= Sill)
                {
                    shape.Add(a);
                }
                if (a.y <= Sill != b.y <= Sill)
                {
                    float t = (Sill - a.y) / (b.y - a.y);
                    shape.Add(new Vector3(a.x + (b.x - a.x) * t, Sill, a.z + (b.z - a.z) * t));
                }
            }
            Vector3 n = piece[start].normal;
            Vector4 along = new Vector4(-n.z, 0f, n.x, 1f);
            VPIGVertex At(Vector3 p, float forward, Vector3 normal)
            {
                float across = (-n.z * p.x + n.x * p.z + Tile / 2f) / Tile;
                float u = wall.x + 0.5f * Mathf.Clamp(across, 0.01f, 0.99f);
                float v = wall.y + 0.5f * Mathf.Clamp((p.y + forward) / Tile, 0.01f, 0.99f);
                return new VPIGVertex(new Vector3(p.x + n.x * forward, p.y, p.z + n.z * forward), normal, along, new Vector2(origin.x + u * scale, origin.y + v * scale));
            }
            for (int j = 1; j + 1 < shape.Count; j++)
            {
                result.Add(At(shape[0], Out, n));
                result.Add(At(shape[j], Out, n));
                result.Add(At(shape[j + 1], Out, n));
            }
            Vector3 up = new Vector3(0f, 1f, 0f);
            for (int j = 0; j < shape.Count; j++)
            {
                Vector3 a = shape[j];
                Vector3 b = shape[(j + 1) % shape.Count];
                if (a.y > Sill - 0.001f && b.y > Sill - 0.001f)
                {
                    foreach ((Vector3 p, float forward) in new[] { (a, 0f), (a, Out), (b, Out), (a, 0f), (b, Out), (b, 0f) })
                    {
                        result.Add(At(p, forward, up));
                    }
                }
            }
        }

        // El cuarto de textura del muro: el que más fachada cubre, sin contar ventanas ni remates.
        internal static void Wall(List<VPIGVertex> piece, ref Vector2 wall, ref float most)
        {
            float[] areas = new float[4];
            for (int i = 0; i < piece.Count; i += 3)
            {
                Vector2 a = piece[i].uv;
                Vector2 b = piece[i + 1].uv;
                Vector2 c = piece[i + 2].uv;
                float area = Soup.Area(piece, i);
                float picture = Mathf.Abs((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)) / 2f;
                float usual = area * 0.25f / (Tile * Tile);
                if (area < 0.2f || Mathf.Abs(piece[i].normal.y) > 0.3f || picture < usual * 0.6f || picture > usual * 1.6f)
                {
                    continue;
                }
                float u = (a.x + b.x + c.x) / 3f;
                float v = (a.y + b.y + c.y) / 3f;
                areas[(u - Mathf.Floor(u) >= 0.5f ? 1 : 0) + (v - Mathf.Floor(v) >= 0.5f ? 2 : 0)] += area;
            }
            foreach (int quarter in new[] { 0, 2, 3 }) // El 1 es el de las ventanas
            {
                if (areas[quarter] > most)
                {
                    most = areas[quarter];
                    wall = new Vector2(quarter == 3 ? 0.5f : 0f, quarter >= 2 ? 0.5f : 0f);
                }
            }
        }

        // Triángulos de los balcones de la planta de la calle: lo que sobresale de la fachada, está unido entre sí y no sube más que
        // una barandilla. Un mirador cerrado llega más arriba y se queda; de un balcón con marco se quita solo la parte baja.
        internal static bool[] Balconies(List<VPIGVertex> walls, List<VPIGVertex> glass)
        {
            List<VPIGVertex> piece = new List<VPIGVertex>(walls);
            piece.AddRange(glass);
            int count = piece.Count / 3;
            bool[] drop = new bool[count];
            List<Vector4> facades = Facades(piece);
            bool[] outside = new bool[count];
            int[] parent = new int[count];
            Dictionary<(int, int, int), int> corners = new Dictionary<(int, int, int), int>();
            for (int i = 0; i < count; i++)
            {
                parent[i] = i;
                for (int j = 0; j < 3; j++)
                {
                    Vector3 p = piece[i * 3 + j].position;
                    foreach (Vector4 facade in facades)
                    {
                        outside[i] |= p.x * facade.x + p.z * facade.z > facade.w + Relief;
                    }
                }
                for (int j = 0; j < 3 && outside[i]; j++)
                {
                    Vector3 p = piece[i * 3 + j].position;
                    (int, int, int) corner = (Mathf.RoundToInt(p.x * 200f), Mathf.RoundToInt(p.y * 200f), Mathf.RoundToInt(p.z * 200f));
                    if (corners.TryGetValue(corner, out int other))
                    {
                        parent[Root(parent, i)] = Root(parent, other);
                    }
                    else
                    {
                        corners.Add(corner, i);
                    }
                }
            }
            float[] top = new float[count];
            float[] slab = new float[count];
            for (int i = 0; i < count; i++)
            {
                if (outside[i])
                {
                    int root = Root(parent, i);
                    float high = High(piece, i);
                    top[root] = Mathf.Max(top[root], high);
                    slab[root] += high < 0.5f && piece[i * 3].normal.y > 0.7f ? Soup.Area(piece, i * 3) : 0f;
                }
            }
            for (int i = 0; i < count; i++)
            {
                if (outside[i])
                {
                    int root = Root(parent, i);
                    drop[i] = top[root] <= Rail || (slab[root] > 0.5f && High(piece, i) <= Rail);
                }
            }
            return drop;
        }

        private static float High(List<VPIGVertex> piece, int triangle)
        {
            int i = triangle * 3;
            return Mathf.Max(piece[i].position.y, Mathf.Max(piece[i + 1].position.y, piece[i + 2].position.y));
        }

        private static int Root(int[] parent, int i)
        {
            while (parent[i] != i)
            {
                parent[i] = parent[parent[i]];
                i = parent[i];
            }
            return i;
        }

        // Los planos de fachada (dirección y distancia al centro), medidos entre la barandilla y el techo, donde no hay balcones.
        internal static List<Vector4> Facades(List<VPIGVertex> piece)
        {
            List<Vector4> facades = new List<Vector4>();
            for (int k = 0; k < 8; k++)
            {
                float x = Mathf.Cos(k * Mathf.PI / 4f);
                float z = Mathf.Sin(k * Mathf.PI / 4f);
                float[] areas = new float[100]; // De 5 en 5 centímetros
                float most = 0f;
                for (int i = 0; i < piece.Count; i += 3)
                {
                    Vector3 a = piece[i].position;
                    Vector3 n = piece[i].normal;
                    float low = Mathf.Min(a.y, Mathf.Min(piece[i + 1].position.y, piece[i + 2].position.y));
                    float high = Mathf.Max(a.y, Mathf.Max(piece[i + 1].position.y, piece[i + 2].position.y));
                    if (n.x * x + n.z * z < 0.96f || high < Rail || low > Floor - 0.4f)
                    {
                        continue;
                    }
                    int bin = Mathf.RoundToInt((a.x * x + a.z * z) * 20f);
                    if (bin >= 0 && bin < areas.Length)
                    {
                        areas[bin] += Soup.Area(piece, i);
                        most = Mathf.Max(most, areas[bin]);
                    }
                }
                for (int bin = areas.Length - 1; bin >= (k % 2 == 0 ? 40 : 24) && most > 1.5f; bin--)
                {
                    if (areas[bin] >= most * 0.25f)
                    {
                        facades.Add(new Vector4(x, 0f, z, bin / 20f));
                        break;
                    }
                }
            }
            return facades;
        }
    }

    // Las piezas del catálogo del juego: listas de triángulos sueltos, ya con su textura.
    internal static class Soup
    {
        public static readonly AccessTools.FieldRef<VPIGCatalog, List<VPIGVertex>> Vertices = AccessTools.FieldRefAccess<VPIGCatalog, List<VPIGVertex>>("vertices");

        public static readonly AccessTools.FieldRef<VPIGCatalog, List<VPIGGeometryGPU>> Geometries = AccessTools.FieldRefAccess<VPIGCatalog, List<VPIGGeometryGPU>>("geometries");

        public static List<VPIGVertex> Read(VPIGCatalog catalog, int id)
        {
            VPIGGeometryGPU geometry = catalog.Geometry(id);
            return Vertices(catalog).GetRange((int)geometry.vertexStart, (int)geometry.vertexCount);
        }

        public static int Add(VPIGCatalog catalog, List<VPIGVertex> piece, uint brick)
        {
            List<VPIGVertex> vertices = Vertices(catalog);
            List<VPIGGeometryGPU> geometries = Geometries(catalog);
            Vector3 min = piece[0].position;
            Vector3 max = min;
            foreach (VPIGVertex vertex in piece)
            {
                Vector3 p = vertex.position;
                min = new Vector3(Mathf.Min(min.x, p.x), Mathf.Min(min.y, p.y), Mathf.Min(min.z, p.z));
                max = new Vector3(Mathf.Max(max.x, p.x), Mathf.Max(max.y, p.y), Mathf.Max(max.z, p.z));
            }
            geometries.Add(new VPIGGeometryGPU
            {
                vertexStart = (uint)vertices.Count,
                vertexCount = (uint)piece.Count,
                triangleCount = (uint)piece.Count / 3,
                weatherBrick = brick,
                boundsCenter = new Vector4((min.x + max.x) / 2f, (min.y + max.y) / 2f, (min.z + max.z) / 2f, 0f),
                boundsExtents = new Vector4((max.x - min.x) / 2f, (max.y - min.y) / 2f, (max.z - min.z) / 2f, 0f)
            });
            vertices.AddRange(piece);
            return geometries.Count - 1;
        }

        public static void Append(VPIGLotRecord record, VPIGCatalog catalog, int id, int material, Matrix4x4 place, bool nearOnly)
        {
            int count = (int)catalog.Geometry(id).vertexCount;
            record.blocks.Add(new VPIGBlockRecord
            {
                lod0GeometryId = id,
                lod1GeometryId = id,
                lod0MaterialGroup = material,
                lod1MaterialGroup = material,
                lod0VertexCount = count,
                lod1VertexCount = count,
                objectToWorld = place,
                lod0Only = nearOnly
            });
        }

        // La pieza de planta baja de esa casilla: el juego la apunta antes que sus cristales, puertas y cimientos.
        public static VPIGBlockRecord At(VPIGLotRecord record, Vector3 tile)
        {
            float ground = Ground(record);
            return record.blocks.Find(block =>
            {
                float x = block.objectToWorld.m03 - tile.x;
                float z = block.objectToWorld.m23 - tile.z;
                return block.objectToWorld.m13 < ground + 1f && x * x + z * z < 1f;
            });
        }

        // Una dirección del mundo, en los ejes de la pieza (que solo está girada).
        public static Vector3 Local(VPIGBlockRecord block, Vector3 v)
        {
            Matrix4x4 m = block.objectToWorld;
            return new Vector3(m.m00 * v.x + m.m10 * v.y + m.m20 * v.z, m.m01 * v.x + m.m11 * v.y + m.m21 * v.z, m.m02 * v.x + m.m12 * v.y + m.m22 * v.z);
        }

        public static float Ground(VPIGLotRecord record)
        {
            float ground = float.MaxValue;
            foreach (VPIGBlockRecord block in record.blocks)
            {
                ground = Mathf.Min(ground, block.objectToWorld.m13);
            }
            return ground;
        }

        public static float Area(List<VPIGVertex> piece, int i)
        {
            Vector3 a = piece[i].position;
            Vector3 b = piece[i + 1].position;
            Vector3 c = piece[i + 2].position;
            float ux = b.x - a.x, uy = b.y - a.y, uz = b.z - a.z;
            float vx = c.x - a.x, vy = c.y - a.y, vz = c.z - a.z;
            float x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
            return Mathf.Sqrt(x * x + y * y + z * z) / 2f;
        }

        // Unity dibuja la cara cuyo producto vectorial apunta hacia fuera: se ordenan los vértices según la normal.
        public static void Quad(List<VPIGVertex> mesh, VPIGVertex a, VPIGVertex b, VPIGVertex c, VPIGVertex d)
        {
            Vector3 p = a.position, q = b.position, r = c.position;
            float ux = q.x - p.x, uy = q.y - p.y, uz = q.z - p.z;
            float vx = r.x - p.x, vy = r.y - p.y, vz = r.z - p.z;
            Vector3 cross = new Vector3(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx);
            mesh.AddRange(Dot(cross, a.normal) > 0f ? new[] { a, b, c, a, c, d } : new[] { a, c, b, a, d, c });
        }

        public static float Dot(Vector3 a, Vector3 b)
        {
            return a.x * b.x + a.y * b.y + a.z * b.z;
        }
    }
}
