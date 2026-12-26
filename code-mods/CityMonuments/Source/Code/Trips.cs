using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace CityMonuments
{
    // Who leaves home to see a monument and how they get there.
    // The game only sends people to benches if they walk to work, and always to the closest place. Nobody with a car went.
    // Here every household that goes out can go to any monument within reach, more likely the bigger and closer it is.
    // People with a car leave it: they go out on foot and get the car back when they return home.
    public static class Trips
    {
        private class Route
        {
            public Vector2Int[] there; // null: cannot be reached on foot
            public Vector2Int[] back;
            public int links;
            public int network;
            public int tick;
        }

        private delegate void WalkToPlace(Activities activities, LotUnit home, Activities.Place place, out Vector2Int[] there, out Vector2Int[] back);

        private delegate void SetOut(Activities activities, ref TrafficAgent ta, Activity activity, ActivityRoutes routes);

        private const float ShortestReach = 400f; // A statue; the biggest one reaches the distance set in the options
        private const float MostLeaving = 0.5f;   // However many monuments there are, half of them get on with their lives
        private const int RouteTicks = 36000;     // Ten game minutes
        private const int MostRoutes = 20000;

        private static readonly WalkToPlace walkToPlace = AccessTools.MethodDelegate<WalkToPlace>(AccessTools.Method(typeof(Activities), "WalkToPlace"));
        private static readonly SetOut setOut = AccessTools.MethodDelegate<SetOut>(AccessTools.Method(typeof(Activities), "SetOut"));

        private static readonly Dictionary<(int home, Monument monument), Route> routes = new Dictionary<(int, Monument), Route>();
        private static readonly HashSet<int> onFoot = new HashSet<int>(); // The ones who left the car at home
        private static readonly List<byte> walkers = new List<byte>();
        private static readonly List<(Monument monument, float pull)> options = new List<(Monument, float)>();
        private static bool changing;

        public static void Clear()
        {
            routes.Clear();
            onFoot.Clear();
            walkers.Clear();
        }

        public static float Reach(Monument monument)
        {
            return Mathf.Lerp(ShortestReach, Mathf.Max(ShortestReach, CityMonumentsMod.Options.distance), monument.size);
        }

        // What share of the households leaving a home at this distance go to see it.
        public static float Pull(float size, float distance, float reach)
        {
            return distance >= reach ? 0f : CityMonumentsMod.Options.pull / 100f * size * (1f - distance / reach);
        }

        // true: this household is going out to see a monument and everything is ready.
        public static bool Depart(ref TrafficAgent ta)
        {
            if (Monuments.All.Count == 0 || ta.householdType != 0 || ta.commute > 1)
            {
                return false;
            }
            Ages age = TrafficManager._.agentTypes[ta.agentTypeIndex].age;
            if (age == Ages.Child || age == Ages.Teen)
            {
                return false; // They go to school
            }
            LotUnit home = LotManager._.GetLot(ta.homeLotIndex);
            if (home == null || !LotManager._.TryGetAgentHousehold(ta, out LotHousehold household))
            {
                return false;
            }
            Activities._.Network();
            options.Clear();
            float total = 0f;
            foreach (Monument monument in Monuments.All)
            {
                float pull = Pull(monument.size, Utils.Distance2D(monument.place.position, home.data.center), Reach(monument));
                if (pull <= 0f)
                {
                    continue; // Far from this home: with hundreds of statues, the rest is expensive
                }
                Monuments.Refresh(monument);
                // "visitors" includes the ones on the way there and back: if only the capacity were allowed, it would almost never fill up.
                if (monument.place.visitors < monument.place.capacity * 2 && monument.Present < monument.place.capacity)
                {
                    options.Add((monument, pull));
                    total += pull;
                }
            }
            if (total <= 0f || Random.value >= Mathf.Min(total, MostLeaving))
            {
                return false;
            }
            float chosen = Random.value * total;
            Monument target = options[options.Count - 1].monument;
            foreach ((Monument monument, float pull) in options)
            {
                chosen -= pull;
                if (chosen < 0f)
                {
                    target = monument;
                    break;
                }
            }
            int place = Activities._.places.IndexOf(target.place);
            Route route = place < 0 ? null : Find(home, target);
            if (route?.there == null || route.there.Length < 1 || route.back == null)
            {
                return false;
            }
            if (ta.commute == 0 && !LeaveCar(ref ta, home, household))
            {
                return false;
            }
            ta.tripChosen = true;
            setOut(Activities._, ref ta, Activity.Bench, new ActivityRoutes { target = place, there = route.there, back = route.back });
            return true;
        }

        private static Route Find(LotUnit home, Monument monument)
        {
            (int, Monument) key = (home.data.lotIndex, monument);
            int tick = TrafficManager.gameTick;
            if (routes.TryGetValue(key, out Route route) && route.links == TrafficNetwork.linksVersion && route.network == Activities._.NetworkVersion
                && tick >= route.tick && tick - route.tick < RouteTicks)
            {
                return route;
            }
            if (routes.Count > MostRoutes)
            {
                routes.Clear();
            }
            route = new Route { links = TrafficNetwork.linksVersion, network = Activities._.NetworkVersion, tick = tick };
            walkToPlace(Activities._, home, monument.place, out route.there, out route.back);
            routes[key] = route;
            return route;
        }

        // Swaps the car parked at home for a person. The saved household is not touched: it still has a car.
        private static bool LeaveCar(ref TrafficAgent ta, LotUnit home, LotHousehold household)
        {
            if (walkers.Count == 0)
            {
                TrafficAgentType[] types = TrafficManager._.agentTypes;
                for (int i = 0; i < types.Length && i <= byte.MaxValue; i++)
                {
                    if (types[i].hasLegs && (types[i].age & (Ages.Adult | Ages.Senior)) != 0)
                    {
                        walkers.Add((byte)i);
                    }
                }
                if (walkers.Count == 0)
                {
                    return false;
                }
            }
            LotHousehold walker = household;
            walker.commute = 1;
            walker.agentType = walkers[(household.homeHouseholdIndex * 31 + household.homeLotIndex * 17) % walkers.Count]; // Always the same person
            walker.goingToWork = true;
            ta.FreeParkingSlot(ref ta, home);
            int wait = ta.waitUntilTick;
            Replace(ref ta, walker);
            ta.waitUntilTick = wait; // A new person would wait at home for several minutes: this one leaves now
            onFoot.Add(ta.allAgentsIndex);
            return true;
        }

        // Someone has just got home. If they had left the car, they become who they were again.
        public static void Home(ref TrafficAgent ta)
        {
            if (changing || onFoot.Count == 0 || !ta.goingToWork || ta.activity != Activity.None || !onFoot.Remove(ta.allAgentsIndex))
            {
                return;
            }
            if (ta.commute == 1 && LotManager._.TryGetAgentHousehold(ta, out LotHousehold household) && household.commute == 0)
            {
                household.goingToWork = true;
                Replace(ref ta, household);
            }
        }

        private static void Replace(ref TrafficAgent ta, LotHousehold household)
        {
            int refresh = ta.refreshTick;
            changing = true;
            try
            {
                ta = new TrafficAgent(household, loadData: false) { refreshTick = refresh };
            }
            finally
            {
                changing = false;
            }
            VPIGAgentManager._.ClearAgentHistory(ta.allAgentsIndex); // So that it is not drawn halfway between car and person
        }
    }
}
