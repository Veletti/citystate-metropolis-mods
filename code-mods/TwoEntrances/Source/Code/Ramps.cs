using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using Dreamteck.Splines;
using HarmonyLib;
using UnityEngine;

namespace TwoEntrances
{
    // Un sitio donde puede ir la rampa del parking.
    public class Ramp
    {
        public int side;            // 0 calle actual de la parcela, 1 fondo, 2 y 3 costados

        public int x;               // Columna, contada ya desde esa calle

        public Vector3 edge;        // Borde de la parcela, junto a la calle

        public Vector3 building;    // Primera casilla de edificio que encuentra el coche
    }

    // El juego solo sabe meter coches por la calle a la que mira la parcela. Para llevar la rampa a otra calle se gira la
    // parcela: las mismas casillas y los mismos bloques, contados desde la calle nueva. El edificio no se mueve.
    // Como es una parcela normal del juego, se guarda con la partida y sigue funcionando sin el mod.
    public static class Ramps
    {
        private static readonly Dictionary<int, float> working = new Dictionary<int, float>(); // Hasta cuándo, como mucho

        private static readonly MethodInfo UpdateBitwise = AccessTools.Method(typeof(LotParking), "UpdateBitwise");

        private static readonly MethodInfo CombineParking = AccessTools.Method(typeof(LotUnit), "CombineParking");

        private static readonly AccessTools.FieldRef<Census, bool> Rebuilding = AccessTools.FieldRefAccess<Census, bool>("rebuildingMesh");

        private static readonly MethodInfo WipeMeshData = AccessTools.Method(typeof(LotUnit), "WipeMeshData");

        public static void Clear()
        {
            working.Clear();
        }

        public static bool Working(LotUnit lot)
        {
            return working.TryGetValue(lot.data.lotIndex, out float until) && Time.unscaledTime < until;
        }

        public static void Removed(LotUnit lot)
        {
            working.Remove(lot.data.lotIndex);
        }

        // ---------- Sitios posibles ----------

        public static List<Ramp> Possible(LotUnit lot)
        {
            List<Ramp> ramps = new List<Ramp>();
            for (int side = 0; side < 4; side++)
            {
                ramps.AddRange(Possible(lot, side));
            }
            return ramps;
        }

        public static List<Ramp> Possible(LotUnit lot, int side)
        {
            List<Ramp> ramps = new List<Ramp>();
            int width = side < 2 ? lot.data.xSize : lot.data.zSize;
            int depth = side < 2 ? lot.data.zSize : lot.data.xSize;
            Vector3 outward = -Inward(lot.data, side);
            for (int x = 0; x < width; x++)
            {
                LotTile front = TileFrom(lot, side, x, 0);
                if (!front.exists)
                {
                    continue;
                }
                LotTile building = default;
                for (int z = 0; z < depth && !building.exists; z++)
                {
                    LotTile tile = TileFrom(lot, side, x, z);
                    if (tile.exists && tile.type == (byte)TileType.Building)
                    {
                        building = tile;
                    }
                }
                Vector3 edge = front.position + outward * 0.5f;
                edge.y = lot.SurfaceHeight(edge);
                bool street = side == 0
                    ? LotParking.MeetsRoad(lot, front)
                    : TouchesStreet(front.position, outward.normalized) && Entrances.RoadBeside(edge, outward.normalized) != null;
                if (building.exists && street)
                {
                    ramps.Add(new Ramp { side = side, x = x, edge = edge, building = building.position });
                }
            }
            return ramps;
        }

        // La prueba de LotParking.MeetsRoad, hacia cualquier lado.
        private static bool TouchesStreet(Vector3 tile, Vector3 outward)
        {
            for (float reach = 1f; reach <= 4f; reach += 1.5f)
            {
                Vector3 above = tile + outward * (LotManager._.cellSize / 2f + reach) + Vector3.up * 200f;
                if (Physics.Raycast(above, Vector3.down, 400f, Raycaster._.roadsSidewalks))
                {
                    return true;
                }
            }
            return false;
        }

        // De la calle de ese lado hacia dentro, con el largo de una casilla.
        internal static Vector3 Inward(LotData data, int side)
        {
            switch (side)
            {
                case 1: return -data.moveZ;
                case 2: return Flat(data.moveX);
                case 3: return -Flat(data.moveX);
                default: return data.moveZ;
            }
        }

