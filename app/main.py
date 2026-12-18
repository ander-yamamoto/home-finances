from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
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


def _parse_mes(mes: str) -> tuple[str, int, int, date, date]:
    """Valida 'YYYY-MM' e retorna (mes_str, ano, mes_num, data_inicio, data_fim)."""
    try:
        ano, mes_num = map(int, mes.split("-"))
        data_inicio = date(ano, mes_num, 1)
    except ValueError:
        hoje_dt = date.today()
        ano, mes_num = hoje_dt.year, hoje_dt.month
        mes = f"{ano:04d}-{mes_num:02d}"
        data_inicio = date(ano, mes_num, 1)

    data_fim = date(ano + 1, 1, 1) if mes_num == 12 else date(ano, mes_num + 1, 1)
    return mes, ano, mes_num, data_inicio, data_fim


@app.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    session: SessionDep,
    mes: str = "2026-12",
):
    mes, _, _, data_inicio, data_fim = _parse_mes(mes)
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
    # ano, mes_num = map(int, mes.split("-"))
    # data_inicio = date(ano, mes_num, 1)
    # data_fim = date(ano + 1, 1, 1) if mes_num == 12 else date(ano, mes_num + 1, 1)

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
    mes, _, _, _, _ = _parse_mes(mes)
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


def _calcular_resumo_mes(session: SessionDep, mes: str) -> dict:
    ano, mes_num = map(int, mes.split("-"))
    data_inicio = date(ano, mes_num, 1)
    data_fim = date(ano + 1, 1, 1) if mes_num == 12 else date(ano, mes_num + 1, 1)

    lancamentos_mes = session.exec(
        select(Lancamento).where(
            Lancamento.data >= data_inicio, Lancamento.data < data_fim
        )
    ).all()

    total_entradas = sum(
        (item.valor for item in lancamentos_mes if item.tipo == TipoLancamento.ENTRADA),
        Decimal("0.00"),
    )
    total_saidas = sum(
        (item.valor for item in lancamentos_mes if item.tipo == TipoLancamento.SAIDA),
        Decimal("0.00"),
    )
    return {
        "total_entradas": total_entradas,
        "total_saidas": total_saidas,
        "saldo": total_entradas - total_saidas,
        "total_registros": len(lancamentos_mes),
    }


@app.get("/lancamentos", response_class=HTMLResponse)
def lancamentos(
    request: Request,
    session: SessionDep,
    mes: str = "2026-12",
):
    try:
        ano, mes_num = map(int, mes.split("-"))
        data_inicio = date(ano, mes_num, 1)
    except ValueError:
        hoje_dt = date.today()
        ano, mes_num = hoje_dt.year, hoje_dt.month
        mes = f"{ano:04d}-{mes_num:02d}"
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

    itens_orcamento = session.exec(
        select(ItemOrcamento)
        .options(joinedload(ItemOrcamento.categoria))
        .order_by(ItemOrcamento.nome)
    ).all()
    modos_pagamento = session.exec(
        select(ModoPagamento)
        .where(ModoPagamento.ativo.is_(True))
        .order_by(ModoPagamento.nome)
    ).all()

    hoje_dt = date.today()
    data_padrao = (
        hoje_dt.isoformat()
        if (hoje_dt.year == ano and hoje_dt.month == mes_num)
        else data_inicio.isoformat()
    )

    context = {
        "active_page": "lancamentos",
        "mes_referencia": mes,
        "data_padrao": data_padrao,
        "lancamentos": lancamentos_db,
        "total_entradas": total_entradas,
        "total_saidas": total_saidas,
        "saldo": total_entradas - total_saidas,
        "itens_orcamento": itens_orcamento,
        "modos_pagamento": modos_pagamento,
    }
    return templates.TemplateResponse(request, "pages/lancamentos.html", context)


def _get_lancamento_completo(session: SessionDep, lancamento_id: int) -> Lancamento:
    lanc = session.exec(
        select(Lancamento)
        .options(
            joinedload(Lancamento.item),
            joinedload(Lancamento.categoria),
            joinedload(Lancamento.modo_pagamento),
        )
        .where(Lancamento.id == lancamento_id)
    ).first()
    if not lanc:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")
    return lanc


