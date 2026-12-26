using System.Collections.Generic;
using UnityEngine;

namespace TwoEntrances
{
    // The tool: click a building and then the points offered on it.
    // Blue = pedestrians, orange = parking. Click to go from one building to another, without leaving the tool.
    public class EntranceTool : MonoBehaviour
    {
        private static readonly Color People = new Color(0.25f, 0.65f, 1f);

        private static readonly Color Cars = new Color(1f, 0.55f, 0.1f);

        private const float ClickReach = 6f; // Meters, at most, between the mouse and the point

        private SGModDraw draw;

        private EntranceBar bar;

        private LotUnit lot;

        private LotUnit redrawing;  // Its ramp has just been moved: it is selected again by itself when it is ready

        private bool wantCars;      // The button pressed, which is kept when going from one building to another

        private bool placingCars;   // What is chosen in this one: without underground parking, always pedestrians

        private List<Door> doors = new List<Door>();

        private List<Ramp> ramps = new List<Ramp>();

        internal static string T(string key)
        {
            return Loc._.Text("twoentrances." + key);
        }

        public void Setup(string folder)
        {
            bar = new EntranceBar(folder, this);
        }

        private void OnEnable()
        {
            draw ??= new SGModDraw();
            if (bar == null)
            {
                return; // Just created, before Setup
            }
            bar.Show(true);
            Select(null);
        }

        private void OnDisable()
        {
            draw?.Clear();
            lot = null;
            redrawing = null;
            bar?.Show(false);
        }

        private void Update()
        {
            if (SGInput._.GetSecondaryClick())
            {
                redrawing = null;
                if (lot != null)
                {
                    Select(null);
                }
                else
                {
                    SGModAPI.CloseTool();
                }
                return;
            }
            draw.Clear();
            if (!ReferenceEquals(lot, null) && !Usable(lot))
            {
                Select(null); // Demolished or under construction while choosing
            }
            if (lot == null && redrawing != null && Usable(redrawing))
            {
                Select(redrawing);
            }
            // With the mouse over another building, the click is for that one and not for this one's points.
            bool elsewhere = lot == null || (Raycaster.targetLot != null && Raycaster.targetLot != lot);
            if (lot != null)
            {
                if (placingCars)
                {
                    PickRamp(!elsewhere);
                }
                else
                {
                    PickDoor(!elsewhere);
                }
            }
            if (elsewhere)
            {
                PickLot();
            }
        }

        private static bool Usable(LotUnit candidate)
        {
            return candidate != null && candidate.data != null && candidate.data.state == LotState.Built && candidate.draft == null && !candidate.isHouse && !Ramps.Working(candidate);
        }

        private static bool Clicked()
        {
            return !Raycaster.overUI && SGInput._.GetActionDown(PlayerInputAction.PrimaryAction);
        }

        private void PickLot()
        {
            if (!Clicked() || Raycaster.targetLot == null)
            {
                return;
            }
            if (Usable(Raycaster.targetLot))
            {
                Select(Raycaster.targetLot);
            }
            else
            {
                LotUnit other = Raycaster.targetLot;
                SGModAPI.Notify(T(other.isHouse ? "house" : Ramps.Working(other) ? "working" : "unfinished"));
            }
        }

        private void Select(LotUnit selected)
        {
            lot = selected;
            draw.Clear();
            if (lot != null)
            {
                redrawing = null;
                doors = Entrances.PossibleDoors(lot);
                ramps = Ramps.Possible(lot);
                TwoEntrancesMod.Instance?.Log("Building " + lot.data.lotIndex + ": " + doors.Count + " places for people, " + ramps.Count + " for the ramp");
            }
            Refresh();
        }

        public void Choose(bool cars)
        {
            wantCars = cars;
            Refresh();
        }

        private void Refresh()
        {
            bool canPark = lot == null || (lot.rci != RCI.S && lot.RequireUndergroundParking());
            placingCars = wantCars && canPark;
            string text = lot == null ? (redrawing != null ? "working" : "pick")
                : placingCars ? "pickcars"
                : doors.Count > 0 ? "pickpeople" : "nostreet";
            Entrance entrance = lot == null ? null : Entrances.Get(lot);
            bool canDoor = lot != null && GroundFloorPatch.OneDoor(lot, out _);
            bar.Refresh(T(text), placingCars, canPark, canDoor, canDoor && Portals.Wanted(lot, entrance), entrance != null);
        }

