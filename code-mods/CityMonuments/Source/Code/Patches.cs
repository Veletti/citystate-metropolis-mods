using System;
using HarmonyLib;
using TMPro;
using Unity.Mathematics;
using UnityEngine;

namespace CityMonuments
{
    // Cada cambio solo actúa si se trata de un monumento; en lo demás el juego sigue igual.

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

    // El juego apunta el atractivo de un objeto justo después de registrarlo.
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

    // Un hogar va a salir de casa: primero se mira si le apetece ver un monumento; si no, decide el juego.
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

    // Los monumentos no tienen volumen para el ratón, solo una base. Si el clic da en uno, se enseña su ficha
    // y el juego hace como si el ratón estuviera sobre una ventana: así no abre además la del edificio de detrás.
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
                        MonumentCard.Close(); // Sale la ficha del edificio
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

    // El juego busca la calle desde el centro del objeto, a 40 m como mucho. En un monumento grande se busca desde su borde.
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

    // En un banco se acercan por delante y se sientan hacia atrás; aquí se quedan donde han llegado.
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
                    // El juego llega a un banco de lado y sale de él de frente: aquí eso sería cruzar el monumento.
                    // Al llegar, "de lado" es la línea recta; al irse, de frente es hacia la salida.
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

    // De la acera a su puesto, en línea recta: es lo que se ha comprobado que está libre.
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

    // De pie y no sentados. Y aquí es donde cuenta la visita.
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
                    int until = TrafficManager.gameTick + Monuments.StayTicks(monument); // El juego pone lo de un banco: de 3 a 7 minutos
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

    // La ficha del vecino dice qué va a ver, en vez de "descansando".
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
