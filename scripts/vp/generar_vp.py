"""Revisión manual de los VP del notebook 06 + diagramas BPMN y figura de capas.

Uso:  .venv/bin/python scripts/vp/generar_vp.py
Salidas:
  resultados/patrones_vp/revision_manual_vp.csv   una fila por (software, archivo, control) VP heurístico
  scripts/vp/bpmn/*.bpmn                   diagramas BPMN 2.0 (abrir en bpmn.io o Camunda Modeler)
  scripts/vp/render/*.html                 páginas para renderizar los PNG (ver render.sh)
"""
import json, re, sqlite3
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parents[1]
DB = ROOT / "resultados" / "patrones_vp" / "patrones_vp.sqlite"
CSV = ROOT / "resultados" / "patrones_vp" / "revision_manual_vp.csv"
BPMN_DIR, RENDER_DIR = AQUI / "bpmn", AQUI / "render"

# ---------------------------------------------------------------------------
# 1. Capas de la arquitectura de un sistema de software cuántico híbrido
# ---------------------------------------------------------------------------
CAPAS = {
    "C1": ("Aplicación", "Programas y aplicaciones que usan el SDK (ejemplos, blockchain, QRNG)"),
    "C2": ("SDK, bibliotecas y simuladores", "API de programación, bibliotecas de algoritmos, simuladores"),
    "C3": ("Compilación e IR", "Transpiladores, pases de optimización, representación intermedia"),
    "C4": ("Runtime y orquestación híbrida", "Ejecución remota, trabajos híbridos, transporte entre nodos"),
    "C5": ("Acceso a servicios cuánticos en la nube", "Clientes REST/gRPC, server helpers, credenciales del proveedor"),
    "C6": ("Proveedor / QPU", "API del proveedor y hardware cuántico (en los repositorios, solo servidores simulados)"),
    "INF": ("Infraestructura de desarrollo", "Herramientas de desarrollo, CI/CD, despliegue (transversal)"),
}

