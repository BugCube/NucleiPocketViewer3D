"""Preview the deployable folder over loopback with Python's static file server."""

import argparse
import errno
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser


SITE = Path(__file__).resolve().parent / "site"


class StaticFiles(SimpleHTTPRequestHandler):
    def log_request(self, code, size="-"):
        if int(code) >= 400:
            super().log_request(code, size)


def server(port=0, directory=SITE):
    handler = partial(StaticFiles, directory=str(directory))
    return ThreadingHTTPServer(("127.0.0.1", port), handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    try:
        httpd = server(8080)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        httpd = server()
    with httpd:
        url = f"http://127.0.0.1:{httpd.server_port}/"
        print(f"NucleiPocketViewer3D Web  {url}", flush=True)
        print("Serving static files only. Press Ctrl+C here to stop.")
        if not args.no_browser:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
