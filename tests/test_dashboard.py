from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlmodel import Session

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


def test_dashboard_vazio(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Resumo Financeiro" in response.text
    assert "0,00" in response.text


def test_dashboard_com_dados(client: TestClient, session: Session) -> None:
    cat_entradas = Categoria(nome="Entradas", icone="wallet", cor="#009E73")
    cat_moradia = Categoria(nome="Moradia & Contas", icone="home", cor="#0072B2")
    modo = ModoPagamento(nome="PIX")
    projecao = ProjecaoMensal(mes_referencia="2026-12")
    session.add_all([cat_entradas, cat_moradia, modo, projecao])
    session.flush()

    item_renda = ItemOrcamento(
        nome="Renda Mensal",
        categoria_id=cat_entradas.id,
        tipo=TipoLancamento.ENTRADA,
        classificacao=ClassificacaoGasto.FIXO,
    )
    item_condominio = ItemOrcamento(
        nome="Condomínio",
        categoria_id=cat_moradia.id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.FIXO,
    )
    session.add_all([item_renda, item_condominio])
    session.flush()

    session.add_all(
        [
            ProjecaoItem(
                projecao_id=projecao.id,
                item_id=item_renda.id,
                valor_mensal=Decimal("10000.00"),
            ),
            ProjecaoItem(
                projecao_id=projecao.id,
                item_id=item_condominio.id,
                valor_mensal=Decimal("2000.00"),
            ),
            Lancamento(
                data=date(2026, 12, 5),
                descricao="Recebimento",
                valor=Decimal("10000.00"),
                tipo=TipoLancamento.ENTRADA,
                item_id=item_renda.id,
                categoria_id=cat_entradas.id,
                modo_pagamento_id=modo.id,
            ),
            Lancamento(
                data=date(2026, 12, 10),
                descricao="Condomínio dez/26",
                valor=Decimal("1000.00"),
                tipo=TipoLancamento.SAIDA,
                item_id=item_condominio.id,
                categoria_id=cat_moradia.id,
                modo_pagamento_id=modo.id,
            ),
        ]
    )
    session.commit()

    response = client.get("/?mes=2026-12")
    assert response.status_code == 200
    assert (
        "Moradia &amp; Contas" in response.text or "Moradia & Contas" in response.text
    )
    assert "1.000,00" in response.text
    assert "2.000,00" in response.text
    assert "50,0%" in response.text  # 1000 / 2000 (Saídas)
    assert "20,0%" in response.text  # 2000 / 10000 (Gastos Fixos)
