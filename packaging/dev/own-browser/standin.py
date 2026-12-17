"""A stand-in for the place Bento fetches its own browser from: the list of builds and one
archive. For tests and for the pictures: the real hosts are Google's.

    python standin.py PORT [what]

`what` chooses the archive: ok (a tiny program that answers --version), broken (it exits 1),
slip (a file that tries to leave its folder), link (a link out of its folder), notzip, or
wrap:/path/to/a/browser (a script that starts that browser, so a live run ends in a Web
window that works). The program is a shell script: nothing here is a browser."""
import http.server
import io
import json
import stat
import sys
import zipfile

VERSION = "199.0.7000.10"


def archive(what: str = "ok") -> bytes:
    if what == "notzip":
        return b"this is not an archive"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        script = "#!/bin/sh\necho 'Chromium " + VERSION + " (stand-in)'\n" + ("exit 1\n" if what == "broken" else "exit 0\n")
        if what.startswith("wrap:"):
            script = "#!/bin/sh\nexec '" + what[5:] + "' \"$@\"\n"
            # padding that doesn't compress, so the download takes long enough to see
            import os as _os
            z.writestr("chrome-linux64/padding.bin", _os.urandom(6 * 1024 * 1024))
        for name, body, mode in (("chrome-linux64/chrome", script, 0o755),
                                 ("chrome-linux64/resources.pak", "x" * 4096, 0o644),
                                 ("chrome-mac-arm64/Stand In.app/Contents/MacOS/Stand In", script, 0o755),
                                 ("chrome-mac-x64/Stand In.app/Contents/MacOS/Stand In", script, 0o755)):
            zi = zipfile.ZipInfo(name)
            zi.external_attr = (stat.S_IFREG | mode) << 16
            z.writestr(zi, body)
        if what == "slip":
            z.writestr("../outside.txt", "escaped")
        if what == "link":
            zi = zipfile.ZipInfo("chrome-linux64/passwd")
            zi.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(zi, "/etc/passwd")
    return buf.getvalue()


def make(port: int, what: str = "ok", url_override: str = ""):
    blob = archive(what)

    class H(http.server.BaseHTTPRequestHandler):
        hits: list = []

        def log_message(self, *a):
            pass

        def do_GET(self):
            H.hits.append(self.path)
            base = f"http://127.0.0.1:{self.server.server_address[1]}"
            if self.path.endswith(".json"):
                dl = [{"platform": p, "url": url_override or f"{base}/builds/{VERSION}/{p}/chrome-{p}.zip"}
                      for p in ("linux64", "mac-arm64", "mac-x64")]
                body, kind = json.dumps({"channels": {"Stable": {"version": VERSION, "downloads": {"chrome": dl}}}}).encode(), "application/json"
            elif self.path.endswith(".zip"):
                body, kind = blob, "application/zip"
            else:
                body, kind = b"not here", "text/plain"
            self.send_response(200 if body != b"not here" else 404)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            import time as _time
            for i in range(0, len(body), 65536):         # in pieces, so a page can show progress
                self.wfile.write(body[i:i + 65536])
                if len(body) > 1024 * 1024:
                    _time.sleep(0.04)
    return http.server.ThreadingHTTPServer(("127.0.0.1", port), H), H


if __name__ == "__main__":
    srv, _ = make(int(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "ok")
    srv.serve_forever()
