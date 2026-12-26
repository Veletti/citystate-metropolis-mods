using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace CityMonuments
{
    // A month by month line chart, drawn by the same renderer as the game's statistics.
    public class Chart
    {
        private const float Left = 88f;   // For the axis numbers
        private const float Bottom = 44f; // For the months
        private const int MostPoints = 300;
        private const int Lines = 4;

        private readonly UILineGraphRenderer graph;
        private readonly TextMeshProUGUI[] scale = new TextMeshProUGUI[Lines + 1];
        private readonly TextMeshProUGUI from;
        private readonly TextMeshProUGUI empty;

        public Chart(Transform owner, float x, float y, float width, float height)
        {
            SGModUIResources kit = SGModUIResources._;
            float plotWidth = width - Left - 8f;
            float plotHeight = height - Bottom - 16f;
            for (int i = 0; i <= Lines; i++)
            {
                float line = y + 16f + plotHeight * i / Lines;
                Image grid = kit.CreateImage(owner, null, x + Left, line - 1f, plotWidth, 2f);
                grid.preserveAspect = false;
                grid.color = new Color(1f, 1f, 1f, i == Lines ? 0.35f : 0.1f);
                scale[i] = kit.CreateLabel(owner, "", x, line - 16f, Left - 12f, 32f, 24f, TextAlignmentOptions.MidlineRight);
            }
            graph = new GameObject("Graph", typeof(RectTransform), typeof(CanvasRenderer), typeof(UILineGraphRenderer)).GetComponent<UILineGraphRenderer>();
            graph.transform.SetParent(owner, false);
            graph.raycastTarget = false;
            graph.lineWidth = 4f;
            SGModUIResources.Place(graph, x + Left, y + 16f, plotWidth, plotHeight);
            from = kit.CreateLabel(owner, "", x + Left, y + height - Bottom + 8f, plotWidth / 2f, 32f, 24f);
            kit.CreateLabel(owner, Loc._.Text("citymonuments.now"), x + Left + plotWidth / 2f, y + height - Bottom + 8f, plotWidth / 2f, 32f, 24f, TextAlignmentOptions.MidlineRight);
            empty = kit.CreateLabel(owner, "", x + Left, y + 16f, plotWidth, plotHeight, 28f, TextAlignmentOptions.Center, true);
        }

        public void Show(params (List<float> values, Color color)[] series)
        {
            graph.ClearSeries();
            int months = 0;
            float highest = 0f;
            foreach ((List<float> values, Color _) in series)
            {
                months = Mathf.Max(months, values.Count);
                foreach (float value in values)
                {
                    highest = Mathf.Max(highest, value);
                }
            }
            float top = Round(highest);
            for (int i = 0; i <= Lines; i++)
            {
                scale[i].text = (top * (Lines - i) / Lines).ToString("N0");
            }
            from.text = months < 2 ? "" : Loc._.Text("citymonuments.ago").Replace("{0}", months.ToString("N0"));
            empty.text = months < 2 ? Loc._.Text("citymonuments.nodata") : "";
            for (int i = 0; i < series.Length && months >= 2; i++)
            {
                float[] points = Points(series[i].values);
                for (int j = 0; j < points.Length; j++)
                {
                    points[j] *= 100f / top; // The renderer goes from 0 to 100
                }
                graph.AddSeries(i, "", series[i].color, points);
            }
        }

        // A round maximum that divides well by four: 4, 8, 20, 40, 80, 200...
        public static float Round(float highest)
        {
            for (float step = 4f; ; step *= 10f)
            {
                foreach (float times in new[] { 1f, 2f, 5f })
                {
                    if (step * times >= highest)
                    {
                        return step * times;
                    }
                }
            }
        }

        // With many months, each group is merged into its average: more points than pixels cannot be seen.
        public static float[] Points(List<float> values)
        {
            if (values.Count <= MostPoints)
            {
                return values.ToArray();
            }
            float[] points = new float[MostPoints];
            for (int i = 0; i < MostPoints; i++)
            {
                int start = (int)((long)i * values.Count / MostPoints);
                int end = (int)((long)(i + 1) * values.Count / MostPoints);
                float sum = 0f;
                for (int j = start; j < end; j++)
                {
                    sum += values[j];
                }
                points[i] = sum / (end - start);
            }
            return points;
        }
    }
}
