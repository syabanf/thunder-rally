using System.Linq;
using UnityEditor;
using UnityEngine;

namespace TR.EditorTools
{
    /// Import settings by folder and name, so re-exported art always lands correctly.
    public class ImportRules : AssetPostprocessor
    {
        public override uint GetVersion() => 12;
        bool Set => Art.Sets.Any(s => In("Art/Track/" + s + "/"));      // shared scenery, not a circuit
        bool In(string folder) => assetPath.StartsWith("Assets/" + folder);

        void OnPreprocessTexture()
        {
            var t = (TextureImporter)assetImporter;
            string n = System.IO.Path.GetFileNameWithoutExtension(assetPath);
            if (In("Art/Sky"))
            {
                bool env = n.EndsWith("_env");
                t.textureShape = env ? TextureImporterShape.TextureCube : TextureImporterShape.Texture2D;
                t.mipmapEnabled = env;
                t.maxTextureSize = env ? 256 : 4096;
                if (env)
                {
                    var s = new TextureImporterSettings();
                    t.ReadTextureSettings(s);
                    s.cubemapConvolution = TextureImporterCubemapConvolution.Specular;
                    s.generateCubemap = TextureImporterGenerateCubemap.Cylindrical;
                    t.SetTextureSettings(s);
                }
                t.wrapModeV = TextureWrapMode.Clamp;
                return;
            }
            if (!In("Art/")) return;

            t.anisoLevel = 4;
            bool themes = Set;
            if (n.EndsWith("_normal"))
            {
                t.textureType = TextureImporterType.NormalMap;
                t.maxTextureSize = 1024;
            }
            else if (n.EndsWith("_metallicRoughness"))
            {
                t.sRGBTexture = false;
                t.maxTextureSize = In("Art/Cars") ? 1024 : 256;       // gloss changes slowly over a wall or rock, and every track file carries its own copy
                t.crunchedCompression = !In("Art/Cars");
            }
            else if (n.Contains("_nor_gl") || n.Contains("_Rough"))   // read as plain data by the track shaders
            {
                t.sRGBTexture = false;
                t.maxTextureSize = n.Contains("_Rough") ? 512 : 1024;
                t.anisoLevel = 8;
            }
            else if (n.Contains("_Diffuse")) { t.maxTextureSize = 2048; t.anisoLevel = 8; }
            else if (n == "palette")
            {
                t.filterMode = FilterMode.Point;
                t.mipmapEnabled = false;
                t.textureCompression = TextureImporterCompression.Uncompressed;
            }
            else if (In("Art/Fx")) { t.textureCompression = TextureImporterCompression.CompressedHQ; t.crunchedCompression = false; return; }      // soft edges show crunch blocks
            else if (In("Art/Previews")) { t.mipmapEnabled = false; t.maxTextureSize = 1024; }
            else
            {
                t.maxTextureSize = In("Art/Cars") || n.StartsWith("RockScan") ? 2048 : 1024;
                if (n.Contains("Billboard")) t.maxTextureSize = 512;
                t.alphaIsTransparency = n is "fence" or "livery" || In("Art/Track/Props") || themes && (n.Contains("_cut_") || n.Contains("_soft_"));
                if (t.alphaIsTransparency && n != "fence")
                {
                    t.mipMapsPreserveCoverage = true;
                    t.alphaTestReferenceValue = .4f;
                }
            }
            if (t.textureCompression != TextureImporterCompression.Uncompressed && t.textureType != TextureImporterType.NormalMap && t.sRGBTexture)
            {
                t.crunchedCompression = true;
                t.compressionQuality = 80;
            }
        }

        void OnPreprocessModel()
        {
            var m = (ModelImporter)assetImporter;
            bool driver = In("Art/Cars") && !In("Art/Cars/kart_");      // skinned, with face shapes
            m.importCameras = m.importLights = m.importAnimation = false;
            m.importBlendShapes = driver;
            m.importBlendShapeNormals = ModelImporterNormals.None;
            m.animationType = driver ? ModelImporterAnimationType.Generic : ModelImporterAnimationType.None;
            m.avatarSetup = ModelImporterAvatarSetup.NoAvatar;
            m.isReadable = false;
            bool circuit = In("Art/Track/") && !In("Art/Track/Props") && !Set;
            m.meshCompression = circuit ? ModelImporterMeshCompression.Off : ModelImporterMeshCompression.Low;
            m.importTangents = circuit ? ModelImporterTangents.None : ModelImporterTangents.CalculateMikk;
        }

        void OnPreprocessAudio()
        {
            var a = (AudioImporter)assetImporter;
            AudioImporterSampleSettings s = a.defaultSampleSettings;
            bool music = assetPath.Contains("music_");
            s.compressionFormat = AudioCompressionFormat.Vorbis;
            s.preloadAudioData = true;
            s.quality = music ? .6f : .5f;
            s.loadType = music ? AudioClipLoadType.CompressedInMemory : AudioClipLoadType.DecompressOnLoad;
            a.defaultSampleSettings = s;
        }
    }
}