# ---------------------------------------------------------------------------
# 2. Reglas de revisión manual (la primera que coincide gana)
#    (proyecto, regex sobre archivo, regex sobre control | None,
#     revisión, capa, elemento, dominio, uso / nota)
# ---------------------------------------------------------------------------
TOKEN = r"token based authentication"
R = [
    # --- 14.QRL: blockchain clásica con criptografía post-cuántica ---
    ("14.QRL", r"AESHelper|Wallet|DaemonHelper", "aes", "VP", "C1", "Cartera (wallet) de blockchain post-cuántica", "clasico",
     "Cifra y descifra la cartera con AES (AESHelper sobre cryptography.hazmat)"),
    ("14.QRL", r".", "sha256", "VP", "C1", "Transacciones, bloques y direcciones de blockchain post-cuántica", "clasico",
     "SHA-256 (sha2_256 de pyqrllib) para el hash de transacciones, encabezados de bloque, direcciones multifirma y el árbol XMSS"),
    # --- 02.NVIDIA_cuda_quantum ---
    ("02.NVIDIA_cuda_quantum", r"scaleway", "session management", "Parcial", "C5", "Cliente QaaS de Scaleway", "cuantico",
     "'Session' es una sesión de reserva de QPU, no una sesión de usuario (polisemia)"),
    ("02.NVIDIA_cuda_quantum", r"utils_mock_qpu", None, "VP", "C6", "Servidor simulado del proveedor de QPU (pruebas)", "cuantico",
     "El mock del proveedor exige la cabecera Authorization y emite id/refresh tokens, igual que la API real"),
    ("02.NVIDIA_cuda_quantum", r"Executor\.cpp|Future\.cpp|ServerHelper\.h", "session management", "VP", "C5",
     "Runtime: envío y sondeo de trabajos (Executor, Future)", "cuantico",
     "Adjunta las cookies del ServerHelper a cada petición REST de envío y consulta de trabajos"),
    ("02.NVIDIA_cuda_quantum", r"BraketExecutor", "tls", "VP", "C5", "Ejecutor de Amazon Braket", "cuantico",
     "Configura TLS del cliente AWS pero con verifySSL = false: desactiva la verificación del certificado (antipatrón)"),
    ("02.NVIDIA_cuda_quantum", r"RestClient", "tls", "VP", "C5", "Cliente REST genérico del runtime (cpr)", "clasico",
     "Opciones SSL de cpr y certificados raíz (cacert.pem) para todas las llamadas HTTPS a los proveedores"),
    ("02.NVIDIA_cuda_quantum", r"python_tests_backends", None, "VP", "C5", "Server helper del proveedor de QPU (pruebas)", "cuantico",
     "Inyecta tokens por variable de entorno (OQC_AUTH_TOKEN, QCI_AUTH_TOKEN) para probar la autenticación del backend"),
    ("02.NVIDIA_cuda_quantum", r"rest_helpers|platform_orca|platform_pasqal|fermioniq", None, "VP", "C5",
     "Server helper del proveedor de QPU (IQM, QCI, Quantinuum, Anyon, TII, ORCA, Pasqal, Fermioniq, Scaleway)", "cuantico",
     "Lee el token de una variable de entorno o de la configuración, lo envía en Authorization / X-Auth-Token y lo renueva con un refresh token"),
    ("02.NVIDIA_cuda_quantum", r"Optimizer", "md5", "Parcial", "C3", "Optimizador / IR MLIR-LLVM", "cuantico",
     "llvm::MD5 para generar nombres e identificadores, no como control de seguridad"),
    # --- 31.Cirq ---
    ("31.Cirq", r"dev_tools_github_repository", None, "Parcial", "INF", "Herramientas de desarrollo (cliente de la API de GitHub)", "clasico",
     "Token de acceso de GitHub en la cabecera Authorization (herramienta de desarrollo, no del SDK)"),
    ("31.Cirq", r"triage-party", None, "Parcial", "INF", "Despliegue Kubernetes de triage-party", "clasico",
     "Token leído de un secreto de Kubernetes (secretKeyRef)"),
    ("31.Cirq", r"transports_grpc", "tls", "VP", "C5", "Transporte gRPC de Google Quantum Engine", "cuantico",
     "Canal gRPC cifrado con SslCredentials"),
    ("31.Cirq", r"pasqal_sampler", "oauth2", "VP", "C5", "Sampler de Pasqal", "cuantico",
     "Táctica cercana: es un token de acceso en la cabecera Authorization, no un flujo OAuth2"),
    ("31.Cirq", r"quantum_engine_service|engine_engine|conftest", "oauth2", "VP", "C5", "Cliente de Google Quantum Engine", "cuantico",
     "Credenciales OAuth2 de Google (google.auth.default, google.oauth2.service_account)"),
    ("31.Cirq", r"quantum_engine_service", TOKEN, "VP", "C5", "Cliente REST de Google Quantum Engine", "cuantico",
     "Credenciales de autorización adjuntas a cada petición"),
    ("31.Cirq", r"aqt_sampler|ionq_client|pasqal_sampler", TOKEN, "VP", "C5", "Sampler / cliente del proveedor (AQT, IonQ, Pasqal)", "cuantico",
     "API key o access token en la cabecera Authorization"),
    # --- 33.OpenFermion ---
    ("33.OpenFermion", r"dev_tools", None, "Parcial", "INF", "Herramientas de desarrollo (cliente de la API de GitHub)", "clasico",
     "Token de GitHub en la cabecera Authorization; una prueba verifica que no viaje en la URL"),
    # --- 34.pyquil ---
    ("34.pyquil", r"qcs_config", None, "VP", "C5", "Configuración del cliente de Rigetti QCS", "cuantico",
     "Credenciales OAuth2 (emisor Okta) y tokens Bearer / refresh de QCS en archivos de configuración"),
    ("34.pyquil", r"test_unit_utils", None, "VP", "C5", "Configuración del cliente de Rigetti QCS", "cuantico",
     "Client secret de prueba para el flujo de autenticación de QCS"),
    # --- 43.ProjectQ ---
    ("43.ProjectQ", r"examples", None, "VP", "C1", "Programas de ejemplo que ejecutan en QPU (IonQ, AWS Braket)", "cuantico",
     "El usuario introduce la API key con getpass o configura sus claves de AWS"),
    ("43.ProjectQ", r"ibm_http_client_test", "oauth2", "VP", "C5", "Cliente HTTP del backend (IBM)", "cuantico",
     "Táctica cercana: intercambio de API key por access token de IBM (autenticación por token)"),
    ("43.ProjectQ", r"ionq_http_client_test", "session management", "VP", "C5", "Cliente HTTP del backend (IonQ)", "cuantico",
     "Táctica cercana: token guardado en la sesión HTTP (autenticación por token)"),
    ("43.ProjectQ", r"backends|setups", None, "VP", "C5", "Cliente HTTP del backend (IBM, IonQ, AQT, AWS Braket)", "cuantico",
     "Autentica la sesión HTTP con el token del usuario (cabecera Authorization); falla si no hay token"),
    # --- 40.amazon_braket_sdk ---
    ("40.amazon_braket_sdk", r"s3", "acl", "VP", "C4", "Almacenamiento de resultados en S3 (trabajos híbridos)", "clasico",
     "Sube objetos a S3 con ACL='private'"),
    ("40.amazon_braket_sdk", r"hybrid_job", "tls", "VP", "C4", "Trabajos híbridos cuántico-clásicos (hybrid jobs)", "cuantico",
     "Contexto TLS de cliente (SSLContext con PROTOCOL_TLS_CLIENT)"),
    ("40.amazon_braket_sdk", r"local_job_container", None, "VP", "C4", "Contenedor local de trabajos híbridos (Amazon ECR)", "clasico",
     "Token de autorización de Amazon ECR para descargar la imagen del contenedor"),
    # --- 26.PaddlePaddle_Quantum ---
    ("26.PaddlePaddle_Quantum", r".", TOKEN, "VP", "C5", "Servicio en la nube de números aleatorios cuánticos (QRNG)", "cuantico",
     "Token del usuario para acceder al servicio cuántico en la nube"),
    # --- 05.tensorcircuit ---
    ("05.tensorcircuit", r"asciiart", None, "Parcial", "C2", "Utilidad de arte ASCII (easter egg)", "clasico",
     "MD5 con 'pepper' y AES para ocultar un easter egg; no protege activos del sistema"),
    ("05.tensorcircuit", r"cloud_utils", "tls", "Parcial", "C5", "Utilidades del cliente de nube de tensorcircuit", "cuantico",
     "Solo captura SSLError para reintentar; no configura TLS"),
    # --- 44.catalyst ---
    ("44.catalyst", r"executor", "ssh", "VP", "C4", "Ejecutor remoto de programas cuánticos (catalyst.executor)", "cuantico",
     "Orquesta ssh / scp: despliega binarios, abre túneles y lanza procesos en el host remoto"),
    ("44.catalyst", r"infiniband", "aes", "Parcial", "C4", "Transporte RDMA del runtime (cabecera InfiniBand)", "clasico",
     "Constante de clave AES-GCM para descarga IPsec en una cabecera de terceros; no se usa como control"),
    ("44.catalyst", r"uid", "sha256", "Parcial", "C3", "Conversión de programas (from_plxpr)", "cuantico",
     "SHA-256 para generar identificadores únicos"),
    # --- resto ---
    ("25.Pulser", r".", "sha256", "Parcial", "C2", "Registro / disposición de átomos (Pulser)", "cuantico",
     "Hash para identificar y comparar disposiciones de átomos"),
    ("36.qiskit_machine_learning", r".", "sha256", "Parcial", "C3", "Hash de circuitos para caché", "cuantico",
     "SHA-256 del circuito como clave de caché"),
    ("48.tqec", r".", "sha256", "Parcial", "C3", "Comparación de circuitos en pruebas (tqec)", "cuantico",
     "SHA-256 del circuito para comparar resultados de prueba"),
    ("15.tequila", r".", "md5", "Parcial", "C2", "Simulador (caché de circuitos)", "cuantico",
     "MD5 del circuito como clave de caché"),
    ("27.Qualtran", r"ui-export", "md5", "Parcial", "INF", "Exportación de documentación", "clasico",
     "MD5 con usedforsecurity=False para nombrar archivos"),
    ("27.Qualtran", r"mypy", "oauth2", "FP", "INF", "Configuración de mypy", "clasico",
     "Solo ignora los tipos del paquete google.auth"),
    ("27.Qualtran", r".", "rsa", "Parcial", "C2", "Bloques de algoritmos criptoanalíticos (Shor: ModExp, estimación de fase)", "cuantico",
     "RSA es el objeto del ataque cuántico, no un control"),
    ("42.torchquantum", r".", "aes", "FP", "C1", "Notebook de ejemplo", "cuantico",
     "Coincidencia con el ID de celda 'd4zraAesQ2vr'"),
    ("50.tket", r".", "audit trail", "FP", "C3", "Pases del compilador tket", "cuantico",
     "'Audit' es un modo de verificación de la caché de pases (polisemia)"),
    ("49.QuEST", r".", "input validation", "VP", "C2", "API del simulador QuEST", "cuantico",
     "Funciones validate_* comprueban los argumentos de cada llamada a la API y reportan el error"),
]


