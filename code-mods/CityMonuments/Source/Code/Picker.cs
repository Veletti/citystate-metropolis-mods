using UnityEngine;

namespace CityMonuments
{
    // Qué monumento hay bajo el ratón.
    public static class Picker
    {
        private const float Behind = 1f; // La base está a ras de suelo: el terreno puede quedar un poco por delante

        // limit: a qué distancia está lo primero que el juego encuentra (suelo, edificio...). Un monumento detrás no cuenta.
        public static Monument Under(Ray ray, float limit)
        {
            Monument picked = null;
            float nearest = limit > 0f ? limit + Behind : float.MaxValue;
            foreach (Monument monument in Monuments.All)
            {
                if (monument.go == null)
                {
                    continue;
                }
                Transform transform = monument.go.transform;
                Ray local = new Ray(transform.InverseTransformPoint(ray.origin), transform.InverseTransformDirection(ray.direction));
                Mesh mesh = monument.go.GetComponent<MeshFilter>().sharedMesh;
                if (!mesh.bounds.IntersectRay(local, out float distance) || distance >= nearest)
                {
                    continue;
                }
                // Una estatua es tan fina que basta con su caja; un edificio tiene huecos y puntas: se mira triángulo a triángulo.
                if (monument.size > 0.1f && mesh.isReadable && !Hit(mesh.vertices, mesh.triangles, local, out distance))
                {
                    continue;
                }
                if (distance < nearest)
                {
                    nearest = distance;
                    picked = monument;
                }
            }
            return picked;
        }

        public static bool Hit(Vector3[] vertices, int[] triangles, Ray ray, out float distance)
        {
            distance = float.MaxValue;
            Vector3 origin = ray.origin;
            Vector3 direction = ray.direction;
            for (int i = 0; i + 2 < triangles.Length; i += 3)
            {
                Vector3 corner = vertices[triangles[i]];
                Vector3 a = vertices[triangles[i + 1]] - corner;
                Vector3 b = vertices[triangles[i + 2]] - corner;
                Vector3 p = Vector3.Cross(direction, b);
                float determinant = Vector3.Dot(a, p);
                if (determinant > -1e-9f && determinant < 1e-9f)
                {
                    continue;
                }
                Vector3 from = origin - corner;
                float u = Vector3.Dot(from, p) / determinant;
                if (u < 0f || u > 1f)
                {
                    continue;
                }
                Vector3 q = Vector3.Cross(from, a);
                float v = Vector3.Dot(direction, q) / determinant;
                if (v < 0f || u + v > 1f)
                {
                    continue;
                }
                float t = Vector3.Dot(b, q) / determinant;
                if (t > 0f && t < distance)
                {
                    distance = t;
                }
            }
            return distance < float.MaxValue;
        }
    }
}
