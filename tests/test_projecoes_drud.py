from decimal import Decimal

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import (
    Categoria,
    ClassificacaoGasto,
    ItemOrcamento,
    ProjecaoItem,
    ProjecaoMensal,
    TipoLancamento,
)


def _setup_projecoes_data(session: Session) -> dict:
    """Cria categorias e itens de orçamento (mensal, anual e entrada) para os testes."""
    cat_entradas = Categoria(nome="Entradas", icone="wallet", cor="#009E73")
    cat_moradia = Categoria(nome="Moradia & Contas", icone="home", cor="#0072B2")
    session.add_all([cat_entradas, cat_moradia])
    session.flush()

    item_salario = ItemOrcamento(
        nome="Salário",
        categoria_id=cat_entradas.id,
        tipo=TipoLancamento.ENTRADA,
        classificacao=ClassificacaoGasto.FIXO,
        is_anual=False,
        ativo=True,
    )
    item_condominio = ItemOrcamento(
        nome="Condomínio",
        categoria_id=cat_moradia.id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.FIXO,
        is_anual=False,
        ativo=True,
    )
    item_iptu = ItemOrcamento(
        nome="IPTU",
        categoria_id=cat_moradia.id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.FIXO,
        is_anual=True,
        ativo=True,
    )
    session.add_all([item_salario, item_condominio, item_iptu])
    session.commit()

    return {
        "cat_entradas": cat_entradas,
        "cat_moradia": cat_moradia,
        "item_salario": item_salario,
        "item_condominio": item_condominio,
        "item_iptu": item_iptu,
    }


def test_criar_projecao_item_cria_mes_e_calcula_anual(
    client: TestClient, session: Session
) -> None:
    dados = _setup_projecoes_data(session)

    # Cria um item anual em um mês que ainda não possui ProjecaoMensal
    resp = client.post(
        "/projecoes/itens",
        data={
            "mes": "2026-12",
            "item_id": dados["item_iptu"].id,
            "valor_mensal": "100.00",
        },
    )
    assert resp.status_code == 200
    assert "IPTU" in resp.text
    assert 'id="projecoes-cards-resumo"' in resp.text
    assert 'hx-swap-oob="true"' in resp.text
    assert f'id="projecao-cat-total-{dados["cat_moradia"].id}"' in resp.text
    assert (
        f'<div id="projecao-cat-itens-{dados["cat_moradia"].id}" '
        'hx-swap-oob="beforeend">'
    ) in resp.text
    assert "1.200,00" in resp.text  # valor_anual = 100 * 12

    proj = session.exec(
        select(ProjecaoMensal).where(ProjecaoMensal.mes_referencia == "2026-12")
    ).first()
    assert proj is not None

    proj_item = session.exec(
        select(ProjecaoItem).where(ProjecaoItem.projecao_id == proj.id)
    ).first()
    assert proj_item is not None
    assert proj_item.valor_mensal == Decimal("100.00")
    assert proj_item.valor_anual == Decimal("1200.00")


def test_obter_edit_e_row_projecao_item(client: TestClient, session: Session) -> None:
    dados = _setup_projecoes_data(session)
    proj = ProjecaoMensal(mes_referencia="2026-12")
    session.add(proj)
    session.flush()

    proj_item = ProjecaoItem(
        projecao_id=proj.id,
        item_id=dados["item_condominio"].id,
        valor_mensal=Decimal("400.00"),
        valor_anual=None,
    )
    session.add(proj_item)
    session.commit()
    session.refresh(proj_item)

    # Modo de edição inline (GET /{id}/edit)
    resp_edit = client.get(f"/projecoes/itens/{proj_item.id}/edit")
    assert resp_edit.status_code == 200
    assert f'hx-put="/projecoes/itens/{proj_item.id}"' in resp_edit.text
    assert "400.00" in resp_edit.text

    # Cancelar edição (GET /{id})
    resp_row = client.get(f"/projecoes/itens/{proj_item.id}")
    assert resp_row.status_code == 200
    assert f'id="projecao-item-{proj_item.id}"' in resp_row.text
    assert "400,00" in resp_row.text


def test_atualizar_projecao_item_sincroniza_anual_e_oob(
    client: TestClient, session: Session
) -> None:
    dados = _setup_projecoes_data(session)
    proj = ProjecaoMensal(mes_referencia="2026-12")
    session.add(proj)
    session.flush()

    proj_item = ProjecaoItem(
        projecao_id=proj.id,
        item_id=dados["item_iptu"].id,
        valor_mensal=Decimal("100.00"),
        valor_anual=Decimal("1200.00"),
    )
    session.add(proj_item)
    session.commit()
    session.refresh(proj_item)

    resp_put = client.put(
        f"/projecoes/itens/{proj_item.id}",
        data={"valor_mensal": "150.00"},
    )
    assert resp_put.status_code == 200
    assert "150,00" in resp_put.text
    assert "1.800,00" in resp_put.text  # 150 * 12
    assert 'id="projecoes-cards-resumo"' in resp_put.text
    assert 'hx-swap-oob="true"' in resp_put.text
    assert f'id="projecao-cat-total-{dados["cat_moradia"].id}"' in resp_put.text

    session.refresh(proj_item)
    assert proj_item.valor_mensal == Decimal("150.00")
    assert proj_item.valor_anual == Decimal("1800.00")


def test_excluir_projecao_item_atualiza_oob(
    client: TestClient, session: Session
) -> None:
    dados = _setup_projecoes_data(session)
    proj = ProjecaoMensal(mes_referencia="2026-12")
    session.add(proj)
    session.flush()

    proj_item = ProjecaoItem(
        projecao_id=proj.id,
        item_id=dados["item_condominio"].id,
        valor_mensal=Decimal("400.00"),
        valor_anual=None,
    )
    session.add(proj_item)
    session.commit()
    session.refresh(proj_item)

    resp_del = client.delete(f"/projecoes/itens/{proj_item.id}")
    assert resp_del.status_code == 200
    assert 'id="projecoes-cards-resumo"' in resp_del.text
    assert 'hx-swap-oob="true"' in resp_del.text
    assert f'id="projecao-cat-total-{dados["cat_moradia"].id}"' in resp_del.text
    assert "0,00" in resp_del.text

    assert session.get(ProjecaoItem, proj_item.id) is None


def test_rotas_projecao_item_inexistente_retornam_404(client: TestClient) -> None:
    assert client.get("/projecoes/itens/99999").status_code == 404
    assert client.get("/projecoes/itens/99999/edit").status_code == 404
    assert client.delete("/projecoes/itens/99999").status_code == 404
