using System.Collections.Generic;
using UnityEngine;

namespace OrderedLots
{
    // Pone un punto blanco frente a cada azul, a la profundidad elegida y sin cruces entre calles.
    internal static class LotLayout
    {
        // Distancia al cursor hasta la que se ponen puntos blancos. Con mucha profundidad (parques) hay que mirar
        // más suelo por cada punto: se acorta para que el juego no dé tirones.
        private const float MaxReach = 200f;

        private const float MinReach = 120f;

        // Puntos azules a la vista en la última actualización del juego.
        private static readonly List<BezierPoint> blue = new List<BezierPoint>();

        private static readonly List<Vector3> bluePositions = new List<Vector3>();

        // La calle en uso: la última que ha tocado el cursor. Va entera; las demás se recortan donde la pisan.
        private static Row active;

        // Punto que eligió esa calle: sirve para encontrarla otra vez en la siguiente actualización.
        private static bool hasStart;

        private static Vector3 startPosition;

        private static Vector3 startInward;

        // El último punto por el que se pidió cambiar de calle: no se insiste si allí no cabe nada.
        private static Vector3 lastTried;

        private static Vector3 lastCursor;

        internal static void SceneReady()
        {
            blue.Clear();
            bluePositions.Clear();
            Forget();
        }

        internal static bool ToolRunning()
        {
            return LotTool._ != null && LotTool._.isActiveAndEnabled && LotTool._.mode == LotTool.ToolMode.Manual;
        }

        internal static void Hide()
        {
            Forget();
        }

        private static void Forget()
        {
            active = null;
            hasStart = false;
            lastTried = Vector3.positiveInfinity;
        }

        // Cada fotograma: ¿ha tocado el cursor otra calle? Con una parcela a medias no se cambia.
        internal static void Tick()
        {
            if (LotTool.userPoints.Count == 0 && !Raycaster.overUI && blue.Count > 0 && Utils.Distance2D(Raycaster.hit.point, lastCursor) > 0.5f)
            {
                lastCursor = Raycaster.hit.point;
                FollowCursor(lastCursor);
            }
        }

        private static void FollowCursor(Vector3 cursor)
        {
            float cell = LotManager._.cellSize;
            int nearest = NearestStreetPoint(cursor);
            if (nearest < 0)
            {
                return;
            }
            float toNearest = Utils.Distance2D(blue[nearest].position, cursor);
            float toActive = float.MaxValue;
            if (active != null)
            {
                foreach (Vector3 point in active.front)
                {
                    toActive = Mathf.Min(toActive, Utils.Distance2D(point, cursor));
                }
            }
            if (toActive < cell)
            {
                lastTried = Vector3.positiveInfinity;
            }
            bool touchesAnother = toNearest < cell && toNearest < toActive - 0.1f;
            bool farAway = toActive > (Depth() + 3) * cell && toNearest < toActive;
            if ((touchesAnother || farAway) && Utils.Distance2D(lastTried, blue[nearest].position) > 0.1f)
            {
                lastTried = blue[nearest].position;
                hasStart = true;
                startPosition = blue[nearest].position;
                startInward = Inward(blue[nearest]);
                LotManager.updateAnchors = true;
            }
        }

        // El juego acaba de elegir sus puntos azules: se añaden los blancos ordenados.
        // Devuelve false si no hay ninguna calle a la vista (entonces el juego pone los suyos).
        internal static bool Rebuild(List<BezierPoint> visible)
        {
            active = null;
            blue.Clear();
            bluePositions.Clear();
            foreach (BezierPoint point in visible)
            {
                if (point.code == 2)
                {
                    blue.Add(point);
                    bluePositions.Add(point.position);
                }
            }
            float cell = LotManager._.cellSize;
            int depth = Depth();
            List<Row> rows = FindRows(Raycaster.hit.point, cell, depth * cell);
            if (rows.Count == 0)
            {
                return false;
            }
            Row first = PickActive(rows, Raycaster.hit.point, cell, out int from);
            // Después de la calle en uso, las más largas. A igual longitud, siempre el mismo orden,
            // para que los puntos de una manzana cuadrada no cambien de lado al mover el cursor.
            rows.Remove(first);
            Frontage.Sort(rows, cell);
            rows.Insert(0, first);

            foreach (Row row in rows)
            {
                for (int i = 0; i < row.front.Count; i++)
                {
                    if (!InReach(row.front[i]))
                    {
                        continue;
                    }
                    row.open[i] = TryBack(row, i, depth, cell, out row.back[i]);
                }
            }
            Frontage.HideCrossings(rows, cell);
            AddPoints(visible, rows);
            active = first;
            hasStart = true;
            startPosition = first.front[from];
            startInward = Frontage.InwardAt(first.front, from);
            return true;
        }