def revisar(row):
    for proy, rx_arch, rx_ctl, rev, capa, elem, dom, uso in R:
        if row.software == proy and re.search(rx_arch, row.archivo) and (rx_ctl is None or re.fullmatch(rx_ctl, row.control)):
            return rev, capa, elem, dom, uso
    return "SIN REVISAR", "", "", "", ""


def construir_revision():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    vp = pd.read_sql("SELECT * FROM controles_vp", con)
    g = (vp.groupby(["software", "archivo", "control"])
         .agg(capa_archivo=("capa", "first"), patrones=("patrones_principales", "first"),
              linea=("linea", "first"), fragmento=("fragmento", "first"),
              combinaciones=("modelo", "size"),
              modelos=("modelo", lambda s: ",".join(sorted(set(s)))),
              modos=("modo", lambda s: ",".join(sorted(set(s)))),
              acertividad_max=("acertividad", lambda s: next(a for a in ("Alta", "Media", "Baja") if a in set(s))),
              prob_max=("prob_media", "max"))
         .reset_index())
    g[["revision", "capa_arquitectura", "elemento_software", "dominio", "uso"]] = g.apply(lambda r: pd.Series(revisar(r)), axis=1)
    g["capa_nombre"] = g["capa_arquitectura"].map(lambda c: CAPAS.get(c, ("",))[0])
    faltan = g[g["revision"] == "SIN REVISAR"]
    assert faltan.empty, f"Pares sin regla de revisión:\n{faltan[['software', 'archivo', 'control']]}"
    g.to_csv(CSV, index=False)
    return g


# ---------------------------------------------------------------------------
# 3. Generador mínimo de BPMN 2.0 con diagrama (DI)
# ---------------------------------------------------------------------------
TAM = {"task": (150, 80), "start": (36, 36), "end": (36, 36), "catch": (36, 36), "xor": (50, 50)}
TAG = {"task": "task", "start": "startEvent", "end": "endEvent", "catch": "intermediateCatchEvent", "xor": "exclusiveGateway"}
COL_W, X0 = 190, 110
CTRL_FILL, CTRL_STROKE = "#dbe9fb", "#1c5cab"     # tareas que implementan un control
WARN_FILL, WARN_STROKE = "#fde3d9", "#b33a2b"     # antipatrón


