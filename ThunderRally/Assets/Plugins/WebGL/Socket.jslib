var SocketLib = {
  $Sock: { ws: null, inbox: [] },
  SocketOpen: function (urlPtr) {
    var url = UTF8ToString(urlPtr) || (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws';
    if (Sock.ws) { Sock.ws.onmessage = null; Sock.ws.close(); }
    Sock.inbox = [];
    try { Sock.ws = new WebSocket(url); } catch (e) { Sock.ws = null; return; }
    Sock.ws.onmessage = function (e) { Sock.inbox.push(e.data); };
  },
  SocketState: function () { return Sock.ws ? Sock.ws.readyState : 3; },
  SocketSend: function (textPtr) { if (Sock.ws && Sock.ws.readyState === 1) Sock.ws.send(UTF8ToString(textPtr)); },
  SocketNext: function () {
    if (!Sock.inbox.length) return 0;
    var text = Sock.inbox.shift(), size = lengthBytesUTF8(text) + 1, ptr = _malloc(size);
    stringToUTF8(text, ptr, size);
    return ptr;
  },
  SocketClose: function () { if (Sock.ws) Sock.ws.close(); Sock.ws = null; Sock.inbox = []; }
};
autoAddDeps(SocketLib, '$Sock');
mergeInto(LibraryManager.library, SocketLib);
