from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import joinedload
from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.models import (
    Categoria,
    ClassificacaoGasto,
    ItemOrcamento,
    Lancamento,
    ModoPagamento,
    ProjecaoItem,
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
    projecao = session.exec(
        select(ProjecaoMensal).where(ProjecaoMensal.mes_referencia == mes)
    ).first()

    # Busca os itens projetados do mês junto com as definições de ItemOrcamento
    itens_proj = (
        session.exec(
            select(ProjecaoItem, ItemOrcamento)
            .join(ItemOrcamento, ProjecaoItem.item_id == ItemOrcamento.id)
            .where(ProjecaoItem.projecao_id == projecao.id)
        ).all()
        if projecao
        else []
    )

    entradas_projetadas = Decimal("0.00")
    total_projetado = Decimal("0.00")
    fixo_projetado = Decimal("0.00")
    projetado_por_categoria: dict[int, Decimal] = {}

    for proj_item, item_orc in itens_proj:
        if item_orc.tipo == TipoLancamento.ENTRADA:
            entradas_projetadas += proj_item.valor_mensal
        else:
            total_projetado += proj_item.valor_mensal
            if item_orc.classificacao == ClassificacaoGasto.FIXO:
                fixo_projetado += proj_item.valor_mensal
            projetado_por_categoria[item_orc.categoria_id] = (
                projetado_por_categoria.get(item_orc.categoria_id, Decimal("0.00"))
                + proj_item.valor_mensal
            )

    # Lançamentos realizados no mês
    ano, mes_num = map(int, mes.split("-"))
    data_inicio = date(ano, mes_num, 1)
    data_fim = date(ano + 1, 1, 1) if mes_num == 12 else date(ano, mes_num + 1, 1)

    lancamentos_db = session.exec(
        select(Lancamento).where(
            Lancamento.data >= data_inicio,
            Lancamento.data < data_fim,
        )
    ).all()

    total_entradas = sum(
        (item.valor for item in lancamentos_db if item.tipo == TipoLancamento.ENTRADA),
        Decimal("0.00"),
    )
    total_saidas = sum(
        (item.valor for item in lancamentos_db if item.tipo == TipoLancamento.SAIDA),
        Decimal("0.00"),
    )
    saldo = total_entradas - total_saidas

    gasto_por_categoria: dict[int, Decimal] = {}
    for item in lancamentos_db:
        if item.tipo == TipoLancamento.SAIDA and item.categoria_id is not None:
            gasto_por_categoria[item.categoria_id] = (
                gasto_por_categoria.get(item.categoria_id, Decimal("0.00")) + item.valor
            )

    # Lista de categorias de saída para as barras
    categorias_db = session.exec(
        select(Categoria)
        .where(Categoria.ativa.is_(True), Categoria.nome != "Entradas")
        .order_by(Categoria.id)
    ).all()

    categorias_resumo = [
        {
            "nome": cat.nome,
            "real": gasto_por_categoria.get(cat.id, Decimal("0.00")),
            "projetado": projetado_por_categoria.get(cat.id, Decimal("0.00")),
        }
        for cat in categorias_db
    ]

    resumo = {
        "mes_referencia": mes,
        "entradas": entradas_projetadas,
        "saidas_reais": total_saidas,
        "projecao_mensal": total_projetado,
        "fixo_projetado": fixo_projetado,
        "saldo_operacional": saldo,
    }

    return templates.TemplateResponse(
        request,
        "pages/dashboard.html",
        {
            "active_page": "dashboard",
            "resumo": resumo,
            "categorias": categorias_resumo,
        },
    )


@app.get("/projecoes", response_class=HTMLResponse)
def projecoes(
    request: Request,
    session: SessionDep,
    mes: str = "2026-12",
):
    projecao = session.exec(
        select(ProjecaoMensal).where(ProjecaoMensal.mes_referencia == mes)
    ).first()

    # Busca todos os itens projetados do mês junto com as definições de ItemOrcamento
    itens_proj = (
        session.exec(
            select(ProjecaoItem, ItemOrcamento)
            .join(ItemOrcamento, ProjecaoItem.item_id == ItemOrcamento.id)
            .where(ProjecaoItem.projecao_id == projecao.id)
            .order_by(ItemOrcamento.nome)
        ).all()
        if projecao
        else []
    )

    entradas_previstas = Decimal("0.00")
    total_projetado = Decimal("0.00")
    total_provisoes = Decimal("0.00")
    itens_por_categoria: dict[int, list[dict]] = {}
    total_por_categoria: dict[int, Decimal] = {}

    for proj_item, item_orc in itens_proj:
        if item_orc.tipo == TipoLancamento.ENTRADA:
            entradas_previstas += proj_item.valor_mensal
            continue

        total_projetado += proj_item.valor_mensal
        if item_orc.is_anual:
            total_provisoes += proj_item.valor_mensal

        cat_id = item_orc.categoria_id
        total_por_categoria[cat_id] = (
            total_por_categoria.get(cat_id, Decimal("0.00")) + proj_item.valor_mensal
        )
        itens_por_categoria.setdefault(cat_id, []).append(
            {
                "id": proj_item.id,
                "nome": item_orc.nome,
                "classificacao": item_orc.classificacao.value,
                "is_anual": item_orc.is_anual,
                "valor_anual": proj_item.valor_anual,
                "valor_mensal": proj_item.valor_mensal,
            }
        )

    categorias_db = session.exec(
        select(Categoria)
        .where(Categoria.ativa.is_(True), Categoria.nome != "Entradas")
        .order_by(Categoria.id)
    ).all()

    categorias_agrupadas = []
    for cat in categorias_db:
        itens_cat = itens_por_categoria.get(cat.id, [])
        if not itens_cat:
            continue
        categorias_agrupadas.append(
            {
                "id": cat.id,
                "nome": cat.nome,
                "cor": cat.cor,
                "total": total_por_categoria.get(cat.id, Decimal("0.00")),
                "itens": itens_cat,
            }
        )

    context = {
        "active_page": "projecoes",
        "mes_referencia": mes,
        "entradas_previstas": entradas_previstas,
        "total_projetado": total_projetado,
        "total_provisoes": total_provisoes,
        "saldo_projetado": entradas_previstas - total_projetado,
        "categorias": categorias_agrupadas,
    }
    return templates.TemplateResponse(request, "pages/projecoes.html", context)


@app.get("/lancamentos", response_class=HTMLResponse)
def lancamentos(
    request: Request,
    session: SessionDep,
    mes: str = "2026-12",
):
    ano, mes_num = map(int, mes.split("-"))
    data_inicio = date(ano, mes_num, 1)
    data_fim = date(ano + 1, 1, 1) if mes_num == 12 else date(ano, mes_num + 1, 1)

    lancamentos_db = session.exec(
        select(Lancamento)
        .options(
            joinedload(Lancamento.item),
            joinedload(Lancamento.categoria),
            joinedload(Lancamento.modo_pagamento),
        )
        .where(Lancamento.data >= data_inicio, Lancamento.data < data_fim)
        .order_by(Lancamento.data.desc(), Lancamento.id.desc())
    ).all()

    total_entradas = sum(
        (item.valor for item in lancamentos_db if item.tipo == TipoLancamento.ENTRADA),
        Decimal("0.00"),
    )
    total_saidas = sum(
        (item.valor for item in lancamentos_db if item.tipo == TipoLancamento.SAIDA),
        Decimal("0.00"),
    )

    categorias = session.exec(
        select(Categoria).where(Categoria.ativa.is_(True)).order_by(Categoria.nome)
    ).all()
    modos_pagamento = session.exec(
        select(ModoPagamento)
        .where(ModoPagamento.ativo.is_(True))
        .order_by(ModoPagamento.nome)
    ).all()

    context = {
        "active_page": "lancamentos",
        "mes_referencia": mes,
        "lancamentos": lancamentos_db,
        "total_entradas": total_entradas,
        "total_saidas": total_saidas,
        "saldo": total_entradas - total_saidas,
        "categorias": categorias,
        "modos_pagamento": modos_pagamento,
    }
    return templates.TemplateResponse(request, "pages/lancamentos.html", context)


@app.get("/configuracoes", response_class=HTMLResponse)
def configuracoes(request: Request, session: SessionDep):
    categorias = session.exec(select(Categoria).order_by(Categoria.nome)).all()
    modos_pagamento = session.exec(
        select(ModoPagamento).order_by(ModoPagamento.nome)
    ).all()
    return templates.TemplateResponse(
        request,
        "pages/configuracoes.html",
        {
            "active_page": "configuracoes",
            "categorias": categorias,
            "modos_pagamento": modos_pagamento,
        },
    )


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "version": settings.app_version}