        private static List<Row> FindRows(Vector3 cursor, float cell, float depth)
        {
            List<Row> rows = new List<Row>();
            Frontage.PointGrid grid = Frontage.Grid(bluePositions, cell);
            // Qué calles pasan ya por cada azul, para no seguir la misma dos veces.
            Dictionary<int, List<Vector3>> followed = new Dictionary<int, List<Vector3>>();
            List<int> near = new List<int>();
            for (int i = 0; i < blue.Count; i++)
            {
                if (!OnStreet(blue[i]) || !InReach(bluePositions[i]))
                {
                    continue;
                }
                Vector3 inward = Inward(blue[i]);
                grid.Near(bluePositions[i], near);
                bool done = false;
                foreach (int other in near)
                {
                    if (!done && followed.TryGetValue(other, out List<Vector3> directions) && Utils.Distance2D(bluePositions[i], bluePositions[other]) < 1f)
                    {
                        done = directions.Exists(direction => Vector3.Dot(direction, inward) > 0.8f);
                    }
                }
                if (done)
                {
                    continue;
                }
                Row row = Frontage.Follow(grid, i, inward, cell, depth, Raycaster._.PositionIsFree);
                if (row.front.Count < 2)
                {
                    continue;
                }
                rows.Add(row);
                for (int k = 0; k < row.blue.Count; k++)
                {
                    if (!followed.TryGetValue(row.blue[k], out List<Vector3> directions))
                    {
                        followed[row.blue[k]] = directions = new List<Vector3>();
                    }
                    directions.Add(Frontage.InwardAt(row.front, k));
                }
            }
            return rows;
        }

        // La calle del último punto de partida; si ya no está, la más cercana al cursor.
        private static Row PickActive(List<Row> rows, Vector3 cursor, float cell, out int from)
        {
            Row picked = null;
            from = 0;
            float best = 2.2f * cell;
            for (int pass = 0; pass < 2 && picked == null; pass++)
            {
                bool keep = pass == 0;
                if (keep && !hasStart)
                {
                    continue;
                }
                if (!keep)
                {
                    best = float.MaxValue;
                }
                foreach (Row row in rows)
                {
                    for (int i = 0; i < row.front.Count; i++)
                    {
                        float distance = Utils.Distance2D(row.front[i], keep ? startPosition : cursor);
                        if (distance < best && (!keep || Vector3.Dot(Frontage.InwardAt(row.front, i), startInward) > 0.7f))
                        {
                            best = distance;
                            picked = row;
                            from = i;
                        }
                    }
                }
            }
            return picked;
        }

        // Baja de casilla en casilla desde la acera hasta el fondo. false si algo lo impide.
        private static bool TryBack(Row row, int at, int depth, float cell, out Vector3 back)
        {
            Vector3 inward = Frontage.InwardAt(row.front, at);
            // En los extremos la línea va justo por el borde de la calle o de la parcela vecina: se comprueba 1 m hacia dentro.
            Vector3 aside = Vector3.zero;
            if (at == 0)
            {
                aside = Frontage.Flat(row.front[1] - row.front[0]).normalized;
            }
            else if (at == row.front.Count - 1)
            {
                aside = Frontage.Flat(row.front[at - 1] - row.front[at]).normalized;
            }
            back = row.front[at];
            for (int i = 1; i <= depth; i++)
            {
                Vector3 point = row.front[at] + inward * (i * cell);
                if (!Raycaster._.PositionIsFreeHeight(point + aside, out Vector3 ground))
                {
                    return false;
                }
                point.y = ground.y;
                back = point;
            }
            return true;
        }

        private static void AddPoints(List<BezierPoint> visible, List<Row> rows)
        {
            List<Vector3> positions = new List<Vector3>();
            foreach (BezierPoint point in visible)
            {
                positions.Add(point.position);
            }
            Frontage.PointGrid taken = new Frontage.PointGrid(positions, 6f);
            List<int> near = new List<int>();
            foreach (Row row in rows)
            {
                bool[] added = new bool[row.front.Count];
                for (int i = 0; i < added.Length; i++)
                {
                    if (row.shown[i])
                    {
                        taken.Near(row.back[i], near);
                        added[i] = !near.Exists(index => Utils.IsWithin2DDistance(positions[index], row.back[i], 2f));
                    }
                }
                Frontage.HideStrays(row, added);
                for (int i = 0; i < added.Length; i++)
                {
                    if (!added[i])
                    {
                        continue;
                    }
                    // Los mismos datos que lleva un punto blanco del juego.
                    BezierPoint point = Utils.MoveTangentsTo(row.back[i], blue[row.blue[i]]);
                    point.code = 5;
                    point.splineIndex = -1;
                    visible.Add(point);
                }
            }
        }

        private static int NearestStreetPoint(Vector3 position)
        {
            int nearest = -1;
            float best = float.MaxValue;
            for (int i = 0; i < blue.Count; i++)
            {
                float distance = Utils.Distance2D(blue[i].position, position);
                if (distance < best && OnStreet(blue[i]))
                {
                    best = distance;
                    nearest = i;
                }
            }
            return nearest;
        }

        // Con el ratón sobre el panel, el cursor apunta a otro sitio: cuenta también la calle en uso.
        private static bool InReach(Vector3 position)
        {
            float reach = Mathf.Clamp(12f * MaxReach / Depth(), MinReach, MaxReach);
            return Utils.Distance2D(position, Raycaster.hit.point) < reach || (hasStart && Utils.Distance2D(position, startPosition) < reach);
        }

        // El juego solo saca puntos blancos de los azules que pertenecen a una calle; aquí, igual.
        private static bool OnStreet(BezierPoint point)
        {
            return point.splineIndex >= 0;
        }

        private static Vector3 Inward(BezierPoint point)
        {
            return Frontage.Flat(LotManager._.PerpendicularOffset(!point.rightSide, 1f, point.position, point.tangent0) - point.position).normalized;
        }

        private static int Depth()
        {
            return Mathf.Max(1, (int)LotTool._.lotDesigner.lotDepth.value);
        }
    }
}
