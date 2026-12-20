from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import joinedload
from sqlmodel import Session, select, update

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

ICONES_CATEGORIA = [
    ("tag", "Etiqueta (Padrão)"),
    ("home", "Casa / Moradia"),
    ("cart", "Mercado / Compras"),
    ("car", "Transporte / Carro"),
    ("paw", "Pet"),
    ("heart", "Saúde / Cuidados"),
    ("pill", "Farmácia / Pílula"),
    ("cross", "Saúde / Cruz"),
    ("umbrella", "Lazer / Praia"),
    ("utensils", "Alimentação / Restaurante"),
    ("credit-card", "Cartões"),
    ("book", "Educação / Ferramentas"),
    ("briefcase", "Trabalho / Entradas"),
    ("zap", "Energia / Contas"),
    ("wifi", "Internet / Telefone"),
    ("plane", "Viagens"),
    ("music", "Assinaturas / Streaming"),
    ("gift", "Presentes"),
    ("wallet", "Poupança / Investimentos"),
    ("star", "Outros"),
]

SessionDep = Annotated[Session, Depends(get_session)]

app = FastAPI(title=settings.app_name, version=settings.app_version)

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")
templates.env.globals["app_name"] = settings.app_name
templates.env.globals["version"] = settings.app_version
templates.env.globals["environment"] = settings.environment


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


def _calcular_serie_balanco(
    session: SessionDep, data_inicio: date, data_fim: date
) -> dict:
    """Retorna os totais acumulados e a série mensal acumulada entre data_inicio (inclusive) e data_fim (exclusive)."""
    lancamentos = session.exec(
        select(Lancamento).where(
            Lancamento.data >= data_inicio,
            Lancamento.data < data_fim,
        )
    ).all()

    meses: list[str] = []
    ano_cur, mes_cur = data_inicio.year, data_inicio.month
    while (ano_cur, mes_cur) < (data_fim.year, data_fim.month):
        meses.append(f"{ano_cur:04d}-{mes_cur:02d}")
        if mes_cur == 12:
            ano_cur += 1
            mes_cur = 1
        else:
            mes_cur += 1

    rec_mes: dict[str, Decimal] = {m: Decimal("0.00") for m in meses}
    desp_mes: dict[str, Decimal] = {m: Decimal("0.00") for m in meses}

    for lanc in lancamentos:
        chave = f"{lanc.data.year:04d}-{lanc.data.month:02d}"
        if chave in rec_mes:
            if lanc.tipo == TipoLancamento.ENTRADA:
                rec_mes[chave] += lanc.valor
            else:
                desp_mes[chave] += lanc.valor

    nomes_meses = [
        "jan",
        "fev",
        "mar",
        "abr",
        "mai",
        "jun",
        "jul",
        "ago",
        "set",
        "out",
        "nov",
        "dez",
    ]
    serie = []
    rec_acum = Decimal("0.00")
    desp_acum = Decimal("0.00")

    for m in meses:
        rec_acum += rec_mes[m]
        desp_acum += desp_mes[m]
        _, mes_num = map(int, m.split("-"))
        serie.append(
            {
                "mes": m,
                "label": nomes_meses[mes_num - 1],
                "rec_acum": float(rec_acum),
                "desp_acum": float(desp_acum),
            }
        )

    max_val = max((max(p["rec_acum"], p["desp_acum"]) for p in serie), default=0.0)
    return {
        "total_receitas": rec_acum,
        "total_despesas": desp_acum,
        "saldo": rec_acum - desp_acum,
        "serie": serie,
        "max_val": max_val if max_val > 0 else 1.0,
    }


