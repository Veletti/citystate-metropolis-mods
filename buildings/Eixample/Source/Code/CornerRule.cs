namespace EixampleCorners
{
    // Pure rules, without Unity, so they can be tested outside the game.
    internal static class CornerRule
    {
        internal const byte ShapeL = 1;

        // Free sides of an L by its turn. Taken from LotBuilding.bitwiseData, where the free side bits are
        // 1 = +Z, 2 = +X, 4 = -Z, 8 = -X:  3 -> turn 0,  6 -> turn 3,  12 -> turn 2,  9 -> turn 1.
        // sideX and sideZ are +1 or -1 along the lot's axes (data.moveX and data.moveZ).
        internal static bool OpenSides(byte rotation, out int sideX, out int sideZ)
        {
            switch (rotation)
            {
                case 0: sideX = 1; sideZ = 1; return true;
                case 1: sideX = -1; sideZ = 1; return true;
                case 2: sideX = -1; sideZ = -1; return true;
                case 3: sideX = 1; sideZ = -1; return true;
                default: sideX = 0; sideZ = 0; return false;
            }
        }

        // Chamfered L in the even sub-sets, square L in the odd ones. The pairs (0,1) ground floor, (2,3) and (4,5)
        // floors and (6,7) roof never mix one role with another.
        internal static byte SubSet(byte chosen, bool straight)
        {
            return (byte)((chosen & ~1) | (straight ? 1 : 0));
        }

        internal static int Key(int x, int z, byte rotation)
        {
            return ((x & 0xFF) << 16) | ((z & 0xFF) << 8) | rotation;
        }
    }
}