        // The ramp moves and the building is redrawn. Meanwhile another one can be clicked.
        private void WaitFor(LotUnit moved)
        {
            redrawing = moved;
            Select(null);
        }

        private void PickDoor(bool active)
        {
            Door current = Entrances.GetDoor(lot);
            Door nearest = null;
            float best = ClickReach;
            foreach (Door door in doors)
            {
                float distance = CursorDistance(door.position, door.edge);
                if (active && !Raycaster.overUI && distance < best)
                {
                    best = distance;
                    nearest = door;
                }
            }
            foreach (Door door in doors)
            {
                bool chosen = door.IsAt(current);
                draw.Marker(door.edge + Vector3.up * 0.3f, chosen ? Color.white : People, door == nearest || chosen ? 5f : 2.5f);
                if (door == nearest)
                {
                    draw.Line(door.position + Vector3.up * 0.3f, door.edge + Vector3.up * 0.3f, People, 1f);
                }
                if (chosen)
                {
                    draw.Label(door.edge + Vector3.up * 5f, T("people"), Color.white);
                }
            }
            if (nearest == null || !Clicked() || nearest.IsAt(current))
            {
                return;
            }
            if (nearest.side == 0 && lot.RequireUndergroundParking() && nearest.x == lot.data.entranceX.Item1)
            {
                SGModAPI.Notify(T("sameplace"));
                return;
            }
            Entrances.SetDoor(lot, nearest);
            Ramps.DrawDoor(lot);
            SGModAPI.Notify(T("done"));
            WaitFor(lot);
        }

        private void PickRamp(bool active)
        {
            Ramp nearest = null;
            float best = ClickReach;
            foreach (Ramp ramp in ramps)
            {
                float distance = CursorDistance(ramp.edge, ramp.building);
                if (active && !Raycaster.overUI && distance < best)
                {
                    best = distance;
                    nearest = ramp;
                }
            }
            foreach (Ramp ramp in ramps)
            {
                bool chosen = IsCurrent(ramp);
                draw.Marker(ramp.edge + Vector3.up * 0.3f, chosen ? Color.white : Cars, ramp == nearest || chosen ? 5f : 2.5f);
                if (ramp == nearest)
                {
                    draw.Line(ramp.building + Vector3.up * 0.3f, ramp.edge + Vector3.up * 0.3f, Cars, 1f);
                }
                if (chosen)
                {
                    draw.Label(ramp.edge + Vector3.up * 5f, T("cars"), Color.white);
                }
            }
            if (nearest == null || !Clicked() || IsCurrent(nearest))
            {
                return;
            }
            Door door = Entrances.GetDoor(lot);
            if (door != null && Utils.Distance2D(door.edge, nearest.edge) < 1f)
            {
                SGModAPI.Notify(T("sameplace"));
                return;
            }
            SGModAPI.Notify(T(Ramps.Move(lot, nearest) ? "done" : "noramp"));
            WaitFor(lot);
        }

        private bool IsCurrent(Ramp ramp)
        {
            return ramp.side == 0 && ramp.x == lot.data.entranceX.Item1;
        }

        private static float CursorDistance(Vector3 a, Vector3 b)
        {
            Vector3 cursor = Raycaster.hit.point;
            return Mathf.Min(Utils.Distance2D(cursor, a), Utils.Distance2D(cursor, b));
        }

        // Adds the mod's door where the building has none, or removes it if it is not needed.
        public void TogglePortal()
        {
            if (lot == null || !GroundFloorPatch.OneDoor(lot, out Entrance entrance))
            {
                return;
            }
            entrance.portal = Portals.Wanted(lot, entrance) ? 2 : 1;
            Ramps.DrawDoor(lot);
            SGModAPI.Notify(T("done"));
            WaitFor(lot);
        }

        public void ResetLot()
        {
            if (lot == null)
            {
                SGModAPI.Notify(T("pick"));
                return;
            }
            Entrance entrance = Entrances.Get(lot);
            if (entrance == null)
            {
                return;
            }
            Ramps.Reset(lot, entrance);
            SGModAPI.Notify(T("done"));
            WaitFor(lot);
        }
    }
}
