using System;
using System.Collections.Generic;
using HarmonyLib;
using UnityEngine;

namespace OrderedLots
{
    // Free lot tool: the white points come out ordered at the chosen depth.
    // Saves nothing in the city: the lots created are normal game lots.
    public class OrderedLotsMod : SGCodeMod
    {
        [Serializable]
        public class Settings
        {
            public bool enabled = true;
        }

        private static OrderedLotsMod instance;

        private static bool failed;

        private Settings settings;

        internal static bool Running => instance != null && instance.settings.enabled && !failed;

        public override void OnLoad()
        {
            settings = SGModSettings.Load<Settings>(this);
            instance = this;
            Harmony.PatchAll(typeof(OrderedLotsMod).Assembly);
        }

        public override void OnSceneReady()
        {
            LotLayout.SceneReady();
            new GameObject("OrderedLots").AddComponent<Ticker>();
        }

        public override void OnSettingsUI(SGModSettingsUI ui)
        {
            ui.AddHeader("Ordered Lots");
            ui.AddToggle("Tidy points in the free lot tool", settings.enabled, on =>
            {
                settings.enabled = on;
                SGModSettings.Save(this, settings);
                if (LotLayout.ToolRunning())
                {
                    LotManager.updateAnchors = true;
                }
            });
            ui.AddText("White points stand opposite the blue ones, at the depth you set. Where two streets overlap, the last one you touched wins. Off: the game's own points.");
        }

        // If something fails (for example, after a game update), it warns once and the game's own points come back.
        internal static void Fail(Exception exception)
        {
            if (failed)
            {
                return;
            }
            failed = true;
            instance?.LogError("Turned off until the next launch: " + exception);
        }
    }

    public class Ticker : MonoBehaviour
    {
        private void Update()
        {
            try
            {
                if (OrderedLotsMod.Running && LotLayout.ToolRunning())
                {
                    LotLayout.Tick();
                }
                else
                {
                    LotLayout.Hide();
                }
            }
            catch (Exception exception)
            {
                OrderedLotsMod.Fail(exception);
            }
        }
    }

    // The game calls this method once per update, right before placing the white points.
    [HarmonyPatch(typeof(LotManager), "FilterPointsByHierarchy")]
    internal static class PointsPatch
    {
        private static void Postfix(List<BezierPoint> candidates, List<BezierPoint> __result)
        {
            if (!OrderedLotsMod.Running || !LotLayout.ToolRunning())
            {
                return;
            }
            try
            {
                if (!LotLayout.Rebuild(__result))
                {
                    return;
                }
                // The game makes a white point from each candidate that belongs to a street: without a street, it makes none.
                for (int i = 0; i < candidates.Count; i++)
                {
                    BezierPoint candidate = candidates[i];
                    candidate.splineIndex = -1;
                    candidates[i] = candidate;
                }
            }
            catch (Exception exception)
            {
                OrderedLotsMod.Fail(exception);
            }
        }
    }
}
