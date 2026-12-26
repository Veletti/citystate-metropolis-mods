using System.Collections.Generic;
using System.Globalization;
using System.Text;
using Dreamteck.Splines;
using HarmonyLib;
using UnityEngine;

namespace CityMonuments
{
    // A monument placed in the city. For the game it is a place people walk to, like a bench, with many spots.
    public class Monument
    {
        public GameObject go;
        public Catalog.Entry entry;
        public Ground ground;
        public Activities.Place place;
        public readonly List<Vector3> gates = new List<Vector3>(); // Points of the edge with a street with a sidewalk next to them
        public bool[] usable;    // Which spots do not fall on a roadway or inside another building
        public int linksVersion = -1;
        public int checkedTick;
        public int node = -1;       // The park path used to reach it, if there is no street next to it
        public int visitsThisMonth;
        public int visitsLastMonth;
        public int visitsTotal;

        public float size;          // From 0 to 1 by area and height. The Sagrada Familia, 1; a statue, almost 0
        public float popularity;    // From 0 to 1: visits per month relative to how many people fit, averaged over the last months
        public float baseQuality = 1f; // The one the game gives it according to the park it is in
        public readonly List<float> history = new List<float>(); // Visits of each month

        public string Name => entry.name;

        public bool Charges => size >= 0.2f; // Looking at a statue in the street is free

        // How much it improves the neighborhood, from 0 to 1: a part for what it is and the rest for the people who really go.
        public float Appeal => size * (0.3f + 0.7f * popularity);

        public int Present
        {
            get
            {
                int count = 0;
                foreach (int sitter in place.sitters)
                {
                    count += sitter >= 0 ? 1 : 0;
                }
                return count;
            }
        }
    }

    public static class Monuments
    {
        private const int Candidates = 700;     // Spots that are stored; later, the ones that work on that site are used
        private const int CheckEvery = 3600;    // One game minute: in case something has been built next to it
        private const float SidewalkHeight = 0.15f;
        private const float MostAppeal = 6f;    // The biggest monument, full: like six giant decorations together
        private const float PropRadius = 4f;    // The one the game gives to any object
        private const float LargestSide = 100f; // Side of the cube with the same volume as the biggest: 100 m is 100%
        private const float SmallSize = 0.1f;   // Up to here, statues and fountains
        private const float BesideStatue = 2f;
        private const float ShortestStay = 15f; // Seconds in front of a statue
        private const int MostMonths = 1200;
        private const int Sidewalks = 14;       // Layer of the sidewalks in the game
        private const float PathReach = 10f;    // Like the game with benches: a path within this distance is good enough to get there

        public static readonly List<Monument> All = new List<Monument>();

        private static readonly Dictionary<Mesh, Ground> grounds = new Dictionary<Mesh, Ground>();

        private static readonly Collider[] hits = new Collider[16];

        // The ones the player removed from the list: if they change their mind, they get their visits back.
        private static readonly Dictionary<GameObject, Monument> dropped = new Dictionary<GameObject, Monument>();

        private static SavedVisits loaded;

        // Which entry of LotManager.propAreaData each object has. It is private in the game.
        private static readonly AccessTools.FieldRef<Dictionary<GameObject, int>> areaIndex =
            AccessTools.StaticFieldRefAccess<Dictionary<GameObject, int>>(AccessTools.Field(typeof(LotManager), "propAreaLookup"));

        private static readonly AccessTools.FieldRef<Activities, bool> placeGone = AccessTools.FieldRefAccess<Activities, bool>("placeGone");

        public static double LastIncome { get; private set; }

        public static void Clear()
        {
            All.Clear();
            grounds.Clear();
            dropped.Clear();
            loaded = null;
            LastIncome = 0.0;
            VisitHistory.Clear();
            PresentHistory.Clear();
        }

        public static Monument Of(GameObject go)
        {
            foreach (Monument monument in All)
            {
                if ((object)monument.go == go)
                {
                    return monument;
                }
            }
            return null;
        }

        public static Monument Of(Activities.Place place)
        {
            if (place == null || place.path != null || place.lot >= 0)
            {
                return null;
            }
            foreach (Monument monument in All)
            {
                if (monument.place == place)
                {
                    return monument;
                }
            }
            return null;
        }

