"""Aplicação FastAPI da área de rotulagem."""
from __future__ import annotations

import csv
import io
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware

from rotulagem import auth
from rotulagem.config import (
    base_url,
    carregar_municipio,
    db_path,
    municipio_id,
    rotulagem_cfg,
)
from rotulagem.db import agora, db, init_db
from rotulagem.fila import metrica_top30, obter_ou_criar_fila, progresso_usuario, top30_ids
from rotulagem.pagamentos import por_id
from rotulagem.ranking import carregar_ranking

COOKIE = "rotulagem_sessao"
ROOT = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(ROOT / "templates"))


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["X-Frame-Options"] = "DENY"
        return resp


def create_app() -> FastAPI:
    init_db(db_path())
    app = FastAPI(title="Rotulagem", docs_url=None, redoc_url=None)
    app.add_middleware(SecurityHeaders)
    app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")

    def mun_cfg():
        mun = carregar_municipio()
        return mun, rotulagem_cfg(mun)

    def exigir_habilitada():
        mun, rcfg = mun_cfg()
        if not rcfg.get("habilitada"):
            raise HTTPException(503, "Rotulagem desabilitada neste município.")
        return mun, rcfg

    def con_db():
        with db(db_path()) as con:
            yield con

    def get_user(request: Request, con=Depends(con_db)):
        return auth.usuario_da_sessao(con, request.cookies.get(COOKIE))

    def login_required(request: Request, con=Depends(con_db)):
        exigir_habilitada()
        u = auth.usuario_da_sessao(con, request.cookies.get(COOKIE))
        if not u:
            raise HTTPException(status_code=303, headers={"Location": "/entrar"})
        return u

    def admin_required(u=Depends(login_required)):
        if u["papel"] != "admin":
            raise HTTPException(403, "Só admin.")
        return u

    def page(request: Request, u=None, **extra):
        mun, rcfg = mun_cfg()
        data = {
            "request": request,
            "municipio": mun,
            "municipio_nome": mun.get("nome") or mun.get("id"),
            "usuario": u,
            "csrf": u["csrf"] if u else "",
            "rotulagem": rcfg,
        }
        data.update(extra)
        return data

    def set_cookie(resp: Response, token: str):
        resp.set_cookie(COOKIE, token, httponly=True, samesite="lax", max_age=14 * 24 * 3600, path="/")

    def fila_prog(con, u, rcfg):
        fila_row = obter_ou_criar_fila(
            con,
            municipio_id=municipio_id(),
            exercicio=int(rcfg["exercicio"]),
            tamanho=int(rcfg["fila_tamanho"]),
            fracao_amostra=float(rcfg["fracao_amostra"]),
        )
        return fila_row, progresso_usuario(con, fila_row["id"], municipio_id(), u["id"])

    @app.get("/saude")
    def saude():
        mun, rcfg = mun_cfg()
        return {"ok": True, "municipio_id": municipio_id(), "habilitada": bool(rcfg.get("habilitada")), "nome": mun.get("nome")}

    @app.get("/", response_class=HTMLResponse)
    def raiz(u=Depends(get_user)):
        exigir_habilitada()
        return RedirectResponse("/fila" if u else "/entrar", status_code=303)

    @app.get("/entrar", response_class=HTMLResponse)
    def entrar_get(request: Request, u=Depends(get_user)):
        exigir_habilitada()
        if u:
            return RedirectResponse("/fila", status_code=303)
        return templates.TemplateResponse(request, "entrar.html", page(request, erro=request.query_params.get("erro")))

    @app.post("/entrar")
    def entrar_post(
        request: Request,
        email: Annotated[str, Form()],
        senha: Annotated[str, Form()],
        con=Depends(con_db),
    ):
        exigir_habilitada()
        row = con.execute(
            "SELECT * FROM usuarios WHERE municipio_id = ? AND email = ? AND ativo = 1",
            (municipio_id(), email.strip().lower()),
        ).fetchone()
        if not row or not auth.verificar_senha(senha, row["senha_hash"]):
            return templates.TemplateResponse(
                request,
                "entrar.html",
                page(request, erro="E-mail ou senha não conferem."),
                status_code=401,
            )
        token, _ = auth.criar_sessao(con, row["id"])
        resp = RedirectResponse("/fila", status_code=303)
        set_cookie(resp, token)
        return resp

    @app.post("/sair")
    def sair(request: Request, csrf: Annotated[str, Form()] = "", con=Depends(con_db)):
        token = request.cookies.get(COOKIE)
        u = auth.usuario_da_sessao(con, token)
        if u and csrf and not auth.exigir_csrf(u, csrf):
            raise HTTPException(400, "CSRF inválido.")
        auth.apagar_sessao(con, token)
        resp = RedirectResponse("/entrar", status_code=303)
        resp.delete_cookie(COOKIE, path="/")
        return resp

    @app.get("/fila", response_class=HTMLResponse)
    def fila(request: Request, u=Depends(login_required), con=Depends(con_db)):
        _, rcfg = mun_cfg()
        _, prog = fila_prog(con, u, rcfg)
        if prog["total"] and prog["feitos"] >= prog["total"]:
            return templates.TemplateResponse(request, "vazio.html", page(request, u, progresso=prog))
        return templates.TemplateResponse(request, "fila.html", page(request, u, progresso=prog))

    @app.get("/gasto", response_class=HTMLResponse)
    def gasto(request: Request, u=Depends(login_required), con=Depends(con_db)):
        _, rcfg = mun_cfg()
        _, prog = fila_prog(con, u, rcfg)
        # Toast no próximo item (Prodigy); Desfazer volta ao pagamento anterior.
        toast_valor = request.cookies.get("rotulo_toast")
        desfazer_id = request.cookies.get("rotulo_desfazer")
        if request.query_params.get("desfazer") and desfazer_id:
            mostrar_id = desfazer_id
            selecionado = None
            toast_valor = None
        elif prog["proximo"]:
            mostrar_id = str(prog["proximo"]["pagamento_id"])
            selecionado = None
        else:
            return RedirectResponse("/fila", status_code=303)
        pag = por_id(int(rcfg["exercicio"]), mostrar_id)
        if not pag:
            return templates.TemplateResponse(
                request,
                "erro.html",
                page(request, u, mensagem="A fila ou o gasto não carregou. Tente de novo."),
                status_code=404,
            )
        pos = next(
            (int(it["posicao"]) + 1 for it in prog["itens"] if str(it["pagamento_id"]) == str(mostrar_id)),
            prog["feitos"] + 1,
        )
        return templates.TemplateResponse(
            request,
            "gasto.html",
            page(
                request,
                u,
                pagamento=pag,
                progresso=prog,
                posicao=pos,
                toast=bool(toast_valor),
                selecionado=selecionado,
                pagamento_id_form=mostrar_id,
                desfazer_id=desfazer_id,
            ),
        )

    @app.post("/gasto/rotular")
    def rotular(
        valor: Annotated[str, Form()],
        csrf: Annotated[str, Form()],
        comentario: Annotated[str, Form()] = "",
        pagamento_id: Annotated[str, Form()] = "",
        u=Depends(login_required),
        con=Depends(con_db),
    ):
        if not auth.exigir_csrf(u, csrf):
            raise HTTPException(400, "CSRF inválido.")
        if valor not in ("normal", "merece_explicacao", "nao_sei"):
            raise HTTPException(400, "Rótulo inválido.")
        _, rcfg = mun_cfg()
        _, prog = fila_prog(con, u, rcfg)
        pid = pagamento_id or (str(prog["proximo"]["pagamento_id"]) if prog["proximo"] else "")
        if not pid or pid not in {str(it["pagamento_id"]) for it in prog["itens"]}:
            raise HTTPException(400, "Pagamento fora da fila.")
        agora_s = agora()
        con.execute(
            """
            INSERT INTO rotulos (municipio_id, pagamento_id, usuario_id, valor, comentario, criado_em, atualizado_em)
            VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(municipio_id, pagamento_id, usuario_id) DO UPDATE SET
              valor=excluded.valor, comentario=excluded.comentario, atualizado_em=excluded.atualizado_em
            """,
            (municipio_id(), pid, u["id"], valor, (comentario or "").strip() or None, agora_s, agora_s),
        )
        resp = RedirectResponse("/gasto", status_code=303)
        resp.set_cookie("rotulo_toast", valor, max_age=12, path="/", samesite="lax")
        resp.set_cookie("rotulo_desfazer", pid, max_age=12, path="/", samesite="lax")
        return resp

    @app.post("/gasto/desfazer")
    def desfazer(
        csrf: Annotated[str, Form()],
        pagamento_id: Annotated[str, Form()],
        u=Depends(login_required),
        con=Depends(con_db),
    ):
        if not auth.exigir_csrf(u, csrf):
            raise HTTPException(400, "CSRF inválido.")
        con.execute(
            "DELETE FROM rotulos WHERE municipio_id = ? AND pagamento_id = ? AND usuario_id = ?",
            (municipio_id(), pagamento_id, u["id"]),
        )
        resp = RedirectResponse("/gasto?desfazer=1", status_code=303)
        resp.set_cookie("rotulo_desfazer", pagamento_id, max_age=30, path="/", samesite="lax")
        resp.delete_cookie("rotulo_toast", path="/")
        return resp

    @app.get("/admin/convidar", response_class=HTMLResponse)
    def convidar_get(request: Request, u=Depends(admin_required), con=Depends(con_db)):
        usuarios = con.execute(
            "SELECT id, nome, email, papel FROM usuarios WHERE municipio_id = ? AND ativo = 1 ORDER BY papel, nome",
            (municipio_id(),),
        ).fetchall()
        return templates.TemplateResponse(
            request,
            "convidar.html",
            page(request, u, usuarios=usuarios, link_gerado=request.query_params.get("link")),
        )

    @app.post("/admin/convidar")
    def convidar_post(
        email: Annotated[str, Form()],
        prazo_dias: Annotated[int, Form()],
        csrf: Annotated[str, Form()],
        u=Depends(admin_required),
        con=Depends(con_db),
    ):
        if not auth.exigir_csrf(u, csrf):
            raise HTTPException(400, "CSRF inválido.")
        if prazo_dias not in (7, 30):
            raise HTTPException(400, "Prazo inválido.")
        token = secrets.token_urlsafe(24)
        expira = (datetime.now(timezone.utc) + timedelta(days=prazo_dias)).strftime("%Y-%m-%dT%H:%M:%SZ")
        con.execute(
            """
            INSERT INTO convites (token, municipio_id, email, papel, expira_em, criado_por, criado_em)
            VALUES (?,?,?,?,?,?,?)
            """,
            (token, municipio_id(), email.strip().lower(), "rotulador", expira, u["id"], agora()),
        )
        return RedirectResponse(f"/admin/convidar?link={base_url()}/convite/{token}", status_code=303)

    @app.post("/admin/remover/{usuario_id}")
    def remover(usuario_id: int, csrf: Annotated[str, Form()], u=Depends(admin_required), con=Depends(con_db)):
        if not auth.exigir_csrf(u, csrf):
            raise HTTPException(400, "CSRF inválido.")
        if usuario_id == u["id"]:
            raise HTTPException(400, "Não remova a si mesmo.")
        con.execute(
            "UPDATE usuarios SET ativo = 0 WHERE id = ? AND municipio_id = ?",
            (usuario_id, municipio_id()),
        )
        return RedirectResponse("/admin/convidar", status_code=303)

    @app.get("/convite/{token}", response_class=HTMLResponse)
    def convite_get(token: str, request: Request, con=Depends(con_db)):
        exigir_habilitada()
        c = con.execute("SELECT * FROM convites WHERE token = ?", (token,)).fetchone()
        erro = None
        if not c:
            erro = "Convite inválido."
        elif c["revogado_em"]:
            erro = "Convite revogado."
        elif c["usado_em"]:
            erro = "Convite já usado."
        elif c["expira_em"] < agora():
            erro = "Convite expirado."
        return templates.TemplateResponse(request, "aceitar_convite.html", page(request, convite=c, token=token, erro=erro))

    @app.post("/convite/{token}")
    def convite_post(
        token: str,
        request: Request,
        nome: Annotated[str, Form()],
        senha: Annotated[str, Form()],
        con=Depends(con_db),
    ):
        exigir_habilitada()
        c = con.execute("SELECT * FROM convites WHERE token = ?", (token,)).fetchone()
        if not c or c["revogado_em"] or c["usado_em"] or c["expira_em"] < agora():
            return templates.TemplateResponse(
                request,
                "aceitar_convite.html",
                page(request, convite=c, token=token, erro="Convite inválido ou expirado."),
                status_code=400,
            )
        if len(senha) < 8:
            return templates.TemplateResponse(
                request,
                "aceitar_convite.html",
                page(request, convite=c, token=token, erro="Senha com pelo menos 8 caracteres."),
                status_code=400,
            )
        if con.execute(
            "SELECT id FROM usuarios WHERE municipio_id = ? AND email = ?",
            (c["municipio_id"], c["email"]),
        ).fetchone():
            return templates.TemplateResponse(
                request,
                "aceitar_convite.html",
                page(request, convite=c, token=token, erro="Já existe conta com este e-mail."),
                status_code=400,
            )
        cur = con.execute(
            """
            INSERT INTO usuarios (municipio_id, email, nome, senha_hash, papel, ativo, criado_em)
            VALUES (?,?,?,?,?,1,?)
            """,
            (c["municipio_id"], c["email"], nome.strip(), auth.hash_senha(senha), c["papel"], agora()),
        )
        con.execute("UPDATE convites SET usado_em = ? WHERE token = ?", (agora(), token))
        sess, _ = auth.criar_sessao(con, cur.lastrowid)
        resp = RedirectResponse("/fila", status_code=303)
        set_cookie(resp, sess)
        return resp

    @app.get("/admin/progresso", response_class=HTMLResponse)
    def progresso(request: Request, u=Depends(admin_required), con=Depends(con_db)):
        _, rcfg = mun_cfg()
        mid = municipio_id()
        fila_row, _ = fila_prog(con, u, rcfg)
        total = con.execute(
            "SELECT COUNT(*) AS n FROM fila_itens WHERE fila_id = ?", (fila_row["id"],)
        ).fetchone()["n"]
        cobertura = con.execute(
            """
            SELECT COUNT(DISTINCT pagamento_id) AS n FROM rotulos
            WHERE municipio_id = ? AND pagamento_id IN (
              SELECT pagamento_id FROM fila_itens WHERE fila_id = ?
            )
            """,
            (mid, fila_row["id"]),
        ).fetchone()["n"]
        acordo = con.execute(
            """
            SELECT COUNT(*) AS n FROM (
              SELECT pagamento_id FROM rotulos WHERE municipio_id = ?
              GROUP BY pagamento_id HAVING COUNT(DISTINCT usuario_id) >= 2
            )
            """,
            (mid,),
        ).fetchone()["n"]
        ranking = carregar_ranking(mid, int(rcfg["exercicio"]))
        metrica = metrica_top30(
            con,
            municipio_id=mid,
            top_ids=top30_ids(ranking, int(rcfg.get("top_n_metrica") or 30)),
            min_rotulos=int(rcfg.get("min_rotulos_metrica") or 20),
        )
        por_pessoa = con.execute(
            """
            SELECT u.nome,
                   SUM(CASE WHEN r.id IS NOT NULL THEN 1 ELSE 0 END) AS feitos,
                   SUM(CASE WHEN r.valor = 'merece_explicacao' THEN 1 ELSE 0 END) AS merece,
                   SUM(CASE WHEN r.valor = 'nao_sei' THEN 1 ELSE 0 END) AS nao_sei
            FROM usuarios u
            LEFT JOIN rotulos r ON r.usuario_id = u.id AND r.municipio_id = u.municipio_id
            WHERE u.municipio_id = ? AND u.ativo = 1
            GROUP BY u.id
            ORDER BY feitos DESC, u.nome
            """,
            (mid,),
        ).fetchall()
        return templates.TemplateResponse(
            request,
            "progresso.html",
            page(
                request,
                u,
                cobertura=cobertura,
                total_fila=total,
                acordo=acordo,
                metrica=metrica,
                por_pessoa=por_pessoa,
            ),
        )

    def export_rows(con, mid, fila_id):
        return con.execute(
            """
            SELECT r.municipio_id, f.exercicio, r.pagamento_id, i.origem AS origem_fila,
                   r.valor AS rotulo, r.comentario, r.usuario_id, u.email AS usuario_email,
                   r.atualizado_em AS rotulado_em
            FROM rotulos r
            JOIN usuarios u ON u.id = r.usuario_id
            JOIN filas f ON f.id = ?
            JOIN fila_itens i ON i.fila_id = f.id AND i.pagamento_id = r.pagamento_id
            WHERE r.municipio_id = ?
            ORDER BY r.atualizado_em, r.pagamento_id
            """,
            (fila_id, mid),
        ).fetchall()

    @app.get("/admin/export.csv")
    def export_csv(u=Depends(admin_required), con=Depends(con_db)):
        _, rcfg = mun_cfg()
        mid = municipio_id()
        fila_row, _ = fila_prog(con, u, rcfg)
        rows = export_rows(con, mid, fila_row["id"])
        buf = io.StringIO()
        campos = [
            "municipio_id", "exercicio", "pagamento_id", "origem_fila",
            "rotulo", "comentario", "usuario_id", "usuario_email", "rotulado_em",
        ]
        w = csv.DictWriter(buf, fieldnames=campos)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in campos})
        return Response(
            buf.getvalue().encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="rotulos_{mid}.csv"'},
        )

    @app.get("/admin/export.json")
    def export_json(u=Depends(admin_required), con=Depends(con_db)):
        _, rcfg = mun_cfg()
        mid = municipio_id()
        fila_row, _ = fila_prog(con, u, rcfg)
        rows = export_rows(con, mid, fila_row["id"])
        return JSONResponse([
            {
                "municipio_id": r["municipio_id"],
                "exercicio": r["exercicio"],
                "pagamento_id": r["pagamento_id"],
                "origem_fila": r["origem_fila"],
                "rotulo": r["rotulo"],
                "comentario": r["comentario"],
                "usuario_id": r["usuario_id"],
                "usuario_email": r["usuario_email"],
                "rotulado_em": r["rotulado_em"],
            }
            for r in rows
        ])

    @app.exception_handler(HTTPException)
    async def http_exc(request: Request, exc: HTTPException):
        if exc.status_code == 303 and exc.headers and exc.headers.get("Location"):
            return RedirectResponse(exc.headers["Location"], status_code=303)
        if exc.status_code == 403:
            return templates.TemplateResponse(
                request,
                "erro.html",
                page(request, mensagem="Você não tem permissão para esta página."),
                status_code=403,
            )
        if exc.status_code == 503:
            return HTMLResponse("<p>Rotulagem desabilitada.</p>", status_code=503)
        return HTMLResponse(exc.detail or "Erro", status_code=exc.status_code)

    return app


app = create_app()
