"""A small release board backed by the PostgreSQL app role from CloudNativePG."""

from contextlib import contextmanager
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os

import psycopg


@contextmanager
def database():
    with psycopg.connect(connect_timeout=3) as connection:
        yield connection


class Board(BaseHTTPRequestHandler):
    def respond(
        self, status, content=b"", content_type="application/json", headers=None
    ):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(content)

    def json(self, status, value):
        self.respond(status, json.dumps(value).encode())

    def do_GET(self):
        if self.path not in {"/", "/healthz", "/api/releases"}:
            self.json(404, {"error": "Not found"})
            return
        try:
            with database() as connection:
                if self.path == "/healthz":
                    connection.execute("SELECT id FROM release LIMIT 0")
                    rows = None
                else:
                    rows = connection.execute(
                        "SELECT id, name FROM release ORDER BY id DESC LIMIT 50"
                    ).fetchall()
        except psycopg.Error:
            self.json(503, {"error": "Database unavailable"})
            return
        if rows is None:
            self.json(200, {"status": "ok"})
        elif self.path == "/api/releases":
            self.json(
                200, {"releases": [{"id": row[0], "name": row[1]} for row in rows]}
            )
        else:
            environment = escape(os.environ["BOARD_ENVIRONMENT"])
            cards = (
                "".join(
                    f"<li><span>#{id_:03d}</span> {escape(name)}</li>"
                    for id_, name in rows
                )
                or "<li>No releases yet.</li>"
            )
            self.respond(
                200,
                PAGE.format(environment=environment, cards=cards).encode(),
                "text/html; charset=utf-8",
            )

    def do_POST(self):
        if self.path != "/api/releases":
            self.json(404, {"error": "Not found"})
            return
        if self.headers.get_content_type() != "application/json":
            self.json(415, {"error": "Expected application/json"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            name = body.get("name") if isinstance(body, dict) else None
            if (
                not isinstance(name, str)
                or not 1 <= len(name.strip()) <= 100
                or "\0" in name
            ):
                raise ValueError
        except ValueError:
            self.json(400, {"error": "Enter a release name up to 100 characters."})
            return
        name = name.strip()
        try:
            with database() as connection:
                (id_,) = connection.execute(
                    "INSERT INTO release (name) VALUES (%s) RETURNING id", (name,)
                ).fetchone()
        except psycopg.Error:
            self.json(503, {"error": "Database unavailable"})
            return
        self.json(201, {"id": id_, "name": name})


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Release Board · {environment}</title>
<style>
* {{ box-sizing: border-box }}
body {{ margin: 0; background: #171b2b; color: #e6ecff; font: 16px system-ui, sans-serif }}
main {{ max-width: 46rem; margin: min(12vh, 6rem) auto; padding: 1.5rem }}
h1 {{ font-size: clamp(2.5rem, 8vw, 4rem); letter-spacing: -.06em; margin: .25rem 0 .4rem }}
header p, small, li span {{ color: #a7b5d5 }}
small, li span {{ font-family: ui-monospace, monospace }}
form {{ display: flex; flex-wrap: wrap; gap: .6rem; margin-top: 2rem }}
input, button {{ border: 1px solid #536489; border-radius: .55rem; padding: .8rem; font: inherit }}
input {{ flex: 1; background: #232b42; color: inherit; min-width: 12rem }}
button {{ background: #8bc5ff; color: #172033; cursor: pointer; font-weight: 650 }}
ul {{ list-style: none; padding: 0 }} li {{ border-bottom: 1px solid #394562; padding: .85rem 0; overflow-wrap: anywhere }}
li span {{ margin-right: .55rem }}
</style>
<main><header><small>ARRANGER / {environment}</small><h1>Release Board</h1>
<p>Release records stored in PostgreSQL by CloudNativePG.</p></header>
<form><input aria-label="Release name" name="name" placeholder="e.g. api v1.4.0" required maxlength="100">
<button>Add release</button></form>
<p role="status" id="status"></p><h2>Recent releases</h2><ul>{cards}</ul></main>
<script>
document.querySelector("form").addEventListener("submit", async (event) => {{
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  const name = new FormData(event.currentTarget).get("name");
  button.disabled = true;
  try {{
    const response = await fetch("/api/releases", {{
      method: "POST", headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify({{ name }})
    }});
    if (response.ok) location.reload();
    else document.querySelector("#status").textContent = (await response.json()).error;
  }} catch {{
    document.querySelector("#status").textContent = "Could not reach the release board.";
  }} finally {{
    button.disabled = false;
  }}
}});
</script></html>
"""


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Board).serve_forever()
