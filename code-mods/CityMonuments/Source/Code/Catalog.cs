using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using UnityEngine;

namespace CityMonuments
{
    // Which objects are monuments. The kit has no way for a mod to say that its object is a monument, so these are checked in order:
    // what the player has chosen, what the author says in their own monuments.txt, this mod's list, what the game
    // classifies as a monument or fountain, the name (Statue, Fountain...) and, if the option is on, the giant ones.
    public static class Catalog
    {
        public class Entry
        {
            public string mod;         // Only for the objects of this mod. null: from any
            public string item;        // Start of the object's name in its mod: "TorreAgbar" also matches "TorreAgbar_8x8"
            public string name;        // How it is shown
            public float inner = -1f;  // Meters inside the edge where people may stand. Negative: anywhere they can walk to
        }

        public class Type
        {
            public Entry entry;
            public int propIndex;
            public int order; // In the window: the ones in the lists, the ones from other mods and the game's own
            public string id; // The one saved in the city: "mod id/object"
            public string source; // The mod it comes from. null: the game
        }

        private const string Vanilla = "sgiii:prop:";
        private const int GiantClass = 6;      // "giant (over 10 m)" in the kit
        private const float GiantHeight = 10f; // And it must be really tall: a pond or a long fence is not one

        private static readonly List<Entry> entries = new List<Entry>();
        private static readonly List<Entry> excluded = new List<Entry>();
        private static readonly HashSet<string> words = new HashSet<string>();
        private static readonly HashSet<string> otherWords = new HashSet<string>();
        private static readonly Dictionary<string, bool> choices = new Dictionary<string, bool>(); // What the player has chosen
        private static readonly Dictionary<int, ParkKind> kinds = new Dictionary<int, ParkKind>(); // The ones it came with, in case they are removed
        private static string choicesFile;
        private static readonly Dictionary<int, Entry> byProp = new Dictionary<int, Entry>();

        public static readonly List<Type> Installed = new List<Type>();

        // What is not a monument but could be if the player wants: objects from other mods and the ones the player removed.
        public static readonly List<Type> Others = new List<Type>();

        public static int Known => entries.Count;

        // Text and not JSON: Unity's JsonUtility does not read lists of classes that come in a mod's DLL.
        public static void Load(string file, string playerFile)
        {
            entries.Clear();
            excluded.Clear();
            words.Clear();
            otherWords.Clear();
            Read(File.ReadAllLines(file), null);
            choicesFile = playerFile;
            choices.Clear();
            if (File.Exists(playerFile))
            {
                foreach (string line in File.ReadAllLines(playerFile))
                {
                    if (line.Length > 1)
                    {
                        choices[line.Substring(1)] = line[0] == '+';
                    }
                }
            }
        }

        // mod: whose list it is. null: this mod's, which applies to all.
        public static void Read(string[] lines, string mod)
        {
            foreach (string raw in lines)
            {
                string line = raw.Trim();
                if (line.Length == 0 || line[0] == '#')
                {
                    continue;
                }
                if (line[0] == '*')
                {
                    bool never = line.StartsWith("*-", StringComparison.Ordinal);
                    if (mod == null)
                    {
                        (never ? otherWords : words).UnionWith(line.Substring(never ? 2 : 1).Split(new[] { ' ' }, StringSplitOptions.RemoveEmptyEntries));
                    }
                    continue;
                }
                if (line[0] == '-')
                {
                    excluded.Add(new Entry { mod = mod, item = line.Substring(1).Trim() });
                    continue;
                }
                string[] parts = line.Split('|');
                Entry entry = new Entry { mod = mod, item = parts[0].Trim() };
                entry.name = parts.Length > 1 && parts[1].Trim().Length > 0 ? parts[1].Trim() : Tidy(entry.item);
                if (parts.Length > 2 && float.TryParse(parts[2], NumberStyles.Float, CultureInfo.InvariantCulture, out float inner))
                {
                    entry.inner = inner;
                }
                entries.Add(entry);
            }
        }

