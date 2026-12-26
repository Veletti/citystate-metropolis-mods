using System;
using System.IO;
using UnityEngine;

namespace TwoEntrances
{
    // Two points per building: where cars go in and where pedestrians go in.
    // - Cars: the game already has a ramp for underground parking. Here you choose which street and which stretch it goes on.
    // - Pedestrians: the game sends them out by the same street as the cars. Here they can leave by another side of the building.
    // Saved with the city, in the mod's folder. Without the mod, pedestrians go back to the game's normal door.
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

        // The traffic changes run many times per second: the first errors are logged and the log is not flooded.
        public static void Report(Exception exception)
        {
            if (errors++ < 10)
            {
                Instance.LogError(exception.ToString());
            }
        }
    }
}
