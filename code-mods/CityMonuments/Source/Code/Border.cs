using System;
using HarmonyLib;
using UnityEngine;

namespace CityMonuments
{
    // A lot next to a monument has the points of that side right on the edge, and for the game the edge is already taken:
    // it skips them and the lot comes out diagonal. Here lots may overlap a narrow strip of the monument.
    public static class Border
    {
        private const float Slack = 0.1f; // The exact edge falls on one side or the other depending on rounding

        // How far inside the edge the point is. Negative: outside.
        public static float Depth(Rect footprint, float x, float z)
        {
            return Mathf.Min(Mathf.Min(x - footprint.xMin, footprint.xMax - x), Mathf.Min(z - footprint.yMin, footprint.yMax - z));
        }

        public static bool Allows(Rect footprint, float x, float z, float margin)
        {
            float depth = Depth(footprint, x, z);
            return margin > 0f && depth > -Slack && depth < margin - Slack;
        }

        // The game says the point is taken. Is it only because of a monument's edge?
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
                return false; // Something else is in the way: a street, a building or another object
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
