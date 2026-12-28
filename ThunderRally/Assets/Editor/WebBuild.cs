using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Threading.Tasks;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;
using CompressionLevel = System.IO.Compression.CompressionLevel;

namespace TR.EditorTools
{
    public static class WebBuild
    {
        const string Output = "Builds/Web", PhoneOutput = "Builds/WebPhone";

        public static void Scenes() => EditorBuildSettings.scenes = TrackSpec.All.Select(t => t.scene).Prepend("Garage")
            .Select(s => new EditorBuildSettingsScene($"Assets/Scenes/{s}.unity", true)).ToArray();

        static void Player()
        {
            NamedBuildTarget web = NamedBuildTarget.WebGL;
            PlayerSettings.companyName = "Thunder Rally";
            PlayerSettings.productName = "Thunder Rally";
            PlayerSettings.colorSpace = ColorSpace.Linear;
            PlayerSettings.stripUnusedMeshComponents = true;
            PlayerSettings.bakeCollisionMeshes = true;
            PlayerSettings.SetManagedStrippingLevel(web, ManagedStrippingLevel.High);
            PlayerSettings.SetIl2CppCodeGeneration(web, Il2CppCodeGeneration.OptimizeSize);
            PlayerSettings.runInBackground = true;           // a host who switches windows keeps driving the bots
            PlayerSettings.WebGL.decompressionFallback = false;
            PlayerSettings.WebGL.dataCaching = true;
            PlayerSettings.WebGL.wasm2023 = true;
            PlayerSettings.WebGL.nameFilesAsHashes = false;
            PlayerSettings.WebGL.initialMemorySize = 256;
            PlayerSettings.WebGL.maximumMemorySize = 2048;
            PlayerSettings.WebGL.powerPreference = WebGLPowerPreference.HighPerformance;
            PlayerSettings.WebGL.template = "PROJECT:ThunderRally";
        }

        /// fast: skips link-time optimisation, exception stripping and compression, for testing.
        public static void Build(bool fast)
        {
            Scenes();
            Player();
            PlayerSettings.WebGL.exceptionSupport = fast ? WebGLExceptionSupport.FullWithoutStacktrace : WebGLExceptionSupport.None;
            EditorUserBuildSettings.SetPlatformSettings("WebGL", "CodeOptimization", fast ? "BuildTimes" : "DiskSizeLTO");
            PlayerSettings.WebGL.compressionFormat = fast ? WebGLCompressionFormat.Disabled : WebGLCompressionFormat.Brotli;
            AssetDatabase.SaveAssets();
            // Phones cannot read the desktop texture format. They share the page and the code, and get data files of their own.
            BuildReport phone = BuildFor(WebGLTextureSubtarget.ASTC, 2048, PhoneOutput, "Builds/TracksPhone", fast);
            BuildReport report = BuildFor(WebGLTextureSubtarget.DXT, 0, Output, "Builds/Tracks", fast);
            string data = Path.GetFileName(Directory.GetFiles($"{Output}/Build", "*.data*").Single());
            File.Copy($"{PhoneOutput}/Build/{Path.GetFileName(Directory.GetFiles($"{PhoneOutput}/Build", "*.data*").Single())}", $"{Output}/Build/Phone{data[data.IndexOf('.')..]}");
            FileUtil.CopyFileOrDirectory($"{PhoneOutput}/StreamingAssets", $"{Output}/StreamingAssets/phone");
            FileUtil.DeleteFileOrDirectory(PhoneOutput);

            bool good = report.summary.result == BuildResult.Succeeded && phone.summary.result == BuildResult.Succeeded;
            string line = $"{(good ? "Succeeded" : "Failed")}, {report.summary.totalErrors + phone.summary.totalErrors} errors, {report.summary.totalTime + phone.summary.totalTime:mm\\:ss}";
            File.WriteAllText("Builds/last_build.txt", line);
            Debug.Log("Web build: " + line);
            if (!good) throw new Exception("Web build failed");
        }

        static BuildReport BuildFor(WebGLTextureSubtarget textures, int maxTextureSize, string output, string tracks, bool fast)
        {
            EditorUserBuildSettings.webGLBuildSubtarget = textures;
            EditorUserBuildSettings.overrideMaxTextureSize = maxTextureSize;
            AssetDatabase.Refresh();
            FileUtil.DeleteFileOrDirectory(output);
            Directory.CreateDirectory(output);
            string[] files = BuildTracks(tracks);
            BuildReport report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = new[] { "Assets/Scenes/Garage.unity" }, locationPathName = output, target = BuildTarget.WebGL, targetGroup = BuildTargetGroup.WebGL,
                assetBundleManifestPath = $"{tracks}/{Path.GetFileName(tracks)}.manifest"      // keeps the code that only track scenes use
            });
            Directory.CreateDirectory($"{output}/StreamingAssets");
            Parallel.ForEach(files, f =>
            {
                using FileStream from = File.OpenRead($"{tracks}/{f}"), to = File.Create($"{output}/StreamingAssets/{f}.br");
                using var brotli = new BrotliStream(to, fast ? CompressionLevel.Fastest : CompressionLevel.Optimal);
                from.CopyTo(brotli);
            });
            return report;
        }

        /// One file per track, which TrackFiles downloads when a race on it starts.
        static string[] BuildTracks(string folder)
        {
            Directory.CreateDirectory(folder);
            AssetBundleBuild[] all = TrackSpec.All.Select(t => new AssetBundleBuild
                { assetBundleName = t.scene.ToLowerInvariant(), assetNames = new[] { $"Assets/Scenes/{t.scene}.unity" } }).ToArray();
            if (!BuildPipeline.BuildAssetBundles(folder, all, BuildAssetBundleOptions.UncompressedAssetBundle, BuildTarget.WebGL)) throw new Exception("Track files failed");
            return all.Select(b => b.assetBundleName).ToArray();
        }

        [MenuItem("Thunder Rally/Build for Web")]
        public static void Release() => Build(false);
    }
}