        // La casilla (x, z) contada desde la calle de ese lado.
        private static LotTile TileFrom(LotUnit lot, int side, int x, int z)
        {
            (int oldX, int oldZ) = Before(side, x, z, lot.data.xSize, lot.data.zSize);
            return lot.GetTileAt(oldX, oldZ);
        }

        internal static (int, int) Before(int side, int x, int z, int xSize, int zSize)
        {
            switch (side)
            {
                case 1: return (xSize - 1 - x, zSize - 1 - z);
                case 2: return (z, zSize - 1 - x);
                case 3: return (xSize - 1 - z, x);
                default: return (x, z);
            }
        }

        internal static (int, int) After(int side, int x, int z, int xSize, int zSize)
        {
            switch (side)
            {
                case 1: return (xSize - 1 - x, zSize - 1 - z);
                case 2: return (zSize - 1 - z, x);
                case 3: return (z, xSize - 1 - x);
                default: return (x, z);
            }
        }

        // ---------- Girar la parcela ----------

        // La parcela pasa a mirar a la calle de ese lado. Solo cambia cómo se cuentan las casillas.
        internal static void Turn(LotData data, int side)
        {
            if (side == 0)
            {
                return;
            }
            int xSize = data.xSize;
            int zSize = data.zSize;
            Vector3 moveX = side == 1 ? -data.moveX : side == 2 ? -data.moveZ : data.moveZ;
            Vector3 moveZ = Inward(data, side);
            // Cada pieza guarda su giro respecto a la parcela: se compensa para que siga mirando a donde miraba.
            int quarters = side == 1 ? 2 : Mathf.RoundToInt(Vector3.SignedAngle(Flat(data.moveX), Flat(moveX), Vector3.up) / 90f);

            LotTile[,] grid = side == 1 ? new LotTile[xSize, zSize] : new LotTile[zSize, xSize];
            for (int x = 0; x < xSize; x++)
            {
                for (int z = 0; z < zSize; z++)
                {
                    LotTile tile = data.grid[x, z];
                    (int newX, int newZ) = After(side, x, z, xSize, zSize);
                    if (tile.exists)
                    {
                        tile.x = (sbyte)newX;
                        tile.z = (sbyte)newZ;
                        for (int level = 0; level < tile.rotation.Length; level++)
                        {
                            tile.rotation[level] = Compensate(tile.rotation[level], quarters);
                        }
                    }
                    grid[newX, newZ] = tile;
                }
            }
            for (int i = 0; i < data.blockData.Length; i++)
            {
                BlockData block = data.blockData[i];
                (int newX, int newZ) = After(side, block.x, block.z, xSize, zSize);
                block.x = (sbyte)newX;
                block.z = (sbyte)newZ;
                block.rotationY = Compensate(block.rotationY, quarters);
                data.blockData[i] = block;
            }
            data.grid = grid;
            data.xSize = grid.GetLength(0);
            data.zSize = grid.GetLength(1);
            data.moveX = moveX;
            data.moveZ = moveZ;
            data.lotRotation = Quaternion.LookRotation(Flat(moveX), Vector3.up);
            data.entranceX = (0, 0);
            data.curb = null;
        }

        private static byte Compensate(byte rotation, int quarters)
        {
            return (byte)(((rotation - quarters) % 4 + 4) % 4);
        }

        private static Vector3 Flat(Vector3 vector)
        {
            return new Vector3(vector.x, 0f, vector.z);
        }

        // ---------- Mover la rampa ----------

        public static bool Move(LotUnit lot, Ramp ramp)
        {
            Entrance entrance = Entrances.GetOrAdd(lot);
            if (ramp.side != 0)
            {
                if (entrance.home == Vector3.zero)
                {
                    entrance.home = lot.data.moveZ;
                }
                KeepPeople(lot, entrance);
            }
            int before = entrance.carX;
            int column = lot.data.entranceX.Item1;
            entrance.carX = ramp.x;
            if (Apply(lot, entrance, ramp.side))
            {
                return true;
            }
            // Sin calle no hay rampa: todo como estaba.
            entrance.carX = ramp.side == 0 ? before : column;
            Apply(lot, entrance, Back(ramp.side), undo: true);
            return false;
        }

        // Quita lo elegido para este edificio y lo deja mirando a su calle de siempre.
        public static void Reset(LotUnit lot, Entrance entrance)
        {
            int side = entrance.home == Vector3.zero ? 0 : SideFacing(lot.data, entrance.home);
            Entrances.Remove(lot);
            if (lot.RequireUndergroundParking())
            {
                Apply(lot, null, side, undo: true);
            }
            else
            {
                StartRedraw(lot, dig: false);
            }
        }

