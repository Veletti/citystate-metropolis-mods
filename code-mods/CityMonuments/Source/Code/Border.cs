using System;
using HarmonyLib;
using UnityEngine;

namespace CityMonuments
{
    // Una parcela pegada a un monumento tiene los puntos de ese lado justo en el borde, y para el juego el borde ya está ocupado:
    // se los salta y la parcela sale en diagonal. Aquí las parcelas pueden pisar una franja estrecha del monumento.
    public static class Border
    {
        private const float Slack = 0.1f; // El borde exacto cae a un lado o a otro según los decimales

        // A qué distancia hacia dentro del borde está el punto. Negativa, fuera.
        public static float Depth(Rect footprint, float x, float z)
        {
            return Mathf.Min(Mathf.Min(x - footprint.xMin, footprint.xMax - x), Mathf.Min(z - footprint.yMin, footprint.yMax - z));
        }

        public static bool Allows(Rect footprint, float x, float z, float margin)
        {
            float depth = Depth(footprint, x, z);
            return margin > 0f && depth > -Slack && depth < margin - Slack;
        }

        // El juego dice que el punto está ocupado. ¿Es solo por el borde de un monumento?
        public static bool Free(Raycaster caster, Vector3 point, out Vector3 ground)
        {
            ground = point;
            float margin = CityMonumentsMod.Options.border;
            if (margin <= 0f || !OnBorder(point, margin))
            {
                return false;
            }
            Vector3 from = point + Vector3.up * caster.lotPlacementRayHeight;
            int others = caster.terrainOnly.value | caster.roadsOnly.value | caster.buildingsOnly.value | caster.sidewalksOnly.value | 0x10;
            if (!Physics.Raycast(from, Vector3.down, out RaycastHit first, caster.lotPlacementRayDistance, others | caster.propsOnly.value, QueryTriggerInteraction.Ignore)
                || Monuments.Of(first.collider.gameObject) == null)
            {
                return false; // Lo que estorba es otra cosa: una calle, un edificio u otro objeto
            }
            if (!Physics.Raycast(from, Vector3.down, out RaycastHit hit, caster.lotPlacementRayDistance, others, QueryTriggerInteraction.Ignore)
                || hit.collider.gameObject.layer != 3 || TerrainMaskMap._.UnderWater(hit.point) || Parks._.InBorder(hit.point))
            {
                return false;
            }
            ground = hit.point;
            return true;
        }

        private static bool OnBorder(Vector3 point, float margin)
        {
            foreach (Monument monument in Monuments.All)
            {
                if (monument.go == null)
                {
                    continue;
                }
                Vector3 local = monument.go.transform.InverseTransformPoint(point);
                if (Allows(monument.ground.footprint, local.x, local.z, margin))
                {
                    return true;
                }
            }
            return false;
        }
    }

    [HarmonyPatch(typeof(Raycaster), nameof(Raycaster.PositionIsFree))]
    internal static class BorderPatch
    {
        private static void Postfix(Raycaster __instance, Vector3 worldPosition, ref bool __result)
        {
            try
            {
                __result = __result || Border.Free(__instance, worldPosition, out _);
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }

    [HarmonyPatch(typeof(Raycaster), nameof(Raycaster.PositionIsFreeHeight))]
    internal static class BorderHeightPatch
    {
        private static void Postfix(Raycaster __instance, Vector3 worldPosition, ref Vector3 terrainHit, ref bool __result)
        {
            try
            {
                if (!__result && Border.Free(__instance, worldPosition, out Vector3 ground))
                {
                    terrainHit = ground;
                    __result = true;
                }
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
        }
    }
}
