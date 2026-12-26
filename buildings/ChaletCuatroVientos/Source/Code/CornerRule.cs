namespace RoofCorners
{
    // Reglas puras, sin Unity, para poder probarlas fuera del juego.
    //
    // Ejes. LotGrid: lotRotation = LookRotation(moveX) y moveZ = up x moveX. Por eso, en un bloque sin girar,
    // +Z del bloque es una celda más en x (+i) y +X del bloque es una celda más en z (+j).
    // Kit: juego (x, y, z) = Blender (-x, z, -y). Así, sin girar: W = +j, S = +i, E = -j, N = -i.
    // Coincide con LotBuilding.bitwiseData (bits de lado libre 1 = +j, 2 = +i, 4 = -j, 8 = -i):
    //   I giro 0 = bit 1 = abierta en W;  L giro 0 = bits 1 y 2 = abierta en W y S;  U giro 0 = bits 1, 2 y 8 = W, S y N.
    // Cada giro del juego son 90 grados: +i pasa a +j y +j pasa a -i (en Blender, visto desde arriba, E pasa a S).
    internal static class CornerRule
    {
        internal const byte ShapeL = 1;
        internal const byte ShapeI = 3;
        internal const byte ShapeO = 4;

        // Esquinas en Blender, en el orden en que las recorre el giro del juego: SE -> SW -> NW -> NE -> SE.
        internal const int SE = 0;
        internal const int SW = 1;
        internal const int NW = 2;
        internal const int NE = 3;

        internal static bool Handles(byte shape)
        {
            return shape == ShapeL || shape == ShapeI || shape == ShapeO;
        }

        // Celda en diagonal que toca esa esquina del bloque, con el bloque girado.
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

        // L: el rincón solo puede estar en NE. Impar = vacío; se conserva la pareja 0-2 o 1-3 que eligió el juego.
        internal static byte SubSetL(byte chosen, bool northEast)
        {
            return (byte)((chosen & 2) | (northEast ? 1 : 0));
        }

        internal static byte SubSetI(bool southEast, bool northEast)
        {
            return (byte)((southEast ? 1 : 0) | (northEast ? 2 : 0));
        }

        // O: empty tiene un bit por esquina vacía (1 << SE, etc.) con el bloque sin girar. Devuelve sub-set y giro.
        // Piezas: 0 ninguna, 1 SE, 2 SE y NE, 3 SE y NW. Con tres o cuatro vacías se cubren dos contiguas.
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
