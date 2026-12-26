using System;
using System.Collections.Generic;
using UnityEngine;

namespace OrderedLots
{
    // Los puntos azules de un lado de una calle, de izquierda a derecha mirando hacia dentro de la manzana,
    // y el punto blanco que le toca a cada uno.
    public class Row
    {
        // Posición de cada punto en la lista de azules.
        public List<int> blue = new List<int>();

        public List<Vector3> front = new List<Vector3>();

        // Punto del fondo; solo vale donde "open" es true (nada lo impide desde la acera).
        public Vector3[] back;

        public bool[] open;

        // false donde el punto blanco caería dentro de lo que ya ocupa otra calle.
        public bool[] shown;
    }

    // Geometría pura, sin tocar el juego: se puede probar fuera de él.
    public static class Frontage
    {
        // Giro máximo entre dos puntos seguidos de la misma calle (coseno de 40 grados).
        private const float MinCosine = 0.766f;

        private const int MaxPoints = 400;

        // Reparte los puntos en casillas grandes para no compararlos todos con todos.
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

            // Los puntos a menos de "size" (y alguno más).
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

        // Sigue la fila de puntos azules que pasa por "seed" hacia los dos lados y se para en las esquinas.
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
                // En una curva cerrada, las líneas hacia dentro se cruzarían: ahí se corta, como en una esquina.
                float turn = Vector3.Dot(nextDirection - direction, Inward(direction, side));
                if (nextLength - depth * turn < 0.3f * nextLength)
                {
                    break;
                }
                // Entre los dos puntos tiene que haber suelo libre, no una calle ni una parcela hecha.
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

        // Hacia dentro de la manzana en el punto "at" de la fila.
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

        // De más larga a más corta (en casillas); los empates, por orientación y posición.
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

        // Quita los cruces: la primera fila sale entera, y cada una de las siguientes solo donde no pisa
        // la franja (de la acera al fondo) de las anteriores.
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

        // Al recortar una fila puede quedar un punto suelto que no sirve para cerrar nada: fuera.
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
