using System;
using HarmonyLib;
using UnityEngine;

namespace RoofCorners
{
    // Chooses the roof block from the diagonal cells, in this mod's tiled houses.
    // Saves nothing in the city and does not change the lot's data: it only decides what is drawn and with which rotation.
    public class RoofCornersMod : SGCodeMod
    {
        private static RoofCornersMod instance;

        private static bool warned;

        public override void OnLoad()
        {
            instance = this;
            try
            {
                Harmony.PatchAll(typeof(RoofCornersMod).Assembly);
            }
            catch (Exception exception)
            {
                // All or nothing: with half a patch, the inner blocks would come out unrotated.
                Harmony.UnpatchAll(Harmony.Id);
                LogError("El juego ha cambiado y el mod queda sin efecto. " + exception);
            }
        }

        // A single warning per session, so Player.log is not flooded.
        internal static void WarnOnce(Exception exception)
        {
            if (warned)
            {
                return;
            }
            warned = true;
            instance?.LogWarning("No se pudo elegir un tejado; se deja el del juego. No se repetirá este aviso. " + exception);
        }
    }

    internal static class Corners
    {
        private const string StylePrefix = "784b383e179e4bbaa6feb3e8b14f8f6f/";

        private static readonly string[] Styles = { "CottageCream", "CottageBrick", "VillaWhite", "VillaStone" };

        // House already designed, in one of the four tiled styles.
        internal static bool Applies(LotUnit lot)
        {
            if (lot is null)
            {
                return false;
            }
            LotData data = lot.data;
            // blockData is null in the dummy lot of the creator's preview: nothing is touched there.
            if (data == null || data.blockData == null || data.grid == null || data.set == null || data.set.Length == 0 || !lot.isHouse)
            {
                return false;
            }
            BuildingSets family = Assets._ is null ? null : Assets._.GetBuildingSets(lot);
            if (family is null || family.lod0Sets == null || data.set[0] >= family.lod0Sets.Length)
            {
                return false;
            }
            Set style = family.lod0Sets[data.set[0]];
            string id = style is null ? null : style.contentID;
            if (id == null || !id.StartsWith(StylePrefix, StringComparison.Ordinal))
            {
                return false;
            }
            foreach (string name in Styles)
            {
                if (id.Length == StylePrefix.Length + name.Length && id.EndsWith(name, StringComparison.Ordinal))
                {
                    return true;
                }
            }
            return false;
        }

        // Same test as LotBuilding.UpdateAllTileShapes for floor 0. Outside the lot there is no cell.
        private static bool Empty(LotUnit lot, int x, int z, int corner, int rotation)
        {
            CornerRule.Diagonal(corner, rotation, out int di, out int dj);
            LotTile tile = lot.GetTileAt(x + di, z + dj);
            return !tile.exists || tile.type != 0;
        }

        // Sub-set and added turn. False if the block stays as the game chose it.
        internal static bool Choose(LotUnit lot, BlockData block, byte chosen, out byte subSet, out int turn)
        {
            subSet = chosen;
            turn = 0;
            if (!CornerRule.Handles(block.shape) || chosen > 3 || !Applies(lot))
            {
                return false;
            }
            LotTile tile = lot.GetTileAt(block.x, block.z);
            if (!tile.exists || tile.type != 0 || tile.buildingEntrance)
            {
                return false;
            }
            int rotation = block.rotationY;
            switch (block.shape)
            {
                case CornerRule.ShapeL:
                    subSet = CornerRule.SubSetL(chosen, Empty(lot, block.x, block.z, CornerRule.NE, rotation));
                    return true;
                case CornerRule.ShapeI:
                    subSet = CornerRule.SubSetI(Empty(lot, block.x, block.z, CornerRule.SE, rotation),
                        Empty(lot, block.x, block.z, CornerRule.NE, rotation));
                    return true;
                default:
                    int empty = 0;
                    for (int corner = 0; corner < 4; corner++)
                    {
                        if (Empty(lot, block.x, block.z, corner, rotation))
                        {
                            empty |= 1 << corner;
                        }
                    }
                    subSet = CornerRule.SubSetO(empty, out turn);
                    return true;
            }
        }