        // The monument this resident is going to, or is at. null if they are doing something else.
        public static Monument Of(in TrafficAgent ta)
        {
            if (All.Count == 0 || ta.activity != Activity.Bench || ta.activityTarget < 0 || ta.activityTarget >= Activities._.places.Count)
            {
                return null;
            }
            return Of(Activities._.places[ta.activityTarget]);
        }

        // ---- Placing and removing

        public static void Add(PropData data, GameObject go)
        {
            Catalog.Entry entry = Catalog.At(data.propIndex);
            if (entry == null || Of(go) != null)
            {
                return;
            }
            Mesh mesh = go.GetComponent<MeshFilter>().sharedMesh;
            if (!grounds.TryGetValue(mesh, out Ground ground))
            {
                Bounds bounds = PropTool.PlacementBounds(mesh);
                Rect footprint = Rect.MinMaxRect(bounds.min.x, bounds.min.z, bounds.max.x, bounds.max.z);
                ground = new Ground(mesh.vertices, mesh.triangles, footprint, entry.inner, Candidates);
                grounds[mesh] = ground;
            }
            int count = ground.spots.Count;
            Activities.Place place = new Activities.Place
            {
                prop = go,
                position = go.transform.position,
                capacity = 0, // Until it is known which streets are close
                seats = new Vector3[count],
                turns = new Quaternion[count],
                sitters = new int[count],
                draw = 0f
            };
            for (int i = 0; i < count; i++)
            {
                place.seats[i] = go.transform.TransformPoint(ground.spots[i].position);
                place.turns[i] = go.transform.rotation * Quaternion.Euler(0f, ground.spots[i].yaw, 0f);
                place.sitters[i] = -1;
            }
            Monument added = new Monument { go = go, entry = entry, ground = ground, place = place, usable = new bool[count] };
            float volume = ground.footprint.width * ground.footprint.height * mesh.bounds.max.y;
            added.size = Mathf.Clamp(Mathf.Pow(Mathf.Max(0f, volume), 1f / 3f) / LargestSide, 0.01f, 1f);
            All.Add(added);
            Activities._.places.Add(place);
            Activities._.PlazasChanged(); // So that the game rebuilds its list of places
        }

        public static void Remove(GameObject go)
        {
            Monument monument = Of(go);
            if (monument == null)
            {
                return;
            }
            All.Remove(monument);
            // The game only removes the first place of each object. The ones that also have benches have two: their own and this one.
            // Anyone visiting or on the way goes back home, as when a bench is demolished.
            int own = Activities._.places.IndexOf(monument.place);
            if (own >= 0)
            {
                Activities._.places[own] = null;
                placeGone(Activities._) = true;
                Activities._.PlazasChanged();
            }
        }

        // Which objects are monuments has changed: the ones already placed in the city are reviewed.
        public static void CatalogChanged()
        {
            foreach (PropEntry prop in DataManager._.allProps)
            {
                bool wanted = prop.data.propIndex >= 0 && Catalog.At(prop.data.propIndex) != null;
                Monument monument = Of(prop.go);
                if (wanted == (monument != null) || !areaIndex().TryGetValue(prop.go, out int index))
                {
                    continue;
                }
                if (wanted)
                {
                    float quality = LotManager.propAreaQuality[index];
                    Add(prop.data, prop.go);
                    if (dropped.TryGetValue(prop.go, out Monument before) && Of(prop.go) is Monument again)
                    {
                        again.visitsThisMonth = before.visitsThisMonth;
                        again.visitsLastMonth = before.visitsLastMonth;
                        again.visitsTotal = before.visitsTotal;
                        again.popularity = before.popularity;
                        again.history.AddRange(before.history);
                        dropped.Remove(prop.go);
                    }
                    LotManager.SetPropQuality(prop.go, quality);
                    ShowAppeal(prop.go);
                }
                else
                {
                    Remove(prop.go);
                    dropped[prop.go] = monument;
                    BuildingData area = LotManager.propAreaData[index];
                    area.radius = PropRadius;
                    LotManager.propAreaData[index] = area;
                    LotManager.SetPropQuality(prop.go, monument.baseQuality);
                }
            }
        }

