from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import (
    Categoria,
    ClassificacaoGasto,
    ItemOrcamento,
    Lancamento,
    ModoPagamento,
    TipoLancamento,
)


@pytest.mark.parametrize("rota", ["/", "/projecoes", "/lancamentos"])
@pytest.mark.parametrize(
    "mes_invalido",
    [
        "invalido",
        "2026-13",  # mês fora do intervalo 1-12
        "2026-00",  # mês zero
        "2026",  # sem separador/mês
        "",  # string vazia
    ],
)
def test_mes_invalido_faz_fallback_para_mes_atual(
    client: TestClient,
    rota: str,
    mes_invalido: str,
) -> None:
    mes_atual = f"{date.today().year:04d}-{date.today().month:02d}"

    resp = client.get(f"{rota}?mes={mes_invalido}")

    assert resp.status_code == 200
    assert f'value="{mes_atual}"' in resp.text


def _setup_base_data(session: Session) -> dict:
    """Cria categorias, itens de orçamento e modo de pagamento base para os testes."""
    cat_entradas = Categoria(nome="Entradas", icone="wallet", cor="#009E73")
    cat_mercado = Categoria(nome="Mercado", icone="shopping-cart", cor="#0072B2")
    modo_pix = ModoPagamento(nome="PIX")
    session.add_all([cat_entradas, cat_mercado, modo_pix])
    session.flush()

    item_salario = ItemOrcamento(
        nome="Salário",
        categoria_id=cat_entradas.id,
        tipo=TipoLancamento.ENTRADA,
        classificacao=ClassificacaoGasto.FIXO,
    )
    item_mercado = ItemOrcamento(
        nome="Supermercado",
        categoria_id=cat_mercado.id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.VARIAVEL,
    )
    session.add_all([item_salario, item_mercado])
    session.commit()

    return {
        "cat_entradas": cat_entradas,
        "cat_mercado": cat_mercado,
        "modo_pix": modo_pix,
        "item_salario": item_salario,
        "item_mercado": item_mercado,
    }


def test_criar_lancamento_htmx_com_oob(client: TestClient, session: Session) -> None:
    dados = _setup_base_data(session)

    # Cria uma entrada primeiro
    resp_entrada = client.post(
        "/lancamentos",
        data={
            "data_lanc": "2026-12-05",
            "item_id": dados["item_salario"].id,
            "descricao": "Salário Dezembro",
            "modo_pagamento_id": dados["modo_pix"].id,
            "valor": "5000.00",
        },
    )
    assert resp_entrada.status_code == 200
    assert "Salário Dezembro" in resp_entrada.text
    assert 'id="cards-resumo"' in resp_entrada.text
    assert 'hx-swap-oob="true"' in resp_entrada.text
    assert "5.000,00" in resp_entrada.text
    # Valida o contador atualizado para 1 registro
    assert (
        '<span id="contador-lancamentos" class="subtitle" hx-swap-oob="true">'
        "1 registro(s)</span>"
    ) in resp_entrada.text

    # Cria uma saída e verifica se o saldo no OOB foi recalculado (5000 - 400 = 4600)
    resp_saida = client.post(
        "/lancamentos",
        data={
            "data_lanc": "2026-12-10",
            "item_id": dados["item_mercado"].id,
            "descricao": "Compra do mês",
            "modo_pagamento_id": dados["modo_pix"].id,
            "valor": "400.00",
        },
    )
    assert resp_saida.status_code == 200
    assert "Compra do mês" in resp_saida.text
    assert 'hx-swap-oob="true"' in resp_saida.text
    assert "400,00" in resp_saida.text
    assert "4.600,00" in resp_saida.text
    # Valida o contador atualizado para 2 registros
    assert (
        '<span id="contador-lancamentos" class="subtitle" hx-swap-oob="true">'
        "2 registro(s)</span>"
    ) in resp_saida.text

    # Garante que tipo e categoria foram herdados do ItemOrcamento
    lanc_db = session.exec(
        select(Lancamento).where(Lancamento.descricao == "Compra do mês")
    ).first()
    assert lanc_db is not None
    assert lanc_db.tipo == TipoLancamento.SAIDA
    assert lanc_db.categoria_id == dados["cat_mercado"].id


def test_obter_edit_e_row_lancamento(client: TestClient, session: Session) -> None:
    dados = _setup_base_data(session)
    lanc = Lancamento(
        data=date(2026, 12, 12),
        descricao="Hortifruti",
        valor=Decimal("120.00"),
        tipo=TipoLancamento.SAIDA,
        item_id=dados["item_mercado"].id,
        categoria_id=dados["cat_mercado"].id,
        modo_pagamento_id=dados["modo_pix"].id,
    )
    session.add(lanc)
    session.commit()
    session.refresh(lanc)

    # Formulário de edição inline (GET /{id}/edit)
    resp_edit = client.get(f"/lancamentos/{lanc.id}/edit")
    assert resp_edit.status_code == 200
    assert f'id="edit-form-{lanc.id}"' in resp_edit.text
    assert f'hx-put="/lancamentos/{lanc.id}"' in resp_edit.text
    assert "Hortifruti" in resp_edit.text

    # Cancelar edição (GET /{id})
    resp_row = client.get(f"/lancamentos/{lanc.id}")
    assert resp_row.status_code == 200
    assert f'id="lancamento-{lanc.id}"' in resp_row.text
    assert "120,00" in resp_row.text


