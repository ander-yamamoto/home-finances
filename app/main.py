from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.models import (
    Categoria,
    Lancamento,
    ProjecaoCategoria,
    ProjecaoMensal,
    TipoLancamento,
)

SessionDep = Annotated[Session, Depends(get_session)]

app = FastAPI(title=settings.app_name, version=settings.app_version)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["app_name"] = settings.app_name
templates.env.globals["version"] = settings.app_version


def format_brl(valor: Decimal | float) -> str:
    """Formata um número para o padrão monetário brasileiro (ex.: 1.234,56)."""
    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def format_pct(valor: float) -> str:
    """Formata porcentagem com vírgula decimal (ex.: 97,1%)."""
    return f"{valor:.1f}%".replace(".", ",")


templates.env.filters["brl"] = format_brl
templates.env.filters["pct"] = format_pct


@app.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    session: SessionDep,
    mes: str = "2026-12",
):
    # 1. Buscar a projeção do mês (se não existir, usa valores zerados)
    projecao = session.exec(
        select(ProjecaoMensal).where(ProjecaoMensal.mes_referencia == mes)
    ).first()

    entradas_projetadas = projecao.entradas_previstas if projecao else Decimal("0.00")

    # 2. Buscar lançamentos do mês selecionado (intervalo início/fim do mês)
    ano, mes_num = map(int, mes.split("-"))
    data_inicio = date(ano, mes_num, 1)
    if mes_num == 12:
        data_fim = date(ano + 1, 1, 1)
    else:
        data_fim = date(ano, mes_num + 1, 1)

    lancamentos = session.exec(
        select(Lancamento).where(
            Lancamento.data >= data_inicio,
            Lancamento.data < data_fim,
        )
    ).all()

    total_entradas = sum(
        (item.valor for item in lancamentos if item.tipo == TipoLancamento.ENTRADA),
        Decimal("0.00"),
    )
    total_saidas = sum(
        (item.valor for item in lancamentos if item.tipo == TipoLancamento.SAIDA),
        Decimal("0.00"),
    )
    saldo = total_entradas - total_saidas

    # Agrupar saídas reais por categoria_id
    gasto_por_categoria: dict[int, Decimal] = {}
    for item in lancamentos:
        if item.tipo == TipoLancamento.SAIDA and item.categoria_id is not None:
            gasto_por_categoria[item.categoria_id] = (
                gasto_por_categoria.get(item.categoria_id, Decimal("0.00")) + item.valor
            )

    # 3. Montar a lista de categorias com projetado vs. efetuado
    itens_projecao = (
        session.exec(
            select(ProjecaoCategoria).where(
                ProjecaoCategoria.projecao_id == projecao.id
            )
        ).all()
        if projecao
        else []
    )
    mapa_projecao = {item.categoria_id: item.valor_projetado for item in itens_projecao}
    total_projetado = sum(mapa_projecao.values(), Decimal("0.00"))

    categorias_db = session.exec(
        select(Categoria).where(Categoria.ativa.is_(True)).order_by(Categoria.id)
    ).all()

    categorias_resumo = []
    for cat in categorias_db:
        projetado = mapa_projecao.get(cat.id, Decimal("0.00"))
        efetuado = gasto_por_categoria.get(cat.id, Decimal("0.00"))
        categorias_resumo.append(
            {
                "nome": cat.nome,
                "real": efetuado,
                "projetado": projetado,
            }
        )

    resumo = {
        "mes_referencia": mes,
        "entradas": entradas_projetadas,
        "saidas_reais": total_saidas,
        "projecao_mensal": total_projetado,
        "saldo_operacional": saldo,
    }

    context = {
        "active_page": "dashboard",
        "resumo": resumo,
        "categorias": categorias_resumo,
    }
    return templates.TemplateResponse(request, "pages/dashboard.html", context)


@app.get("/projecoes", response_class=HTMLResponse)
def projecoes(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="pages/projecoes.html",
        context={
            "app_name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "active_page": "projecoes",
        },
    )


@app.get("/lancamentos", response_class=HTMLResponse)
def lancamentos(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="pages/lancamentos.html",
        context={
            "app_name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "active_page": "lancamentos",
        },
    )


@app.get("/configuracoes", response_class=HTMLResponse)
def configuracoes(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="pages/configuracoes.html",
        context={
            "app_name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "active_page": "configuracoes",
        },
    )


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "version": settings.app_version}