        // ---- Streets and spots

        // Trips decides who goes to a monument. For the game's own assignment of benches, monuments do not count.
        public static void HideFromBenches()
        {
            foreach (Monument monument in All)
            {
                monument.place.draw = 0f;
            }
        }

        public static void OptionsChanged()
        {
            foreach (Monument monument in All)
            {
                monument.linksVersion = -1;
                ShowAppeal(monument);
            }
        }

        public static void Refresh(Monument monument)
        {
            if (monument.linksVersion == TrafficNetwork.linksVersion && monument.node == monument.place.node && TrafficManager.gameTick - monument.checkedTick < CheckEvery && TrafficManager.gameTick >= monument.checkedTick)
            {
                return;
            }
            bool newRoads = monument.linksVersion != TrafficNetwork.linksVersion;
            monument.linksVersion = TrafficNetwork.linksVersion;
            monument.checkedTick = TrafficManager.gameTick;
            monument.node = monument.place.node;
            for (int i = 0; i < monument.usable.Length; i++)
            {
                if (monument.place.sitters[i] < 0)
                {
                    monument.usable[i] = Usable(monument, i);
                }
            }
            Transform transform = monument.go.transform;
            if (newRoads)
            {
                monument.gates.Clear();
                foreach (List<Vector3> side in monument.ground.Edges())
                {
                    float nearest = float.MaxValue;
                    Vector3 best = Vector3.zero;
                    foreach (Vector3 point in side)
                    {
                        Vector3 world = transform.TransformPoint(point);
                        world.y = Raycaster._.GetTerrainHeightAt(world);
                        float distance = Activities._.NearestRoad(world, out SplineComputer _, out float _);
                        if (distance < nearest)
                        {
                            nearest = distance;
                            best = world;
                        }
                    }
                    if (nearest < float.MaxValue && Visible(monument, transform.InverseTransformPoint(best)) >= 3)
                    {
                        monument.gates.Add(best);
                    }
                }
                // An entrance at a corner that sees almost no free space is not used if there is a better one.
                List<int> seen = monument.gates.ConvertAll(gate => Visible(monument, transform.InverseTransformPoint(gate)));
                int most = 0;
                seen.ForEach(count => most = Mathf.Max(most, count));
                for (int i = seen.Count - 1; i >= 0; i--)
                {
                    if (seen[i] < most * 0.4f)
                    {
                        monument.gates.RemoveAt(i);
                    }
                }
            }
            // As many fit as its size allows, if there is room: it counts the spots visible from the entrances, on average.
            int capacity = Mathf.Max(2, Mathf.RoundToInt(CityMonumentsMod.Options.crowd * monument.size));
            if (monument.node >= 0 && monument.node < Activities._.nodes.Count)
            {
                capacity = Mathf.Min(capacity, Visible(monument, transform.InverseTransformPoint(Activities._.nodes[monument.node].position)));
            }
            else if (monument.gates.Count == 0)
            {
                capacity = 0;
            }
            else
            {
                int seen = 0;
                foreach (Vector3 gate in monument.gates)
                {
                    seen += Visible(monument, transform.InverseTransformPoint(gate));
                }
                capacity = Mathf.Min(capacity, seen / monument.gates.Count);
            }
            monument.place.capacity = capacity;
        }

        // The game has just rebuilt its path network. With a street next to it, it is always reached from there; if there is none
        // (a monument in the middle of a park), from the path end or junction closest to the edge.
        public static void Connect()
        {
            List<Activities.PathNode> nodes = Activities._.nodes;
            foreach (Monument monument in All)
            {
                monument.place.node = -1;
                monument.linksVersion = -1;
                Refresh(monument);
                if (monument.gates.Count > 0)
                {
                    continue;
                }
                Rect footprint = monument.ground.footprint;
                float nearest = PathReach;
                for (int i = 0; i < nodes.Count; i++)
                {
                    Vector3 local = monument.go.transform.InverseTransformPoint(nodes[i].position);
                    float x = Mathf.Max(0f, Mathf.Max(footprint.xMin - local.x, local.x - footprint.xMax));
                    float z = Mathf.Max(0f, Mathf.Max(footprint.yMin - local.z, local.z - footprint.yMax));
                    float distance = Mathf.Sqrt(x * x + z * z);
                    if (distance < nearest && Visible(monument, local) >= 3)
                    {
                        nearest = distance;
                        monument.place.node = i;
                    }
                }
            }
        }