class Diagrama:
    def __init__(self, id_, nombre):
        self.id, self.nombre = id_, nombre
        self.pools, self.nodes, self.flows, self.msgs, self.notes = [], {}, [], [], []

    def pool(self, pid, nombre, filas=1, alto_nota=120):
        y = sum(p["h"] for p in self.pools) + 40 * len(self.pools)
        h = 40 + filas * 120 + alto_nota
        self.pools.append({"id": pid, "nombre": nombre, "y": y, "h": h, "nota_y": y + 40 + filas * 120})
        return pid

    def nodo(self, nid, pool, tipo, nombre, col, fila=0, estilo=None, msg=False):
        p = next(p for p in self.pools if p["id"] == pool)
        w, h = TAM[tipo]
        cx, cy = X0 + col * COL_W + 75, p["y"] + 20 + 60 + fila * 120
        self.nodes[nid] = {"id": nid, "pool": pool, "tipo": tipo, "nombre": nombre, "x": cx - w / 2, "y": cy - h / 2,
                           "w": w, "h": h, "cx": cx, "cy": cy, "estilo": estilo, "msg": msg}

    def flujo(self, a, b, nombre="", via=None):
        self.flows.append((a, b, nombre, via))

    def mensaje(self, a, b, nombre="", dxa=0, dxb=0):
        self.msgs.append((a, b, nombre, dxa, dxb))

    def nota(self, nodo, texto, dx=0, w=180, h=None):
        n = self.nodes[nodo]
        p = next(p for p in self.pools if p["id"] == n["pool"])
        h = h or 18 + 15 * (texto.count("\n") + 1)
        self.notes.append({"id": f"nota_{len(self.notes)}", "nodo": nodo, "texto": texto,
                           "x": n["cx"] - w / 2 + dx, "y": p["nota_y"] + 6, "w": w, "h": h})

    # --- geometría de los flujos ---
    def _puntos(self, a, b, via):
        A, B = self.nodes[a], self.nodes[b]
        if via == "abajo":              # sale por abajo y entra por arriba (misma columna)
            return [(A["cx"], A["y"] + A["h"]), (B["cx"], B["y"])]
        if via == "abajo-derecha":      # sale por abajo y entra por la izquierda
            return [(A["cx"], A["y"] + A["h"]), (A["cx"], B["cy"]), (B["x"], B["cy"])]
        if via == "arriba-derecha":     # sale por la derecha y entra por abajo
            return [(A["x"] + A["w"], A["cy"]), (B["cx"], A["cy"]), (B["cx"], B["y"] + B["h"])]
        if via == "retorno":            # vuelve hacia atrás por debajo
            yb = max(A["y"] + A["h"], B["y"] + B["h"]) + 22
            return [(A["cx"], A["y"] + A["h"]), (A["cx"], yb), (B["cx"], yb), (B["cx"], B["y"] + B["h"])]
        if abs(A["cy"] - B["cy"]) < 1:
            return [(A["x"] + A["w"], A["cy"]), (B["x"], B["cy"])]
        xm = (A["x"] + A["w"] + B["x"]) / 2
        return [(A["x"] + A["w"], A["cy"]), (xm, A["cy"]), (xm, B["cy"]), (B["x"], B["cy"])]

    def _puntos_msg(self, a, b, dxa=0, dxb=0):
        A, B = self.nodes[a], self.nodes[b]
        pool = lambda n: next(p for p in self.pools if p["id"] == n["pool"])
        abajo = A["cy"] < B["cy"]
        y1 = A["y"] + A["h"] if abajo else A["y"]
        y2 = B["y"] if abajo else B["y"] + B["h"]
        xa, xb = A["cx"] + dxa, B["cx"] + dxb
        if abs(xa - xb) < 1:
            return [(xa, y1), (xb, y2)]
        sup = pool(A) if abajo else pool(B)          # el cambio de dirección va en el hueco bajo el pool superior
        ym = sup["y"] + sup["h"] + 20
        return [(xa, y1), (xa, ym), (xb, ym), (xb, y2)]

    def ancho(self):
        return max(n["x"] + n["w"] for n in self.nodes.values()) + 60

    def xml(self):
        W = self.ancho()
        procs, shapes, edges = [], [], []
        col_attr = lambda e: (f' color:background-color="{e[0]}" color:border-color="{e[1]}"' if e else "")
        for p in self.pools:
            pid = p["id"]
            elems = []
            for n in [n for n in self.nodes.values() if n["pool"] == pid]:
                inner = '<bpmn:messageEventDefinition />' if n["msg"] else ""
                elems.append(f'<bpmn:{TAG[n["tipo"]]} id="{n["id"]}" name="{escape(n["nombre"], {chr(34): "&quot;"})}">{inner}</bpmn:{TAG[n["tipo"]]}>')
                shapes.append(f'<bpmndi:BPMNShape id="{n["id"]}_di" bpmnElement="{n["id"]}"{col_attr(n["estilo"])}>'
                              f'<dc:Bounds x="{n["x"]:.0f}" y="{n["y"]:.0f}" width="{n["w"]}" height="{n["h"]}" /></bpmndi:BPMNShape>')
            for i, (a, b, nombre, via) in enumerate(self.flows):
                if self.nodes[a]["pool"] != pid:
                    continue
                fid = f"{pid}_f{i}"
                elems.append(f'<bpmn:sequenceFlow id="{fid}" name="{escape(nombre)}" sourceRef="{a}" targetRef="{b}" />')
                wps = "".join(f'<di:waypoint x="{x:.0f}" y="{y:.0f}" />' for x, y in self._puntos(a, b, via))
                edges.append(f'<bpmndi:BPMNEdge id="{fid}_di" bpmnElement="{fid}">{wps}</bpmndi:BPMNEdge>')
            for nt in [nt for nt in self.notes if self.nodes[nt["nodo"]]["pool"] == pid]:
                elems.append(f'<bpmn:textAnnotation id="{nt["id"]}"><bpmn:text>{escape(nt["texto"])}</bpmn:text></bpmn:textAnnotation>')
                elems.append(f'<bpmn:association id="{nt["id"]}_a" sourceRef="{nt["nodo"]}" targetRef="{nt["id"]}" />')
                shapes.append(f'<bpmndi:BPMNShape id="{nt["id"]}_di" bpmnElement="{nt["id"]}">'
                              f'<dc:Bounds x="{nt["x"]:.0f}" y="{nt["y"]:.0f}" width="{nt["w"]}" height="{nt["h"]}" /></bpmndi:BPMNShape>')
                n = self.nodes[nt["nodo"]]
                edges.append(f'<bpmndi:BPMNEdge id="{nt["id"]}_a_di" bpmnElement="{nt["id"]}_a">'
                             f'<di:waypoint x="{n["cx"]:.0f}" y="{n["y"] + n["h"]:.0f}" />'
                             f'<di:waypoint x="{nt["x"] + nt["w"] / 2:.0f}" y="{nt["y"]:.0f}" /></bpmndi:BPMNEdge>')
            procs.append(f'<bpmn:process id="proc_{pid}" isExecutable="false">{"".join(elems)}</bpmn:process>')
            shapes.insert(0, f'<bpmndi:BPMNShape id="{pid}_di" bpmnElement="{pid}" isHorizontal="true">'
                             f'<dc:Bounds x="0" y="{p["y"]}" width="{W:.0f}" height="{p["h"]}" /></bpmndi:BPMNShape>')
        parts = [f'<bpmn:participant id="{p["id"]}" name="{escape(p["nombre"])}" processRef="proc_{p["id"]}" />' for p in self.pools]
        for i, (a, b, nombre, dxa, dxb) in enumerate(self.msgs):
            mid = f"msg_{i}"
            parts.append(f'<bpmn:messageFlow id="{mid}" name="{escape(nombre)}" sourceRef="{a}" targetRef="{b}" />')
            wps = "".join(f'<di:waypoint x="{x:.0f}" y="{y:.0f}" />' for x, y in self._puntos_msg(a, b, dxa, dxb))
            edges.append(f'<bpmndi:BPMNEdge id="{mid}_di" bpmnElement="{mid}">{wps}</bpmndi:BPMNEdge>')
        return f'''<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI"
  xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" xmlns:di="http://www.omg.org/spec/DD/20100524/DI"
  xmlns:color="http://www.omg.org/spec/BPMN/non-normative/color/1.0" id="def_{self.id}" targetNamespace="http://tesis/vp">
<bpmn:collaboration id="colab_{self.id}">{"".join(parts)}</bpmn:collaboration>
{"".join(procs)}
<bpmndi:BPMNDiagram id="diag_{self.id}"><bpmndi:BPMNPlane id="plane_{self.id}" bpmnElement="colab_{self.id}">
{"".join(shapes)}{"".join(edges)}
</bpmndi:BPMNPlane></bpmndi:BPMNDiagram>
</bpmn:definitions>'''

    def tamano(self):
        bottom = max(max(p["y"] + p["h"] for p in self.pools), max((n["y"] + n["h"] for n in self.notes), default=0))
        return int(self.ancho()) + 20, int(bottom) + 20


