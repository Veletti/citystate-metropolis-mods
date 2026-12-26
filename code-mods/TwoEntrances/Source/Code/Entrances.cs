using System;
using System.Collections.Generic;
using UnityEngine;

namespace TwoEntrances
{
    // Lo que elige el jugador para un edificio. Se guarda por casillas, no por metros, para que aguante una ampliación.
    [Serializable]
    public class Entrance
    {
        public int lot;

        public Vector3 center;      // Para comprobar que la parcela sigue siendo la misma

        public int walkSide = -1;   // 0 calle de la parcela, 1 fondo, 2 y 3 costados; -1 = puerta normal del juego

        public int walkX;

        public int walkZ;

        public int portal;          // La puerta del mod: 0 la que decida el mod, 1 puesta, 2 quitada

        public int carX = -1;       // Columna de la rampa; -1 = la que elija el juego

        public Vector3 walkAt;      // La casilla y el lado de la puerta, en el mundo, por si la parcela se cuenta desde otra calle

        public Vector3 walkOut;

        public Vector3 front;       // Hacia dentro desde la calle de los coches; cero = guardado con la versión 0.1

        public Vector3 home;        // Lo mismo, desde la calle original, si se ha cambiado
    }

    // Una puerta de peatones ya situada en el mundo.
    public class Door
    {
        public int side;

        public int x;

        public int z;

        public Vector3 position;    // En la fachada

        public Vector3 edge;        // En el borde de la parcela, junto a la acera

        public Vector3 inward;      // De la calle hacia el edificio, con el largo de una casilla (como LotData.moveZ)

        public int road;

        public float percent;

        public bool IsAt(Door other)
        {
            return other != null && side == other.side && x == other.x && z == other.z;
        }
    }

    public static class Entrances
    {
        private class Located
        {
            public Door door;

            public float retryAt;
        }

        private static readonly Dictionary<int, Entrance> all = new Dictionary<int, Entrance>();

        private static readonly Dictionary<int, Located> located = new Dictionary<int, Located>();

        private static readonly Collider[] hits = new Collider[64];

        private static readonly List<SplineComputer> roads = new List<SplineComputer>();

        public static int Count => all.Count;

        public static void Clear()
        {
            all.Clear();
            located.Clear();
        }

        // Las calles o el edificio han cambiado: se vuelven a situar las puertas cuando hagan falta.
        public static void Forget()
        {
            located.Clear();
        }

        // Un edificio por línea. Unity puede ignorar sin avisar las listas de clases propias en las DLL que se cargan con el
        // juego en marcha; un objeto suelto con números y vectores sí lo guarda. Hasta la 0.8 era una sola lista.
        public static void Load(string text)
        {
            const string List = "{\"entrances\":[";
            text = text.Trim();
            if (text.StartsWith(List) && text.EndsWith("]}"))
            {
                // Las llaves de los vectores van seguidas de una coma y otro nombre, nunca de otra llave
                text = text.Substring(List.Length, text.Length - List.Length - 2).Replace("},{", "}\n{");
            }
            foreach (string line in text.Split(new[] { '\n', '\r' }, StringSplitOptions.RemoveEmptyEntries))
            {
                if (!line.StartsWith("{\"lot\":"))
                {
                    continue;
                }
                try
                {
                    Entrance entrance = JsonUtility.FromJson<Entrance>(line);
                    all[entrance.lot] = entrance;
                }
                catch (ArgumentException exception)
                {
                    TwoEntrancesMod.Report(exception); // Una línea estropeada no se lleva las demás
                }
            }
        }

        public static string Save()
        {
            List<string> lines = new List<string>();
            foreach (Entrance entrance in all.Values)
            {
                lines.Add(JsonUtility.ToJson(entrance));
            }
            return string.Join("\n", lines);
        }

        public static void Remove(LotUnit lot)
        {
            all.Remove(lot.data.lotIndex);
            located.Remove(lot.data.lotIndex);
        }

