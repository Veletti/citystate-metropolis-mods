using System;
using System.Collections.Generic;
using UnityEngine;

namespace OrderedLots
{
    // The blue points of one side of a street, from left to right looking into the block,
    // and the white point that belongs to each one.
    public class Row
    {
        // Position of each point in the list of blue ones.
        public List<int> blue = new List<int>();

        public List<Vector3> front = new List<Vector3>();

        // Point at the back; only valid where "open" is true (nothing blocks it from the sidewalk).
        public Vector3[] back;

        public bool[] open;

        // false where the white point would fall inside what another street already takes.
        public bool[] shown;
    }

    // Pure geometry, without touching the game: it can be tested outside it.
    public static class Frontage
    {
        // Maximum turn between two consecutive points of the same street (cosine of 40 degrees).
        private const float MinCosine = 0.766f;

        private const int MaxPoints = 400;

        // Sorts the points into large cells so they are not all compared with each other.
        public class PointGrid
        {
            private readonly Dictionary<Vector2Int, List<int>> cells = new Dictionary<Vector2Int, List<int>>();

            private readonly float size;

            public readonly IReadOnlyList<Vector3> points;

            public PointGrid(IReadOnlyList<Vector3> points, float size)
            {
                this.points = points;
                this.size = size;
                for (int i = 0; i < points.Count; i++)
                {
                    Vector2Int key = Key(points[i]);
                    if (!cells.TryGetValue(key, out List<int> list))
                    {
                        cells[key] = list = new List<int>();
                    }
                    list.Add(i);
                }
            }

            // The points closer than "size" (and a few more).
            public void Near(Vector3 position, List<int> found)
            {
                found.Clear();
                Vector2Int key = Key(position);
                for (int x = -1; x <= 1; x++)
                {
                    for (int y = -1; y <= 1; y++)
                    {
                        if (cells.TryGetValue(new Vector2Int(key.x + x, key.y + y), out List<int> list))
                        {
                            found.AddRange(list);
                        }
                    }
                }
            }

            private Vector2Int Key(Vector3 position)
            {
                return new Vector2Int((int)Math.Floor(position.x / size), (int)Math.Floor(position.z / size));
            }
        }

        public static PointGrid Grid(IReadOnlyList<Vector3> points, float cell)
        {
            return new PointGrid(points, 2.2f * cell);
        }

        // Follows the row of blue points through "seed" in both directions and stops at the corners.
        public static Row Follow(PointGrid grid, int seed, Vector3 inward, float cell, float depth, Func<Vector3, bool> isFree)
        {
            HashSet<int> used = new HashSet<int> { seed };
            List<int> left = Walk(grid, used, seed, inward, -1f, cell, depth, isFree);
            List<int> right = Walk(grid, used, seed, inward, 1f, cell, depth, isFree);
            left.Reverse();
            left.Add(seed);
            left.AddRange(right);
            Row row = new Row { blue = left };
            foreach (int index in left)
            {
                row.front.Add(grid.points[index]);
            }
            row.back = new Vector3[left.Count];
            row.open = new bool[left.Count];
            row.shown = new bool[left.Count];
            return row;
        }

        private static List<int> Walk(PointGrid grid, HashSet<int> used, int seed, Vector3 inward, float side, float cell, float depth, Func<Vector3, bool> isFree)
        {
            IReadOnlyList<Vector3> points = grid.points;
            List<int> found = new List<int>();
            List<int> near = new List<int>();
            Vector3 direction = Vector3.Cross(Vector3.up, inward).normalized * side;
            int current = seed;
            while (found.Count < MaxPoints)
            {
                int next = -1;
                float best = float.MaxValue;
                Vector3 nextDirection = Vector3.zero;
                float nextLength = 0f;
                grid.Near(points[current], near);
                foreach (int i in near)
                {
                    Vector3 step = Flat(points[i] - points[current]);
                    float length = step.magnitude;
                    if (length < 0.3f * cell || length > 2.2f * cell || used.Contains(i))
                    {
                        continue;
                    }
                    float cosine = Vector3.Dot(step, direction) / length;
                    if (cosine < MinCosine)
                    {
                        continue;
                    }
                    float score = length + 4f * cell * (1f - cosine);
                    if (score < best)
                    {
                        best = score;
                        next = i;
                        nextDirection = step / length;
                        nextLength = length;
                    }
                }
                if (next < 0)
                {
                    break;
                }
                // On a tight curve, the inward lines would cross: it is cut there, as at a corner.
                float turn = Vector3.Dot(nextDirection - direction, Inward(direction, side));
                if (nextLength - depth * turn < 0.3f * nextLength)
                {
                    break;
                }
                // Between the two points there must be free ground, not a street or an existing lot.
                Vector3 middle = (points[current] + points[next]) * 0.5f;
                if (!isFree(middle + Inward(nextDirection, side)))
                {
                    break;
                }
                found.Add(next);
                used.Add(next);
                current = next;
                direction = nextDirection;
            }
            return found;
        }

