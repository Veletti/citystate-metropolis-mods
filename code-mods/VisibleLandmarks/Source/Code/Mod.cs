using System;
using System.Globalization;
using HarmonyLib;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace VisibleLandmarks
{
    // Los props gigantes de los mods (monumentos) se siguen viendo de lejos.
    // El juego los borra a unos 1.000 m; aquí, a partir de ahí se dibuja solo su modelo lejano.
    // No guarda nada en la partida: al quitar el mod, todo vuelve a ser como antes.
    public class VisibleLandmarksMod : SGCodeMod
    {
        [Serializable]
        public class Settings
        {
            public bool enabled = true;

            public float distance = 6000f;
        }

        // El mapa mide 8.192 m de lado. Con 16.000 m, un monumento se ve entero de una esquina a la otra
        // con la cámara en lo más alto, porque el juego empieza a difuminar al 80 % de la distancia.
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

        // Barra y casilla en la misma fila: al mover una cambia la otra.
        private void AddDistance(SGModSettingsUI ui)
        {
            TMP_InputField box = null;
            Slider slider = ui.AddSlider("Distance (m)", MinDistance, MaxDistance, settings.distance, value =>
            {
                float rounded = Mathf.Round(value / Step) * Step;
                box?.SetTextWithoutNotify(Text(rounded));
                SetDistance(rounded);
            });

            // El número del tirador casi no se lee: lo sustituye la casilla.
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

        // Si algo falla (por ejemplo, tras una actualización del juego), avisa una vez y se aparta.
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
