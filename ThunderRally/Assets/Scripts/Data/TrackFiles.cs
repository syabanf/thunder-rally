using System;
using UnityEngine;
using UnityEngine.Networking;
using UnityEngine.SceneManagement;

namespace TR
{
    /// Web builds keep every track in a file of its own, downloaded when a race on it starts. The browser caches the file until the next build.
    public static class TrackFiles
    {
        static AssetBundle open;

        /// Loads any scene. Reports progress from 0 to 1 and throws when a download fails.
        public static async Awaitable Load(string scene, Action<float> progress)
        {
            AssetBundle next = open;
            float done = 0;
            if (!Application.CanStreamedLevelBeLoaded(scene))
            {
                string url = $"{Application.streamingAssetsPath}/{scene.ToLowerInvariant()}.br";
                using UnityWebRequest get = UnityWebRequestAssetBundle.GetAssetBundle(url, Hash128.Compute(Application.buildGUID + scene), 0);
                UnityWebRequestAsyncOperation wait = get.SendWebRequest();
                while (!wait.isDone)
                {
                    progress(done = .8f * (1 - Mathf.Exp(-(float)get.downloadedBytes / 3e7f)));     // browsers hide the size of compressed files
                    await Awaitable.NextFrameAsync();
                }
                if (get.result != UnityWebRequest.Result.Success) throw new Exception(get.error);
                next = DownloadHandlerAssetBundle.GetContent(get);
            }

            AsyncOperation op = SceneManager.LoadSceneAsync(scene);
            while (!op.isDone)
            {
                progress(Mathf.Lerp(done, 1, op.progress / .9f));
                await Awaitable.NextFrameAsync();
            }
            if (open && open != next) open.Unload(true);
            open = next;
        }
    }
}
