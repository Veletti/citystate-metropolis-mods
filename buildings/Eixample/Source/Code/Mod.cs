using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using HarmonyLib;
using UnityEngine;

namespace EixampleCorners
{
    // Puts a chamfer only on corners whose two free sides face a street; all other corners stay square.
    // Saves nothing in the city: it only changes which sub-set is drawn in the L blocks of this mod's styles.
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

        // A single warning per session, so Player.log is not flooded.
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

        // Maximum distance from the facade to the street, in meters: one cell.
        private const float Reach = 6f;

        private const float Step = 0.5f;

        // The ray only covers 12 m above and below the lot, so high viaducts and tunnels do not count.
        private const float Vertical = 12f;

        private sealed class Entry
        {
            public LotData data;

            public BlockData[] blocks;

            public Vector3 center;

            public Vector3 moveX;

            public Vector3 moveZ;

            // Cell and turn of the chamfered Ls. Whatever is not here is square.
            public readonly HashSet<int> chamfered = new HashSet<int>();

            public bool Matches(LotData current)
            {
                return ReferenceEquals(data, current) && ReferenceEquals(blocks, current.blockData)
                    && center == current.center && moveX == current.moveX && moveZ == current.moveZ;
            }
        }

        // Weak keys: a demolished building does not stay in memory.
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
            // blockData is null in the dummy lot of the creator's preview: nothing is touched there.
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
                // Stored before computing: if something fails, the whole lot stays square and is not retried block by block.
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

        // Decides all the corners of the lot at once, so each column always gives the same result.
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

        // Street or sidewalk within Reach meters of the facade, with the same layers as LotParking.MeetsRoad.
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