        private static int Visible(Monument monument, Vector3 from)
        {
            int count = 0;
            for (int i = 0; i < monument.usable.Length; i++)
            {
                if (monument.usable[i] && monument.ground.Clear(from, monument.ground.spots[i].position))
                {
                    count++;
                }
            }
            return count;
        }

        private static bool Usable(Monument monument, int spot)
        {
            Vector3 seat = monument.place.seats[spot];
            bool inside = monument.ground.spots[spot].inside;
            float height = inside ? monument.go.transform.position.y + monument.ground.spots[spot].position.y : Raycaster._.GetTerrainHeightAt(seat);
            // Where there is a lot there may be a building, or one may go up. Also on the monument's edge, which lots may overlap.
            if (Physics.Raycast(seat + Vector3.up * 200f, Vector3.down, out RaycastHit building, 400f, Raycaster._.buildingsOnly)
                && building.collider.GetComponentInParent<LotUnit>() != null)
            {
                return false;
            }
            if (!inside)
            {
                // Under the streets the terrain is sunken: on the sidewalk, the height of the street is what counts.
                bool paved = Raycaster._.RoadAt(seat, out float pavement);
                if (paved)
                {
                    height = Mathf.Max(height, pavement);
                }
                seat.y = height;
                int count = Physics.OverlapSphereNonAlloc(seat, 0.4f, hits, Raycaster._.terraformingBlockers, QueryTriggerInteraction.Ignore);
                for (int i = 0; i < count; i++)
                {
                    GameObject other = hits[i].gameObject;
                    if (other == monument.go)
                    {
                        continue;
                    }
                    if (other.TryGetComponent(out SplineComputer road) && road.roadData != null)
                    {
                        // On the sidewalk, yes; on the roadway, no.
                        float percent = Utils.GetSplinePercentAtPosition(road, seat);
                        Vector3 center = Utils.GetPositionAlongBezierCurve(road, percent);
                        float sidewalk = road.roadData.RoadMesh().sidewalkWidth;
                        if (Utils.Distance2D(center, seat) < road.roadData.halfSize - sidewalk + 0.5f)
                        {
                            return false;
                        }
                        height = Mathf.Max(height, center.y + SidewalkHeight);
                    }
                    else if (other.layer != Sidewalks && !other.TryGetComponent(out Surface _) && !Activities._.IsPathFence(other))
                    {
                        return false; // A junction, another building, a fence or another object
                    }
                    else
                    {
                        paved = true; // Sidewalk, plaza or path
                    }
                }
                if (!paved && !OnGrass(monument, monument.ground.spots[spot].position, seat))
                {
                    return false;
                }
                if (TerrainMaskMap._.UnderWater(seat) || Mathf.Abs(height - monument.go.transform.position.y) > 2f)
                {
                    return false;
                }
            }
            seat.y = height;
            monument.place.seats[spot] = seat;
            return true;
        }

        // Nobody stays on the grass around it, because a building may go there. Only inside a park,
        // or right next to a statue or a fountain, which have no space of their own.
        private static bool OnGrass(Monument monument, Vector3 local, Vector3 world)
        {
            if (Parks._.At(world) != null)
            {
                return true;
            }
            Rect footprint = monument.ground.footprint;
            float x = Mathf.Max(footprint.xMin - local.x, local.x - footprint.xMax);
            float z = Mathf.Max(footprint.yMin - local.z, local.z - footprint.yMax);
            return monument.size < SmallSize && Mathf.Max(x, z) < BesideStatue;
        }

        // Where someone goes when the visit ends: the park path or the street they came by.
        public static Vector3 Exit(Monument monument, in TrafficAgent ta)
        {
            int node = monument.place.node;
            if (node >= 0 && node < Activities._.nodes.Count)
            {
                return Activities._.nodes[node].position;
            }
            LotUnit home = LotManager._.GetLot(ta.homeLotIndex);
            Gate(monument, home != null ? home.data.center : monument.place.position, out Vector3 gate);
            return gate;
        }