C, W_ = (CTRL_FILL, CTRL_STROKE), (WARN_FILL, WARN_STROKE)


def bpmn_nube():
    d = Diagrama("nube", "Envío de un trabajo a una QPU en la nube")
    d.pool("p_user", "Usuario / aplicación cuántica", alto_nota=60)
    d.pool("p_sdk", "SDK cliente (cuda-quantum · Cirq · ProjectQ · pyquil · Paddle Quantum)", filas=2, alto_nota=150)
    d.pool("p_prov", "Proveedor cuántico en la nube (API + QPU)", filas=2, alto_nota=20)
    # Usuario
    d.nodo("u0", "p_user", "start", "Programa cuántico listo", 0)
    d.nodo("u1", "p_user", "task", "Proveer credenciales", 1, estilo=C)
    d.nodo("u2", "p_user", "catch", "Resultados recibidos", 8, msg=True)
    d.nodo("u3", "p_user", "end", "Fin", 9)
    d.flujo("u0", "u1"); d.flujo("u1", "u2"); d.flujo("u2", "u3")
    d.nota("u1", "Token-based: variable de entorno (ORCA_AUTH_TOKEN), getpass (ProjectQ), secrets.toml (pyquil)", w=330, dx=215)
    # SDK
    d.nodo("s1", "p_sdk", "task", "Cargar credenciales del proveedor", 1, estilo=C)
    d.nodo("s2", "p_sdk", "xor", "¿Token vigente?", 2)
    d.nodo("s3", "p_sdk", "task", "Renovar token (refresh / OAuth2)", 2, fila=1, estilo=C)
    d.nodo("s4", "p_sdk", "task", "Abrir canal TLS con el proveedor", 3, estilo=C)
    d.nodo("s5", "p_sdk", "task", "Enviar trabajo con cabecera Authorization y cookies", 4, estilo=C)
    d.nodo("s6", "p_sdk", "task", "Consultar estado del trabajo", 6, estilo=C)
    d.nodo("s7", "p_sdk", "task", "Entregar resultados", 7)
    d.flujo("s1", "s2"); d.flujo("s2", "s4", "sí"); d.flujo("s2", "s3", "no", via="abajo")
    d.flujo("s3", "s4", via="arriba-derecha"); d.flujo("s4", "s5"); d.flujo("s5", "s6"); d.flujo("s6", "s7")
    d.nota("s3", "OAuth2: google.oauth2 service account (Cirq), emisor Okta (pyquil QCS), refresh token (Quantinuum, ORCA, Anyon)", w=200, dx=-10)
    d.nota("s4", "TLS: cpr SslOptions + cacert.pem (RestClient), SslCredentials gRPC (Cirq). Antipatrón: verifySSL = false (BraketExecutor)", w=200, dx=-5)
    d.nota("s5", "Token-based: «Authorization: Bearer <token>», X-Auth-Token, x-api-token. Sesión: cookies del ServerHelper", w=200, dx=110)
    d.nota("s6", "Sesión: cookies en cada sondeo (Executor / Future)", w=170, dx=60)
    # Proveedor
    d.nodo("v0", "p_prov", "start", "Petición recibida", 4, msg=True)
    d.nodo("v1", "p_prov", "task", "Validar token", 5, estilo=C)
    d.nodo("v2", "p_prov", "xor", "¿Válido?", 6)
    d.nodo("v3", "p_prov", "end", "401 No autorizado", 6, fila=1)
    d.nodo("v4", "p_prov", "task", "Encolar y ejecutar en la QPU", 7)
    d.nodo("v5", "p_prov", "end", "Resultados publicados", 8)
    d.flujo("v0", "v1"); d.flujo("v1", "v2"); d.flujo("v2", "v4", "sí"); d.flujo("v2", "v3", "no", via="abajo"); d.flujo("v4", "v5")
    d.mensaje("u1", "s1", "credenciales"); d.mensaje("s5", "v0", "trabajo + token", dxa=-45)
    d.mensaje("v4", "s6", "estado", dxb=-40); d.mensaje("s7", "u2", "resultados")
    return d


def bpmn_catalyst():
    d = Diagrama("ssh", "Ejecución remota de un programa cuántico por SSH (catalyst.executor)")
    d.pool("p_cat", "Catalyst: frontend + executor (máquina local)", alto_nota=110)
    d.pool("p_host", "Host remoto (nodo con aceleradores / QPU)", alto_nota=20)
    d.nodo("c0", "p_cat", "start", "Programa compilado", 0)
    d.nodo("c1", "p_cat", "task", "Abrir conexión SSH (RemoteLauncher)", 1, estilo=C)
    d.nodo("c2", "p_cat", "task", "Desplegar binario por scp", 2, estilo=C)
    d.nodo("c3", "p_cat", "task", "Abrir túnel de puertos", 3, estilo=C)
    d.nodo("c4", "p_cat", "task", "Analizar salida remota (OutputPatterns)", 5)
    d.nodo("c5", "p_cat", "task", "Limpiar directorio remoto (RemoteOps.rmdir)", 6, estilo=C)
    d.nodo("c6", "p_cat", "end", "Resultados locales", 7)
    for a, b in [("c0", "c1"), ("c1", "c2"), ("c2", "c3"), ("c3", "c4"), ("c4", "c5"), ("c5", "c6")]:
        d.flujo(a, b)
    d.nota("c1", "SSH: autenticación del usuario en el host; detecta prompts de contraseña y fallos de sudo", w=150, dx=40, h=95)
    d.nota("c2", "SSH / scp: transferencia cifrada del binario (SCP.deploy)", w=150, dx=40)
    d.nota("c3", "SSH: túnel cifrado para el canal de control; detecta conflictos de puerto", w=150, dx=40, h=80)
    d.nota("c5", "SSH: comandos remotos para borrar artefactos", w=170)
    d.nodo("h0", "p_host", "start", "Sesión SSH aceptada", 1, msg=True)
    d.nodo("h1", "p_host", "task", "Lanzar proceso del ejecutor", 3)
    d.nodo("h2", "p_host", "task", "Ejecutar programa cuántico", 4)
    d.nodo("h3", "p_host", "end", "Proceso terminado", 6)
    d.flujo("h0", "h1"); d.flujo("h1", "h2"); d.flujo("h2", "h3")
    d.mensaje("c1", "h0", "ssh", dxa=-55); d.mensaje("c3", "h1", "comando remoto", dxa=-55); d.mensaje("h2", "c4", "salida / resultados")
    return d