        private static Vector3 Inward(Vector3 direction, float side)
        {
            return Vector3.Cross(direction, Vector3.up) * side;
        }

        // Into the block at point "at" of the row.
        public static Vector3 InwardAt(IReadOnlyList<Vector3> row, int at)
        {
            Vector3 along = Vector3.zero;
            if (at > 0)
            {
                along += Flat(row[at] - row[at - 1]).normalized;
            }
            if (at < row.Count - 1)
            {
                along += Flat(row[at + 1] - row[at]).normalized;
            }
            return Vector3.Cross(along, Vector3.up).normalized;
        }

        // From longest to shortest (in cells); ties, by direction and position.
        public static void Sort(List<Row> rows, float cell)
        {
            Dictionary<Row, float[]> keys = new Dictionary<Row, float[]>();
            foreach (Row row in rows)
            {
                float length = 0f;
                for (int i = 0; i + 1 < row.front.Count; i++)
                {
                    length += Flat(row.front[i + 1] - row.front[i]).magnitude;
                }
                Vector3 first = row.front[0];
                Vector3 last = row.front[row.front.Count - 1];
                Vector3 along = last - first;
                keys[row] = new[]
                {
                    -Mathf.Round(length / cell),
                    Mathf.Abs(along.x) * 1.1f >= Mathf.Abs(along.z) ? 0f : 1f,
                    Mathf.Round(first.x + last.x),
                    Mathf.Round(first.z + last.z)
                };
            }
            rows.Sort((a, b) =>
            {
                float[] left = keys[a];
                float[] right = keys[b];
                int order = 0;
                for (int i = 0; i < left.Length && order == 0; i++)
                {
                    order = left[i].CompareTo(right[i]);
                }
                return order;
            });
        }

        // Removes the crossings: the first row is kept whole, and each of the next ones only where it does not overlap
        // the strip (from the sidewalk to the back) of the previous ones.
        public static void HideCrossings(IReadOnlyList<Row> rows, float cell)
        {
            for (int r = 0; r < rows.Count; r++)
            {
                Row row = rows[r];
                for (int i = 0; i < row.front.Count; i++)
                {
                    row.shown[i] = row.open[i];
                    for (int earlier = 0; earlier < r && row.shown[i]; earlier++)
                    {
                        row.shown[i] = !Covers(rows[earlier], row.back[i], 0.4f * cell);
                    }
                }
            }
        }

        private static bool Covers(Row row, Vector3 position, float margin)
        {
            for (int i = 0; i + 1 < row.front.Count; i++)
            {
                if (!row.open[i] || !row.open[i + 1])
                {
                    continue;
                }
                Vector3 along = Flat(row.front[i + 1] - row.front[i]);
                Vector3 inside = Flat(row.back[i] - row.front[i]);
                Vector3 to = Flat(position - row.front[i]);
                float depth = inside.magnitude;
                float width = along.magnitude;
                if (to.sqrMagnitude > (depth + width + margin) * (depth + width + margin))
                {
                    continue;
                }
                float across = Vector3.Dot(to, along) / width;
                float down = Vector3.Dot(to, inside) / depth;
                if (across > -margin && across < width + margin && down > -margin && down < depth + margin)
                {
                    return true;
                }
            }
            return false;
        }

        // Cutting a row can leave a single point that cannot close anything: removed.
        public static void HideStrays(Row row, bool[] added)
        {
            bool Has(bool[] flags, int at) => at >= 0 && at < flags.Length && flags[at];
            bool Trimmed(int at) => Has(row.open, at) && !row.shown[at];
            bool[] before = (bool[])added.Clone();
            for (int i = 0; i < added.Length; i++)
            {
                if (before[i] && !Has(before, i - 1) && !Has(before, i + 1) && (Trimmed(i - 1) || Trimmed(i + 1)))
                {
                    added[i] = false;
                }
            }
        }

        public static Vector3 Flat(Vector3 vector)
        {
            return new Vector3(vector.x, 0f, vector.z);
        }
    }
}