        // The lists that other authors' mods bring.
        private static void ReadMods()
        {
            entries.RemoveAll(entry => entry.mod != null);
            excluded.RemoveAll(entry => entry.mod != null);
            foreach (SGMod mod in SGModManager.Mods)
            {
                string file = Path.Combine(mod.folder, "monuments.txt");
                if (mod.Active && mod.folder != CityMonumentsMod.Instance.Folder && !string.IsNullOrEmpty(mod.manifest.id) && File.Exists(file))
                {
                    try
                    {
                        Read(File.ReadAllLines(file), mod.manifest.id);
                    }
                    catch (IOException exception)
                    {
                        CityMonumentsMod.Report(exception);
                    }
                }
            }
        }

        // "StatueOfLiberty_3x3" -> statue, of, liberty, x. Without accents and without the plural "s".
        public static List<string> Words(string item)
        {
            List<string> found = new List<string>();
            StringBuilder word = new StringBuilder();
            char before = ' ';
            foreach (char letter in item.Normalize(NormalizationForm.FormD))
            {
                if (CharUnicodeInfo.GetUnicodeCategory(letter) == UnicodeCategory.NonSpacingMark)
                {
                    continue;
                }
                if (!char.IsLetter(letter) || (char.IsUpper(letter) && !char.IsUpper(before)))
                {
                    End();
                }
                if (char.IsLetter(letter))
                {
                    word.Append(char.ToLowerInvariant(letter));
                }
                before = letter;
            }
            End();
            return found;

            void End()
            {
                if (word.Length > 0)
                {
                    found.Add(word.ToString());
                    word.Clear();
                }
            }
        }

        private static bool Has(HashSet<string> set, List<string> name)
        {
            return name.Exists(word => set.Contains(word) || (word.EndsWith("s", StringComparison.Ordinal) && set.Contains(word.Substring(0, word.Length - 1))));
        }

        private static bool Matches(string item, string start)
        {
            return item == start || item.StartsWith(start + "_", StringComparison.Ordinal);
        }

        // null: not a monument. order: see Type.
        public static Entry Of(string contentID, ParkKind kind, int size, float height, bool giants, out int order)
        {
            order = 0;
            if (string.IsNullOrEmpty(contentID))
            {
                return null;
            }
            bool vanilla = contentID.StartsWith(Vanilla, StringComparison.Ordinal);
            int slash = contentID.LastIndexOf('/');
            string mod = vanilla || slash < 0 ? "" : contentID.Substring(0, slash);
            string item = vanilla ? contentID.Substring(Vanilla.Length) : contentID.Substring(slash + 1);
            bool chosen = choices.TryGetValue(contentID, out bool wanted);
            if (chosen && !wanted)
            {
                return null;
            }
            Entry known = vanilla ? null : entries.Find(entry => entry.mod == mod && Matches(item, entry.item))
                ?? entries.Find(entry => entry.mod == null && Matches(item, entry.item));
            if (!chosen && (known == null || known.mod == null) && excluded.Exists(entry => (entry.mod == null || entry.mod == mod) && Matches(item, entry.item)))
            {
                return null;
            }
            if (known != null)
            {
                return known;
            }
            order = vanilla ? 2 : 1;
            List<string> name = Words(item);
            bool monument = chosen
                || (vanilla ? kind == ParkKind.Monument || kind == ParkKind.Water
                    : (Has(words, name) && !Has(otherWords, name)) || (giants && size >= GiantClass && height >= GiantHeight));
            return monument ? new Entry { item = item, name = Tidy(item) } : null;
        }

        // "Obelisk (Oneironauticus)" -> "Obelisk"; "Big_Tower_8x8" -> "Big Tower"
        private static string Tidy(string item)
        {
            int author = item.IndexOf(" (", StringComparison.Ordinal);
            string name = author > 0 ? item.Substring(0, author) : item;
            int size = name.LastIndexOf('_');
            if (size > 0 && name.Substring(size + 1).Split('x') is string[] sides && sides.Length == 2 && int.TryParse(sides[0], out _) && int.TryParse(sides[1], out _))
            {
                name = name.Substring(0, size);
            }
            return name.Replace('_', ' ');
        }