        // Where someone coming from this home goes in.
        public static bool Gate(Monument monument, Vector3 home, out Vector3 gate)
        {
            Refresh(monument);
            gate = monument.place.position;
            float nearest = float.MaxValue;
            foreach (Vector3 point in monument.gates)
            {
                float distance = Utils.FastDistance2D(point, home);
                if (distance < nearest)
                {
                    nearest = distance;
                    gate = point;
                }
            }
            return monument.gates.Count > 0;
        }

        // Gives them a free spot reachable in a straight line, at random so that people spread out. false: none left.
        public static bool Claim(Monument monument, ref TrafficAgent ta)
        {
            Activities.Place place = monument.place;
            ta.slotIndex = -1;
            Refresh(monument);
            Vector3 from = monument.go.transform.InverseTransformPoint(ta.lanePosition);
            int seen = 0;
            for (int i = 0; i < place.seats.Length; i++)
            {
                if (place.sitters[i] >= 0 || !monument.usable[i])
                {
                    continue;
                }
                Vector3 to = monument.ground.spots[i].position;
                if (monument.ground.Clear(from, to) && UnityEngine.Random.Range(0, ++seen) == 0)
                {
                    ta.slotIndex = i;
                }
            }
            if (ta.slotIndex < 0)
            {
                return false;
            }
            place.sitters[ta.slotIndex] = ta.allAgentsIndex;
            return true;
        }

        // ---- Visits and money

        // How long they stay looking: longer the more there is to see. In game steps, 60 per second.
        public static int StayTicks(Monument monument)
        {
            float longest = Mathf.Lerp(ShortestStay, Mathf.Max(ShortestStay, CityMonumentsMod.Options.stay), monument.size);
            return (int)(longest * UnityEngine.Random.Range(0.6f, 1f) * 60f);
        }

        public static void Visited(Monument monument)
        {
            monument.visitsThisMonth++;
            monument.visitsTotal++;
        }

        public static readonly List<float> VisitHistory = new List<float>();   // For the whole city, month by month
        public static readonly List<float> PresentHistory = new List<float>(); // How many there were at once at the end of each month

        public static void Month()
        {
            int visits = 0;
            int present = 0;
            double income = 0.0;
            foreach (Monument monument in All)
            {
                int here = monument.Present;
                present += here;
                visits += monument.visitsThisMonth;
                income += monument.Charges ? (double)monument.visitsThisMonth * CityMonumentsMod.Options.ticket : 0.0;
                float full = monument.place.capacity > 0 ? Mathf.Clamp01((float)monument.visitsThisMonth / monument.place.capacity) : 0f;
                monument.popularity = Mathf.Lerp(monument.popularity, full, 0.2f);
                Record(monument.history, monument.visitsThisMonth);
                monument.visitsLastMonth = monument.visitsThisMonth;
                monument.visitsThisMonth = 0;
                ShowAppeal(monument);
            }
            Record(VisitHistory, visits);
            Record(PresentHistory, present);
            LastIncome = income;
            if (LastIncome > 0.0)
            {
                Budget._.Charge(-LastIncome); // Negative: money comes in
            }
        }

        private static void Record(List<float> history, float value)
        {
            if (history.Count >= MostMonths)
            {
                history.RemoveAt(0);
            }
            history.Add(value);
        }

        public static float Quality(GameObject go, float quality)
        {
            Monument monument = Of(go);
            if (monument == null)
            {
                return quality;
            }
            monument.baseQuality = quality;
            return CityMonumentsMod.Options.appeal ? quality * Mathf.Max(1f, MostAppeal * monument.Appeal) : quality;
        }

        public static void ShowAppeal(GameObject go)
        {
            Monument monument = Of(go);
            if (monument != null)
            {
                ShowAppeal(monument);
            }
        }

