namespace RoofCorners
{
    // Pure rules, without Unity, so they can be tested outside the game.
    //
    // Axes. LotGrid: lotRotation = LookRotation(moveX) and moveZ = up x moveX. So, in an unrotated block,
    // +Z of the block is one more cell in x (+i) and +X of the block is one more cell in z (+j).
    // Kit: game (x, y, z) = Blender (-x, z, -y). So, unrotated: W = +j, S = +i, E = -j, N = -i.
    // Matches LotBuilding.bitwiseData (free side bits 1 = +j, 2 = +i, 4 = -j, 8 = -i):
    //   I turn 0 = bit 1 = open to W;  L turn 0 = bits 1 and 2 = open to W and S;  U turn 0 = bits 1, 2 and 8 = W, S and N.
    // Each turn in the game is 90 degrees: +i becomes +j and +j becomes -i (in Blender, seen from above, E becomes S).
    internal static class CornerRule
    {
        internal const byte ShapeL = 1;
        internal const byte ShapeI = 3;
        internal const byte ShapeO = 4;

        // Corners in Blender, in the order the game's turn goes through them: SE -> SW -> NW -> NE -> SE.
        internal const int SE = 0;
        internal const int SW = 1;
        internal const int NW = 2;
        internal const int NE = 3;

        internal static bool Handles(byte shape)
        {
            return shape == ShapeL || shape == ShapeI || shape == ShapeO;
        }

        // Diagonal cell that touches that corner of the block, with the block rotated.
        internal static void Diagonal(int corner, int rotation, out int di, out int dj)
        {
            switch ((corner + rotation) & 3)
            {
                case SE: di = 1; dj = -1; return;
                case SW: di = 1; dj = 1; return;
                case NW: di = -1; dj = 1; return;
                default: di = -1; dj = -1; return;
            }
        }

        // L: the inner corner can only be at NE. Odd = empty; the pair 0-2 or 1-3 that the game chose is kept.
        internal static byte SubSetL(byte chosen, bool northEast)
        {
            return (byte)((chosen & 2) | (northEast ? 1 : 0));
        }

        internal static byte SubSetI(bool southEast, bool northEast)
        {
            return (byte)((southEast ? 1 : 0) | (northEast ? 2 : 0));
        }

        // O: empty has one bit per empty corner (1 << SE, etc.) with the block unrotated. Returns sub-set and turn.
        // Blocks: 0 none, 1 SE, 2 SE and NE, 3 SE and NW. With three or four empty ones, two adjacent ones are covered.
        internal static byte SubSetO(int empty, out int turn)
        {
            turn = 0;
            empty &= 15;
            if (empty == 0)
            {
                return 0;
            }
            for (int t = 0; t < 4; t++)
            {
                if (empty == 1 << t)
                {
                    turn = t;
                    return 1;
                }
            }
            if (empty == ((1 << SE) | (1 << NW)) || empty == ((1 << SW) | (1 << NE)))
            {
                turn = (empty & (1 << SE)) != 0 ? 0 : 1;
                return 3;
            }
            for (int t = 0; t < 4; t++)
            {
                int pair = (1 << t) | (1 << ((t + 3) & 3));
                if ((empty & pair) == pair)
                {
                    turn = t;
                    return 2;
                }
            }
            return 0;
        }
    }
}