def bpmn_braket():
    d = Diagrama("braket", "Trabajo híbrido cuántico-clásico en Amazon Braket")
    d.pool("p_cli", "Cliente: Amazon Braket SDK", alto_nota=110)
    d.pool("p_aws", "Servicios AWS (ECR · Braket · S3)", alto_nota=80)
    d.nodo("b0", "p_cli", "start", "Script híbrido listo", 0)
    d.nodo("b1", "p_cli", "task", "Obtener token de autorización de ECR", 1, estilo=C)
    d.nodo("b2", "p_cli", "task", "Descargar imagen del contenedor", 2)
    d.nodo("b3", "p_cli", "task", "Crear trabajo híbrido (canal TLS)", 3, estilo=C)
    d.nodo("b4", "p_cli", "catch", "Trabajo terminado", 6, msg=True)
    d.nodo("b5", "p_cli", "task", "Leer resultados de S3", 7)
    d.nodo("b6", "p_cli", "end", "Fin", 8)
    for a, b in [("b0", "b1"), ("b1", "b2"), ("b2", "b3"), ("b3", "b4"), ("b4", "b5"), ("b5", "b6")]:
        d.flujo(a, b)
    d.nota("b1", "Token-based: ecr_client.get_authorization_token()", w=170)
    d.nota("b3", "TLS: SSLContext(PROTOCOL_TLS_CLIENT)", w=250, dx=140)
    d.nodo("a0", "p_aws", "start", "Trabajo recibido", 3, msg=True)
    d.nodo("a1", "p_aws", "task", "Ejecutar algoritmo clásico + tareas en QPU", 4)
    d.nodo("a2", "p_aws", "task", "Guardar resultados en S3 con ACL privada", 5, estilo=C)
    d.nodo("a3", "p_aws", "end", "Resultados almacenados", 6)
    d.flujo("a0", "a1"); d.flujo("a1", "a2"); d.flujo("a2", "a3")
    d.nota("a2", "ACL: obj.put(ACL='private', ...)", w=220)
    d.mensaje("b3", "a0", "trabajo"); d.mensaje("a3", "b4", "fin del trabajo"); d.mensaje("a2", "b5", "objeto S3")
    return d


def bpmn_qrl():
    d = Diagrama("qrl", "Transacción en una blockchain post-cuántica (QRL)")
    d.pool("p_wal", "Cartera del usuario (Wallet / DaemonHelper)", alto_nota=110)
    d.pool("p_nod", "Red de nodos QRL", filas=2, alto_nota=110)
    d.nodo("w0", "p_wal", "start", "Usuario inicia transferencia", 0)
    d.nodo("w1", "p_wal", "task", "Descifrar la cartera", 1, estilo=C)
    d.nodo("w2", "p_wal", "task", "Construir transacción y calcular su hash", 2, estilo=C)
    d.nodo("w3", "p_wal", "task", "Firmar con XMSS", 3, estilo=C)
    d.nodo("w4", "p_wal", "task", "Difundir transacción", 4)
    d.nodo("w5", "p_wal", "end", "Transacción enviada", 5)
    for a, b in [("w0", "w1"), ("w1", "w2"), ("w2", "w3"), ("w3", "w4"), ("w4", "w5")]:
        d.flujo(a, b)
    d.nota("w1", "AES: AESHelper cifra / descifra la cartera con la contraseña", w=170)
    d.nota("w2", "SHA-256: sha2_256 (pyqrllib) sobre los campos de la transacción", w=170)
    d.nota("w3", "SHA-256 dentro de la firma XMSS (post-cuántica, sin clase propia en el modelo)", w=180)
    d.nodo("n0", "p_nod", "start", "Transacción recibida", 4, msg=True)
    d.nodo("n1", "p_nod", "task", "Verificar hash y firma", 5, estilo=C)
    d.nodo("n2", "p_nod", "xor", "¿Válida?", 6)
    d.nodo("n3", "p_nod", "end", "Rechazada", 6, fila=1)
    d.nodo("n4", "p_nod", "task", "Incluir en bloque y calcular hash del encabezado", 7, estilo=C)
    d.nodo("n5", "p_nod", "end", "Bloque añadido", 8)
    d.flujo("n0", "n1"); d.flujo("n1", "n2"); d.flujo("n2", "n4", "sí"); d.flujo("n2", "n3", "no", via="abajo"); d.flujo("n4", "n5")
    d.nota("n1", "SHA-256 + XMSS: integridad y autenticidad", w=170)
    d.nota("n4", "SHA-256: hash del encabezado de bloque y minado", w=170, dx=10)
    d.mensaje("w4", "n0", "transacción firmada")
    return d


