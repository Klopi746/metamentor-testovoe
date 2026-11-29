mergeInto(LibraryManager.library, {
  StudioGetCatFace: function () {
    var frame = window.frameElement;
    var data = frame && frame.studioCatFace;
    if (typeof data !== 'string' || data.indexOf('data:image/png;base64,') !== 0) return 0;
    var base64 = data.substring(22);
    var buffer = _malloc(base64.length + 1);
    stringToUTF8(base64, buffer, base64.length + 1);
    return buffer;
  }
});
