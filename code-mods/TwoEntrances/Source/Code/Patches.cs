using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using UnityEngine;

namespace TwoEntrances
{
    // The game stores a single street access for each lot, used by both cars and pedestrians. While the game computes something
    // for a PEDESTRIAN, it is lent the access of their door here; at the end the original is given back, whatever happens.
    // Cars never see the change.
    internal static class OnFoot
    {
        private const byte Walker = 1;

        internal class Loan
        {
            private readonly LotData data;

            private readonly int road;

            private readonly float percent;

            private readonly (byte, byte) entranceX;

            private readonly Vector3 moveZ;

            private readonly Loan previous;

            private static readonly HashSet<LotData> lent = new HashSet<LotData>();

            private Loan(LotData data, Door door, Loan previous)
            {
                this.data = data;
                this.previous = previous;
                road = data.accessAllRoadsIndex;
                percent = data.accessSplinePercent;
                entranceX = data.entranceX;
                moveZ = data.moveZ;
                data.accessAllRoadsIndex = door.road;
                data.accessSplinePercent = door.percent;
                data.entranceX = ((byte)door.x, (byte)door.z);
                data.moveZ = door.inward;
                lent.Add(data);
            }

            // Returns the chain of loans, to undo them all at once.
            public static Loan Make(LotData data, Loan previous)
            {
                if (data == null || lent.Contains(data))
                {
                    return previous; // Already lent by an outer call: that one will give it back.
                }
                Door door = Entrances.GetDoor(data);
                return door == null ? previous : new Loan(data, door, previous);
            }

            public void Return()
            {
                data.accessAllRoadsIndex = road;
                data.accessSplinePercent = percent;
                data.entranceX = entranceX;
                data.moveZ = moveZ;
                lent.Remove(data);
                previous?.Return();
            }
        }

        public static Loan Lend(LotData a, LotData b)
        {
            Loan loan = null;
            try
            {
                loan = Loan.Make(a, null);
                loan = Loan.Make(b, loan);
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
            return loan;
        }

        public static Loan Lend(LotUnit a, LotUnit b)
        {
            return Lend(a != null ? a.data : null, b != null ? b.data : null);
        }

        // Both ends of a pedestrian's trip.
        public static Loan Lend(in TrafficAgent agent)
        {
            if (Entrances.Count == 0 || agent.commute != Walker || !LotManager._.TryGetAgentHousehold(agent, out LotHousehold household))
            {
                return null;
            }
            return Lend(LotManager._.GetLot(agent.homeLotIndex), LotManager._.GetLot(Activities.AwayLot(in agent, in household)));
        }

        public static bool IsWalk(Vector2Int[] path)
        {
            return path != null && path.Length > 0 && RoadManager.TrafficNode(path[0]).commute == Walker;
        }

        // The street by which this lot receives whoever travels by "commute".
        public static int AccessRoad(LotData data, byte commute)
        {
            if (commute == Walker && Entrances.Count > 0)
            {
                try
                {
                    Door door = Entrances.GetDoor(data);
                    if (door != null)
                    {
                        return door.road;
                    }
                }
                catch (Exception exception)
                {
                    TwoEntrancesMod.Report(exception);
                }
            }
            return data.accessAllRoadsIndex;
        }
    }

    // ---------- Walking routes ----------

    [HarmonyPatch(typeof(TrafficNetwork), nameof(TrafficNetwork.PathfindLots))]
    internal static class PathfindLotsPatch
    {
        private static void Prefix(LotData fromLot, LotData toLot, byte commute, out OnFoot.Loan __state)
        {
            __state = commute == 1 && Entrances.Count > 0 ? OnFoot.Lend(fromLot, toLot) : null;
        }

        private static void Finalizer(OnFoot.Loan __state)
        {
            __state?.Return();
        }
    }

    [HarmonyPatch(typeof(TrafficNetwork), nameof(TrafficNetwork.PathfindByBus))]
    internal static class PathfindByBusPatch
    {
        private static void Prefix(LotHousehold lh, out OnFoot.Loan __state)
        {
            __state = Entrances.Count > 0 ? OnFoot.Lend(LotManager._.GetLot(lh.homeLotIndex), LotManager._.GetLot(lh.workLotIndex)) : null;
        }

