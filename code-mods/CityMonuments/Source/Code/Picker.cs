using UnityEngine;

namespace CityMonuments
{
    // Which monument is under the mouse.
    public static class Picker
    {
        private const float Behind = 1f; // The base is at ground level: the terrain may be slightly in front

        // limit: how far away the first thing the game finds is (ground, building...). A monument behind it does not count.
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
                // A statue is so thin that its box is enough; a building has gaps and spires: it is checked triangle by triangle.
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