        // El jugador ha elegido por dónde entran los peatones: camino hasta esa puerta, y ventanas en las demás.
        public static void DrawDoor(LotUnit lot)
        {
            Entrance entrance = Entrances.Get(lot);
            if (lot.RequireUndergroundParking())
            {
                if (entrance.carX < 0)
                {
                    entrance.carX = lot.data.entranceX.Item1; // La rampa se queda donde está
                }
                Apply(lot, entrance, 0);
                return;
            }
            // Con aparcamiento en superficie no se toca su trazado.
            List<Vector3> paved = Paved(lot.data);
            PavePath(lot);
            ClearTrees(lot, paved);
            StartRedraw(lot, dig: false);
        }

        // Al cargar la ciudad, el juego dibuja los edificios antes de que el mod sepa qué puerta tienen.
        public static void ShowDoor(LotUnit lot)
        {
            Entrance entrance = Entrances.Get(lot);
            if (entrance != null && entrance.walkSide >= 0 && lot.data.state == LotState.Built && !lot.isHouse && !Working(lot))
            {
                PavePath(lot); // En las ciudades guardadas con versiones anteriores, el camino podía cortarse
                ClearWay.Of(lot)?.ClearTrees();
                StartRedraw(lot, dig: false);
            }
        }

        // El jugador ha aplicado un rediseño: el juego acaba de repartir el suelo de nuevo, y aún no lo ha dibujado.
        public static void Redesigned(LotUnit lot)
        {
            if (Entrances.Get(lot) != null)
            {
                Entrances.Forget();
                PavePath(lot);
            }
        }

        // El juego puede rehacer la parcela (al rediseñarla, por ejemplo) y volver a contarla desde la calle original.
        public static void Follow(LotUnit lot)
        {
            try
            {
                FollowFront(lot);
            }
            catch (Exception exception)
            {
                TwoEntrancesMod.Report(exception);
            }
        }

        private static void FollowFront(LotUnit lot)
        {
            Entrance entrance = Entrances.Get(lot);
            if (entrance == null || lot.data.state != LotState.Built)
            {
                return;
            }
            if (entrance.front == Vector3.zero)
            {
                Entrances.Remember(lot, entrance); // Guardado con la versión 0.1
            }
            int side = SideFacing(lot.data, entrance.front);
            if (side != 0)
            {
                Entrances.Reread(lot, entrance);
                if (entrance.carX >= 0 && lot.RequireUndergroundParking() && Possible(lot, side).Count > 0 && !Working(lot))
                {
                    int column = lot.data.entranceX.Item1;
                    if (!Apply(lot, entrance, side))
                    {
                        entrance.carX = column;
                        Apply(lot, entrance, Back(side), undo: true);
                    }
                    return;
                }
                entrance.carX = -1;
                entrance.home = Vector3.zero;
                Entrances.Remember(lot, entrance);
            }
            if (entrance.carX >= 0 && lot.RequireUndergroundParking())
            {
                ClearTrees(lot);
            }
            // Al ampliar el edificio, el juego vuelve a repartir el suelo y puede borrar el camino.
            if (entrance.walkSide >= 0 && !lot.isHouse && !Working(lot) && PavePath(lot))
            {
                ClearWay.Of(lot)?.ClearTrees();
                StartRedraw(lot, dig: false);
            }
        }

        private static int Back(int side)
        {
            return side == 2 ? 3 : side == 3 ? 2 : side;
        }

        private static int SideFacing(LotData data, Vector3 inward)
        {
            int best = 0;
            float most = float.MinValue;
            for (int side = 0; side < 4; side++)
            {
                float dot = Vector3.Dot(Inward(data, side), inward);
                if (dot > most + 0.01f)
                {
                    most = dot;
                    best = side;
                }
            }
            return best;
        }

        // Al llevarse los coches a otra calle, los vecinos se quedan con la puerta que ya tenían.
        private static void KeepPeople(LotUnit lot, Entrance entrance)
        {
            if (entrance.walkSide >= 0)
            {
                return;
            }
            Vector3 position = LotManager.parking.WalkerDoor(lot, 0f, out _);
            Door nearest = null;
            foreach (Door door in Entrances.PossibleDoors(lot))
            {
                if (door.side == 0 && (nearest == null || Utils.Distance2D(position, door.position) < Utils.Distance2D(position, nearest.position)))
                {
                    nearest = door;
                }
            }
            if (nearest != null)
            {
                Entrances.SetDoor(lot, nearest);
            }
        }

