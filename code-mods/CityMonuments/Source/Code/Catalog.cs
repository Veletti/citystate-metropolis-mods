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
    // Qué objetos son monumentos. El kit no deja a un mod decir que lo suyo es un monumento, así que se mira, por este orden:
    // lo que haya elegido el jugador, lo que diga el autor en su propio monuments.txt, la lista de este mod, lo que el juego
    // clasifica como monumento o fuente, el nombre (Statue, Fountain...) y, si la opción está puesta, los gigantes.
    public static class Catalog
    {
        public class Entry
        {
            public string mod;         // Solo para los objetos de este mod. null: de cualquiera
            public string item;        // Principio del nombre del objeto en su mod: "TorreAgbar" vale para "TorreAgbar_8x8"
            public string name;        // Cómo se enseña
            public float inner = -1f;  // Metros hacia dentro del borde donde puede haber gente. Negativo: donde se llegue andando
        }

        public class Type
        {
            public Entry entry;
            public int propIndex;
            public int order; // En la ventana: los de las listas, los de otros mods y los del juego
            public string id; // El que se guarda en la ciudad: "id del mod/objeto"
            public string source; // El mod del que viene. null: del juego
        }

        private const string Vanilla = "sgiii:prop:";
        private const int GiantClass = 6;      // "giant (over 10 m)" en el kit
        private const float GiantHeight = 10f; // Y que sea alto de verdad: un estanque o una valla larga no lo son

        private static readonly List<Entry> entries = new List<Entry>();
        private static readonly List<Entry> excluded = new List<Entry>();
        private static readonly HashSet<string> words = new HashSet<string>();
        private static readonly HashSet<string> otherWords = new HashSet<string>();
        private static readonly Dictionary<string, bool> choices = new Dictionary<string, bool>(); // Lo que ha elegido el jugador
        private static readonly Dictionary<int, ParkKind> kinds = new Dictionary<int, ParkKind>(); // Los que traían, por si se quitan
        private static string choicesFile;
        private static readonly Dictionary<int, Entry> byProp = new Dictionary<int, Entry>();

        public static readonly List<Type> Installed = new List<Type>();

        // Lo que no es monumento pero podría serlo si el jugador quiere: objetos de otros mods y los que él ha quitado.
        public static readonly List<Type> Others = new List<Type>();

        public static int Known => entries.Count;

        // Texto y no JSON: el JsonUtility de Unity no lee listas de clases que vienen en la DLL de un mod.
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

        // mod: de quién es la lista. null: la de este mod, que vale para todos.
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

        // Las listas que traen los mods de otros autores.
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

        // "StatueOfLiberty_3x3" -> statue, of, liberty, x. Sin acentos y sin la "s" del plural.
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

        // null: no es un monumento. order: ver Type.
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

        // Para el registro.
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

        // El jugador añade o quita un objeto, y se nota al momento en los que ya están puestos.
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
                        continue; // Los bancos y las plantas del juego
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
                    prop.parkKind = ParkKind.Monument; // Para la variedad del parque en el que esté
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
