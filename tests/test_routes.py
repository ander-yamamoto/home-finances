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


def test_projecoes_vazio(client: TestClient) -> None:
    response = client.get("/projecoes")
    assert response.status_code == 200


def test_projecoes_com_dados(client: TestClient, session: Session) -> None:
    cat = Categoria(nome="Mercado", icone="shopping-cart", cor="#009E73")
    projecao = ProjecaoMensal(mes_referencia="2026-12")
    session.add_all([cat, projecao])
    session.flush()

    item = ItemOrcamento(
        nome="Mercado",
        categoria_id=cat.id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.FIXO,
    )
    session.add(item)
    session.flush()

    session.add(
        ProjecaoItem(
            projecao_id=projecao.id,
            item_id=item.id,
            valor_mensal=Decimal("1800.00"),
        )
    )
    session.commit()

    response = client.get("/projecoes?mes=2026-12")
    assert response.status_code == 200
    assert "Mercado" in response.text
    assert "1.800,00" in response.text


def test_lancamentos_vazio(client: TestClient) -> None:
    response = client.get("/lancamentos")
    assert response.status_code == 200


def test_lancamentos_com_dados(client: TestClient, session: Session) -> None:
    cat = Categoria(nome="Transporte", icone="car", cor="#56B4E9")
    modo = ModoPagamento(nome="Cartão de Crédito")
    session.add_all([cat, modo])
    session.flush()

    item = ItemOrcamento(
        nome="Combustível",
        categoria_id=cat.id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.VARIAVEL,
    )
    session.add(item)
    session.flush()

    session.add(
        Lancamento(
            data=date(2026, 12, 14),
            descricao="Posto centro",
            valor=Decimal("250.00"),
            tipo=TipoLancamento.SAIDA,
            item_id=item.id,
            categoria_id=cat.id,
            modo_pagamento_id=modo.id,
        )
    )
    session.commit()

    response = client.get("/lancamentos?mes=2026-12")
    assert response.status_code == 200
    assert "Combustível" in response.text
    assert "Posto centro" in response.text
    assert "250,00" in response.text
