using System;
using HarmonyLib;
using UnityEngine;

namespace RoofCorners
{
    // Elige la pieza de tejado según las celdas en diagonal, en las casas de teja de este mod.
    // No guarda nada en la partida ni cambia los datos de la parcela: solo decide qué se dibuja y con qué giro.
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
                // Todo o nada: con medio parche, las piezas interiores saldrían sin girar.
                Harmony.UnpatchAll(Harmony.Id);
                LogError("El juego ha cambiado y el mod queda sin efecto. " + exception);
            }
        }

        // Un solo aviso por sesión, para no inundar Player.log.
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

        // Casa ya diseñada de uno de los cuatro estilos de teja.
        internal static bool Applies(LotUnit lot)
        {
            if (lot is null)
            {
                return false;
            }
            LotData data = lot.data;
            // blockData es null en la parcela ficticia de la vista previa del creador: ahí no se toca nada.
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

        // Misma prueba que LotBuilding.UpdateAllTileShapes para la planta 0. Fuera de la parcela no hay celda.
        private static bool Empty(LotUnit lot, int x, int z, int corner, int rotation)
        {
            CornerRule.Diagonal(corner, rotation, out int di, out int dj);
            LotTile tile = lot.GetTileAt(x + di, z + dj);
            return !tile.exists || tile.type != 0;
        }

        // Sub-set y giro añadido. Falso si la pieza se queda como la eligió el juego.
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

        // Giro añadido, en grados, de la pieza interior de esa celda. 0 si no hay que girarla.
        internal static float Yaw(LotUnit lot, BlockData block)
        {
            return block.shape == CornerRule.ShapeO && Choose(lot, block, 0, out _, out int turn) ? 90f * turn : 0f;
        }
    }

    // Qué pieza: lo usan el dibujo final (cerca y lejos), la obra y los accesorios.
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

    // Giro de la O en el dibujo final. Cambia la matriz del registro que va a la tarjeta gráfica, no BlockData.
    // Va antes que los postfix de otros mods (Day/Night), para que lean ya la matriz buena.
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

        // El bloque se reconoce por su posición exacta. Los cimientos van 1 cm más abajo y no hace falta girarlos.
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

    // Giro de la O durante la obra: gira el objeto provisional antes de que el juego lea su matriz.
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
