using System;
using System.IO;
using UnityEngine;

namespace TwoEntrances
{
    // Dos puntos por edificio: por dónde entran los coches y por dónde los peatones.
    // - Coches: el juego ya tiene una rampa para el parking subterráneo. Aquí se elige en qué calle y en qué tramo va.
    // - Peatones: el juego los saca por la misma calle que los coches. Aquí pueden salir por otro lado del edificio.
    // Se guarda con la ciudad, en la carpeta del mod. Sin el mod, los peatones vuelven a la puerta normal del juego.
    public class TwoEntrancesMod : SGCodeMod
    {
        public static TwoEntrancesMod Instance;

        private static int errors;

        private EntranceTool tool;

        public override void OnLoad()
        {
            Instance = this;
            Harmony.PatchAll(typeof(TwoEntrancesMod).Assembly);
            SGModAPI.RoadNetworkChanged += Entrances.Forget;
            SGModAPI.LotBuilt += LotBuilt;
            SGModAPI.LotRemoved += Entrances.Remove;
            SGModAPI.LotRemoved += Ramps.Removed;
        }

        private static void LotBuilt(LotUnit lot)
        {
            Entrances.Forget();
            Ramps.Follow(lot);
        }

        public override void OnSceneReady()
        {
            Entrances.Clear();
            Ramps.Clear();
            errors = 0;
            tool = new GameObject("TwoEntrances").AddComponent<EntranceTool>();
            tool.enabled = false;
            Sprite icon = SGModAPI.LoadSprite(Path.Combine(Folder, "icon.png"));
            SGModAPI.AddMenuButton(SGToolMenu.Zoning, icon, Loc._.Text("twoentrances.tooltip"), () => SGModAPI.OpenTool(tool));
            tool.Setup(Folder);
        }

        public override void OnLoadData(string folder)
        {
            string path = Path.Combine(folder, "entrances.json");
            if (File.Exists(path))
            {
                Entrances.Load(File.ReadAllText(path));
            }
        }

        public override void OnCityReady(bool loadedFromSave)
        {
            Entrances.Forget();
            Entrances.FollowAll();
            Log("Buildings with their own entrances: " + Entrances.Count);
        }

        public override void OnSave(string folder)
        {
            if (Entrances.Count > 0)
            {
                File.WriteAllText(Path.Combine(folder, "entrances.json"), Entrances.Save());
            }
        }

        // Los cambios del tráfico corren muchas veces por segundo: se anotan los primeros errores y no se llena el registro.
        public static void Report(Exception exception)
        {
            if (errors++ < 10)
            {
                Instance.LogError(exception.ToString());
            }
        }
    }
}