        public static Entrance Get(LotUnit lot)
        {
            if (all.Count == 0 || lot == null || lot.data == null || !all.TryGetValue(lot.data.lotIndex, out Entrance entrance))
            {
                return null;
            }
            // El borrador de un rediseño comparte número con la parcela, y vale igual: es el mismo sitio.
            Vector3 offset = entrance.center - lot.data.center;
            offset.y = 0f;
            return offset.sqrMagnitude < 4f ? entrance : null;
        }

        public static Entrance GetOrAdd(LotUnit lot)
        {
            Entrance entrance = Get(lot);
            if (entrance == null)
            {
                entrance = new Entrance { lot = lot.data.lotIndex, center = lot.data.center, front = lot.data.moveZ };
                all[entrance.lot] = entrance;
            }
            return entrance;
        }

        public static void SetDoor(LotUnit lot, Door door)
        {
            Entrance entrance = GetOrAdd(lot);
            entrance.portal = 0; // Otro lado, otra fachada: se vuelve a mirar si falta puerta
            entrance.walkSide = door.side;
            entrance.walkX = door.x;
            entrance.walkZ = door.z;
            Remember(lot, entrance);
            located.Remove(lot.data.lotIndex);
        }

        // Anota en el mundo lo que está guardado en casillas.
        public static void Remember(LotUnit lot, Entrance entrance)
        {
            entrance.front = lot.data.moveZ;
            if (entrance.walkSide >= 0)
            {
                entrance.walkAt = lot.GetTileAt(entrance.walkX, entrance.walkZ).position;
                entrance.walkOut = -Ramps.Inward(lot.data, entrance.walkSide);
            }
        }

        // Lo contrario: la parcela se cuenta ahora desde otra calle, y la puerta no se ha movido.
        public static void Reread(LotUnit lot, Entrance entrance)
        {
            if (entrance.walkSide < 0)
            {
                return;
            }
            located.Remove(entrance.lot);
            if (LotParking.TileAt(lot, entrance.walkAt, out int x, out int z) < 0)
            {
                entrance.walkSide = -1;
                return;
            }
            entrance.walkX = x;
            entrance.walkZ = z;
            float most = float.MinValue;
            for (int side = 0; side < 4; side++)
            {
                float dot = -Vector3.Dot(Ramps.Inward(lot.data, side), entrance.walkOut);
                if (dot > most)
                {
                    most = dot;
                    entrance.walkSide = side;
                }
            }
        }

        public static void FollowAll()
        {
            foreach (int index in new List<int>(all.Keys))
            {
                LotUnit lot = LotManager._.GetLot(index);
                if (lot != null)
                {
                    Ramps.Follow(lot);
                    Ramps.ShowDoor(lot);
                }
            }
        }

        // La puerta de peatones elegida, o null si el edificio usa la normal (o si ya no hay calle por ese lado).
        public static Door GetDoor(LotUnit lot)
        {
            Entrance entrance = Get(lot);
            if (entrance == null || entrance.walkSide < 0)
            {
                return null;
            }
            if (!located.TryGetValue(entrance.lot, out Located found))
            {
                located.Add(entrance.lot, found = new Located());
            }
            if (found.door == null && Time.unscaledTime >= found.retryAt)
            {
                found.door = Locate(lot, entrance.walkX, entrance.walkZ, entrance.walkSide);
                found.retryAt = Time.unscaledTime + 5f;
            }
            return found.door;
        }

        public static Door GetDoor(LotData data)
        {
            if (all.Count == 0 || data == null)
            {
                return null;
            }
            LotUnit lot = LotManager._.GetLot(data.lotIndex);
            return lot != null && lot.data == data ? GetDoor(lot) : null;
        }

        // Todos los sitios donde este edificio puede tener la puerta de peatones.
        public static List<Door> PossibleDoors(LotUnit lot)
        {
            List<Door> doors = new List<Door>();
            for (int x = 0; x < lot.data.xSize; x++)
            {
                for (int z = 0; z < lot.data.zSize; z++)
                {
                    for (int side = 0; side < 4; side++)
                    {
                        Door door = Locate(lot, x, z, side);
                        if (door != null)
                        {
                            doors.Add(door);
                        }
                    }
                }
            }
            // Las piezas de esquina no siempre traen puerta: si ese lado tiene tramos rectos, solo se ofrecen estos.
            List<Door> straight = doors.FindAll(door => lot.GetTileAt(door.x, door.z).shape[0] == (byte)Shape.I);
            doors.RemoveAll(door => !straight.Contains(door) && straight.Exists(other => other.side == door.side));
            return doors;
        }