@app.get("/", response_class=HTMLResponse)
def dashboard(
    request: Request,
    session: SessionDep,
    mes: str = "2026-12",
):
    mes, ano, mes_num, data_inicio, data_fim = _parse_mes(mes)

    # 1. Balanço do ano atual (jan até o mês selecionado)
    inicio_ano = date(ano, 1, 1)
    balanco_ano = _calcular_serie_balanco(session, inicio_ano, data_fim)

    # 2. Balanço dos últimos 12 meses (terminando no mês selecionado)
    if mes_num == 12:
        inicio_12m = date(ano, 1, 1)
    else:
        inicio_12m = date(ano - 1, mes_num + 1, 1)

    balanco_12m = _calcular_serie_balanco(session, inicio_12m, data_fim)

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
    projetado_por_item: dict[tuple[int, int], Decimal] = {}
    nomes_itens: dict[int, str] = {}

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
            chave_item = (item_orc.categoria_id, item_orc.id)
            projetado_por_item[chave_item] = (
                projetado_por_item.get(chave_item, Decimal("0.00"))
                + proj_item.valor_mensal
            )
            nomes_itens[item_orc.id] = item_orc.nome

    lancamentos_db = session.exec(
        select(Lancamento)
        .options(joinedload(Lancamento.item))
        .where(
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
    fixo_reais = sum(
        (
            item.valor
            for item in lancamentos_db
            if item.tipo == TipoLancamento.SAIDA
            and item.item is not None
            and item.item.classificacao == ClassificacaoGasto.FIXO
        ),
        Decimal("0.00"),
    )
    saldo = total_entradas - total_saidas

    gasto_por_categoria: dict[int, Decimal] = {}
    gasto_por_item: dict[tuple[int, int], Decimal] = {}
    for lanc in lancamentos_db:
        if lanc.tipo == TipoLancamento.SAIDA and lanc.categoria_id is not None:
            gasto_por_categoria[lanc.categoria_id] = (
                gasto_por_categoria.get(lanc.categoria_id, Decimal("0.00")) + lanc.valor
            )
            if lanc.item_id is not None:
                chave_item = (lanc.categoria_id, lanc.item_id)
                gasto_por_item[chave_item] = (
                    gasto_por_item.get(chave_item, Decimal("0.00")) + lanc.valor
                )
                if lanc.item is not None:
                    nomes_itens.setdefault(lanc.item_id, lanc.item.nome)

    categorias_db = session.exec(
        select(Categoria)
        .where(Categoria.ativa.is_(True), Categoria.nome != "Entradas")
        .order_by(Categoria.id)
    ).all()

    todas_chaves_itens = set(projetado_por_item.keys()) | set(gasto_por_item.keys())

    categorias_resumo = []
    for cat in categorias_db:
        itens_cat = []
        for cat_id, item_id in todas_chaves_itens:
            if cat_id != cat.id:
                continue
            real_item = gasto_por_item.get((cat_id, item_id), Decimal("0.00"))
            proj_item_val = projetado_por_item.get((cat_id, item_id), Decimal("0.00"))
            itens_cat.append(
                {
                    "nome": nomes_itens.get(item_id, "Sem item"),
                    "real": real_item,
                    "projetado": proj_item_val,
                }
            )
        itens_cat.sort(key=lambda x: x["nome"].lower())

        categorias_resumo.append(
            {
                "nome": cat.nome,
                "icone": cat.icone,
                "cor": cat.cor,
                "real": gasto_por_categoria.get(cat.id, Decimal("0.00")),
                "projetado": projetado_por_categoria.get(cat.id, Decimal("0.00")),
                "itens": itens_cat,
            }
        )

    resumo = {
        "mes_referencia": mes,
        "entradas": entradas_projetadas,
        "entradas_reais": total_entradas,
        "saidas_reais": total_saidas,
        "projecao_mensal": total_projetado,
        "fixo_projetado": fixo_projetado,
        "fixo_reais": fixo_reais,
        "saldo_operacional": saldo,
    }

    return templates.TemplateResponse(
        request,
        "pages/dashboard.html",
        {
            "active_page": "dashboard",
            "mes_referencia": mes,
            "resumo": resumo,
            "categorias": categorias_resumo,
            "balanco_ano": balanco_ano,
            "balanco_12m": balanco_12m,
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
    itens_entradas: list[dict] = []
    total_projetado = Decimal("0.00")
    total_provisoes = Decimal("0.00")
    total_fixos_projetado = Decimal("0.00")
    itens_por_categoria: dict[int, list[dict]] = {}
    total_por_categoria: dict[int, Decimal] = {}

    for proj_item, item_orc in itens_proj:
        if item_orc.tipo == TipoLancamento.ENTRADA:
            entradas_previstas += proj_item.valor_mensal
            itens_entradas.append(
                {
                    "id": proj_item.id,
                    "nome": item_orc.nome,
                    "classificacao": item_orc.classificacao.value,
                    "is_anual": item_orc.is_anual,
                    "valor_anual": proj_item.valor_anual,
                    "valor_mensal": proj_item.valor_mensal,
                }
            )
            continue

        total_projetado += proj_item.valor_mensal
        if item_orc.is_anual:
            total_provisoes += proj_item.valor_mensal
        if item_orc.classificacao == ClassificacaoGasto.FIXO:
            total_fixos_projetado += proj_item.valor_mensal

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

    itens_orcamento = session.exec(
        select(ItemOrcamento)
        .options(joinedload(ItemOrcamento.categoria))
        .where(ItemOrcamento.ativo.is_(True))
        .order_by(ItemOrcamento.nome)
    ).all()

    context = {
        "active_page": "projecoes",
        "mes_referencia": mes,
        "entradas_previstas": entradas_previstas,
        "total_projetado": total_projetado,
        "total_provisoes": total_provisoes,
        "total_fixos_projetado": total_fixos_projetado,
        "saldo_projetado": entradas_previstas - total_projetado,
        "categorias": categorias_agrupadas,
        "itens_entradas": itens_entradas,
        "itens_orcamento": itens_orcamento,
    }
    return templates.TemplateResponse(request, "pages/projecoes.html", context)


def _get_projecao_item_dict(
    session: SessionDep, proj_item_id: int
) -> tuple[ProjecaoItem, ItemOrcamento, dict]:
    row = session.exec(
        select(ProjecaoItem, ItemOrcamento)
        .join(ItemOrcamento, ProjecaoItem.item_id == ItemOrcamento.id)
        .where(ProjecaoItem.id == proj_item_id)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Item de projeção não encontrado")

    proj_item, item_orc = row
    item_dict = {
        "id": proj_item.id,
        "nome": item_orc.nome,
        "classificacao": item_orc.classificacao.value,
        "is_anual": item_orc.is_anual,
        "valor_anual": proj_item.valor_anual,
        "valor_mensal": proj_item.valor_mensal,
    }
    return proj_item, item_orc, item_dict


def _calcular_resumo_projecao(
    session: SessionDep, projecao_id: int, categoria_id: int
) -> dict:
    itens_proj = session.exec(
        select(ProjecaoItem, ItemOrcamento)
        .join(ItemOrcamento, ProjecaoItem.item_id == ItemOrcamento.id)
        .where(ProjecaoItem.projecao_id == projecao_id)
    ).all()

    entradas_previstas = Decimal("0.00")
    total_projetado = Decimal("0.00")
    total_provisoes = Decimal("0.00")
    total_fixos_projetado = Decimal("0.00")
    total_categoria = Decimal("0.00")

    for proj_item, item_orc in itens_proj:
        if item_orc.tipo == TipoLancamento.ENTRADA:
            entradas_previstas += proj_item.valor_mensal
            continue

        total_projetado += proj_item.valor_mensal
        if item_orc.is_anual:
            total_provisoes += proj_item.valor_mensal
        if item_orc.classificacao == ClassificacaoGasto.FIXO:
            total_fixos_projetado += proj_item.valor_mensal
        if item_orc.categoria_id == categoria_id:
            total_categoria += proj_item.valor_mensal

    return {
        "entradas_previstas": entradas_previstas,
        "total_projetado": total_projetado,
        "total_provisoes": total_provisoes,
        "total_fixos_projetado": total_fixos_projetado,
        "saldo_projetado": entradas_previstas - total_projetado,
        "total_categoria": total_categoria,
    }


@app.get("/projecoes/itens/{proj_item_id}", response_class=HTMLResponse)
def obter_projecao_item_row(
    request: Request,
    session: SessionDep,
    proj_item_id: int,
):
    _, _, item_dict = _get_projecao_item_dict(session, proj_item_id)
    return templates.TemplateResponse(
        request, "partials/projecao_item_row.html", {"item": item_dict}
    )


@app.get("/projecoes/itens/{proj_item_id}/edit", response_class=HTMLResponse)
def editar_projecao_item_form(
    request: Request,
    session: SessionDep,
    proj_item_id: int,
):
    _, _, item_dict = _get_projecao_item_dict(session, proj_item_id)
    return templates.TemplateResponse(
        request, "partials/projecao_item_edit_row.html", {"item": item_dict}
    )


@app.put("/projecoes/itens/{proj_item_id}", response_class=HTMLResponse)
def atualizar_projecao_item(
    request: Request,
    session: SessionDep,
    proj_item_id: int,
    valor_mensal: Annotated[Decimal, Form()],
):
    proj_item, item_orc, _ = _get_projecao_item_dict(session, proj_item_id)

    proj_item.valor_mensal = valor_mensal
    if item_orc.is_anual:
        proj_item.valor_anual = (valor_mensal * Decimal(12)).quantize(Decimal("0.01"))

    session.add(proj_item)
    session.commit()
    session.refresh(proj_item)

    item_dict = {
        "id": proj_item.id,
        "nome": item_orc.nome,
        "classificacao": item_orc.classificacao.value,
        "is_anual": item_orc.is_anual,
        "valor_anual": proj_item.valor_anual,
        "valor_mensal": proj_item.valor_mensal,
    }
    resumo = _calcular_resumo_projecao(
        session, proj_item.projecao_id, item_orc.categoria_id
    )

    row_html = templates.get_template("partials/projecao_item_row.html").render(
        {"request": request, "item": item_dict}
    )
    cards_html = templates.get_template("partials/projecoes_cards.html").render(
        {"request": request, "oob": True, **resumo}
    )
    cat_total_html = (
        f'<strong id="projecao-cat-total-{item_orc.categoria_id}" hx-swap-oob="true">'
        f"R$ {format_brl(resumo['total_categoria'])}</strong>"
    )
    return HTMLResponse(content=row_html + cards_html + cat_total_html)


@app.post("/projecoes/itens", response_class=HTMLResponse)
def criar_projecao_item(
    request: Request,
    session: SessionDep,
    mes: Annotated[str, Form()],
    item_id: Annotated[int, Form()],
    valor_mensal: Annotated[Decimal, Form()],
):
    mes, _, _, _, _ = _parse_mes(mes)
    item_orc = session.get(ItemOrcamento, item_id)
    if not item_orc:
        raise HTTPException(status_code=404, detail="Item de orçamento não encontrado")

    projecao = session.exec(
        select(ProjecaoMensal).where(ProjecaoMensal.mes_referencia == mes)
    ).first()
    if not projecao:
        projecao = ProjecaoMensal(mes_referencia=mes)
        session.add(projecao)
        session.commit()
        session.refresh(projecao)

    valor_anual = (
        (valor_mensal * Decimal(12)).quantize(Decimal("0.01"))
        if item_orc.is_anual
        else None
    )
    novo = ProjecaoItem(
        projecao_id=projecao.id,
        item_id=item_orc.id,
        valor_mensal=valor_mensal,
        valor_anual=valor_anual,
    )
    session.add(novo)
    session.commit()
    session.refresh(novo)

    item_dict = {
        "id": novo.id,
        "nome": item_orc.nome,
        "classificacao": item_orc.classificacao.value,
        "is_anual": item_orc.is_anual,
        "valor_anual": novo.valor_anual,
        "valor_mensal": novo.valor_mensal,
    }
    resumo = _calcular_resumo_projecao(session, projecao.id, item_orc.categoria_id)

    row_html = templates.get_template("partials/projecao_item_row.html").render(
        {"request": request, "item": item_dict}
    )
    cards_html = templates.get_template("partials/projecoes_cards.html").render(
        {"request": request, "oob": True, **resumo}
    )
    cat_total_html = (
        f'<strong id="projecao-cat-total-{item_orc.categoria_id}" hx-swap-oob="true">'
        f"R$ {format_brl(resumo['total_categoria'])}</strong>"
    )
    container_id = (
        "projecao-entradas-itens"
        if item_orc.tipo == TipoLancamento.ENTRADA
        else f"projecao-cat-itens-{item_orc.categoria_id}"
    )
    item_oob_html = f'<div id="{container_id}" hx-swap-oob="beforeend">{row_html}</div>'
    return HTMLResponse(content=item_oob_html + cards_html + cat_total_html)


@app.delete("/projecoes/itens/{proj_item_id}", response_class=HTMLResponse)
def excluir_projecao_item(
    request: Request,
    session: SessionDep,
    proj_item_id: int,
):
    proj_item, item_orc, _ = _get_projecao_item_dict(session, proj_item_id)
    projecao_id = proj_item.projecao_id
    categoria_id = item_orc.categoria_id

    session.delete(proj_item)
    session.commit()

    resumo = _calcular_resumo_projecao(session, projecao_id, categoria_id)
    cards_html = templates.get_template("partials/projecoes_cards.html").render(
        {"request": request, "oob": True, **resumo}
    )
    cat_total_html = (
        f'<strong id="projecao-cat-total-{categoria_id}" hx-swap-oob="true">'
        f"R$ {format_brl(resumo['total_categoria'])}</strong>"
    )
    return HTMLResponse(content=cards_html + cat_total_html)


def _calcular_resumo_mes(session: SessionDep, mes: str) -> dict:
    ano, mes_num = map(int, mes.split("-"))
    data_inicio = date(ano, mes_num, 1)
    data_fim = date(ano + 1, 1, 1) if mes_num == 12 else date(ano, mes_num + 1, 1)

    lancamentos_mes = session.exec(
        select(Lancamento)
        .options(joinedload(Lancamento.item))
        .where(Lancamento.data >= data_inicio, Lancamento.data < data_fim)
    ).all()

    total_entradas = sum(
        (item.valor for item in lancamentos_mes if item.tipo == TipoLancamento.ENTRADA),
        Decimal("0.00"),
    )
    total_saidas = sum(
        (item.valor for item in lancamentos_mes if item.tipo == TipoLancamento.SAIDA),
        Decimal("0.00"),
    )
    total_fixos_reais = sum(
        (
            item.valor
            for item in lancamentos_mes
            if item.tipo == TipoLancamento.SAIDA
            and item.item is not None
            and item.item.classificacao == ClassificacaoGasto.FIXO
        ),
        Decimal("0.00"),
    )

    projecao = session.exec(
        select(ProjecaoMensal).where(ProjecaoMensal.mes_referencia == mes)
    ).first()
    itens_proj = (
        session.exec(
            select(ProjecaoItem, ItemOrcamento)
            .join(ItemOrcamento, ProjecaoItem.item_id == ItemOrcamento.id)
            .where(ProjecaoItem.projecao_id == projecao.id)
        ).all()
        if projecao
        else []
    )
    entradas_previstas = sum(
        (p.valor_mensal for p, o in itens_proj if o.tipo == TipoLancamento.ENTRADA),
        Decimal("0.00"),
    )
    total_provisoes = sum(
        (
            p.valor_mensal
            for p, o in itens_proj
            if o.tipo == TipoLancamento.SAIDA and o.is_anual
        ),
        Decimal("0.00"),
    )

    return {
        "total_entradas": total_entradas,
        "total_saidas": total_saidas,
        "total_fixos_reais": total_fixos_reais,
        "entradas_previstas": entradas_previstas,
        "total_provisoes": total_provisoes,
        "saldo": total_entradas - total_saidas,
        "total_registros": len(lancamentos_mes),
    }


@app.get("/lancamentos", response_class=HTMLResponse)
def lancamentos(
    request: Request,
    session: SessionDep,
    mes: str = "2026-12",
):
    mes, ano, mes_num, data_inicio, data_fim = _parse_mes(mes)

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

    resumo_mes = _calcular_resumo_mes(session, mes)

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
        **resumo_mes,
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


@app.get("/lancamentos/novo/modal", response_class=HTMLResponse)
def novo_lancamento_modal(
    request: Request,
    session: SessionDep,
    mes: str = "2026-12",
):
    mes, ano, mes_num, data_inicio, _ = _parse_mes(mes)
    hoje_dt = date.today()
    data_padrao = (
        hoje_dt.isoformat()
        if (hoje_dt.year == ano and hoje_dt.month == mes_num)
        else data_inicio.isoformat()
    )
    itens_orcamento = session.exec(
        select(ItemOrcamento)
        .options(joinedload(ItemOrcamento.categoria))
        .where(ItemOrcamento.ativo.is_(True))
        .order_by(ItemOrcamento.nome)
    ).all()
    modos_pagamento = session.exec(
        select(ModoPagamento)
        .where(ModoPagamento.ativo.is_(True))
        .order_by(ModoPagamento.nome)
    ).all()
    return templates.TemplateResponse(
        request,
        "partials/lancamento_modal.html",
        {
            "lanc": None,
            "data_padrao": data_padrao,
            "itens_orcamento": itens_orcamento,
            "modos_pagamento": modos_pagamento,
        },
    )


@app.post("/lancamentos", response_class=HTMLResponse)
def criar_lancamento(
    request: Request,
    session: SessionDep,
    data_lanc: Annotated[date, Form()],
    item_id: Annotated[int, Form()],
    modo_pagamento_id: Annotated[int, Form()],
    valor: Annotated[Decimal, Form()],
    descricao: Annotated[str, Form()] = "",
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

    current_url = request.headers.get("HX-Current-URL", "")
    if current_url and "/lancamentos" not in current_url:
        return HTMLResponse(content="", headers={"HX-Refresh": "true"})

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
    modo_pagamento_id: Annotated[int, Form()],
    valor: Annotated[Decimal, Form()],
    descricao: Annotated[str, Form()] = "",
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
        "partials/lancamento_modal.html",
        {
            "lanc": lanc,
            "data_padrao": lanc.data.isoformat(),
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
def configuracoes(request: Request, session: SessionDep, mes: str | None = None):
    mes_ref, _, _, _, _ = _parse_mes(mes or "2026-12")
    categorias = session.exec(select(Categoria).order_by(Categoria.nome)).all()
    modos_pagamento = session.exec(
        select(ModoPagamento).order_by(ModoPagamento.nome)
    ).all()
    itens_orcamento = session.exec(
        select(ItemOrcamento)
        .options(joinedload(ItemOrcamento.categoria))
        .order_by(ItemOrcamento.nome)
    ).all()
    return templates.TemplateResponse(
        request,
        "pages/configuracoes.html",
        {
            "active_page": "configuracoes",
            "mes_referencia": mes_ref,
            "categorias": categorias,
            "modos_pagamento": modos_pagamento,
            "itens_orcamento": itens_orcamento,
            "icones_categoria": ICONES_CATEGORIA,  # <-- adicione esta linha
        },
    )


# --- CRUD HTMX: Itens de Orçamento ---


@app.post("/configuracoes/itens", response_class=HTMLResponse)
def criar_item_orcamento(
    request: Request,
    session: SessionDep,
    nome: Annotated[str, Form()],
    categoria_id: Annotated[int, Form()],
    tipo: Annotated[TipoLancamento, Form()],
    classificacao: Annotated[ClassificacaoGasto, Form()],
    is_anual: Annotated[bool, Form()] = False,
):
    novo = ItemOrcamento(
        nome=nome.strip(),
        categoria_id=categoria_id,
        tipo=tipo,
        classificacao=classificacao,
        is_anual=is_anual,
        ativo=True,
    )
    session.add(novo)
    session.commit()

    item_completo = session.exec(
        select(ItemOrcamento)
        .options(joinedload(ItemOrcamento.categoria))
        .where(ItemOrcamento.id == novo.id)
    ).first()
    return templates.TemplateResponse(
        request, "partials/item_orcamento_row.html", {"item": item_completo}
    )


@app.get("/configuracoes/itens/{item_id}", response_class=HTMLResponse)
def obter_item_orcamento_row(request: Request, session: SessionDep, item_id: int):
    item = session.exec(
        select(ItemOrcamento)
        .options(joinedload(ItemOrcamento.categoria))
        .where(ItemOrcamento.id == item_id)
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item não encontrado")
    return templates.TemplateResponse(
        request, "partials/item_orcamento_row.html", {"item": item}
    )


@app.get("/configuracoes/itens/{item_id}/edit", response_class=HTMLResponse)
def editar_item_orcamento_form(request: Request, session: SessionDep, item_id: int):
    item = session.get(ItemOrcamento, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item não encontrado")
    categorias = session.exec(select(Categoria).order_by(Categoria.nome)).all()
    return templates.TemplateResponse(
        request,
        "partials/item_orcamento_edit_row.html",
        {"item": item, "categorias": categorias},
    )


@app.put("/configuracoes/itens/{item_id}", response_class=HTMLResponse)
def atualizar_item_orcamento(
    request: Request,
    session: SessionDep,
    item_id: int,
    nome: Annotated[str, Form()],
    categoria_id: Annotated[int, Form()],
    tipo: Annotated[TipoLancamento, Form()],
    classificacao: Annotated[ClassificacaoGasto, Form()],
    is_anual: Annotated[bool, Form()] = False,
    ativo: Annotated[bool, Form()] = False,
):
    item = session.get(ItemOrcamento, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item não encontrado")

    categoria_mudou = item.categoria_id != categoria_id
    tipo_mudou = item.tipo != tipo

    item.nome = nome.strip()
    item.categoria_id = categoria_id
    item.tipo = tipo
    item.classificacao = classificacao
    item.is_anual = is_anual
    item.ativo = ativo
    session.add(item)

    if categoria_mudou or tipo_mudou:
        session.exec(
            update(Lancamento)
            .where(Lancamento.item_id == item.id)
            .values(categoria_id=categoria_id, tipo=tipo)
        )

    session.commit()

    item_completo = session.exec(
        select(ItemOrcamento)
        .options(joinedload(ItemOrcamento.categoria))
        .where(ItemOrcamento.id == item.id)
    ).first()
    return templates.TemplateResponse(
        request, "partials/item_orcamento_row.html", {"item": item_completo}
    )


@app.delete("/configuracoes/itens/{item_id}", response_class=HTMLResponse)
def excluir_item_orcamento(session: SessionDep, item_id: int):
    item = session.get(ItemOrcamento, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item não encontrado")
    session.delete(item)
    session.commit()
    return HTMLResponse(content="")


@app.post("/configuracoes/categorias", response_class=HTMLResponse)
def criar_categoria(
    request: Request,
    session: SessionDep,
    nome: Annotated[str, Form()],
    cor: Annotated[str, Form()] = "#0072B2",
    icone: Annotated[str, Form()] = "tag",
):
    nova = Categoria(nome=nome.strip(), icone=icone, cor=cor, ativa=True)
    session.add(nova)
    session.commit()
    session.refresh(nova)
    return templates.TemplateResponse(
        request, "partials/categoria_row.html", {"cat": nova}
    )


@app.get("/configuracoes/categorias/{cat_id}", response_class=HTMLResponse)
def obter_categoria_row(request: Request, session: SessionDep, cat_id: int):
    cat = session.get(Categoria, cat_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    return templates.TemplateResponse(
        request, "partials/categoria_row.html", {"cat": cat}
    )


@app.get("/configuracoes/categorias/{cat_id}/edit", response_class=HTMLResponse)
def editar_categoria_form(request: Request, session: SessionDep, cat_id: int):
    cat = session.get(Categoria, cat_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    return templates.TemplateResponse(
        request,
        "partials/categoria_edit_row.html",
        {"cat": cat, "icones_categoria": ICONES_CATEGORIA},
    )


@app.put("/configuracoes/categorias/{cat_id}", response_class=HTMLResponse)
def atualizar_categoria(
    request: Request,
    session: SessionDep,
    cat_id: int,
    nome: Annotated[str, Form()],
    cor: Annotated[str, Form()] = "#0072B2",
    icone: Annotated[str, Form()] = "tag",
    ativa: Annotated[bool, Form()] = False,
):
    cat = session.get(Categoria, cat_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    cat.nome = nome.strip()
    cat.cor = cor
    cat.icone = icone
    cat.ativa = ativa
    session.add(cat)
    session.commit()
    session.refresh(cat)
    return templates.TemplateResponse(
        request, "partials/categoria_row.html", {"cat": cat}
    )


@app.delete("/configuracoes/categorias/{cat_id}", response_class=HTMLResponse)
def excluir_categoria(session: SessionDep, cat_id: int):
    cat = session.get(Categoria, cat_id)
    if not cat:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    session.delete(cat)
    session.commit()
    return HTMLResponse(content="")


# --- CRUD HTMX: Modos de Pagamento ---


@app.post("/configuracoes/modos", response_class=HTMLResponse)
def criar_modo_pagamento(
    request: Request,
    session: SessionDep,
    nome: Annotated[str, Form()],
):
    novo = ModoPagamento(nome=nome.strip(), ativo=True)
    session.add(novo)
    session.commit()
    session.refresh(novo)
    return templates.TemplateResponse(
        request, "partials/modo_pagamento_row.html", {"modo": novo}
    )


@app.get("/configuracoes/modos/{modo_id}", response_class=HTMLResponse)
def obter_modo_pagamento_row(request: Request, session: SessionDep, modo_id: int):
    modo = session.get(ModoPagamento, modo_id)
    if not modo:
        raise HTTPException(status_code=404, detail="Modo de pagamento não encontrado")
    return templates.TemplateResponse(
        request, "partials/modo_pagamento_row.html", {"modo": modo}
    )


@app.get("/configuracoes/modos/{modo_id}/edit", response_class=HTMLResponse)
def editar_modo_pagamento_form(request: Request, session: SessionDep, modo_id: int):
    modo = session.get(ModoPagamento, modo_id)
    if not modo:
        raise HTTPException(status_code=404, detail="Modo de pagamento não encontrado")
    return templates.TemplateResponse(
        request, "partials/modo_pagamento_edit_row.html", {"modo": modo}
    )


@app.put("/configuracoes/modos/{modo_id}", response_class=HTMLResponse)
def atualizar_modo_pagamento(
    request: Request,
    session: SessionDep,
    modo_id: int,
    nome: Annotated[str, Form()],
    ativo: Annotated[bool, Form()] = False,
):
    modo = session.get(ModoPagamento, modo_id)
    if not modo:
        raise HTTPException(status_code=404, detail="Modo de pagamento não encontrado")
    modo.nome = nome.strip()
    modo.ativo = ativo
    session.add(modo)
    session.commit()
    session.refresh(modo)
    return templates.TemplateResponse(
        request, "partials/modo_pagamento_row.html", {"modo": modo}
    )


@app.delete("/configuracoes/modos/{modo_id}", response_class=HTMLResponse)
def excluir_modo_pagamento(session: SessionDep, modo_id: int):
    modo = session.get(ModoPagamento, modo_id)
    if not modo:
        raise HTTPException(status_code=404, detail="Modo de pagamento não encontrado")
    session.delete(modo)
    session.commit()
    return HTMLResponse(content="")


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "version": settings.app_version}
