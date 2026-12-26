using System.Collections.Generic;
using System.IO;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace CityMonuments
{
    // The button of the bottom bar and the window it opens: monuments to place and visits of the ones already placed.
    public class MonumentsWindow : MonoBehaviour
    {
        private const float Width = 1180f;
        private const float Height = 1100f;
        private const float RowHeight = 104f;
        private const float RowWidth = 1030f;

        private readonly List<(Monument monument, TextMeshProUGUI label)> lines = new List<(Monument, TextMeshProUGUI)>();

        private Image barButton;
        private Sprite icon;
        private Sprite iconOpen;
        private RectTransform window;
        private TextMeshProUGUI summary;
        private int shown;
        private int tab;
        private bool editing; // "Remove" only shows this way: next to "Place" it was pressed by accident
        private Chart chart;
        private int months;
        private float nextRefresh;

        private static string T(string key)
        {
            return Loc._.Text("citymonuments." + key);
        }

        public void Setup(string folder)
        {
            icon = LoadIcon(Path.Combine(folder, "bar.png"));
            iconOpen = LoadIcon(Path.Combine(folder, "bar_open.png"));
            // The dark slot of the bar is a button of the game, "Gov", which does nothing today. It is used only while that is the case:
            // if an update gives it a job, the mod's button moves to the mods drawer of the recreation bar.
            Transform slot = ToolManager._.toolsSpriteGroup.transform.Find("Gov");
            if (slot != null && slot.gameObject.activeSelf && slot.TryGetComponent(out Button button) && slot.TryGetComponent(out Image image)
                && button.onClick.GetPersistentEventCount() == 0 && !(slot.TryGetComponent(out ToolTipTrigger tip) && tip.enabled))
            {
                barButton = image;
                barButton.sprite = icon;
                button.onClick.AddListener(Toggle);
                SGModUIResources.SetTooltip(button, T("title"));
                if (slot.TryGetComponent(out ToolTipTrigger tooltip))
                {
                    tooltip.enabled = true;
                }
            }
            else
            {
                CityMonumentsMod.Instance.LogWarning("The empty slot of the main bar is not free: the button is in the Recreation bar, under mods.");
                SGModAPI.AddMenuButton(SGToolMenu.Recreation, icon, T("title"), Toggle);
            }
        }

        // Like the game's: 112 x 112 and without reduced versions, so it looks sharp.
        private static Sprite LoadIcon(string file)
        {
            Texture2D texture = new Texture2D(2, 2, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            texture.LoadImage(File.ReadAllBytes(file), true);
            return Sprite.Create(texture, new Rect(0f, 0f, texture.width, texture.height), new Vector2(0.5f, 0.5f), 100f);
        }

        private void Toggle()
        {
            if (window != null)
            {
                SGModUIResources.CloseWindow(window.gameObject, Closed);
                return;
            }
            ToolManager._.CloseTools();
            editing = false;
            Build(Vector2.zero);
        }

        private void Closed()
        {
            window = null;
            if (barButton != null)
            {
                barButton.sprite = icon;
            }
        }

        private void Build(Vector2 position)
        {
            SGModUIResources kit = SGModUIResources._;
            window = kit.CreateWindow(T("title"), Width, Height, out RectTransform content, Closed);
            window.anchoredPosition = position;
            if (barButton != null)
            {
                barButton.sprite = iconOpen;
            }
            string[] tabs = { "tab.place", "tab.city", "tab.chart", "tab.others" };
            for (int i = 0; i < tabs.Length; i++)
            {
                int index = i;
                float share = (Width - 96f) / tabs.Length;
                kit.SetButtonColors(kit.CreateButton(content, T(tabs[i]), share * i, 0f, share - 12f, 64f, () => Open(index)), tab == i);
            }
            float summaryWidth = Width - 96f;
            if (tab == 0 && Catalog.Installed.Count > 0)
            {
                summaryWidth -= 220f;
                kit.SetButtonColors(kit.CreateButton(content, T(editing ? "done" : "edit"), summaryWidth + 8f, 88f, 200f, 64f, Edit), editing);
            }
            summary = kit.CreateLabel(content, "", 0f, 84f, summaryWidth, 80f, 30f, TextAlignmentOptions.TopLeft, true);
            lines.Clear();
            chart = null;
            shown = Monuments.All.Count;
            if (tab == 2)
            {
                BuildChart(content);
            }
            else
            {
                kit.CreateScrollList(content, 0f, 180f, Width - 96f, Height - 348f, out RectTransform rows);
                if (tab == 0)
                {
                    BuildPlace(rows);
                }
                else if (tab == 1)
                {
                    BuildCity(rows);
                }
                else
                {
                    BuildOthers(rows);
                }
            }
            Refresh();
        }

        private void Open(int index)
        {
            Vector2 position = window.anchoredPosition;
            SGModUIResources.CloseWindow(window.gameObject, Closed);
            editing &= tab == index;
            tab = index;
            Build(position);
        }

        private void Edit()
        {
            editing = !editing;
            Reopen();
        }

        // Rebuilds the tab without the list jumping to the top.
        private void Reopen()
        {
            float scroll = window.GetComponentInChildren<ScrollRect>().verticalNormalizedPosition;
            Open(tab);
            Canvas.ForceUpdateCanvases();
            window.GetComponentInChildren<ScrollRect>().verticalNormalizedPosition = scroll;
        }

        private void BuildPlace(RectTransform rows)
        {
            SGModUIResources kit = SGModUIResources._;
            if (Catalog.Installed.Count == 0)
            {
                Note(rows, T("none"));
            }
            foreach (Catalog.Type type in Catalog.Installed)
            {
                RectTransform row = SGModUIResources.AddRow(rows, RowHeight);
                kit.CreateImage(row, Picture(type.propIndex), 8f, 4f, 96f, 96f);
                kit.CreateLabel(row, Title(type), 128f, 0f, RowWidth - 128f - 252f, RowHeight, 28f, TextAlignmentOptions.MidlineLeft, true);
                if (editing)
                {
                    kit.CreateButton(row, T("remove"), RowWidth - 240f, 20f, 224f, 64f, () => Choose(type, false));
                }
                else
                {
                    kit.CreateButton(row, T("place"), RowWidth - 240f, 20f, 224f, 64f, () => Place(type.propIndex));
                }
            }
        }

        private static string Title(Catalog.Type type)
        {
            return string.IsNullOrEmpty(type.source) ? type.entry.name : type.entry.name + "\n<size=75%>" + SGModUIResources.Grey + type.source + "</color></size>";
        }

        // The objects from other mods that were not recognized, in case one is a monument.
        private void BuildOthers(RectTransform rows)
        {
            SGModUIResources kit = SGModUIResources._;
            if (Catalog.Others.Count == 0)
            {
                Note(rows, T("others.none"));
            }
            foreach (Catalog.Type type in Catalog.Others)
            {
                RectTransform row = SGModUIResources.AddRow(rows, RowHeight);
                kit.CreateImage(row, Picture(type.propIndex), 8f, 4f, 96f, 96f);
                kit.CreateLabel(row, Title(type), 128f, 0f, RowWidth - 128f - 316f, RowHeight, 28f, TextAlignmentOptions.MidlineLeft, true);
                kit.CreateButton(row, T("add"), RowWidth - 304f, 20f, 288f, 64f, () => Choose(type, true), 26f);
            }
        }

        private void Choose(Catalog.Type type, bool monument)
        {
            Catalog.Choose(type.id, monument);
            Reopen();
        }

        private void BuildCity(RectTransform rows)
        {
            SGModUIResources kit = SGModUIResources._;
            if (Monuments.All.Count == 0)
            {
                Note(rows, T("city.none"));
            }
            List<Monument> sorted = new List<Monument>(Monuments.All);
            sorted.Sort((a, b) => b.size.CompareTo(a.size));
            foreach (Monument monument in sorted)
            {
                RectTransform row = SGModUIResources.AddRow(rows, RowHeight);
                TextMeshProUGUI label = kit.CreateLabel(row, "", 16f, 0f, RowWidth - 280f, RowHeight, 28f, TextAlignmentOptions.MidlineLeft, true);
                lines.Add((monument, label));
                kit.CreateButton(row, T("see"), RowWidth - 240f, 20f, 224f, 64f, () =>
                {
                    if (monument.go != null)
                    {
                        Metropolis_Camera._.MoveCameraTo(monument.go.transform.position);
                        MonumentCard.Open(monument);
                    }
                });
            }
        }

        private void BuildChart(RectTransform content)
        {
            SGModUIResources kit = SGModUIResources._;
            kit.CreateLabel(content, SGModUIResources.Gold + T("chart.visits") + "</color>     " + SGModUIResources.Green + T("chart.present") + "</color>", 0f, 180f, Width - 96f, 48f, 28f);
            chart = new Chart(content, 0f, 236f, Width - 96f, Height - 168f - 236f);
            months = -1;
        }

        private static void Note(RectTransform rows, string text)
        {
            RectTransform row = SGModUIResources.AddRow(rows, RowHeight);
            SGModUIResources._.CreateLabel(row, text, 16f, 0f, RowWidth - 32f, RowHeight, 28f, TextAlignmentOptions.MidlineLeft, true);
        }

        // The thumbnail the game has already made for its list of objects.
        private static Sprite Picture(int propIndex)
        {
            Transform button = MainInterface._.propsUIRectTransform.Find("prop_" + propIndex);
            return button != null && button.TryGetComponent(out Image image) ? image.sprite : null;
        }

        private void Place(int propIndex)
        {
            SGModUIResources.CloseWindow(window.gameObject, Closed);
            ToolManager tools = ToolManager._;
            tools.CloseTools();
            tools.placementMode = 0; // One at a time: the game remembers whether they were last placed in a group or in a row
            tools.drawingRow = false;
            // The placing tool is inside the recreation menu and only works while it is open:
            // it is opened by its props tab and the monument's button is pressed, as the player would do.
            tools.lastLeisureButton = tools.leisureParent.transform.Find("Props").GetComponent<Button>();
            tools.SwitchTool("Recreation");
            Transform button = MainInterface._.propsUIRectTransform.Find("prop_" + propIndex);
            if (button != null)
            {
                button.GetComponent<Button>().onClick.Invoke();
            }
            else
            {
                tools.propTool.enabled = true;
                tools.propTool.SelectNewPropType(propIndex);
            }
        }

        private void Update()
        {
            if (window == null || Time.unscaledTime < nextRefresh)
            {
                return;
            }
            if (shown != Monuments.All.Count)
            {
                Vector2 position = window.anchoredPosition;
                SGModUIResources.CloseWindow(window.gameObject, Closed);
                Build(position);
                return;
            }
            Refresh();
        }

        private void Refresh()
        {
            nextRefresh = Time.unscaledTime + 1f;
            int now = 0;
            int month = 0;
            foreach (Monument monument in Monuments.All)
            {
                Monuments.Refresh(monument);
                now += monument.Present;
                month += monument.visitsThisMonth;
            }
            foreach ((Monument monument, TextMeshProUGUI label) in lines)
            {
                string state = monument.place.capacity == 0
                    ? SGModUIResources.Red + T(monument.gates.Count == 0 && monument.place.node < 0 ? "noroad" : "noroom") + "</color>"
                    : T("line").Replace("{0}", monument.Present.ToString()).Replace("{1}", monument.place.capacity.ToString())
                        .Replace("{2}", monument.visitsThisMonth.ToString("N0")).Replace("{3}", monument.visitsLastMonth.ToString("N0"));
                label.text = monument.Name + "\n<size=85%>" + state + "</size>";
            }
            if (chart != null && months != Monuments.VisitHistory.Count)
            {
                months = Monuments.VisitHistory.Count;
                chart.Show((Monuments.PresentHistory, ColorManager._.lightGreenSG), (Monuments.VisitHistory, ColorManager._.lightGoldSG));
            }
            summary.text = tab == 3 ? T("others.help") : editing ? T("edit.help") : T("summary").Replace("{0}", now.ToString("N0")).Replace("{1}", month.ToString("N0")).Replace("{2}", SG.MetroDollar(Monuments.LastIncome));
        }
    }
}
