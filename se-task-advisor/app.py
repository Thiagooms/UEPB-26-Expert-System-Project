from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs
import html
import mimetypes

from inference_engine import infer


BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"


FIELD_LABELS = {
    "task_complexity": "Complexidade da task",
    "task_clarity": "Clareza do requisito",
    "project_context": "Contexto do projeto",
    "affected_area": "Area afetada",
    "test_coverage": "Cobertura de testes",
    "regression_risk": "Risco de regressao",
    "module_familiarity": "Familiaridade com o modulo",
    "small_pr": "Mudanca cabe em PR pequeno",
}


VALUE_LABELS = {
    "simple": "Simples",
    "medium": "Media",
    "high": "Alta",
    "clear": "Clara",
    "partial": "Parcial",
    "low": "Baixa",
    "sufficient": "Suficiente",
    "insufficient": "Insuficiente",
    "ui": "Interface",
    "backend": "Backend",
    "database": "Banco de dados",
    "auth": "Autenticacao",
    "payment": "Pagamento",
    "security": "Seguranca",
    "business_rule": "Regra de negocio",
    "good": "Boa",
    "none": "Nenhuma",
    "yes": "Sim",
    "no": "Nao",
}


def render_template(name, **context):
    content = (TEMPLATE_DIR / name).read_text(encoding="utf-8")
    for key, value in context.items():
        content = content.replace("{{ " + key + " }}", str(value))
    return content.encode("utf-8")


def escape(value):
    return html.escape(str(value), quote=True)


def facts_from_body(body):
    parsed = parse_qs(body.decode("utf-8"))
    return {key: parsed.get(key, [""])[0] for key in FIELD_LABELS}


def build_facts_html(facts):
    rows = []
    for key, label in FIELD_LABELS.items():
        value = VALUE_LABELS.get(facts.get(key), facts.get(key, ""))
        rows.append(
            "<tr>"
            f"<th>{escape(label)}</th>"
            f"<td>{escape(value)}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def build_rules_html(fired_rules):
    if not fired_rules:
        return "<p>Nenhuma regra foi acionada.</p>"

    items = []
    for rule in fired_rules:
        items.append(
            "<article class=\"rule-card\">"
            f"<strong>{escape(rule['id'])} - {escape(rule['name'])}</strong>"
            f"<p>{escape(rule['description'])}</p>"
            "</article>"
        )
    return "\n".join(items)


class TaskAdvisorHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self.respond_html(render_template("index.html"))
            return

        if self.path.startswith("/static/"):
            self.serve_static()
            return

        self.send_error(404, "Pagina nao encontrada")

    def do_POST(self):
        if self.path != "/result":
            self.send_error(404, "Pagina nao encontrada")
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        facts = facts_from_body(self.rfile.read(content_length))
        result = infer(facts)
        risk_class = f"risk-{result['risk_level']}"

        self.respond_html(
            render_template(
                "result.html",
                risk_level=escape(result["risk_level"].upper()),
                risk_class=escape(risk_class),
                score=escape(result["score"]),
                diagnosis=escape(result["diagnosis"]),
                facts_rows=build_facts_html(facts),
                fired_rules=build_rules_html(result["fired_rules"]),
            )
        )

    def serve_static(self):
        requested = (BASE_DIR / self.path.lstrip("/")).resolve()
        if not str(requested).startswith(str(STATIC_DIR.resolve())):
            self.send_error(403, "Acesso negado")
            return

        if not requested.exists() or not requested.is_file():
            self.send_error(404, "Arquivo nao encontrado")
            return

        content_type = mimetypes.guess_type(requested.name)[0] or "application/octet-stream"
        data = requested.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def respond_html(self, data):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run(host="127.0.0.1", port=8000):
    server = ThreadingHTTPServer((host, port), TaskAdvisorHandler)
    print(f"Servidor iniciado em http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
