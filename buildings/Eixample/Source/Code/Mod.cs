using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using HarmonyLib;
using UnityEngine;

namespace EixampleCorners
{
    // Pone chaflán solo en las esquinas cuyos dos lados libres dan a calle; las demás esquinas quedan rectas.
    // No guarda nada en la partida: solo cambia qué sub-set se dibuja en los bloques L de los estilos de este mod.
    public class EixampleCornersMod : SGCodeMod
    {
        private static EixampleCornersMod instance;

        private static bool warned;

        public override void OnLoad()
        {
            instance = this;
            Harmony.PatchAll(typeof(EixampleCornersMod).Assembly);
        }

        public override void OnSceneReady()
        {
            Corners.Clear();
        }

        public override void OnCityReady(bool loadedFromSave)
        {
            Corners.Clear();
        }

        public override void OnSceneUnloading()
        {
            Corners.Clear();
        }

        // Un solo aviso por sesión, para no inundar Player.log.
        internal static void WarnOnce(Exception exception)
        {
            if (warned)
            {
                return;
            }
            warned = true;
            instance?.LogWarning("No se pudo decidir una esquina; queda recta. No se repetirá este aviso. " + exception);
        }
    }

    internal static class Corners
    {
        private const string StylePrefix = "bba16436ea1a4e77aa7744cbaa8feb1e/";

        // Distancia máxima de la fachada a la calle, en metros: una celda.
        private const float Reach = 6f;

        private const float Step = 0.5f;

        // El rayo solo cubre 12 m por encima y por debajo de la parcela, para no contar viaductos altos ni túneles.
        private const float Vertical = 12f;

        private sealed class Entry
        {
            public LotData data;

            public BlockData[] blocks;

            public Vector3 center;

            public Vector3 moveX;

            public Vector3 moveZ;

            // Celda y giro de las L con chaflán. Lo que no está aquí es recto.
            public readonly HashSet<int> chamfered = new HashSet<int>();

            public bool Matches(LotData current)
            {
                return ReferenceEquals(data, current) && ReferenceEquals(blocks, current.blockData)
                    && center == current.center && moveX == current.moveX && moveZ == current.moveZ;
            }
        }

        // Claves débiles: un edificio derribado no se queda en memoria.
        private static ConditionalWeakTable<LotUnit, Entry> cache = new ConditionalWeakTable<LotUnit, Entry>();

        internal static void Clear()
        {
            cache = new ConditionalWeakTable<LotUnit, Entry>();
        }

        internal static bool Applies(LotUnit lot, BlockData block)
        {
            if (block.shape != CornerRule.ShapeL || lot == null)
            {
                return false;
            }
            LotData data = lot.data;
            // blockData es null en la parcela ficticia de la vista previa del creador: ahí no se toca nada.
            if (data == null || data.blockData == null || data.set == null || data.set.Length == 0 || lot.isHouse)
            {
                return false;
            }
            BuildingSets family = Assets._ == null ? null : Assets._.GetBuildingSets(lot);
            if (family == null || family.lod0Sets == null || data.set[0] >= family.lod0Sets.Length)
            {
                return false;
            }
            Set style = family.lod0Sets[data.set[0]];
            return style != null && style.contentID != null && style.contentID.StartsWith(StylePrefix, StringComparison.Ordinal);
        }

        internal static bool Straight(LotUnit lot, BlockData block)
        {
            if (Raycaster._ == null)
            {
                return true;
            }
            if (!cache.TryGetValue(lot, out Entry entry) || !entry.Matches(lot.data))
            {
                entry = new Entry
                {
                    data = lot.data,
                    blocks = lot.data.blockData,
                    center = lot.data.center,
                    moveX = lot.data.moveX,
                    moveZ = lot.data.moveZ
                };
                // Se guarda antes de calcular: si algo falla, la parcela entera queda recta y no se reintenta por bloque.
                cache.Remove(lot);
                cache.Add(lot, entry);
                try
                {
                    Fill(lot.data, entry);
                }
                catch
                {
                    entry.chamfered.Clear();
                    throw;
                }
            }
            return !entry.chamfered.Contains(CornerRule.Key(block.x, block.z, block.rotationY));
        }

        // Decide de una vez todas las esquinas de la parcela, así cada columna da siempre lo mismo.
        private static void Fill(LotData data, Entry entry)
        {
            Vector3 axisX = Flat(data.moveX);
            Vector3 axisZ = Flat(data.moveZ);
            if (axisX == Vector3.zero || axisZ == Vector3.zero || data.grid == null)
            {
                return;
            }
            float half = LotManager._.cellSize * 0.5f;
            HashSet<int> seen = new HashSet<int>();
            foreach (BlockData block in data.blockData)
            {
                int key = CornerRule.Key(block.x, block.z, block.rotationY);
                if (block.shape != CornerRule.ShapeL || !seen.Add(key)
                    || !CornerRule.OpenSides(block.rotationY, out int sideX, out int sideZ))
                {
                    continue;
                }
                Vector3 cell = data.grid[block.x, block.z].position;
                cell.y = data.height;
                if (Street(cell, axisX * sideX, half) && Street(cell, axisZ * sideZ, half))
                {
                    entry.chamfered.Add(key);
                }
            }
        }

        private static Vector3 Flat(Vector3 vector)
        {
            vector.y = 0f;
            return vector.normalized;
        }

        // Calle o acera a Reach metros o menos de la fachada, con las mismas capas que LotParking.MeetsRoad.
        private static bool Street(Vector3 cell, Vector3 outward, float half)
        {
            int layers = Raycaster._.roadsSidewalks;
            for (float distance = Step; distance <= Reach; distance += Step)
            {
                Vector3 from = cell + outward * (half + distance) + Vector3.up * Vertical;
                if (Physics.Raycast(from, Vector3.down, Vertical * 2f, layers))
                {
                    return true;
                }
            }
            return false;
        }
    }

    [HarmonyPatch(typeof(LotBuilding), nameof(LotBuilding.GetSubSet), new Type[] { typeof(LotUnit), typeof(int), typeof(BlockData) })]
    internal static class SubSetPatch
    {
        private static void Postfix(LotUnit lu, BlockData bd, ref byte __result)
        {
            bool applies = false;
            try
            {
                applies = Corners.Applies(lu, bd);
                if (applies)
                {
                    __result = CornerRule.SubSet(__result, Corners.Straight(lu, bd));
                }
            }
            catch (Exception exception)
            {
                if (applies)
                {
                    __result = CornerRule.SubSet(__result, true);
                }
                EixampleCornersMod.WarnOnce(exception);
            }
        }
    }
}
