using System;
using System.Text;
using UnityEngine;

namespace TR
{
    /// Draws short text, up to 106 bytes, as a QR code: byte mode, error correction L, versions 1 to 5, mask 0.
    public static class QrCode
    {
        const int Quiet = 4, Format = 0b111011111000100;           // level L with mask 0
        static readonly int[] DataBytes = { 19, 34, 55, 80, 108 }, CheckBytes = { 7, 10, 15, 20, 26 };

        /// One pixel per module with a quiet border, or null if the text is too long.
        public static Texture2D Draw(string text)
        {
            byte[] bytes = Encoding.UTF8.GetBytes(text);
            int v = Array.FindIndex(DataBytes, n => bytes.Length + 2 <= n);
            if (v < 0) return null;
            bool[,] dark = Modules(Codewords(bytes, DataBytes[v], CheckBytes[v]), v + 1);
            int size = dark.GetLength(0), full = size + Quiet * 2;
            var pixels = new Color32[full * full];
            Array.Fill(pixels, new Color32(255, 255, 255, 255));
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                    if (dark[x, y]) pixels[(full - 1 - Quiet - y) * full + Quiet + x] = new Color32(8, 11, 17, 255);
            var picture = new Texture2D(full, full, TextureFormat.RGBA32, false) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
            picture.SetPixels32(pixels);
            picture.Apply(false, true);
            return picture;
        }

        /// Mode 4, the length, the text and padding, then the Reed-Solomon check bytes.
        static byte[] Codewords(byte[] text, int data, int check)
        {
            var all = new byte[data + check];
            all[0] = (byte)(0x40 | text.Length >> 4);
            all[1] = (byte)(text.Length << 4);
            for (int i = 0; i < text.Length; i++)
            {
                all[i + 1] |= (byte)(text[i] >> 4);
                all[i + 2] = (byte)(text[i] << 4);
            }
            for (int i = text.Length + 2, k = 0; i < data; i++, k++) all[i] = (byte)(k % 2 == 0 ? 0xEC : 0x11);

            var generator = new byte[check];
            generator[^1] = 1;
            for (int i = 0, root = 1; i < check; i++, root = Multiply(root, 2))
                for (int j = 0; j < check; j++)
                    generator[j] = (byte)(Multiply(generator[j], root) ^ (j + 1 < check ? generator[j + 1] : 0));

            var rest = new byte[check];
            for (int i = 0; i < data; i++)
            {
                int factor = all[i] ^ rest[0];
                for (int j = 0; j < check; j++) rest[j] = (byte)((j + 1 < check ? rest[j + 1] : 0) ^ Multiply(generator[j], factor));
            }
            rest.CopyTo(all, data);
            return all;
        }

        /// Product in the field of 256 elements that QR codes use.
        static int Multiply(int a, int b)
        {
            int p = 0;
            for (; b > 0; b >>= 1, a = a << 1 ^ (a >> 7) * 0x11D) if ((b & 1) != 0) p ^= a;
            return p;
        }

        static bool[,] Modules(byte[] codewords, int version)
        {
            int size = version * 4 + 17;
            bool[,] dark = new bool[size, size], used = new bool[size, size];
            void Set(int x, int y, bool on) { dark[x, y] = on; used[x, y] = true; }

            for (int i = 0; i < size; i++) { Set(6, i, i % 2 == 0); Set(i, 6, i % 2 == 0); }
            foreach ((int cx, int cy) in new[] { (3, 3), (size - 4, 3), (3, size - 4) })
                for (int y = -4; y <= 4; y++)
                    for (int x = -4; x <= 4; x++)
                    {
                        int ring = Mathf.Max(Mathf.Abs(x), Mathf.Abs(y)), px = cx + x, py = cy + y;
                        if (px >= 0 && px < size && py >= 0 && py < size) Set(px, py, ring != 2 && ring != 4);
                    }
            if (version > 1)
                for (int y = -2; y <= 2; y++)
                    for (int x = -2; x <= 2; x++) Set(size - 7 + x, size - 7 + y, Mathf.Max(Mathf.Abs(x), Mathf.Abs(y)) != 1);

            for (int i = 0; i < 15; i++)
            {
                bool on = (Format >> i & 1) != 0;
                Set(8, i < 6 ? i : i < 8 ? i + 1 : size - 15 + i, on);
                Set(i < 8 ? size - 1 - i : i == 8 ? 7 : 14 - i, 8, on);
            }
            Set(8, size - 8, true);

            int bit = 0;
            for (int right = size - 1; right > 0; right -= 2)
            {
                if (right == 6) right = 5;                          // the timing column
                bool up = (right + 1 & 2) == 0;
                for (int step = 0; step < size; step++)
                    for (int x = right; x > right - 2; x--)
                    {
                        int y = up ? size - 1 - step : step;
                        if (used[x, y]) continue;
                        bool on = bit < codewords.Length * 8 && (codewords[bit >> 3] >> 7 - (bit & 7) & 1) != 0;
                        dark[x, y] = on ^ (x + y) % 2 == 0;
                        bit++;
                    }
            }
            return dark;
        }
    }
}