        // Los mismos pasos que da el juego al rediseñar una parcela ya construida, sin tocar plantas ni vecinos.
        private static bool Apply(LotUnit lot, Entrance entrance, int side, bool undo = false)
        {
            LotData data = lot.data;
            Turn(data, side);
            List<Vector3> paved = Paved(data);
            for (int x = 0; x < data.xSize; x++)
            {
                for (int z = 0; z < data.zSize; z++)
                {
                    data.grid[x, z].buildingEntrance = false;
                }
            }
            if (entrance != null)
            {
                Entrances.Reread(lot, entrance);
                Entrances.Remember(lot, entrance);
            }
            Entrances.Forget();
            float height = data.height;
            lot.DesignParking(); // Las piezas de la entrada las pone el redibujado
            data.height = height;
            PavePath(lot);
            bool street = LotManager._.LookForNewRoadAccess(lot);
            if (!street)
            {
                if (side != 0 && !undo)
                {
                    return false; // Quien llama lo deshace, y entonces se redibuja
                }
                RoadManager._.GetRoadAndPercentAccessToLot(lot);
            }
            LotManager.parking.SetHeights(lot, vacant: false);
            Entrances.Forget();
            ClearTrees(lot, paved);
            PlantTrees(lot, paved);
            StartRedraw(lot, dig: true);
            return true;
        }

        private static List<Vector3> Paved(LotData data)
        {
            List<Vector3> paved = new List<Vector3>();
            foreach (LotTile tile in data.grid)
            {
                if (tile.exists && IsPaved(tile))
                {
                    paved.Add(tile.position);
                }
            }
            return paved;
        }

        private static void StartRedraw(LotUnit lot, bool dig)
        {
            working[lot.data.lotIndex] = Time.unscaledTime + 60f;
            World._.StartCoroutine(Redraw(lot, lot.data.lotIndex, dig));
        }

        private static bool IsPaved(LotTile tile)
        {
            return tile.type >= (byte)TileType.ParkingSlot && tile.type <= (byte)TileType.WalkingAccess;
        }

        // El juego pone el camino hasta la puerta que él elige: aquí, hasta la del jugador. Las plazas de aparcamiento que
        // quedan justo delante dejan de serlo; los carriles se respetan, porque llevan a las demás. Dice si ha cambiado algo.
        private static bool PavePath(LotUnit lot)
        {
            Door door = Entrances.GetDoor(lot);
            if (door == null)
            {
                return false;
            }
            bool changed = false;
            foreach (LotTile tile in lot.data.grid)
            {
                if (tile.exists && OnPath(door, tile.x, tile.z) && tile.type != (byte)TileType.WalkingAccess
                    && tile.type != (byte)TileType.ParkingAccess && lot.CanPave(tile, building: false))
                {
                    lot.SetTileType(tile, TileType.WalkingAccess, userSet: false, overrideUser: true);
                    changed = true;
                }
            }
            UpdateBitwise.Invoke(LotManager.parking, new object[] { lot });
            return changed;
        }

        // Las casillas entre la puerta y la calle. Locate ya ha comprobado que no hay edificio por medio.
        internal static bool OnPath(Door door, int x, int z)
        {
            switch (door.side)
            {
                case 0: return x == door.x && z < door.z;
                case 1: return x == door.x && z > door.z;
                case 2: return z == door.z && x < door.x;
                default: return z == door.z && x > door.x;
            }
        }

        private static IEnumerator Redraw(LotUnit lot, int index, bool dig)
        {
            // El juego redibuja los edificios de uno en uno. Si mientras se espera el turno este se derriba o entra en obras, no hay
            // nada que dibujar, y pedirlo dejaría la cola del juego parada para todos.
            while (Rebuilding(Census._))
            {
                yield return null;
            }
            if (lot == null || lot.data.state != LotState.Built)
            {
                working.Remove(index);
                yield break;
            }
            yield return Census._.RebuildBuildingMesh(lot);
            if (dig && lot != null)
            {
                yield return Dig(lot);
            }
            working.Remove(index);
        }