@app.post("/lancamentos", response_class=HTMLResponse)
def criar_lancamento(
    request: Request,
    session: SessionDep,
    data_lanc: Annotated[date, Form()],
    item_id: Annotated[int, Form()],
    descricao: Annotated[str, Form()],
    modo_pagamento_id: Annotated[int, Form()],
    valor: Annotated[Decimal, Form()],
):
    item = session.get(ItemOrcamento, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item de orçamento não encontrado")

    novo = Lancamento(
        data=data_lanc,
        descricao=descricao.strip(),
        valor=valor,
        tipo=item.tipo,
        item_id=item.id,
        categoria_id=item.categoria_id,
        modo_pagamento_id=modo_pagamento_id,
    )
    session.add(novo)
    session.commit()
    session.refresh(novo)

    lanc = _get_lancamento_completo(session, novo.id)
    mes = f"{data_lanc.year:04d}-{data_lanc.month:02d}"
    resumo = _calcular_resumo_mes(session, mes)

    row_html = templates.get_template("partials/lancamento_row.html").render(
        {"request": request, "lanc": lanc}
    )
    cards_html = templates.get_template("partials/lancamentos_cards.html").render(
        {"request": request, "oob": True, **resumo}
    )
    contador_html = (
        f'<span id="contador-lancamentos" class="subtitle" hx-swap-oob="true">'
        f"{resumo['total_registros']} registro(s)</span>"
    )
    return HTMLResponse(content=row_html + cards_html + contador_html)


@app.put("/lancamentos/{lancamento_id}", response_class=HTMLResponse)
def atualizar_lancamento(
    request: Request,
    session: SessionDep,
    lancamento_id: int,
    data_lanc: Annotated[date, Form()],
    item_id: Annotated[int, Form()],
    descricao: Annotated[str, Form()],
    modo_pagamento_id: Annotated[int, Form()],
    valor: Annotated[Decimal, Form()],
):
    lanc = session.get(Lancamento, lancamento_id)
    if not lanc:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")

    item = session.get(ItemOrcamento, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item de orçamento não encontrado")

    lanc.data = data_lanc
    lanc.descricao = descricao.strip()
    lanc.valor = valor
    lanc.tipo = item.tipo
    lanc.item_id = item.id
    lanc.categoria_id = item.categoria_id
    lanc.modo_pagamento_id = modo_pagamento_id

    session.add(lanc)
    session.commit()

    lanc_atualizado = _get_lancamento_completo(session, lanc.id)
    mes = f"{data_lanc.year:04d}-{data_lanc.month:02d}"
    resumo = _calcular_resumo_mes(session, mes)

    row_html = templates.get_template("partials/lancamento_row.html").render(
        {"request": request, "lanc": lanc_atualizado}
    )
    cards_html = templates.get_template("partials/lancamentos_cards.html").render(
        {"request": request, "oob": True, **resumo}
    )
    return HTMLResponse(content=row_html + cards_html)


@app.get("/lancamentos/{lancamento_id}/edit", response_class=HTMLResponse)
def editar_lancamento_form(request: Request, session: SessionDep, lancamento_id: int):
    lanc = _get_lancamento_completo(session, lancamento_id)
    itens_orcamento = session.exec(
        select(ItemOrcamento)
        .options(joinedload(ItemOrcamento.categoria))
        .order_by(ItemOrcamento.nome)
    ).all()
    modos_pagamento = session.exec(
        select(ModoPagamento)
        .where(ModoPagamento.ativo.is_(True))
        .order_by(ModoPagamento.nome)
    ).all()
    return templates.TemplateResponse(
        request,
        "partials/lancamento_edit_row.html",
        {
            "lanc": lanc,
            "itens_orcamento": itens_orcamento,
            "modos_pagamento": modos_pagamento,
        },
    )


@app.delete("/lancamentos/{lancamento_id}", response_class=HTMLResponse)
def excluir_lancamento(
    request: Request,
    session: SessionDep,
    lancamento_id: int,
):
    lanc = session.get(Lancamento, lancamento_id)
    if not lanc:
        raise HTTPException(status_code=404, detail="Lançamento não encontrado")

    mes = f"{lanc.data.year:04d}-{lanc.data.month:02d}"
    session.delete(lanc)
    session.commit()

    resumo = _calcular_resumo_mes(session, mes)
    cards_html = templates.get_template("partials/lancamentos_cards.html").render(
        {"request": request, "oob": True, **resumo}
    )
    contador_html = (
        f'<span id="contador-lancamentos" class="subtitle" hx-swap-oob="true">'
        f"{resumo['total_registros']} registro(s)</span>"
    )
    return HTMLResponse(content=cards_html + contador_html)


@app.get("/lancamentos/{lancamento_id}", response_class=HTMLResponse)
def obter_lancamento_row(
    request: Request,
    session: SessionDep,
    lancamento_id: int,
):
    lanc = _get_lancamento_completo(session, lancamento_id)
    return templates.TemplateResponse(
        request, "partials/lancamento_row.html", {"lanc": lanc}
    )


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
