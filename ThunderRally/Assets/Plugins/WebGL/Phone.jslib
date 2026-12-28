var PhoneLib = {
  $Phone: { ws: null, code: '' },
  $PhoneConnect: function () {
    var tell = function (text) { SendMessage('PhonePad', 'Receive', text); };
    var ws = Phone.ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
    ws.onopen = function () { ws.send(JSON.stringify({ t: 'screen', code: Phone.code })); };
    ws.onmessage = function (e) {
      var m = JSON.parse(e.data);
      if (m.t === 'code') Phone.code = m.code;
      tell(e.data);
    };
    ws.onclose = function () {
      if (!Phone.code) return;                       // this host only serves files
      tell('{"t":"code","code":""}');
      setTimeout(PhoneConnect, 3000);
    };
  },
  PhoneOpen__deps: ['$PhoneConnect'],
  PhoneOpen: function () { PhoneConnect(); },
  PhoneSend: function (textPtr) { if (Phone.ws && Phone.ws.readyState === 1) Phone.ws.send(UTF8ToString(textPtr)); }
};
autoAddDeps(PhoneLib, '$Phone');
mergeInto(LibraryManager.library, PhoneLib);