        private static void Finalizer(OnFoot.Loan __state)
        {
            __state?.Return();
        }
    }

    // Outings: parks, dog walking, running...
    [HarmonyPatch(typeof(Activities), "WalkToPlace")]
    internal static class WalkToPlacePatch
    {
        private static void Prefix(LotUnit home, out OnFoot.Loan __state)
        {
            __state = Entrances.Count > 0 ? OnFoot.Lend(home, null) : null;
        }

        private static void Finalizer(OnFoot.Loan __state)
        {
            __state?.Return();
        }
    }

    // Checks whether a saved walk still starts on the home's street.
    [HarmonyPatch(typeof(Activities), "StillThere")]
    internal static class StillTherePatch
    {
        private static void Prefix(LotUnit home, Activity activity, ActivityRoutes routes, out OnFoot.Loan __state)
        {
            __state = null;
            if (Entrances.Count > 0 && OnFoot.IsWalk(routes.there))
            {
                __state = OnFoot.Lend(home, Activities.IsPlace(activity) ? null : LotManager._.GetLot(routes.target));
            }
        }

        private static void Finalizer(OnFoot.Loan __state)
        {
            __state?.Return();
        }
    }

    [HarmonyPatch(typeof(TrafficManager), nameof(TrafficManager.GetPathTravelTime))]
    internal static class GetPathTravelTimePatch
    {
        private static void Prefix(int pathIndex, LotUnit lotA, LotUnit lotB, out OnFoot.Loan __state)
        {
            __state = null;
            if (Entrances.Count > 0 && (lotA != null || lotB != null) && OnFoot.IsWalk(TrafficManager.allPaths[pathIndex]))
            {
                __state = OnFoot.Lend(lotA, lotB);
            }
        }

        private static void Finalizer(OnFoot.Loan __state)
        {
            __state?.Return();
        }
    }

    // Before each trip the game checks whether the route starts and ends on the lot's street, and rebuilds it if not.
    // For pedestrians it has to be compared with the street of their door.
    [HarmonyPatch(typeof(TrafficManager), "Update")]
    internal static class RouteCheckPatch
    {
        private static readonly FieldInfo Access = AccessTools.Field(typeof(LotData), nameof(LotData.accessAllRoadsIndex));

        private static readonly FieldInfo Commute = AccessTools.Field(typeof(TrafficAgent), nameof(TrafficAgent.commute));

        private static readonly MethodInfo AccessRoad = AccessTools.Method(typeof(OnFoot), nameof(OnFoot.AccessRoad));

        private static readonly MethodInfo AwayLot = AccessTools.Method(typeof(Activities), nameof(Activities.AwayLot));

        private static IEnumerable<CodeInstruction> Transpiler(IEnumerable<CodeInstruction> instructions)
        {
            List<CodeInstruction> code = new List<CodeInstruction>(instructions);
            // Just before, the game calls AwayLot(in agent, in household): the agent is taken from there.
            int call = code.FindIndex(i => i.Calls(AwayLot));
            if (call < 2 || (code[call - 2].opcode != OpCodes.Ldloca && code[call - 2].opcode != OpCodes.Ldloca_S))
            {
                throw new InvalidOperationException("Route check: the agent was not found");
            }
            CodeInstruction agent = code[call - 2];
            int changed = 0;
            for (int i = 0; i < code.Count; i++)
            {
                if (code[i].LoadsField(Access))
                {
                    CodeInstruction loadAgent = new CodeInstruction(agent.opcode, agent.operand);
                    loadAgent.labels.AddRange(code[i].labels);
                    loadAgent.blocks.AddRange(code[i].blocks);
                    code[i] = loadAgent;
                    code.Insert(i + 1, new CodeInstruction(OpCodes.Ldfld, Commute));
                    code.Insert(i + 2, new CodeInstruction(OpCodes.Call, AccessRoad));
                    i += 2;
                    changed++;
                }
            }
            if (changed != 4)
            {
                throw new InvalidOperationException("Route check: expected 4 uses of the lot's road, found " + changed);
            }
            return code;
        }
    }

    // ---------- Going in and out on foot ----------

