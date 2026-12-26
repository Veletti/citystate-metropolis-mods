using System.IO;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace TwoEntrances
{
    // Los botones de la herramienta, dentro del cajón de mods de la barra de zonas, a la derecha del botón del mod.
    public class EntranceBar
    {
        private const float HelpWidth = 700f;

        private static readonly Color Off = new Color(1f, 1f, 1f, 0.25f);

        private readonly Transform menu;

        private readonly GridLayoutGroup grid;

        private readonly Button people;

        private readonly Button parking;

        private readonly Button portal;

        private readonly Button reset;

        private readonly RectTransform helpBox; // Aparte, para que la cuadrícula de botones no lo encoja

        private readonly TextMeshProUGUI help;

        private readonly GameObject frame; // El mismo marco con el que el juego señala el botón elegido

        public EntranceBar(string folder, EntranceTool tool)
        {
            menu = ToolManager._.modMenus[(int)SGToolMenu.Zoning].transform;
            grid = menu.GetComponent<GridLayoutGroup>();
            SGModUIResources kit = SGModUIResources._;
            people = kit.CreateIconButton(menu, SGModAPI.LoadSprite(Path.Combine(folder, "people.png")), 0f, 0f, 0f, () => tool.Choose(false));
            parking = kit.CreateIconButton(menu, SGModAPI.LoadSprite(Path.Combine(folder, "parking.png")), 0f, 0f, 0f, () => tool.Choose(true));
            portal = kit.CreateIconButton(menu, SGModAPI.LoadSprite(Path.Combine(folder, "door.png")), 0f, 0f, 0f, tool.TogglePortal);
            reset = kit.CreateIconButton(menu, SGModAPI.LoadSprite(Path.Combine(folder, "reset.png")), 0f, 0f, 0f, tool.ResetLot);
            SGModUIResources.SetTooltip(people, EntranceTool.T("people"));
            SGModUIResources.SetTooltip(reset, EntranceTool.T("reset"));
            helpBox = SGModUIResources.CreateContainer(menu, "Help", 0f, 0f, HelpWidth, 100f);
            helpBox.gameObject.AddComponent<LayoutElement>().ignoreLayout = true;
            help = kit.CreateLabel(helpBox, "", 0f, 0f, HelpWidth, 100f, 28f, TextAlignmentOptions.Left, true);
            frame = Object.Instantiate(ToolManager._.proceduralButtonSelector);
            Show(false);
        }

        public void Show(bool visible)
        {
            people.gameObject.SetActive(visible);
            parking.gameObject.SetActive(visible);
            portal.gameObject.SetActive(visible);
            reset.gameObject.SetActive(visible);
            helpBox.gameObject.SetActive(visible);
            frame.SetActive(visible);
        }

        // cars: se están eligiendo los puntos del parking. canPark: este edificio admite rampa. canDoor: tiene un punto de peatones
        // elegido. hasDoor: lleva la puerta del mod.
        public void Refresh(string text, bool cars, bool canPark, bool canDoor, bool hasDoor, bool canReset)
        {
            Enable(parking, canPark);
            Enable(portal, canDoor);
            Enable(reset, canReset);
            SGModUIResources.SetTooltip(portal, EntranceTool.T(!canDoor ? "doorfirst" : hasDoor ? "doorout" : "doorin"));
            SGModUIResources.SetTooltip(parking, EntranceTool.T(canPark ? "cars" : "nogarage"));
            frame.transform.SetParent((cars ? parking : people).transform, false);
            frame.transform.localScale = Vector3.one * (grid.cellSize.x / 128f);
            help.text = text;
            // Detrás de los botones que haya, también los de otros mods.
            int buttons = 0;
            foreach (Transform child in menu)
            {
                if (child.gameObject.activeSelf && child != helpBox)
                {
                    buttons++;
                }
            }
            float left = grid.padding.left + buttons * (grid.cellSize.x + grid.spacing.x) + 16f;
            SGModUIResources.Place(helpBox, left, grid.padding.top, HelpWidth, grid.cellSize.y);
            SGModUIResources.Place(help, 0f, 0f, HelpWidth, grid.cellSize.y);
        }

        private static void Enable(Button button, bool enabled)
        {
            button.interactable = enabled;
            button.targetGraphic.color = enabled ? Color.white : Off;
        }
    }
}
