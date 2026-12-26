using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace TwoEntrances
{
    // En viviendas y oficinas, cada pieza de la planta baja trae su propia puerta. Cuando el jugador elige por dónde se entra,
    // solo esa casilla conserva la pieza con puerta: las demás llevan una de arriba, adaptada a la calle (Windows.cs).
    // Los bloques del Eixample conservan su planta baja y cambian los portales que sobran por persianas (Shutters.cs).
    // Tiendas e industria no cambian: sus puertas son escaparates y naves. Casas y servicios ya tienen una sola entrada.
    [HarmonyPatch(typeof(LotBuilding), nameof(LotBuilding.GetSubSet))]
    internal static class GroundFloorPatch
    {
        private static bool asking;

        // Antes que otros mods que ajustan la pieza de las esquinas (los bloques del Eixample).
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
                    __result = door ? (byte)0 : __result; // La fila 0 es la que trae portal; los que sobran los tapa Shutters
                }
                // Con la puerta del mod, la casilla de la entrada también cambia: su puerta de siempre puede dar a otra fachada.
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

        // La pieza que pondría el juego sin este mod.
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

        // Viviendas y oficinas con un punto de peatones elegido, si esa casilla sigue siendo edificio.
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

        // La puerta del garaje se dibuja delante de la planta baja de siempre, en el primer tramo de edificio de su columna.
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

    // Los objetos de los balcones quitados: el juego los apunta por piezas, en el mismo orden que los bloques.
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
                if (next == lu.pus.Count) // Si otro mod ha cambiado la lista, mejor no tocarla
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
