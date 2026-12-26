using System;
using System.Collections.Generic;
using UnityEngine;

namespace TwoEntrances
{
    // What the player chooses for a building. Saved by cells, not meters, so it survives an extension.
    [Serializable]
    public class Entrance
    {
        public int lot;

        public Vector3 center;      // To check that the lot is still the same one

        public int walkSide = -1;   // 0 the lot's street, 1 back, 2 and 3 sides; -1 = the game's normal door

        public int walkX;

        public int walkZ;

        public int portal;          // The mod's door: 0 whatever the mod decides, 1 added, 2 removed

        public int carX = -1;       // Column of the ramp; -1 = the one the game chooses

        public Vector3 walkAt;      // The cell and side of the door, in the world, in case the lot is counted from another street

        public Vector3 walkOut;

        public Vector3 front;       // Inwards from the cars' street; zero = saved with version 0.1

        public Vector3 home;        // The same, from the original street, if it has been changed
    }

    // A pedestrian door already located in the world.
    public class Door
    {
        public int side;

        public int x;

        public int z;

        public Vector3 position;    // On the facade

        public Vector3 edge;        // On the edge of the lot, next to the sidewalk

        public Vector3 inward;      // From the street towards the building, one cell long (like LotData.moveZ)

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

        // The streets or the building have changed: the doors are located again when needed.
        public static void Forget()
        {
            located.Clear();
        }

        // One building per line. Unity can silently ignore lists of custom classes in DLLs that are loaded while the
        // game is running; a single object with numbers and vectors is saved. Up to 0.8 it was one list.
        public static void Load(string text)
        {
            const string List = "{\"entrances\":[";
            text = text.Trim();
            if (text.StartsWith(List) && text.EndsWith("]}"))
            {
                // The braces of the vectors are followed by a comma and another name, never by another brace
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
                    TwoEntrancesMod.Report(exception); // One broken line does not take the others with it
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
            // The draft of a redesign shares its number with the lot, and it is just as valid: it is the same place.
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
            entrance.portal = 0; // Another side, another facade: whether a door is missing is checked again
            entrance.walkSide = door.side;
            entrance.walkX = door.x;
            entrance.walkZ = door.z;
            Remember(lot, entrance);
            located.Remove(lot.data.lotIndex);
        }

        // Writes down in the world what is saved in cells.
        public static void Remember(LotUnit lot, Entrance entrance)
        {
            entrance.front = lot.data.moveZ;
            if (entrance.walkSide >= 0)
            {
                entrance.walkAt = lot.GetTileAt(entrance.walkX, entrance.walkZ).position;
                entrance.walkOut = -Ramps.Inward(lot.data, entrance.walkSide);
            }
        }

        // The opposite: the lot is now counted from another street, and the door has not moved.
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

        // The chosen pedestrian door, or null if the building uses the normal one (or if there is no longer a street on that side).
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

        // All the places where this building can have its pedestrian door.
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
            // Until 1.0 only straight pieces were offered, because corners do not always have a door. Now the mod adds it.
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
            // From the facade outwards, until leaving the lot. There cannot be more building in between.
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
            // Without a sidewalk on this side nobody can leave on foot. At a crossing there may be several streets: the nearest one that has it.
            SplineComputer road = RoadBeside(edge, outward.normalized, candidate => HasSidewalk(candidate, edge, tile.position));
            if (road == null)
            {
                return null;
            }
            float percent = Utils.GetSplinePercentAtPosition(road, edge);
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

        private static bool HasSidewalk(SplineComputer road, Vector3 edge, Vector3 building)
        {
            bool left = Utils.IsLeftOfSpline(road, Utils.GetSplinePercentAtPosition(road, edge), building);
            TrafficNode sidewalk = RoadManager.GetTrafficNode(road.allRoadsIndex, left ? 19 : 0);
            return sidewalk.exists && sidewalk.commute == 1;
        }

        // Where the street starts. LotGrid.RoadAhead gives up if there is already "road" three metres inside, and for the game plazas
        // and hedges count as road too (Raycaster.RoadAt): then it searches from the edge, and the caller checks it more closely.
        private static bool Curb(Vector3 edge, Vector3 outward, out Vector3 curb, out bool sure)
        {
            sure = LotGrid.RoadAhead(edge, outward, out float gap);
            if (!sure)
            {
                gap = 0.5f;
                while (!Raycaster._.RoadAt(edge + outward * gap, out _))
                {
                    gap += 0.5f;
                    if (gap > 2f * LotManager._.cellSize)
                    {
                        curb = edge;
                        return false;
                    }
                }
            }
            curb = edge + outward * gap;
            return true;
        }

        // The same search the game does in LotManager.LookForNewRoadAccess, but towards the chosen side.
        internal static SplineComputer RoadBeside(Vector3 edge, Vector3 outward, Predicate<SplineComputer> accept = null)
        {
            if (!Curb(edge, outward, out Vector3 curb, out bool sure))
            {
                return null;
            }
            // On a slope, the street may be metres below or above the lot: search at its own height.
            if (Raycaster._.RoadAt(curb + outward * 0.5f, out float height))
            {
                curb.y = height;
            }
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
                Vector3 offset = road.SnapToSpline(curb).position - curb;
                offset.y = 0f;
                float ahead = Vector3.Dot(offset, outward);
                float distance = offset.magnitude - road.roadData.halfSize;
                if (ahead < 0f || (!sure && (ahead < 0.7f * offset.magnitude || distance > 2f * LotManager._.cellSize)))
                {
                    continue;
                }
                if (distance < bestDistance && (accept == null || accept(road)))
                {
                    bestDistance = distance;
                    best = road;
                }
            }
            return best;
        }
    }
}
