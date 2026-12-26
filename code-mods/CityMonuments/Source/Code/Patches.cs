using System;
using HarmonyLib;
using TMPro;
using Unity.Mathematics;
using UnityEngine;

namespace CityMonuments
{
    // Each change only acts on a monument; for everything else the game stays the same.

    [HarmonyPatch(typeof(DataManager), nameof(DataManager.RegisterProp))]
    internal static class PlacedPatch
    {
        private static void Postfix(PropData data, GameObject go)
        {
            try
            {
                Monuments.Add(data, go);
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    [HarmonyPatch(typeof(DataManager), nameof(DataManager.UnregisterProp))]
    internal static class RemovedPatch
    {
        private static void Prefix(GameObject go)
        {
            try
            {
                Monuments.Remove(go);
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    // The game writes down an object's appeal right after registering it.
    [HarmonyPatch(typeof(LotManager), nameof(LotManager.AddPropAreaData))]
    internal static class AppealStartPatch
    {
        private static void Postfix(GameObject go)
        {
            Monuments.ShowAppeal(go);
        }
    }

    [HarmonyPatch(typeof(LotManager), nameof(LotManager.SetPropQuality))]
    internal static class AppealPatch
    {
        private static void Prefix(GameObject go, ref float quality)
        {
            quality = Monuments.Quality(go, quality);
        }
    }

    [HarmonyPatch(typeof(Activities), "Destination")]
    internal static class DestinationPatch
    {
        private static void Prefix(Activity activity)
        {
            if (activity == Activity.Bench)
            {
                Monuments.HideFromBenches();
            }
        }
    }

    // A household is about to leave home: first, whether they feel like seeing a monument; if not, the game decides.
    [HarmonyPatch(typeof(Activities), nameof(Activities.Depart))]
    internal static class DepartPatch
    {
        private static bool Prefix(ref TrafficAgent ta, ref bool __result)
        {
            try
            {
                if (Trips.Depart(ref ta))
                {
                    __result = true;
                    return false;
                }
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
            return true;
        }
    }

    [HarmonyPatch(typeof(TrafficAgent), nameof(TrafficAgent.StopParkingAnimation))]
    internal static class HomePatch
    {
        private static void Postfix(ref TrafficAgent ta)
        {
            try
            {
                Trips.Home(ref ta);
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    // Monuments have no volume for the mouse, only a base. If the click hits one, its card is shown
    // and the game acts as if the mouse were over a window: that way it does not also open the card of the building behind.
    [HarmonyPatch(typeof(MainInterface), "Update")]
    internal static class ClickPatch
    {
        private static void Prefix(out bool __state)
        {
            __state = false;
            try
            {
                if (Monuments.All.Count == 0 || Raycaster.overUI || Raycaster.targetAgent >= 0 || !SGInput._.GetActionDown(PlayerInputAction.PrimaryAction)
                    || !ToolManager._.AllToolsDisabled())
                {
                    return;
                }
                if (!(Picker.Under(Raycaster.ray, Raycaster.pointerDistance) is Monument monument))
                {
                    if (Raycaster.targetLot != null)
                    {
                        MonumentCard.Close(); // The building's card is shown
                    }
                }
                else
                {
                    MonumentCard.Open(monument);
                    Raycaster.overUI = true;
                    __state = true;
                }
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }

        private static void Finalizer(bool __state)
        {
            if (__state)
            {
                Raycaster.overUI = false;
            }
        }
    }

    [HarmonyPatch(typeof(Activities), "BuildNetwork")]
    internal static class NetworkPatch
    {
        private static void Postfix()
        {
            try
            {
                Monuments.Connect();
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    // The game looks for the street from the object's center, 40 m at most. For a big monument it is searched from its edge.
    [HarmonyPatch(typeof(Activities), "Gate")]
    internal static class GatePatch
    {
        private static bool Prefix(Vector3 home, Activities.Place place, ref Vector3 gate, ref bool __result)
        {
            try
            {
                Monument monument = Monuments.Of(place);
                if (monument == null || place.node >= 0)
                {
                    return true;
                }
                __result = Monuments.Gate(monument, home, out gate);
                return false;
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
                return true;
            }
        }
    }

    [HarmonyPatch(typeof(Activities), nameof(Activities.ClaimSeat))]
    internal static class ClaimPatch
    {
        private static bool Prefix(ref TrafficAgent ta, ref bool __result)
        {
            try
            {
                Monument monument = Monuments.Of(in ta);
                if (monument == null)
                {
                    return true;
                }
                __result = Monuments.Claim(monument, ref ta);
                return false;
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
                return true;
            }
        }
    }

    // At a bench they come from the front and sit down backwards; here they stay where they arrived.
    [HarmonyPatch(typeof(TrafficAgent), "StandPoint")]
    internal static class StandPatch
    {
        private static void Postfix(in TrafficAgent ta, ref float3 __result, ref Quaternion turn)
        {
            try
            {
                Monument monument = Monuments.Of(in ta);
                if (monument != null && ta.slotIndex >= 0)
                {
                    Vector3 seat = monument.place.seats[ta.slotIndex];
                    __result = seat;
                    // The game reaches a bench sideways and leaves it forwards: here that would mean walking through the monument.
                    // On arrival, "sideways" is the straight line; when leaving, forwards is towards the exit.
                    Vector3 way = seat - (Vector3)ta.lanePosition;
                    way.y = 0f;
                    bool arriving = way.sqrMagnitude > 0.1f;
                    Vector3 forward = arriving ? Vector3.Cross(way, Vector3.up) : Monuments.Exit(monument, in ta) - seat;
                    forward.y = 0f;
                    if (forward.sqrMagnitude > 0.01f)
                    {
                        turn = Quaternion.LookRotation(forward, Vector3.up);
                    }
                }
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    // From the sidewalk to their spot, in a straight line: that is what has been checked to be free.
    [HarmonyPatch(typeof(TrafficAgent), "WalkToSeat")]
    internal static class ApproachPatch
    {
        private static void Prefix(ref TrafficAgent ta)
        {
            try
            {
                Monument monument = Monuments.Of(in ta);
                if (monument != null && ta.slotIndex >= 0)
                {
                    Vector3 way = monument.place.seats[ta.slotIndex] - (Vector3)ta.lanePosition;
                    way.y = 0f;
                    if (way.sqrMagnitude > 0.1f)
                    {
                        ta.rotation = Quaternion.LookRotation(way, Vector3.up);
                    }
                }
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    // Standing, not sitting. And this is where the visit counts.
    [HarmonyPatch(typeof(TrafficAgent), "Sit")]
    internal static class LookPatch
    {
        private static void Postfix(ref TrafficAgent ta, bool startStay)
        {
            try
            {
                Monument monument = ta.state == AgentState.Parked ? Monuments.Of(in ta) : null;
                if (monument != null)
                {
                    ta.clips = 0;
                    int until = TrafficManager.gameTick + Monuments.StayTicks(monument); // The game sets the time of a bench: 3 to 7 minutes
                    ta.waitUntilTick = startStay ? until : Math.Min(ta.waitUntilTick, until);
                    if (startStay)
                    {
                        Monuments.Visited(monument);
                    }
                }
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    // The resident's card says what they are going to see, instead of "resting".
    [HarmonyPatch(typeof(CensusAgent), "ShowAgentData")]
    internal static class CensusPatch
    {
        private static void Postfix(TrafficAgent _ta, TextMeshProUGUI ___activity)
        {
            try
            {
                Monument monument = Monuments.Of(in _ta);
                if (monument == null)
                {
                    return;
                }
                bool there = _ta.state == AgentState.Parked || (_ta.state == AgentState.Local && _ta.pathIndex > 0);
                if (there ? !_ta.goingToWork : _ta.goingToWork)
                {
                    ___activity.text = Loc._.Text(there ? "citymonuments.at" : "citymonuments.going").Replace("{0}", monument.Name);
                }
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }
}
