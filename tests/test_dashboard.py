from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import (
    Categoria,
    Lancamento,
    ModoPagamento,
    ProjecaoCategoria,
    ProjecaoMensal,
    TipoLancamento,
)


def test_dashboard_vazio(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Resumo Financeiro" in response.text
    assert "0,00" in response.text


def test_dashboard_com_dados(client: TestClient, session: Session) -> None:
    cat = Categoria(nome="Moradia & Contas", icone="home", cor="#0072B2")
    modo = ModoPagamento(nome="PIX")
    projecao = ProjecaoMensal(
        mes_referencia="2026-12",
        entradas_previstas=Decimal("10000.00"),
    )
    session.add_all([cat, modo, projecao])
    session.flush()

    session.add(
        ProjecaoCategoria(
            projecao_id=projecao.id,
            categoria_id=cat.id,
            valor_projetado=Decimal("2000.00"),
        )
    )
    session.add_all(
        [
            Lancamento(
                data=date(2026, 12, 5),
                descricao="Recebimento",
                valor=Decimal("10000.00"),
                tipo=TipoLancamento.ENTRADA,
                modo_pagamento_id=modo.id,
            ),
            Lancamento(
                data=date(2026, 12, 10),
                descricao="Condomínio",
                valor=Decimal("1000.00"),
                tipo=TipoLancamento.SAIDA,
                categoria_id=cat.id,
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
    assert "50,0%" in response.text
