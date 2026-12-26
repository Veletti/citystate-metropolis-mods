using System;
using System.IO;
using HarmonyLib;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace CityMonuments
{
    // Convierte en monumentos los objetos que ya existen como adorno (estatuas, fuentes, la Sagrada Família...), sean de quien sean:
    // los vecinos van andando a verlos, se quedan un rato delante y vuelven a casa.
    // No cambia los mods de los monumentos ni la ciudad guardada: sin este mod vuelven a ser adornos.
    public class CityMonumentsMod : SGCodeMod
    {
        public static CityMonumentsMod Instance;

        public static Options Options = new Options();

        private static int errors;

        public override void OnLoad()
        {
            Instance = this;
            Options = Options.Load(Path.Combine(SettingsFolder, "options.json"));
            Catalog.Load(Path.Combine(Folder, "monuments.txt"), Path.Combine(SettingsFolder, "choices.txt"));
            Harmony.PatchAll(typeof(CityMonumentsMod).Assembly);
            SGModAPI.MonthStarted += Monuments.Month;
        }

        public override void OnSceneReady()
        {
            errors = 0;
            Monuments.Clear();
            Trips.Clear();
            Catalog.Find();
            new GameObject("CityMonuments").AddComponent<MonumentsWindow>().Setup(Folder);
        }

        public override void OnLoadData(string folder)
        {
            string path = Path.Combine(folder, "visits.txt");
            if (File.Exists(path))
            {
                Monuments.LoadVisits(File.ReadAllText(path));
            }
        }

        public override void OnCityReady(bool loadedFromSave)
        {
            Monuments.GiveVisits();
            Log("Monuments listed: " + Catalog.Known + ", found: " + Catalog.Installed.Count + ", placed in this city: " + Monuments.All.Count);
            if (Catalog.Installed.Count == 0)
            {
                LogWarning("None of the installed items is a known monument. Items from mods: " + Catalog.ModItems());
            }
        }

        public override void OnSave(string folder)
        {
            if (Monuments.All.Count > 0 || Monuments.VisitHistory.Exists(visits => visits > 0f))
            {
                File.WriteAllText(Path.Combine(folder, "visits.txt"), Monuments.SaveVisits());
            }
        }

        public override void OnSettingsUI(SGModSettingsUI ui)
        {
            string file = Path.Combine(SettingsFolder, "options.json");
            AddSlider("pull", 5f, 100f, Options.pull, "0' %'", value => Options.pull = (int)value);
            AddSlider("people", 20f, 200f, Options.crowd, "0", value => Options.crowd = (int)value);
            AddSlider("reach", 500f, 4000f, Options.distance, "#,0' m'", value => Options.distance = value);
            AddSlider("stay", 15f, 300f, Options.stay, "0' s'", value => Options.stay = (int)value);
            AddSlider("ticket", 0f, 50f, Options.ticket, "0", value => Options.ticket = (int)value);
            AddSlider("border", 0f, 6f, Options.border, "0' m'", value => Options.border = value);
            ui.AddToggle(Loc._.Text("citymonuments.opt.snap"), Options.snap, value => Change(() => Options.snap = value));
            ui.AddToggle(Loc._.Text("citymonuments.opt.appeal"), Options.appeal, value => Change(() => Options.appeal = value));
            ui.AddToggle(Loc._.Text("citymonuments.opt.giants"), Options.giants, value => Change(() =>
            {
                Options.giants = value;
                if (PropsLibrary._ != null && PropsLibrary._.playerProps != null && DataManager._ != null)
                {
                    Catalog.Update();
                }
            }));

            // El texto entero en su línea; debajo, la barra y el número en un recuadro. La del kit corta el texto y pone el número en el tirador.
            void AddSlider(string key, float min, float max, float start, string format, Action<float> set)
            {
                const float Line = 56f;
                const float Box = 168f;
                SGModUIResources kit = SGModUIResources._;
                float width = AccessTools.FieldRefAccess<SGModSettingsUI, float>(ui, "width");
                RectTransform row = SGModUIResources.AddRow(ui.Parent, Line + 80f);
                kit.CreateLabel(row, Loc._.Text("citymonuments.opt." + key), 0f, 0f, width, Line, 30f, TextAlignmentOptions.BottomLeft, true);
                RectTransform box = kit.CreatePanel(row, width - Box, Line + 4f, Box, 64f);
                TextMeshProUGUI number = kit.CreateLabel(box, start.ToString(format), 0f, 0f, Box, 64f, 34f, TextAlignmentOptions.Center);
                number.color = Color.white;
                Slider slider = kit.CreateSlider(row, min, max, start, 0f, Line + 4f, width - Box - 32f, value =>
                {
                    number.text = value.ToString(format);
                    Change(() => set(value));
                }, true);
                slider.handleRect.GetComponentInChildren<TMP_Text>(true).enabled = false;
            }

            void Change(Action change)
            {
                change();
                Options.Save(file);
                Monuments.OptionsChanged();
            }
        }

        // Los parches corren muchas veces por segundo: se anotan los primeros errores y no se llena el registro.
        public static void Report(Exception exception)
        {
            if (errors++ < 10)
            {
                Instance.LogError(exception.ToString());
            }
        }
    }

    [Serializable]
    public class Options
    {
        // Las cuatro primeras son para un monumento del 100 %; los demás, en proporción a su tamaño.
        public int pull = 50;           // De cada cien hogares que salen de una casa vecina, cuántos van a verlo
        public int crowd = 120;         // Visitantes a la vez, como mucho
        public float distance = 2000f;  // Metros en línea recta desde los que vienen andando
        public int stay = 60;           // Segundos que se quedan mirando, como mucho, a velocidad normal
        public int ticket = 5;       // Entrada, por visita. 0: gratis
        public bool appeal = true;   // Sube el valor del suelo de alrededor
        public bool snap = true;     // Al colocarlos, encajan en los puntos de la calle
        public float border = 1f;    // Metros del borde de un monumento que puede pisar una parcela
        public bool giants = true;   // También son monumentos los objetos gigantes de otros mods

        public static Options Load(string file)
        {
            try
            {
                if (File.Exists(file))
                {
                    return JsonUtility.FromJson<Options>(File.ReadAllText(file)) ?? new Options();
                }
            }
            catch (Exception exception)
            {
                CityMonumentsMod.Report(exception);
            }
            return new Options();
        }

        public void Save(string file)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(file));
            File.WriteAllText(file, JsonUtility.ToJson(this, true));
        }
    }
}
