using System;
using System.Collections.Generic;
using UnityEngine;

namespace CityMonuments
{
    // Looks at a monument's mesh and works out where people can walk around it and where they can look at it from.
    // Everything in meters and in the model's own space (x, z), only once per model.
    public class Ground
    {
        public struct Spot
        {
            public Vector3 position; // y = height of the model's ground at that point (0 outside it)
            public float yaw;        // Towards the monument
            public bool inside;      // Inside the footprint: in its plaza or garden
        }

        private const float Cell = 0.5f;
        private const float Margin = 4f;       // How far to look outside the footprint
        private const float StepHeight = 0.45f; // Below this it is ground; above it, an obstacle
        private const float HeadHeight = 2f;    // Whatever is higher is not in the way: people walk under an arch
        private const float Spacing = 1.4f;
        private const float FarthestView = 16f;
        private const float Outside = 1.5f;

        public readonly Rect footprint;
        public readonly List<Spot> spots = new List<Spot>();

        private readonly int width;
        private readonly int depth;
        private readonly float left;
        private readonly float back;
        private readonly bool[] blocked; // There is something at the height of a person
        private readonly bool[] walkable; // Can be reached from outside
        private readonly float[] floor;

        // inner: how many meters inside the edge people may stand (for gardens with water). Negative: no limit.
        public Ground(Vector3[] vertices, int[] triangles, Rect footprint, float inner, int most)
        {
            this.footprint = footprint;
            left = footprint.xMin - Margin;
            back = footprint.yMin - Margin;
            width = Mathf.CeilToInt((footprint.width + 2f * Margin) / Cell);
            depth = Mathf.CeilToInt((footprint.height + 2f * Margin) / Cell);
            blocked = new bool[width * depth];
            walkable = new bool[width * depth];
            floor = new float[width * depth];
            for (int i = 0; i + 2 < triangles.Length; i += 3)
            {
                Mark(vertices[triangles[i]], vertices[triangles[i + 1]], vertices[triangles[i + 2]]);
            }
            Flood();
            Choose(inner, most);
        }

        private int At(float x, float z)
        {
            int column = Mathf.FloorToInt((x - left) / Cell);
            int row = Mathf.FloorToInt((z - back) / Cell);
            return column < 0 || row < 0 || column >= width || row >= depth ? -1 : row * width + column;
        }

        private Vector2 Center(int cell)
        {
            return new Vector2(left + (cell % width + 0.5f) * Cell, back + (cell / width + 0.5f) * Cell);
        }

        // Spreads points over the triangle, closer together than the cells, and notes whether they are an obstacle or ground.
        private void Mark(Vector3 a, Vector3 b, Vector3 c)
        {
            if (Mathf.Min(a.y, Mathf.Min(b.y, c.y)) > HeadHeight || Mathf.Max(a.y, Mathf.Max(b.y, c.y)) < 0f)
            {
                return;
            }
            float longest = Mathf.Sqrt(Mathf.Max((b - a).sqrMagnitude, Mathf.Max((c - a).sqrMagnitude, (c - b).sqrMagnitude)));
            int steps = Mathf.Clamp(Mathf.CeilToInt(longest / (Cell * 0.5f)), 1, 1000);
            for (int i = 0; i <= steps; i++)
            {
                for (int j = 0; j <= steps - i; j++)
                {
                    Vector3 point = a + (b - a) * ((float)i / steps) + (c - a) * ((float)j / steps);
                    int cell = point.y < 0f || point.y > HeadHeight ? -1 : At(point.x, point.z);
                    if (cell < 0)
                    {
                        continue;
                    }
                    if (point.y > StepHeight)
                    {
                        blocked[cell] = true;
                    }
                    else
                    {
                        floor[cell] = Mathf.Max(floor[cell], point.y);
                    }
                }
            }
        }

        // From the outer edge inwards: what cannot be reached is the inside of the building.
        private void Flood()
        {
            Queue<int> queue = new Queue<int>();
            for (int cell = 0; cell < blocked.Length; cell++)
            {
                int column = cell % width;
                int row = cell / width;
                if ((column == 0 || row == 0 || column == width - 1 || row == depth - 1) && !Near(cell, 1))
                {
                    walkable[cell] = true;
                    queue.Enqueue(cell);
                }
            }
            while (queue.Count > 0)
            {
                int cell = queue.Dequeue();
                int column = cell % width;
                int row = cell / width;
                Visit(column - 1, row);
                Visit(column + 1, row);
                Visit(column, row - 1);
                Visit(column, row + 1);
            }

            void Visit(int column, int row)
            {
                int cell = row * width + column;
                if (column >= 0 && row >= 0 && column < width && row < depth && !walkable[cell] && !Near(cell, 1))
                {
                    walkable[cell] = true;
                    queue.Enqueue(cell);
                }
            }
        }

        // There is an obstacle within this many cells: a person takes up more than a point.
        private bool Near(int cell, int reach)
        {
            int column = cell % width;
            int row = cell / width;
            for (int z = Mathf.Max(0, row - reach); z <= Mathf.Min(depth - 1, row + reach); z++)
            {
                for (int x = Mathf.Max(0, column - reach); x <= Mathf.Min(width - 1, column + reach); x++)
                {
                    if (blocked[z * width + x])
                    {
                        return true;
                    }
                }
            }
            return false;
        }