    // These methods orient the pedestrian with moveZ, the direction from the street to the building.
    [HarmonyPatch]
    internal static class WalkInAndOutPatch
    {
        private static IEnumerable<MethodBase> TargetMethods()
        {
            yield return AccessTools.Method(typeof(TrafficAgent), "ParkAgent");
            yield return AccessTools.Method(typeof(TrafficAgent), "UnparkAgent");
            yield return AccessTools.Method(typeof(TrafficAgent), "ContinueParking");
        }

        private static void Prefix(ref TrafficAgent ta, out OnFoot.Loan __state)
        {
            __state = OnFoot.Lend(in ta);
        }

        private static void Finalizer(OnFoot.Loan __state)
        {
            __state?.Return();
        }
    }

    [HarmonyPatch(typeof(LotParking), nameof(LotParking.WalkerDoor))]
    internal static class WalkerDoorPatch
    {
        private static bool Prefix(LotUnit lu, float random, ref Vector3 edge, ref Vector3 __result)
        {
            if (Entrances.Count == 0)
            {
                return true;
            }
            try
            {
                Door door = Entrances.GetDoor(lu);
                if (door == null)
                {
                    return true;
                }
                Vector3 inward = door.inward.normalized;
                Vector3 along = Vector3.Cross(Vector3.up, inward);
                // Like the game: they do not all leave by exactly the same point.
                Vector3 position = door.position + along * (Mathf.Repeat(random * 7.31f, 1f) - 0.5f);
                if (ModelDoor(lu, door, out Vector3 point))
                {
                    position = point;
                }
                edge = position - inward * Vector3.Dot(position - door.edge, inward);
                position.y = lu.SurfaceHeight(position);
                edge.y = lu.SurfaceHeight(edge);
                __result = position;
                return false;
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
                return true;
            }
        }

        // The door that opens, in styles that have one, if it is on the chosen stretch.
        internal static bool ModelDoor(LotUnit lot, Door door, out Vector3 point)
        {
            return SGBuildingExtras.TryGetDoor(lot, out point) && Utils.Distance2D(point, door.position) < 3f;
        }
    }

    // If they leave by another side, the model's door does not open by itself.
    [HarmonyPatch(typeof(SGBuildingExtras), nameof(SGBuildingExtras.Door))]
    internal static class ModelDoorPatch
    {
        private static bool Prefix(LotUnit lu, bool open)
        {
            if (!open || Entrances.Count == 0)
            {
                return true;
            }
            try
            {
                Door door = Entrances.GetDoor(lu);
                return door == null || WalkerDoorPatch.ModelDoor(lu, door, out _);
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
                return true;
            }
        }
    }

    // ---------- Parking ramp ----------

    // The game puts the ramp in the column that reaches the building first, and leaves the ones not facing the street for last.
    // While it chooses, it is told that only the player's column faces the street.
    [HarmonyPatch(typeof(LotParking), nameof(LotParking.DesignUndergroundParking))]
    internal static class RampPatch
    {
        internal static LotUnit lot;

        internal static int column;

        private static void Prefix(LotUnit lu)
        {
            lot = null;
            try
            {
                Entrance entrance = Entrances.Get(lu);
                if (entrance != null && entrance.carX >= 0 && Ramps.Possible(lu, 0).Exists(ramp => ramp.x == entrance.carX))
                {
                    column = entrance.carX;
                    lot = lu;
                }
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }

        private static void Finalizer()
        {
            lot = null;
        }
    }

    [HarmonyPatch(typeof(LotParking), nameof(LotParking.MeetsRoad))]
    internal static class MeetsRoadPatch
    {
        private static void Postfix(LotUnit lu, LotTile lt, ref bool __result)
        {
            if (RampPatch.lot != null && lu == RampPatch.lot && lt.x != RampPatch.column)
            {
                __result = false;
            }
        }
    }

    // Applying a redesign does not notify mods, unlike a construction.
    [HarmonyPatch(typeof(LotUnit), nameof(LotUnit.RedesignBuilding))]
    internal static class RedesignPatch
    {
        private static void Postfix(LotUnit __instance)
        {
            try
            {
                Ramps.Redesigned(__instance);
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }
    }
}
