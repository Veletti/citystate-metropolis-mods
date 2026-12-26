using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace TwoEntrances
{
    // In homes and offices, each ground floor block has its own door. When the player chooses where to go in,
    // only that cell keeps the block with a door: the others get one from the floors above, adapted to the street (Windows.cs).
    // The Eixample blocks keep their ground floor and swap the extra doorways for shutters (Shutters.cs).
    // Shops and industry do not change: their doors are storefronts and warehouses. Houses and services already have a single entrance.
    [HarmonyPatch(typeof(LotBuilding), nameof(LotBuilding.GetSubSet))]
    internal static class GroundFloorPatch
    {
        private static bool asking;

        // Before other mods that adjust the corner block (the Eixample blocks).
        [HarmonyPriority(Priority.First)]
        private static void Postfix(LotUnit lu, int floorBLOCK, BlockData bd, ref byte __result)
        {
            if (floorBLOCK != 0 || asking)
            {
                return;
            }
            try
            {
                if (!OneDoor(lu, out Entrance entrance))
                {
                    return;
                }
                bool door = bd.x == entrance.walkX && bd.z == entrance.walkZ;
                Set style = Style(lu);
                if (Shutters.Has(style))
                {
                    __result = door ? (byte)0 : __result; // Row 0 is the one with a doorway; Shutters covers the extra ones
                }
                // With the mod's door, the entrance cell changes too: its usual door may face another facade.
                else if ((!door || Portals.Wanted(lu, entrance)) && !Garage(lu, bd) && Windows.Row(style, __result) is byte row && row > 0)
                {
                    __result = row;
                }
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }

        // The block the game would use without this mod.
        public static byte Original(LotUnit lu, BlockData bd)
        {
            asking = true;
            try
            {
                return (LotManager.building ?? new LotBuilding()).GetSubSet(lu, 0, bd);
            }
            finally
            {
                asking = false;
            }
        }

        // Homes and offices with a chosen pedestrian point, if that cell is still building.
        public static bool OneDoor(LotUnit lu, out Entrance entrance)
        {
            entrance = null;
            if (Entrances.Count == 0 || lu.isHouse || (lu.rci != RCI.R && lu.rci != RCI.O))
            {
                return false;
            }
            entrance = Entrances.Get(lu);
            if (entrance == null || entrance.walkSide < 0)
            {
                return false;
            }
            LotTile tile = lu.GetTileAt(entrance.walkX, entrance.walkZ);
            return tile.exists && tile.type == (byte)TileType.Building;
        }

        // The garage door is drawn in front of the usual ground floor, on the first stretch of building in its column.
        private static bool Garage(LotUnit lu, BlockData bd)
        {
            if (bd.x != lu.data.entranceX.Item1 || !lu.RequireUndergroundParking())
            {
                return false;
            }
            for (int z = 0; z < bd.z; z++)
            {
                LotTile tile = lu.GetTileAt(bd.x, z);
                if (tile.exists && tile.type == (byte)TileType.Building)
                {
                    return false;
                }
            }
            return true;
        }

        public static Set Style(LotUnit lot)
        {
            return Assets._.GetBuildingSets(lot).lod0Sets[lot.data.set[0]];
        }
    }

    // The objects of the removed balconies: the game lists them by block, in the same order as the blocks.
    [HarmonyPatch(typeof(LotProping), nameof(LotProping.GatherPropsOnBuildingBlocks))]
    internal static class BalconyPropsPatch
    {
        private static void Prefix(LotUnit lu, out int __state)
        {
            __state = lu.pus.Count;
        }

        private static void Postfix(LotUnit lu, int __state)
        {
            try
            {
                if (!GroundFloorPatch.OneDoor(lu, out _))
                {
                    return;
                }
                Set set = GroundFloorPatch.Style(lu);
                if (!Windows.Has(set))
                {
                    return;
                }
                VPIGCatalog catalog = VPIGBuildingManager.Catalog();
                HashSet<PropUnit> gone = new HashSet<PropUnit>();
                int next = __state;
                foreach (BlockData block in lu.data.blockData)
                {
                    if (block.shape == 5 || (block.shape == 4 && block.roof == 0) || LotBuilding.SkipRoofProps(lu, block))
                    {
                        continue;
                    }
                    GameObject piece = set.GetSubSet(LotManager.building.GetSubSet(lu, block.floorBLOCK, block), block.shape);
                    foreach (PropUnit prop in catalog.PropMetadata(piece))
                    {
                        if (prop.propType == PropType.BrandSign)
                        {
                            continue;
                        }
                        if (block.floorBLOCK == 0 && next < lu.pus.Count && Windows.OnBalcony(piece, prop))
                        {
                            gone.Add(lu.pus[next]);
                        }
                        next++;
                    }
                }
                if (next == lu.pus.Count) // If another mod has changed the list, better not touch it
                {
                    lu.pus.RemoveAll(gone.Contains);
                }
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }
    }
}