        private void Choose(float inner, int most)
        {
            Vector2 middle = Vector2.zero;
            int walls = 0;
            for (int cell = 0; cell < blocked.Length; cell++)
            {
                if (blocked[cell])
                {
                    middle += Center(cell);
                    walls++;
                }
            }
            if (walls == 0)
            {
                return;
            }
            middle /= walls;
            List<int> open = new List<int>();
            for (int cell = 0; cell < walkable.Length; cell++)
            {
                if (walkable[cell] && !Near(cell, 2))
                {
                    open.Add(cell);
                }
            }
            // Always the same layout for the same model.
            System.Random random = new System.Random(open.Count);
            for (int i = open.Count - 1; i > 0; i--)
            {
                int other = random.Next(i + 1);
                (open[i], open[other]) = (open[other], open[i]);
            }
            foreach (int cell in open)
            {
                if (spots.Count >= most)
                {
                    break;
                }
                Vector2 point = Center(cell);
                float depthInside = Mathf.Min(Mathf.Min(point.x - footprint.xMin, footprint.xMax - point.x), Mathf.Min(point.y - footprint.yMin, footprint.yMax - point.y));
                if (inner >= 0f && depthInside > inner)
                {
                    continue;
                }
                if (spots.Exists(spot => (new Vector2(spot.position.x, spot.position.z) - point).sqrMagnitude < Spacing * Spacing) || !Wall(cell, out Vector2 wall))
                {
                    continue;
                }
                Vector2 look = (wall - point).normalized + (middle - point).normalized * 0.5f;
                spots.Add(new Spot
                {
                    position = new Vector3(point.x, floor[cell], point.y),
                    yaw = Mathf.Atan2(look.x, look.y) * Mathf.Rad2Deg + (float)(random.NextDouble() - 0.5) * 40f,
                    inside = depthInside > 0f
                });
            }
        }

        private bool Wall(int cell, out Vector2 wall)
        {
            wall = Vector2.zero;
            Vector2 point = Center(cell);
            float nearest = FarthestView * FarthestView;
            int reach = Mathf.CeilToInt(FarthestView / Cell);
            int column = cell % width;
            int row = cell / width;
            bool found = false;
            for (int z = Mathf.Max(0, row - reach); z <= Mathf.Min(depth - 1, row + reach); z++)
            {
                for (int x = Mathf.Max(0, column - reach); x <= Mathf.Min(width - 1, column + reach); x++)
                {
                    int other = z * width + x;
                    if (blocked[other])
                    {
                        Vector2 center = Center(other);
                        float distance = (center - point).sqrMagnitude;
                        if (distance < nearest)
                        {
                            nearest = distance;
                            wall = center;
                            found = true;
                        }
                    }
                }
            }
            return found;
        }

        // Can be walked in a straight line without going through anything (points in the model's space).
        public bool Clear(Vector3 from, Vector3 to)
        {
            Vector2 a = new Vector2(from.x, from.z);
            Vector2 b = new Vector2(to.x, to.z);
            int steps = Mathf.CeilToInt((b - a).magnitude / (Cell * 0.5f));
            for (int i = 0; i <= steps; i++)
            {
                Vector2 point = steps == 0 ? a : Vector2.Lerp(a, b, (float)i / steps);
                int cell = At(point.x, point.y);
                if (cell >= 0 && !walkable[cell])
                {
                    return false;
                }
            }
            return true;
        }

        // Points along the edge of the footprint, just over a meter outwards, to find which streets are close. Four lists: one per side.
        public List<Vector3>[] Edges()
        {
            List<Vector3>[] sides = new List<Vector3>[4];
            for (int side = 0; side < 4; side++)
            {
                sides[side] = new List<Vector3>();
                float length = side < 2 ? footprint.width : footprint.height;
                int count = Mathf.Clamp(Mathf.RoundToInt(length / 10f), 1, 8);
                for (int i = 0; i < count; i++)
                {
                    float along = (i + 0.5f) / count * length;
                    sides[side].Add(side == 0 ? new Vector3(footprint.xMin + along, 0f, footprint.yMax + Outside)
                        : side == 1 ? new Vector3(footprint.xMin + along, 0f, footprint.yMin - Outside)
                        : side == 2 ? new Vector3(footprint.xMax + Outside, 0f, footprint.yMin + along)
                        : new Vector3(footprint.xMin - Outside, 0f, footprint.yMin + along));
                }
            }
            return sides;
        }

        // For the tests outside the game: 0 free, 1 obstacle, 2 inside.
        public byte[] Map(out int columns, out int rows, out Vector2 corner)
        {
            columns = width;
            rows = depth;
            corner = new Vector2(left, back);
            byte[] map = new byte[blocked.Length];
            for (int i = 0; i < map.Length; i++)
            {
                map[i] = (byte)(blocked[i] ? 1 : walkable[i] ? 0 : 2);
            }
            return map;
        }
    }
}
