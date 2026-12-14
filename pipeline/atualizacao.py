"""Decide o que a atualização semanal faz. Não empurra nada para o main.

O workflow chama `config`, e em caso de falha `falha`. Se o pipeline e a suíte
passam, `publicar` abre um pull request com os dados novos.
"""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TITULO_FALHA = "Atualização semanal não abriu PR"


def ler_config(caminho=None):
    path = Path(caminho) if caminho else RAIZ / "atualizacao.json"
    return json.loads(path.read_text(encoding="utf-8"))


def deve_rodar(doc, evento):
    """O agendamento obedece habilitada. O disparo manual sempre roda."""
    if evento == "schedule" and not doc.get("habilitada", True):
        return False
    return True


def escrever_saida(doc, evento, destino):
    seguir = deve_rodar(doc, evento)
    linhas = ["seguir=" + ("true" if seguir else "false")]
    if seguir:
        linhas.append("municipio=" + (doc.get("municipio") or "municipios/paulinia.json"))
    Path(destino).write_text("\n".join(linhas) + "\n", encoding="utf-8")


def texto_falha(log):
    miolo = (log or "").strip()
    if "Os totais não bateram" in miolo:
        motivo = "Os totais não bateram com o que a config declara. Nenhum pull request foi aberto."
    elif "Falha ao consultar" in miolo or "Não achei estas visões" in miolo:
        motivo = "A fonte não respondeu. Nenhum pull request foi aberto."
    elif miolo:
        motivo = "A atualização parou antes de abrir um pull request."
    else:
        motivo = "A suíte falhou depois do pipeline. Nenhum pull request foi aberto."
    cauda = "\n".join(miolo.splitlines()[-80:])
    corpo = motivo
    if cauda:
        corpo += "\n\n```\n" + cauda[-6000:] + "\n```"
    return corpo


def ha_mudanca(porcelain):
    return bool((porcelain or "").strip())


def comandos_publicacao(ramo):
    """Comandos do PR. Nenhum deles envia commit para o main."""
    mensagem = "Atualiza os dados publicados e os alertas novos da semana."
    return [
        ["git", "checkout", "-b", ramo],
        ["git", "add", "--", "data", "alertas", "municipios"],
        ["git", "commit", "-m", mensagem],
        ["git", "push", "-u", "origin", "HEAD"],
        ["gh", "pr", "create", "--base", "main", "--title", mensagem, "--body",
         "Gerado pela atualização semanal. A suíte passou neste runner. O main não foi alterado direto."],
    ]


def _run(cmd, **kwargs):
    subprocess.run(cmd, check=True, **kwargs)


def publicar(raiz=None):
    raiz = Path(raiz) if raiz else RAIZ
    status = subprocess.run(
        ["git", "status", "--porcelain", "--", "data", "alertas", "municipios"],
        cwd=raiz, capture_output=True, text=True, check=True,
    )
    if not ha_mudanca(status.stdout):
        print("Sem mudança nos dados. Nenhum pull request.")
        return 0
    _run(["git", "config", "user.name", "github-actions[bot]"], cwd=raiz)
    _run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], cwd=raiz)
    ramo = "atualizacao/" + datetime.now().strftime("%Y%m%d-%H%M")
    for cmd in comandos_publicacao(ramo):
        _run(cmd, cwd=raiz)
    return 0


def falha(log_path, raiz=None):
    raiz = Path(raiz) if raiz else RAIZ
    path = Path(log_path) if log_path else None
    log = path.read_text(encoding="utf-8", errors="replace") if path and path.is_file() else ""
    corpo = texto_falha(log)
    lista = subprocess.run(
        ["gh", "issue", "list", "--state", "open", "--search", TITULO_FALHA, "--json", "number,title"],
        cwd=raiz, capture_output=True, text=True, check=True,
    )
    abertas = [i for i in json.loads(lista.stdout or "[]") if i.get("title") == TITULO_FALHA]
    if abertas:
        _run(["gh", "issue", "comment", str(abertas[0]["number"]), "--body", corpo], cwd=raiz)
    else:
        _run(["gh", "issue", "create", "--title", TITULO_FALHA, "--body", corpo], cwd=raiz)
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        raise SystemExit(
            "Uso:\n"
            "  python3 -m pipeline.atualizacao config\n"
            "  python3 -m pipeline.atualizacao publicar\n"
            "  python3 -m pipeline.atualizacao falha /tmp/pipeline.log\n"
        )
    if argv[0] == "config":
        doc = ler_config()
        evento = os.environ.get("GITHUB_EVENT_NAME") or "workflow_dispatch"
        destino = os.environ.get("GITHUB_OUTPUT")
        if not destino:
            print("seguir=" + ("true" if deve_rodar(doc, evento) else "false"))
            return 0
        escrever_saida(doc, evento, destino)
        return 0
    if argv[0] == "publicar":
        return publicar()
    if argv[0] == "falha":
        return falha(argv[1] if len(argv) > 1 else "")
    raise SystemExit(f"Comando desconhecido: {argv[0]}")


if __name__ == "__main__":
    raise SystemExit(main())