        // Como LotUnit.TerraformUnderParkingLot: baja el terreno que asome por encima del suelo nuevo.
        private static IEnumerator Dig(LotUnit lot)
        {
            yield return (IEnumerator)CombineParking.Invoke(lot, null);
            if (lot.parkingParent.GetComponent<MeshFilter>().sharedMesh == null)
            {
                yield break;
            }
            Collider collider = lot.GetComponent<Collider>();
            HashSet<Terrain> terrains = new HashSet<Terrain>();
            foreach (SplinePoint point in lot.lotSpline.GetPoints())
            {
                terrains.Add(TerrainManager._.GetTerrainFromWorldPosition(point.position));
            }
            collider.enabled = false;
            List<TerrainBlendTask> tasks = new List<TerrainBlendTask>();
            foreach (Terrain terrain in terrains)
            {
                TerrainBlendTask task = new TerrainBlendTask(terrain, new List<GameObject> { lot.parkingParent }, 4, 0.1f, GroundType.NoPaint,
                    preserveFlora: true, paintOnly: false, digginOnly: true) { paved = true };
                TerrainBlend._.Terraform(task);
                tasks.Add(task);
            }
            float limit = Time.unscaledTime + 20f;
            while (tasks.Exists(task => !task.isCompleted) && Time.unscaledTime < limit)
            {
                yield return null;
            }
            if (lot == null)
            {
                yield break; // Demolido mientras tanto
            }
            collider.enabled = true;
            LotParking.DigUnderBentEdges(new List<LotUnit> { lot });
            WipeMeshData.Invoke(lot, new object[] { lot.parkingParent });
        }

        // ---------- Árboles ----------

        // Quita los árboles plantados sobre la rampa, y sobre los caminos que no estaban antes.
        public static void ClearTrees(LotUnit lot, List<Vector3> pavedBefore = null)
        {
            ClearWay.Of(lot)?.ClearTrees();
            if (lot.data.halfCells != null)
            {
                foreach (Vector3 point in lot.data.halfCells)
                {
                    if (LotParking.OnWayToCurb(lot, point))
                    {
                        FloraMatrix._.ClearFloraAtWorldPosition(point);
                    }
                }
            }
            foreach (LotTile tile in lot.data.grid)
            {
                bool ramp = tile.type == (byte)TileType.ParkingAccess;
                bool newPath = pavedBefore != null && tile.type == (byte)TileType.WalkingAccess && !pavedBefore.Contains(tile.position);
                if (!tile.exists || (!ramp && !newPath))
                {
                    continue;
                }
                for (float x = -1f; x <= 1f; x += 0.25f)
                {
                    for (float z = -1f; z <= 1f; z += 0.25f)
                    {
                        Vector3 point = tile.position + lot.data.moveX * (x * 0.7f) + lot.data.moveZ * (z * 0.7f);
                        ClearTree(lot, tile, point);
                    }
                }
            }
        }

        // El árbol plantado en la celda de este punto, y dónde está de verdad.
        internal static bool TreeAt(Vector3 point, out Vector3 tree)
        {
            tree = default;
            int cell = FloraMatrix.CellAt(point, out TerrainID terrain);
            byte type = terrain.cellPrototype[cell];
            int index = terrain.cellMatrixIndex[cell];
            if (type == byte.MaxValue || index < 0)
            {
                return false;
            }
            VPIGPackedMatrix matrix = VPIGFloraManager._.objectMatrices[VPIGFloraManager.TypeBase(type) + index];
            tree = new Vector3(matrix.c3x, 0f, matrix.c3z);
            return true;
        }

        private static void ClearTree(LotUnit lot, LotTile tile, Vector3 point)
        {
            if (!TreeAt(point, out Vector3 tree))
            {
                return;
            }
            // La celda de los árboles no coincide con la casilla: se respetan los que están fuera.
            Vector3 offset = new Vector3(tree.x - tile.position.x, 0f, tree.z - tile.position.z);
            float reach = 0.7f * LotManager._.cellSize;
            if (Mathf.Abs(Vector3.Dot(offset, Flat(lot.data.moveX).normalized)) < reach
                && Mathf.Abs(Vector3.Dot(offset, Flat(lot.data.moveZ).normalized)) < reach)
            {
                FloraMatrix._.ClearFloraAtWorldPosition(point);
            }
        }

        // Donde estaba la rampa vuelve a haber jardín, y el juego solo planta al construir.
        private static void PlantTrees(LotUnit lot, List<Vector3> paved)
        {
            foreach (Vector3 position in paved)
            {
                if (LotParking.TileAt(lot, position, out int x, out int z) >= 0 && lot.GetTileAt(x, z).type == (byte)TileType.Tree)
                {
                    Vector3 point = position;
                    point.y = Raycaster._.GetTerrainHeightAt(point);
                    FloraMatrix._.SetFloraAtWorldPosition(FloraMatrix._.GetUrbanFlora(lot, point, isParkingFlora: false), point);
                }
            }
        }
    }
}
