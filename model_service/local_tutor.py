"""Serve the selected model to a backend on this computer only. One request at a time; others wait in line.

Set TUTOR_TOKEN and SELECTION_SHA256, then run: python -m model_service.local_tutor <folder with selection.json and adapter/>
"""
import argparse
import json
import os
import secrets
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from model_service.modal_tutor import MAX_BODY, load_model, respond, uses_base, validate_tokens


def create_server(port, generate, selection, tutor_token):
    base_token = secrets.token_hex(32)  # never shown, so nobody can reach the base weights here
    validate_tokens(tutor_token, base_token)

    class Handler(BaseHTTPRequestHandler):
        timeout = 10  # a caller that sends nothing must not hold the line

        def do_POST(self):
            size = self.headers.get("content-length", "")
            if uses_base(self.headers.get("authorization", ""), tutor_token, base_token) is None:
                status, reply = 401, {"detail": "Unauthorized"}
            elif not (size.isascii() and size.isdigit()):
                status, reply = 411, {"detail": "Length required"}
            elif int(size) > MAX_BODY:
                status, reply = 413, {"detail": "Request too long"}
            else:
                status, reply = respond(self.rfile.read(int(size)), False, generate, selection)
            body = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return HTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    token = os.environ["TUTOR_TOKEN"]
    import sympy.logic.boolalg  # noqa: F401 - must load before torch on Windows
    import torch
    torch.cuda.set_per_process_memory_fraction(0.85)  # past this Windows spills into slow shared memory
    generate, selection = load_model(args.folder, os.environ["SELECTION_SHA256"])
    server = create_server(args.port, generate, selection, token)
    print(f"Ready on http://127.0.0.1:{args.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