        // The value an object gives to the land reaches four times its radius, measured from the center. With the 4 m of any
        // decoration it would not get out from under a building, so here the radius goes with its size.
        private static void ShowAppeal(Monument monument)
        {
            if (!areaIndex().TryGetValue(monument.go, out int index))
            {
                return;
            }
            BuildingData area = LotManager.propAreaData[index];
            Rect footprint = monument.ground.footprint;
            area.radius = CityMonumentsMod.Options.appeal ? Mathf.Max(PropRadius, 0.6f * Mathf.Sqrt(footprint.width * footprint.height / Mathf.PI)) : PropRadius;
            LotManager.propAreaData[index] = area;
            LotManager.SetPropQuality(monument.go, monument.baseQuality); // The SetPropQuality patch adds the monument's part
        }

        // ---- Saving: the game saves the monuments; here, only their visits

        private class SavedMonument
        {
            public Vector3 position;
            public int month;
            public int last;
            public int total;
            public float popularity;
            public List<float> history = new List<float>();
        }

        private class SavedVisits
        {
            public double income;
            public readonly List<SavedMonument> monuments = new List<SavedMonument>();
        }

        // First line, the income. "T": the history of the city. The others, one monument each:
        // x, y, z, visits this month, last month, in total, popularity and visits month by month.
        public static string SaveVisits()
        {
            StringBuilder text = new StringBuilder();
            text.Append(LastIncome.ToString("R", CultureInfo.InvariantCulture)).Append('\n');
            text.Append("T;").Append(Join(VisitHistory)).Append(';').Append(Join(PresentHistory)).Append('\n');
            foreach (Monument monument in All)
            {
                Vector3 position = monument.place.position;
                text.Append(string.Format(CultureInfo.InvariantCulture, "{0:R};{1:R};{2:R};{3};{4};{5};{6:R};{7}\n", position.x, position.y, position.z,
                    monument.visitsThisMonth, monument.visitsLastMonth, monument.visitsTotal, monument.popularity, Join(monument.history)));
            }
            return text.ToString();
        }

        public static void LoadVisits(string text)
        {
            string[] lines = text.Split('\n');
            loaded = new SavedVisits { income = double.Parse(lines[0], CultureInfo.InvariantCulture) };
            for (int i = 1; i < lines.Length; i++)
            {
                string[] parts = lines[i].Split(';');
                if (parts[0] == "T" && parts.Length == 3)
                {
                    VisitHistory.AddRange(Split(parts[1]));
                    PresentHistory.AddRange(Split(parts[2]));
                }
                else if (parts.Length >= 6)
                {
                    SavedMonument saved = new SavedMonument
                    {
                        position = new Vector3(Number(parts[0]), Number(parts[1]), Number(parts[2])),
                        month = int.Parse(parts[3], CultureInfo.InvariantCulture),
                        last = int.Parse(parts[4], CultureInfo.InvariantCulture),
                        total = int.Parse(parts[5], CultureInfo.InvariantCulture)
                    };
                    if (parts.Length >= 8) // Cities saved with 0.3 do not have it
                    {
                        saved.popularity = Number(parts[6]);
                        saved.history = Split(parts[7]);
                    }
                    loaded.monuments.Add(saved);
                }
            }
        }

        private static float Number(string part)
        {
            return float.Parse(part, CultureInfo.InvariantCulture);
        }

        private static string Join(List<float> values)
        {
            return string.Join(",", values.ConvertAll(value => value.ToString("0", CultureInfo.InvariantCulture)));
        }

        private static List<float> Split(string part)
        {
            return part.Length == 0 ? new List<float>() : new List<float>(System.Array.ConvertAll(part.Split(','), Number));
        }

        public static void GiveVisits()
        {
            if (loaded == null)
            {
                return;
            }
            LastIncome = loaded.income;
            foreach (Monument monument in All)
            {
                SavedMonument saved = loaded.monuments.Find(other => Utils.FastDistance2D(other.position, monument.place.position) < 1f);
                if (saved != null)
                {
                    monument.visitsThisMonth = saved.month;
                    monument.visitsLastMonth = saved.last;
                    monument.visitsTotal = saved.total;
                    monument.popularity = saved.popularity;
                    monument.history.AddRange(saved.history);
                    ShowAppeal(monument);
                }
            }
            loaded = null;
        }
    }
}