        private static bool IsBuilt(LotTile tile)
        {
            return tile.exists && tile.type == (byte)TileType.Building;
        }

        private static Door Locate(LotUnit lot, int x, int z, int side)
        {
            LotTile tile = lot.GetTileAt(x, z);
            if (!IsBuilt(tile))
            {
                return null;
            }
            // Desde la fachada hacia fuera, hasta salir de la parcela. No puede haber más edificio por medio.
            int stepX = side == 2 ? -1 : side == 3 ? 1 : 0;
            int stepZ = side == 0 ? -1 : side == 1 ? 1 : 0;
            LotTile last = tile;
            for (int i = 1; ; i++)
            {
                LotTile next = lot.GetTileAt(x + stepX * i, z + stepZ * i);
                if (!next.exists)
                {
                    break;
                }
                if (IsBuilt(next))
                {
                    return null;
                }
                last = next;
            }

            Vector3 outward = lot.data.moveX * stepX + lot.data.moveZ * stepZ;
            Vector3 position = tile.position + outward * 0.5f;
            Vector3 edge = last.position + outward * 0.5f;
            position.y = lot.SurfaceHeight(position);
            edge.y = lot.SurfaceHeight(edge);
            SplineComputer road = RoadBeside(edge, outward.normalized);
            if (road == null)
            {
                return null;
            }
            float percent = Utils.GetSplinePercentAtPosition(road, edge);
            // Sin acera de este lado no se puede salir a pie.
            bool left = Utils.IsLeftOfSpline(road, percent, tile.position);
            TrafficNode sidewalk = RoadManager.GetTrafficNode(road.allRoadsIndex, left ? 19 : 0);
            if (!sidewalk.exists || sidewalk.commute != 1)
            {
                return null;
            }
            return new Door
            {
                side = side,
                x = x,
                z = z,
                position = position,
                edge = edge,
                inward = -outward,
                road = road.allRoadsIndex,
                percent = percent
            };
        }

        // La misma búsqueda que hace el juego en LotManager.LookForNewRoadAccess, pero hacia el lado elegido.
        internal static SplineComputer RoadBeside(Vector3 edge, Vector3 outward)
        {
            if (!LotGrid.RoadAhead(edge, outward, out float gap))
            {
                return null;
            }
            Vector3 curb = edge + outward * gap;
            roads.Clear();
            int count = Physics.OverlapSphereNonAlloc(curb, LotManager._.roadAccessDistance, hits, Raycaster._.roadsOnly);
            for (int i = 0; i < count; i++)
            {
                if (hits[i].TryGetComponent(out SplineComputer road) && road.roadData != null)
                {
                    roads.Add(road);
                    continue;
                }
                RoadIntersection crossing = hits[i].GetComponentInParent<RoadIntersection>();
                if (crossing != null)
                {
                    for (int j = 0; j < crossing.splinesBranch.Count; j++)
                    {
                        roads.Add(crossing.GetBranch(j));
                    }
                }
            }

            SplineComputer best = null;
            float bestDistance = float.MaxValue;
            foreach (SplineComputer road in roads)
            {
                if (road == null || road.IsBridge() || !LotManager.Zonable(road.roadData.RoadMesh()))
                {
                    continue;
                }
                Vector3 position = road.SnapToSpline(curb).position;
                if (Vector3.Dot(position - curb, outward) < 0f)
                {
                    continue;
                }
                float distance = Utils.Distance2D(curb, position) - road.roadData.halfSize;
                if (distance < bestDistance)
                {
                    bestDistance = distance;
                    best = road;
                }
            }
            return best;
        }
    }
}
