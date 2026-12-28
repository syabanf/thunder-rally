#!/bin/sh
# Builds the web game into ThunderRally/Builds/Web and installs the server. Run after every git pull.
# Needs the Unity version in ProjectVersion.txt with its Web module, and Node. Set UNITY to use an Editor elsewhere.
set -e
cd "$(dirname "$0")"
version=$(awk '/^m_EditorVersion:/ { print $2 }' ThunderRally/ProjectSettings/ProjectVersion.txt)
for editor in "$UNITY" \
    "/Applications/Unity/Hub/Editor/$version/Unity.app/Contents/MacOS/Unity" \
    "/c/Program Files/Unity/Hub/Editor/$version/Editor/Unity.exe" \
    "$HOME/Unity/Hub/Editor/$version/Editor/Unity"; do
    [ -x "$editor" ] && break
done
if [ ! -x "$editor" ]; then
    echo "Unity $version not found. Install it with the Web module from Unity Hub, or set UNITY to its path." >&2
    exit 1
fi

(cd server && npm ci --no-fund --no-audit)
echo "Building with Unity $version. The first build imports every model and takes much longer."
if ! "$editor" -batchmode -quit -projectPath ThunderRally -buildTarget WebGL \
    -executeMethod TR.EditorTools.WebBuild.Release -logFile build.log; then
    echo "Build failed, see build.log. Close the project in the Unity Editor if it is open." >&2
    exit 1
fi
cat ThunderRally/Builds/last_build.txt
echo
echo "Start the game: cd server && npm start"
