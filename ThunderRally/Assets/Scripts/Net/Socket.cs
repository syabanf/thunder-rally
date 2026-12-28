#if UNITY_WEBGL && !UNITY_EDITOR
using System.Runtime.InteropServices;

namespace TR
{
    /// Text WebSocket on the page's own host. Socket.jslib does the work.
    public static class Socket
    {
        [DllImport("__Internal")] static extern void SocketOpen(string url);
        [DllImport("__Internal")] static extern int SocketState();
        [DllImport("__Internal")] static extern void SocketSend(string text);
        [DllImport("__Internal")] static extern string SocketNext();
        [DllImport("__Internal")] static extern void SocketClose();

        public static bool Connecting => SocketState() == 0;
        public static bool Connected => SocketState() == 1;
        public static void Open() => SocketOpen("");
        public static void Send(string text) => SocketSend(text);
        public static string Next() => SocketNext();
        public static void Close() => SocketClose();
    }
}
#else
using System;
using System.Collections.Concurrent;
using System.IO;
using System.Net.WebSockets;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

namespace TR
{
    /// Editor version of the browser socket: talks to a server on this machine.
    public static class Socket
    {
        static ClientWebSocket ws;
        static ConcurrentQueue<string> inbox = new();
        static Task sending = Task.CompletedTask;

        public static bool Connecting => ws?.State == WebSocketState.Connecting;
        public static bool Connected => ws?.State == WebSocketState.Open;

        public static void Open()
        {
            Close();
            ws = new ClientWebSocket();
            inbox = new ConcurrentQueue<string>();
            _ = Run(ws, inbox);
        }

        static async Task Run(ClientWebSocket s, ConcurrentQueue<string> to)
        {
            try
            {
                await s.ConnectAsync(new Uri("ws://localhost:8123/ws"), CancellationToken.None);
                var buffer = new byte[16384];
                while (s.State == WebSocketState.Open)
                {
                    using var text = new MemoryStream();
                    WebSocketReceiveResult r;
                    do { r = await s.ReceiveAsync(buffer, CancellationToken.None); text.Write(buffer, 0, r.Count); } while (!r.EndOfMessage);
                    if (r.MessageType == WebSocketMessageType.Text) to.Enqueue(Encoding.UTF8.GetString(text.ToArray()));
                }
            }
            catch (Exception e) when (e is WebSocketException or ObjectDisposedException or OperationCanceledException) { s.Abort(); }
        }

        public static void Send(string text)
        {
            ClientWebSocket s = ws;
            sending = sending.ContinueWith(_ => s.State == WebSocketState.Open
                ? s.SendAsync(Encoding.UTF8.GetBytes(text), WebSocketMessageType.Text, true, CancellationToken.None) : Task.CompletedTask).Unwrap();
        }

        public static string Next() => inbox.TryDequeue(out string s) ? s : null;
        public static void Close() { ws?.Abort(); ws = null; }
    }
}
#endif
