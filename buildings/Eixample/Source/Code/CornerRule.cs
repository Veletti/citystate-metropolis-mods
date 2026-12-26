namespace EixampleCorners
{
    // Reglas puras, sin Unity, para poder probarlas fuera del juego.
    internal static class CornerRule
    {
        internal const byte ShapeL = 1;

        // Lados libres de una L según su giro. Sale de LotBuilding.bitwiseData, donde los bits de lado libre son
        // 1 = +Z, 2 = +X, 4 = -Z, 8 = -X:  3 -> giro 0,  6 -> giro 3,  12 -> giro 2,  9 -> giro 1.
        // sideX y sideZ son +1 o -1 sobre los ejes de la parcela (data.moveX y data.moveZ).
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

        // L con chaflán en los sub-sets pares, L recta en los impares. Las parejas (0,1) planta baja, (2,3) y (4,5)
        // plantas y (6,7) tejado no mezclan nunca unas funciones con otras.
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