        // Added rotation, in degrees, of the inner block of that cell. 0 if it does not need rotating.
        internal static float Yaw(LotUnit lot, BlockData block)
        {
            return block.shape == CornerRule.ShapeO && Choose(lot, block, 0, out _, out int turn) ? 90f * turn : 0f;
        }
    }

    // Which block: used by the final drawing (near and far), the construction stage and the accessories.
    [HarmonyPatch(typeof(LotBuilding), nameof(LotBuilding.GetSubSet), new Type[] { typeof(LotUnit), typeof(int), typeof(BlockData) })]
    internal static class SubSetPatch
    {
        private static void Postfix(LotUnit lu, BlockData bd, ref byte __result)
        {
            try
            {
                if (Corners.Choose(lu, bd, __result, out byte subSet, out _))
                {
                    __result = subSet;
                }
            }
            catch (Exception exception)
            {
                RoofCornersMod.WarnOnce(exception);
            }
        }
    }

    // Rotation of the O in the final drawing. Changes the matrix of the record sent to the graphics card, not BlockData.
    // Runs before the postfixes of other mods (Day/Night), so that they already read the right matrix.
    [HarmonyPatch(typeof(VPIGBuildingRecordBuilder), nameof(VPIGBuildingRecordBuilder.Build))]
    [HarmonyPriority(Priority.First)]
    internal static class DrawPatch
    {
        private static void Postfix(LotUnit lu, VPIGLotRecord __result)
        {
            try
            {
                if (__result == null || !Corners.Applies(lu))
                {
                    return;
                }
                LotBuilding building = LotManager.building ?? new LotBuilding();
                float height = Assets.GetBlockHeight(lu.estate, lu.data.floorsReal, lu.rci);
                foreach (BlockData block in lu.data.blockData)
                {
                    float yaw = Corners.Yaw(lu, block);
                    if (yaw != 0f)
                    {
                        Turn(__result, building.TileToBlockPosition(lu, block, height), yaw);
                    }
                }
            }
            catch (Exception exception)
            {
                RoofCornersMod.WarnOnce(exception);
            }
        }

        // The block is recognized by its exact position. The foundations sit 1 cm lower and need no rotation.
        private static void Turn(VPIGLotRecord record, Vector3 position, float yaw)
        {
            Matrix4x4 turn = Matrix4x4.Rotate(Quaternion.Euler(0f, yaw, 0f));
            foreach (VPIGBlockRecord block in record.blocks)
            {
                Vector3 origin = block.objectToWorld.GetColumn(3);
                if ((origin - position).sqrMagnitude < 1e-6f)
                {
                    block.objectToWorld *= turn;
                }
            }
        }
    }

    // Rotation of the O during construction: rotates the temporary object before the game reads its matrix.
    [HarmonyPatch(typeof(ConstructionBlock), nameof(ConstructionBlock.StartBuild))]
    internal static class ConstructionPatch
    {
        private static void Prefix(ConstructionBlock __instance, LotUnit owner, Shape shape)
        {
            try
            {
                if ((byte)shape != CornerRule.ShapeO || !Corners.Applies(owner))
                {
                    return;
                }
                Vector3 position = __instance.transform.position;
                foreach (BlockData block in owner.data.blockData)
                {
                    Vector3 cell = owner.data.grid[block.x, block.z].position;
                    if (block.shape == CornerRule.ShapeO && Mathf.Abs(cell.x - position.x) < 0.01f && Mathf.Abs(cell.z - position.z) < 0.01f)
                    {
                        float yaw = Corners.Yaw(owner, block);
                        if (yaw != 0f)
                        {
                            __instance.transform.Rotate(0f, yaw, 0f);
                        }
                        return;
                    }
                }
            }
            catch (Exception exception)
            {
                RoofCornersMod.WarnOnce(exception);
            }
        }
    }
}
