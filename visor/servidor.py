"""Visor local de resultados/patrones_vp/patrones_vp.sqlite (notebook 06).

Uso:  .venv/bin/python visor/servidor.py [--puerto 8765] [--db ruta.sqlite]
Abre http://localhost:8765
"""
import argparse, json, sqlite3
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent
DB_DEFECTO = ROOT / "resultados" / "patrones_vp" / "patrones_vp.sqlite"


def consultar(db, sql, params=()):
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        return [dict(r) for r in con.execute(sql, params)]


class Handler(SimpleHTTPRequestHandler):
    db = DB_DEFECTO

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(AQUI), **kw)

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == "/api/detecciones":
                return self._json(consultar(self.db, "SELECT * FROM detecciones"))
            if url.path == "/api/evidencias":
                return self._json(consultar(self.db, "SELECT * FROM evidencias WHERE id_deteccion = ?",
                                            (int(q.get("id", ["0"])[0]),)))
            if url.path == "/api/catalogo":
                return self._json(consultar(self.db, "SELECT * FROM catalogo_patrones"))
            if url.path == "/api/ejecucion":
                return self._json(consultar(self.db, "SELECT * FROM ejecucion ORDER BY fecha_ejecucion DESC"))
        except sqlite3.Error as e:
            return self._json({"error": str(e)}, 500)
        return super().do_GET()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--db", type=Path, default=DB_DEFECTO)
    args = ap.parse_args()
    assert args.db.exists(), f"No existe {args.db}; ejecuta antes notebooks/06_patrones_vp.ipynb"
    Handler.db = args.db.resolve()
    print(f"Visor en http://localhost:{args.puerto}  (base: {Handler.db})")
    ThreadingHTTPServer(("127.0.0.1", args.puerto), Handler).serve_forever()
