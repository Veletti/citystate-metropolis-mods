using System;
using System.Globalization;
using HarmonyLib;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace VisibleLandmarks
{
    // The giant props of mods (landmarks) stay visible from afar.
    // The game removes them at about 1,000 m; here, from there on only their far model is drawn.
    // Saves nothing in the city: when the mod is removed, everything is as before.
    public class VisibleLandmarksMod : SGCodeMod
    {
        [Serializable]
        public class Settings
        {
            public bool enabled = true;

            public float distance = 6000f;
        }

        // The map is 8,192 m on each side. With 16,000 m, a landmark is fully visible from one corner to the other
        // with the camera at its highest, because the game starts fading at 80% of the distance.
        private const float MinDistance = 1500f;

        private const float MaxDistance = 16000f;

        private const float Step = 100f;

        private const float BoxWidth = 200f;

        private static VisibleLandmarksMod instance;

        private static bool failed;

        private Settings settings;

        public override void OnLoad()
        {
            instance = this;
            settings = SGModSettings.Load<Settings>(this);
            Harmony.PatchAll(typeof(VisibleLandmarksMod).Assembly);
            FarView.Configure(settings.enabled, settings.distance);
        }

        public override void OnSceneReady()
        {
            new GameObject("VisibleLandmarks").AddComponent<Ticker>();
        }

        public override void OnCityReady(bool loadedFromSave)
        {
            Log("Giant props found in this city: " + FarView.Count + ". Enabled: " + settings.enabled + ", drawn up to " + settings.distance + " m.");
        }

        public override void OnSettingsUI(SGModSettingsUI ui)
        {
            ui.AddHeader("Visible Landmarks");
            ui.AddToggle("Keep giant props visible from afar", settings.enabled, on => { settings.enabled = on; Apply(); });
            AddDistance(ui);
            ui.AddText("16000 m covers the whole map. You can also type a number in the box.");
        }

        // Slider and box on the same row: moving one changes the other.
        private void AddDistance(SGModSettingsUI ui)
        {
            TMP_InputField box = null;
            Slider slider = ui.AddSlider("Distance (m)", MinDistance, MaxDistance, settings.distance, value =>
            {
                float rounded = Mathf.Round(value / Step) * Step;
                box?.SetTextWithoutNotify(Text(rounded));
                SetDistance(rounded);
            });

            // The handle's number is barely readable: the box replaces it.
            TMP_Text knob = slider.handleRect.GetComponentInChildren<TMP_Text>(true);
            if (knob != null)
            {
                knob.enabled = false;
            }

            RectTransform bar = (RectTransform)slider.transform;
            float left = bar.anchoredPosition.x;
            float width = bar.sizeDelta.x;
            bar.sizeDelta = new Vector2(width - BoxWidth - 32f, bar.sizeDelta.y);
            box = SGModUIResources._.CreateInput(bar.parent, Text(settings.distance), left + width - BoxWidth, 0f, BoxWidth, 64f,
                TMP_InputField.ContentType.IntegerNumber, typed =>
            {
                if (float.TryParse(typed, NumberStyles.Integer, CultureInfo.InvariantCulture, out float number))
                {
                    number = Mathf.Clamp(number, MinDistance, MaxDistance);
                    slider.SetValueWithoutNotify(number);
                    SetDistance(number);
                }
                box.SetTextWithoutNotify(Text(settings.distance));
            });
        }

        private static string Text(float distance)
        {
            return Mathf.RoundToInt(distance).ToString(CultureInfo.InvariantCulture);
        }

        private void SetDistance(float distance)
        {
            if (!Mathf.Approximately(distance, settings.distance))
            {
                settings.distance = distance;
                Apply();
            }
        }

        private void Apply()
        {
            SGModSettings.Save(this, settings);
            FarView.Configure(settings.enabled, settings.distance);
        }

        // If something fails (for example, after a game update), it warns once and steps aside.
        internal static void Fail(Exception exception)
        {
            if (failed)
            {
                return;
            }
            failed = true;
            FarView.Stop();
            instance?.LogError("Turned off until the next launch: " + exception);
        }

        internal static bool Failed => failed;
    }

    public class Ticker : MonoBehaviour
    {
        private void LateUpdate()
        {
            if (VisibleLandmarksMod.Failed || VPIGPropManager._ == null || Metropolis_Camera.cam == null)
            {
                return;
            }
            try
            {
                FarView.Tick(VPIGPropManager._, Metropolis_Camera.cam.transform.position);
            }
            catch (Exception exception)
            {
                VisibleLandmarksMod.Fail(exception);
            }
        }
    }

    [HarmonyPatch(typeof(VPIGPropManager), nameof(VPIGPropManager.SetDistanceDefaults))]
    internal static class DistancePatch
    {
        private static void Postfix(VPIGPropManager __instance, float space5Plus)
        {
            if (VisibleLandmarksMod.Failed)
            {
                return;
            }
            try
            {
                FarView.SetGameDistance(__instance, space5Plus);
            }
            catch (Exception exception)
            {
                VisibleLandmarksMod.Fail(exception);
            }
        }
    }

    [HarmonyPatch(typeof(VPIGPropManager), nameof(VPIGPropManager.Register))]
    internal static class RegisterPatch
    {
        private static void Postfix(object owner, GameObject prefab, Matrix4x4 matrix, int propSize)
        {
            if (VisibleLandmarksMod.Failed || propSize < 6)
            {
                return;
            }
            try
            {
                PropDefinition definition = SGModManager.ProceduralProps.Find(d => d.prefab == prefab);
                if (definition == null || !definition.playerBuildable || definition.farMesh == null)
                {
                    return;
                }
                Mesh mesh = prefab.GetComponent<MeshFilter>().sharedMesh;
                Vector3 size = mesh.bounds.size;
                if (Mathf.Max(size.x, Mathf.Max(size.y, size.z)) >= FarView.MinSize)
                {
                    FarView.Add(VPIGPropManager._, owner, mesh, definition.farMesh, matrix.MultiplyPoint3x4(mesh.bounds.center));
                }
            }
            catch (Exception exception)
            {
                VisibleLandmarksMod.Fail(exception);
            }
        }
    }
}