PAGINA = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/bpmn-js@17.11.1/dist/assets/diagram-js.css">
<link rel="stylesheet" href="https://unpkg.com/bpmn-js@17.11.1/dist/assets/bpmn-js.css">
<style>html,body{{margin:0;background:#fff}} #c{{width:{w}px;height:{h}px}}
.djs-container text, .djs-label {{font-family: system-ui, "Segoe UI", sans-serif !important}}</style>
<script src="https://unpkg.com/bpmn-js@17.11.1/dist/bpmn-viewer.production.min.js"></script></head>
<body><div id="c"></div><script>
const xml = {xml};
const v = new BpmnJS({{container: "#c"}});
v.importXML(xml).then(() => {{ v.get("canvas").viewbox({{x: -10, y: -10, width: {w}, height: {h}}}); document.title = "ok"; }})
 .catch(e => {{ document.body.innerText = "ERROR " + e; }});
</script></body></html>"""


def capas_html(rev):
    vp = rev[rev["revision"] == "VP"]
    filas = []
    for c in ["C1", "C2", "C3", "C4", "C5", "C6", "INF"]:
        nombre, desc = CAPAS[c]
        sub = vp[vp["capa_arquitectura"] == c]
        par = rev[(rev["capa_arquitectura"] == c) & (rev["revision"] == "Parcial")]
        chips = "".join(f'<span class="chip"><b>{n}</b> {escape(k)}</span>' for k, n in sub["control"].value_counts().items())
        chips_p = "".join(f'<span class="chip p"><b>{n}</b> {escape(k)}</span>' for k, n in par["control"].value_counts().items())
        elems = sorted(set(sub["elemento_software"]))
        filas.append(f'''<div class="fila {'inf' if c == 'INF' else ''}"><div class="cap"><div class="id">{c}</div><div><div class="n">{escape(nombre)}</div><div class="d">{escape(desc)}</div></div></div>
<div class="ctl">{chips or '<span class="vacio">Sin controles VP</span>'}{chips_p}</div>
<div class="el">{"<br>".join(escape(e) for e in elems[:6]) or "—"}{"<br>…" if len(elems) > 6 else ""}</div></div>''')
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#fff;font:13px/1.4 system-ui,"Segoe UI",sans-serif;color:#0b0b0b}}
.w{{width:1180px;padding:18px}} h1{{font-size:17px;margin:0 0 4px}} .sub{{color:#52514e;margin-bottom:12px}}
.hd,.fila{{display:grid;grid-template-columns:330px 1fr 380px;gap:12px;align-items:center}}
.hd{{color:#52514e;font-size:12px;padding:0 10px 6px}}
.fila{{border:1px solid #c3c2b7;border-radius:8px;padding:10px;margin-bottom:6px;background:#fcfcfb}}
.fila.inf{{border-style:dashed;margin-top:14px}}
.cap{{display:flex;gap:10px;align-items:center}} .id{{background:#1c5cab;color:#fff;border-radius:6px;padding:4px 8px;font-weight:700;min-width:34px;text-align:center}}
.inf .id{{background:#898781}} .n{{font-weight:650}} .d{{color:#52514e;font-size:12px}}
.chip{{display:inline-block;border:1px solid #1c5cab;background:#dbe9fb;border-radius:12px;padding:2px 9px;margin:2px 4px 2px 0}}
.chip.p{{border-color:#c3c2b7;background:#f0efec;color:#52514e}} .vacio{{color:#898781;margin-right:8px}} .el{{font-size:12px;color:#52514e}}
.ley{{margin-top:10px;font-size:12px;color:#52514e}} .ley .chip{{margin-right:6px}}
</style></head><body><div class="w">
<h1>Capas de un sistema de software cuántico híbrido y controles detectados</h1>
<div class="sub">Pares (software, archivo, control) tras la revisión manual de los VP del notebook 06</div>
<div class="hd"><div>Capa</div><div>Controles (n.º de archivos)</div><div>Elementos de software que los usan</div></div>
{"".join(filas)}
<div class="ley"><span class="chip"><b>n</b> VP confirmado</span><span class="chip p"><b>n</b> Parcial (término real, sin función de seguridad)</span></div>
</div></body></html>"""


# ---------------------------------------------------------------------------
# 4. Rendimiento comparado de los modelos en el dominio (con y sin preprocesado)
#    Precisión estimada  = detecciones de pares VP confirmados / detecciones
#    Exhaustividad rel.  = pares VP confirmados que encuentra / pares VP confirmados de todas las combinaciones (pooling)
# ---------------------------------------------------------------------------
MODELOS = [("codebert", "CodeBERT"), ("graphcodebert", "GraphCodeBERT")]
MODOS = [("sin_preprocesado", "Sin preprocesado", "#2a78d6"), ("con_preprocesado", "Con preprocesado", "#eb6834")]
CONSENSO_MIN = 6


def rendimiento(rev):
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    d = pd.read_sql("SELECT software, archivo, control, modelo, modo, pliegues FROM detecciones", con)
    vp = rev[rev["revision"] == "VP"][["software", "archivo", "control"]].assign(vp=True)
    d = d.merge(vp, on=["software", "archivo", "control"], how="left")
    d["vp"] = d["vp"].eq(True)
    total = len(vp)
    filas = []
    for subconj, sub in (("todas", d), ("consenso", d[d["pliegues"] >= CONSENSO_MIN])):
        for (m, mo), g in sub.groupby(["modelo", "modo"]):
            p, r = g["vp"].mean(), g["vp"].sum() / total
            filas.append({"subconjunto": subconj, "modelo": m, "modo": mo, "detecciones": len(g), "vp_confirmados": int(g["vp"].sum()),
                          "precision": p, "exhaustividad_relativa": r, "f1": 2 * p * r / (p + r) if p + r else 0.0})
    return pd.DataFrame(filas), total


def rendimiento_html(df, total):
    metricas = [("precision", "Precisión estimada"), ("exhaustividad_relativa", "Exhaustividad relativa"), ("f1", "F1 estimado")]
    filas_sub = [("todas", "Todas las detecciones"), ("consenso", f"Solo consenso (≥ {CONSENSO_MIN} de 10 pliegues)")]
    W, H, L, B, T = 330, 210, 40, 34, 22         # panel
    bar, gap_s, gap_c = 24, 2, 56                # ancho de columna, separación entre series y entre modelos

    def techo(v):                               # (máximo del eje, paso entre marcas): marcas en números redondos
        for t, paso in ((10, 2), (20, 5), (25, 5), (30, 10), (40, 10), (50, 10), (60, 20), (80, 20), (100, 25)):
            if v <= t:
                return t, paso
        return 100, 25

    def panel(sub, met):
        g = df[df["subconjunto"] == sub].set_index(["modelo", "modo"])
        top, paso = techo(100 * df[met].max())   # misma escala en las dos filas de una métrica
        sy = lambda v: T + (1 - v / top) * (H - T - B)
        out = [f'<svg viewBox="0 0 {W} {H}" width="{W}" height="{H}">']
        for t in range(0, top + 1, paso):
            out.append(f'<line x1="{L}" x2="{W - 8}" y1="{sy(t):.1f}" y2="{sy(t):.1f}" class="{"bl" if t == 0 else "gl"}"/>'
                       f'<text x="{L - 6}" y="{sy(t) + 4:.1f}" class="ax" text-anchor="end">{t:g}%</text>')
        grupo = 2 * bar + gap_s
        x0 = L + (W - 8 - L - (2 * grupo + gap_c)) / 2
        for i, (m, mlab) in enumerate(MODELOS):
            gx = x0 + i * (grupo + gap_c)
            for j, (mo, _, color) in enumerate(MODOS):
                v = 100 * g.loc[(m, mo), met]
                x, y, h = gx + j * (bar + gap_s), sy(v), sy(0) - sy(v)
                r = min(4, h / 2, bar / 2)
                path = (f"M{x},{sy(0)}V{y + r}a{r},{r} 0 0 1 {r},{-r}h{bar - 2 * r}a{r},{r} 0 0 1 {r},{r}V{sy(0)}Z" if h > 0
                        else f"M{x},{sy(0)}h{bar}")
                out.append(f'<path d="{path}" fill="{color}"><title>{mlab} · {escape(MODOS[j][1])}: {v:.1f} %</title></path>'
                           f'<text x="{x + bar / 2}" y="{y - 5:.1f}" class="val" text-anchor="middle">{v:.0f}</text>')
            out.append(f'<text x="{gx + grupo / 2}" y="{H - B + 18}" class="cat" text-anchor="middle">{mlab}</text>')
        out.append("</svg>")
        return "".join(out)

    celdas = "".join(f'<div class="rl">{escape(lab)}</div>' + "".join(
        f'<div class="pn"><div class="pt">{escape(mlab)}</div>{panel(sub, met)}</div>' for met, mlab in metricas)
        for sub, lab in filas_sub)
    ley = "".join(f'<span><i style="background:{c}"></i>{escape(l)}</span>' for _, l, c in MODOS)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#fcfcfb;font:13px/1.4 system-ui,"Segoe UI",sans-serif;color:#0b0b0b}}
.w{{width:1080px;padding:18px 20px}} h1{{font-size:17px;margin:0 0 4px}} .sub{{color:#52514e;margin-bottom:10px}}
.ley{{display:flex;gap:18px;color:#52514e;margin-bottom:6px}} .ley span{{display:inline-flex;align-items:center;gap:6px}}
.ley i{{width:10px;height:10px;border-radius:2px;display:inline-block}}
.g{{display:grid;grid-template-columns:repeat(3,{W}px);gap:4px 24px}} .rl{{grid-column:1/-1;font-weight:650;margin-top:10px;border-bottom:1px solid #e1e0d9;padding-bottom:3px}}
.pt{{color:#52514e;font-size:12px;margin:6px 0 0 {L}px}}
svg text{{font-size:11px}} .ax{{fill:#898781}} .cat{{fill:#52514e;font-size:12px}} .val{{fill:#0b0b0b;font-weight:600}}
.gl{{stroke:#e1e0d9;stroke-width:1}} .bl{{stroke:#c3c2b7;stroke-width:1}}
.nota{{color:#52514e;font-size:12px;margin-top:12px;max-width:1040px}}
</style></head><body><div class="w">
<h1>Rendimiento de CodeBERT y GraphCodeBERT en software cuántico, con y sin preprocesado</h1>
<div class="sub">Métricas estimadas con los {total} pares (software, archivo, control) confirmados como VP en la revisión manual</div>
<div class="ley">{ley}</div>
<div class="g">{celdas}</div>
<div class="nota">Precisión estimada = detecciones de pares VP confirmados / detecciones del modelo. Exhaustividad relativa = pares VP confirmados que
encuentra el modelo / {total} pares VP confirmados entre las cuatro combinaciones (<i>pooling</i>; no incluye los VP que ningún modelo detectó).
F1 = media armónica de ambas. Cada métrica usa la misma escala en las dos filas.</div>
</div></body></html>"""


if __name__ == "__main__":
    rev = construir_revision()
    print(rev["revision"].value_counts().to_string())
    BPMN_DIR.mkdir(parents=True, exist_ok=True); RENDER_DIR.mkdir(parents=True, exist_ok=True)
    tamanos = {}
    for d in (bpmn_nube(), bpmn_catalyst(), bpmn_braket(), bpmn_qrl()):
        xml = d.xml()
        (BPMN_DIR / f"{d.id}.bpmn").write_text(xml, encoding="utf-8")
        w, h = d.tamano()
        (RENDER_DIR / f"bpmn_{d.id}.html").write_text(PAGINA.format(w=w, h=h, xml=json.dumps(xml)), encoding="utf-8")
        tamanos[f"bpmn_{d.id}"] = (w, h)
    (RENDER_DIR / "capas.html").write_text(capas_html(rev), encoding="utf-8")
    tamanos["capas"] = (1216, 0)
    rend, total = rendimiento(rev)
    rend.round(4).to_csv(ROOT / "resultados" / "patrones_vp" / "rendimiento_modelos.csv", index=False)
    print(rend.round(3).to_string(index=False))
    (RENDER_DIR / "rendimiento.html").write_text(rendimiento_html(rend, total), encoding="utf-8")
    tamanos["rendimiento"] = (1120, 720)
    (RENDER_DIR / "tamanos.json").write_text(json.dumps(tamanos), encoding="utf-8")
    print("Generado:", CSV, BPMN_DIR, RENDER_DIR)
