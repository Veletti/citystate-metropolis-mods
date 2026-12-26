using System;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;
using UnityEngine;

namespace TwoEntrances
{
    // El juego guarda en cada parcela un solo acceso a la calle, y lo usan coches y peatones. Mientras el juego calcula algo
    // de un PEATÓN, aquí se le presta el acceso de su puerta; al terminar se devuelve el original, pase lo que pase.
    // Los coches nunca ven el cambio.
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

            // Devuelve la cadena de préstamos, para deshacerlos todos de una vez.
            public static Loan Make(LotData data, Loan previous)
            {
                if (data == null || lent.Contains(data))
                {
                    return previous; // Ya prestado por una llamada de fuera: lo devolverá ella.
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

        // Las dos puntas del viaje de un peatón.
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

        // La calle por la que esta parcela recibe a quien va en "commute".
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

    // ---------- Rutas a pie ----------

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

    // Paseos: parques, perro, correr...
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

    // Comprueba si una ruta de paseo guardada sigue empezando en la calle de la casa.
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

    // Antes de cada viaje el juego mira si la ruta empieza y acaba en la calle de la parcela, y si no, la rehace.
    // Para los peatones hay que comparar con la calle de su puerta.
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
            // Justo antes el juego llama a AwayLot(in agente, in hogar): de ahí se toma el agente.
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

    // ---------- Entrar y salir a pie ----------

    // Estos métodos orientan al peatón con moveZ, la dirección de la calle al edificio.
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
                // Como el juego: no salen todos exactamente por el mismo punto.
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

        // La puerta que se abre, de los estilos que la traen, si está en el tramo elegido.
        internal static bool ModelDoor(LotUnit lot, Door door, out Vector3 point)
        {
            return SGBuildingExtras.TryGetDoor(lot, out point) && Utils.Distance2D(point, door.position) < 3f;
        }
    }

    // Si salen por otro lado, la puerta del modelo no se abre sola.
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

    // ---------- Rampa del parking ----------

    // El juego pone la rampa en la columna que antes toca edificio, y deja para el final las que no dan a la calle.
    // Mientras elige, se le dice que solo la columna del jugador da a la calle.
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

    // Aplicar un rediseño no avisa a los mods, como sí hace una construcción.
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