def test_atualizar_lancamento_htmx_com_oob(
    client: TestClient, session: Session
) -> None:
    dados = _setup_base_data(session)
    lanc = Lancamento(
        data=date(2026, 12, 12),
        descricao="Mercado semana",
        valor=Decimal("200.00"),
        tipo=TipoLancamento.SAIDA,
        item_id=dados["item_mercado"].id,
        categoria_id=dados["cat_mercado"].id,
        modo_pagamento_id=dados["modo_pix"].id,
    )
    session.add(lanc)
    session.commit()
    session.refresh(lanc)

    # Atualiza valor e descrição
    resp_put = client.put(
        f"/lancamentos/{lanc.id}",
        data={
            "data_lanc": "2026-12-15",
            "item_id": dados["item_mercado"].id,
            "descricao": "Mercado semana (atualizado)",
            "modo_pagamento_id": dados["modo_pix"].id,
            "valor": "350.00",
        },
    )
    assert resp_put.status_code == 200
    assert "Mercado semana (atualizado)" in resp_put.text
    assert "350,00" in resp_put.text
    assert 'id="cards-resumo"' in resp_put.text
    assert 'hx-swap-oob="true"' in resp_put.text
    assert "-350,00" in resp_put.text or "350,00" in resp_put.text

    session.refresh(lanc)
    assert lanc.descricao == "Mercado semana (atualizado)"
    assert lanc.valor == Decimal("350.00")


def test_excluir_lancamento_htmx_com_oob(client: TestClient, session: Session) -> None:
    dados = _setup_base_data(session)
    lanc = Lancamento(
        data=date(2026, 12, 18),
        descricao="Compra teste exclusão",
        valor=Decimal("180.00"),
        tipo=TipoLancamento.SAIDA,
        item_id=dados["item_mercado"].id,
        categoria_id=dados["cat_mercado"].id,
        modo_pagamento_id=dados["modo_pix"].id,
    )
    session.add(lanc)
    session.commit()
    session.refresh(lanc)

    resp_del = client.delete(f"/lancamentos/{lanc.id}")
    assert resp_del.status_code == 200
    assert 'id="cards-resumo"' in resp_del.text
    assert 'hx-swap-oob="true"' in resp_del.text
    assert "0,00" in resp_del.text
    # Valida o contador voltando para 0 registros
    assert (
        '<span id="contador-lancamentos" class="subtitle" hx-swap-oob="true">'
        "0 registro(s)</span>"
    ) in resp_del.text

    # Garante remoção no banco
    assert session.get(Lancamento, lanc.id) is None


def test_rotas_lancamento_inexistente_retornam_404(client: TestClient) -> None:
    assert client.get("/lancamentos/99999").status_code == 404
    assert client.get("/lancamentos/99999/edit").status_code == 404
    assert client.delete("/lancamentos/99999").status_code == 404


def test_filtro_mes_lancamentos(client: TestClient, session: Session) -> None:
    dados = _setup_base_data(session)
    session.add_all(
        [
            Lancamento(
                data=date(2026, 11, 10),
                descricao="Compra Novembro",
                valor=Decimal("100.00"),
                tipo=TipoLancamento.SAIDA,
                item_id=dados["item_mercado"].id,
                categoria_id=dados["cat_mercado"].id,
                modo_pagamento_id=dados["modo_pix"].id,
            ),
            Lancamento(
                data=date(2026, 12, 10),
                descricao="Compra Dezembro",
                valor=Decimal("250.00"),
                tipo=TipoLancamento.SAIDA,
                item_id=dados["item_mercado"].id,
                categoria_id=dados["cat_mercado"].id,
                modo_pagamento_id=dados["modo_pix"].id,
            ),
        ]
    )
    session.commit()

    resp_nov = client.get("/lancamentos?mes=2026-11")
    assert resp_nov.status_code == 200
    assert "Compra Novembro" in resp_nov.text
    assert "Compra Dezembro" not in resp_nov.text
    assert "100,00" in resp_nov.text

    resp_dez = client.get("/lancamentos?mes=2026-12")
    assert resp_dez.status_code == 200
    assert "Compra Dezembro" in resp_dez.text
    assert "Compra Novembro" not in resp_dez.text
    assert "250,00" in resp_dez.text
