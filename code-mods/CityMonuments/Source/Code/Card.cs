using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace CityMonuments
{
    // La ficha de un monumento, que sale al hacer clic en él como la de un edificio.
    public class MonumentCard : MonoBehaviour
    {
        private const float Width = 820f;
        private const float Height = 900f;
        private const float Row = 40f;
        private const int Rows = 9;

        private static MonumentCard current;

        private Monument monument;
        private readonly TextMeshProUGUI[] values = new TextMeshProUGUI[Rows];
        private Chart chart;
        private int months = -1;
        private float nextRefresh;

        private static string T(string key)
        {
            return Loc._.Text("citymonuments." + key);
        }

        public static void Open(Monument monument)
        {
            Close();
            if (Census._.gameObject.activeSelf)
            {
                Census._.ClosePanel(); // Una ficha cada vez
            }
            SGModUIResources kit = SGModUIResources._;
            RectTransform window = kit.CreateWindow(monument.Name, Width, Height, out RectTransform content);
            window.anchoredPosition = Beside(window);
            MonumentCard card = window.gameObject.AddComponent<MonumentCard>();
            card.monument = monument;
            current = card;
            float inside = Width - 96f;
            string[] labels = T("card.labels").Split('\n');
            for (int i = 0; i < Rows; i++) // Una etiqueta por línea: en una sola, un texto largo se llevaba por delante los siguientes
            {
                kit.CreateLabel(content, i < labels.Length ? labels[i] : "", 0f, Row * i, inside * 0.68f, Row, 28f);
                card.values[i] = kit.CreateLabel(content, "", inside * 0.68f, Row * i, inside * 0.32f, Row, 28f, TextAlignmentOptions.MidlineRight);
            }
            kit.CreateLabel(content, SGModUIResources.Gold + T("chart.visits") + "</color>", 0f, Row * Rows + 8f, inside, 40f, 28f);
            card.chart = new Chart(content, 0f, Row * Rows + 52f, inside, Height - 168f - Row * Rows - 52f);
            card.Refresh();
        }

        public static void Close()
        {
            if (current != null)
            {
                SGModUIResources.CloseWindow(current.gameObject);
                current = null;
            }
        }

        // Al lado del ratón, sin salirse de la pantalla ni tapar el monumento.
        private static Vector2 Beside(RectTransform window)
        {
            RectTransform parent = (RectTransform)window.parent;
            Canvas canvas = parent.GetComponentInParent<Canvas>().rootCanvas;
            Camera camera = canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;
            RectTransformUtility.ScreenPointToLocalPointInRectangle(parent, Input.mousePosition, camera, out Vector2 mouse);
            Rect area = parent.rect;
            float aside = mouse.x < area.center.x ? Width / 2f + 120f : -Width / 2f - 120f;
            Vector2 middle = mouse + new Vector2(aside, 0f);
            middle.x = Mathf.Clamp(middle.x, area.xMin + Width / 2f, Mathf.Max(area.xMin + Width / 2f, area.xMax - Width / 2f));
            middle.y = Mathf.Clamp(middle.y, area.yMin + Height / 2f, Mathf.Max(area.yMin + Height / 2f, area.yMax - Height / 2f));
            return middle - area.center; // Las ventanas se anclan al centro
        }

        private void Update()
        {
            if (!Monuments.All.Contains(monument))
            {
                Close(); // Lo han demolido
            }
            else if (Time.unscaledTime >= nextRefresh)
            {
                Refresh();
            }
        }

        private void Refresh()
        {
            nextRefresh = Time.unscaledTime + 1f;
            Monuments.Refresh(monument);
            float ground = World._.GetAreaDataBilinear(monument.place.position).r * 100f;
            string people = monument.place.capacity == 0
                ? SGModUIResources.Red + T("none.short") + "</color>"
                : T("of").Replace("{0}", monument.Present.ToString()).Replace("{1}", monument.place.capacity.ToString());
            string[] texts =
            {
                people,
                Mathf.Max(0, monument.place.visitors - monument.Present).ToString("N0"),
                monument.visitsThisMonth.ToString("N0"),
                monument.visitsTotal.ToString("N0"),
                monument.Charges ? SG.MetroDollar((double)monument.visitsLastMonth * CityMonumentsMod.Options.ticket) : T("free"),
                Percent(monument.size),
                Percent(monument.popularity),
                CityMonumentsMod.Options.appeal ? Percent(monument.Appeal) : "-",
                ground.ToString("0")
            };
            for (int i = 0; i < Rows; i++)
            {
                values[i].text = texts[i];
            }
            if (months != monument.history.Count)
            {
                months = monument.history.Count;
                chart.Show((monument.history, ColorManager._.lightGoldSG));
            }
        }

        private static string Percent(float share)
        {
            return share > 0f && share < 0.01f ? "< 1 %" : Mathf.RoundToInt(share * 100f) + " %";
        }
    }
}
