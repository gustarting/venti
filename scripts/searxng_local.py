"""Run the private local instance with a truthful direct-client WSGI address."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".runtime/searxng"))


class DirectClientAddress:
    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        # This server binds only to loopback. There is no reverse proxy: derive
        # the value from the actual socket, never from caller-supplied headers.
        environ.pop("HTTP_X_FORWARDED_FOR", None)
        if environ.get("REMOTE_ADDR"):
            environ["HTTP_X_REAL_IP"] = environ["REMOTE_ADDR"]
        else:
            environ.pop("HTTP_X_REAL_IP", None)
        return self.app(environ, start_response)


if __name__ == "__main__":
    from searx import webapp

    webapp.app.wsgi_app = DirectClientAddress(webapp.app.wsgi_app)
    webapp.run()