        public static Entry At(int propIndex)
        {
            return byProp.TryGetValue(propIndex, out Entry entry) ? entry : null;
        }

        // For the log.
        public static string ModItems()
        {
            List<string> items = new List<string>();
            List<PropDefinition> props = PropsLibrary._.playerProps;
            for (int i = 0; props != null && i < props.Count; i++)
            {
                string id = SGModManager.GetPropID(i);
                if (!id.StartsWith("sgiii:", StringComparison.Ordinal))
                {
                    items.Add(id);
                }
            }
            return items.Count == 0 ? "none" : string.Join(", ", items);
        }

        public static void Find()
        {
            ReadMods();
            kinds.Clear();
            Sort();
        }

        // The player adds or removes an object, and the ones already placed change at once.
        public static void Choose(string id, bool monument)
        {
            choices[id] = monument;
            Directory.CreateDirectory(Path.GetDirectoryName(choicesFile));
            File.WriteAllLines(choicesFile, choices.Select(choice => (choice.Value ? "+" : "-") + choice.Key));
            Update();
        }

        public static void Update()
        {
            Sort();
            Monuments.CatalogChanged();
        }

        private static void Sort()
        {
            Installed.Clear();
            Others.Clear();
            byProp.Clear();
            List<PropDefinition> props = PropsLibrary._.playerProps;
            for (int i = 0; props != null && i < props.Count; i++)
            {
                PropDefinition prop = props[i];
                if (!kinds.TryGetValue(i, out ParkKind kind))
                {
                    kind = kinds[i] = prop.parkKind;
                }
                prop.parkKind = kind;
                string id = SGModManager.GetPropID(i);
                bool vanilla = id.StartsWith(Vanilla, StringComparison.Ordinal);
                float height = prop.prefab.TryGetComponent(out MeshFilter filter) && filter.sharedMesh != null ? filter.sharedMesh.bounds.max.y : 0f;
                Entry entry = Of(id, kind, prop.propSize, height, CityMonumentsMod.Options.giants, out int order);
                bool monument = entry != null;
                if (!monument)
                {
                    if (vanilla && !choices.ContainsKey(id))
                    {
                        continue; // The game's benches and plants
                    }
                    string item = id.Substring(vanilla ? Vanilla.Length : id.LastIndexOf('/') + 1);
                    entry = new Entry { item = item, name = Tidy(item) };
                }
                if (!vanilla && !entries.Contains(entry))
                {
                    entry.name = Regex.Replace(entry.name, @"(?<=\p{Ll})(?=\p{Lu})", " "); // ClockTower -> Clock Tower
                }
                if (vanilla && Loc._.Text("citymonuments.game." + entry.name) is string text && !text.StartsWith("'", StringComparison.Ordinal))
                {
                    entry.name = text;
                }
                Type type = new Type { entry = entry, propIndex = i, order = order, id = id, source = vanilla ? null : Source(id) };
                if (!monument)
                {
                    Others.Add(type);
                    continue;
                }
                if (kind == ParkKind.None)
                {
                    prop.parkKind = ParkKind.Monument; // For the variety of the park it is in
                }
                byProp[i] = entry;
                Installed.Add(type);
            }
            Others.Sort((a, b) => string.Compare(a.entry.name, b.entry.name, StringComparison.CurrentCulture));
            Installed.Sort((a, b) => a.order != b.order ? a.order.CompareTo(b.order) : string.Compare(a.entry.name, b.entry.name, StringComparison.CurrentCulture));
        }

        private static string Source(string id)
        {
            string mod = id.Substring(0, Math.Max(0, id.LastIndexOf('/')));
            return SGModManager.Mods.Find(other => other.manifest.id == mod)?.Title ?? "";
        }
    }
}
