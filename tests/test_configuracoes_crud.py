from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import (
    Categoria,
    ClassificacaoGasto,
    ItemOrcamento,
    TipoLancamento,
)


def _setup_categorias(session: Session) -> dict[str, Categoria]:
    cat_moradia = Categoria(nome="Moradia", icone="home", cor="#0072B2", ativa=True)
    cat_saude = Categoria(nome="Saúde", icone="heart", cor="#009E73", ativa=True)
    session.add_all([cat_moradia, cat_saude])
    session.commit()
    return {"moradia": cat_moradia, "saude": cat_saude}


def test_pagina_configuracoes_exibe_itens(client: TestClient, session: Session) -> None:
    cats = _setup_categorias(session)
    item = ItemOrcamento(
        nome="Aluguel",
        categoria_id=cats["moradia"].id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.FIXO,
        is_anual=False,
        ativo=True,
    )
    session.add(item)
    session.commit()

    resp = client.get("/configuracoes")
    assert resp.status_code == 200
    assert "Itens de Orçamento" in resp.text
    assert "Aluguel" in resp.text
    assert "Moradia" in resp.text


def test_criar_item_orcamento_htmx(client: TestClient, session: Session) -> None:
    cats = _setup_categorias(session)

    resp = client.post(
        "/configuracoes/itens",
        data={
            "nome": "  IPTU  ",
            "categoria_id": cats["moradia"].id,
            "tipo": "saida",
            "classificacao": "fixo",
            "is_anual": "true",
        },
    )
    assert resp.status_code == 200
    assert "IPTU" in resp.text
    assert "Moradia" in resp.text
    assert "Anual (1/12)" in resp.text

    item_db = session.exec(
        select(ItemOrcamento).where(ItemOrcamento.nome == "IPTU")
    ).first()
    assert item_db is not None
    assert item_db.categoria_id == cats["moradia"].id
    assert item_db.tipo == TipoLancamento.SAIDA
    assert item_db.classificacao == ClassificacaoGasto.FIXO
    assert item_db.is_anual is True
    assert item_db.ativo is True


def test_obter_edit_e_row_item_orcamento(client: TestClient, session: Session) -> None:
    cats = _setup_categorias(session)
    item = ItemOrcamento(
        nome="Plano de Saúde",
        categoria_id=cats["saude"].id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.FIXO,
        is_anual=False,
        ativo=True,
    )
    session.add(item)
    session.commit()
    session.refresh(item)

    # Modo de edição inline (GET /configuracoes/itens/{id}/edit)
    resp_edit = client.get(f"/configuracoes/itens/{item.id}/edit")
    assert resp_edit.status_code == 200
    assert f'hx-put="/configuracoes/itens/{item.id}"' in resp_edit.text
    assert 'value="Plano de Saúde"' in resp_edit.text
    assert "Moradia" in resp_edit.text
    assert "Saúde" in resp_edit.text

    # Cancelar edição (GET /configuracoes/itens/{id})
    resp_row = client.get(f"/configuracoes/itens/{item.id}")
    assert resp_row.status_code == 200
    assert f'id="item-orc-{item.id}"' in resp_row.text
    assert "Plano de Saúde" in resp_row.text


def test_atualizar_item_orcamento_htmx(client: TestClient, session: Session) -> None:
    cats = _setup_categorias(session)
    item = ItemOrcamento(
        nome="Consulta",
        categoria_id=cats["saude"].id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.VARIAVEL,
        is_anual=False,
        ativo=True,
    )
    session.add(item)
    session.commit()
    session.refresh(item)

    # Altera nome, categoria, tipo, classificacao, marca is_anual e desativa (sem enviar 'ativo')
    resp_put = client.put(
        f"/configuracoes/itens/{item.id}",
        data={
            "nome": "Reembolso Médico",
            "categoria_id": cats["moradia"].id,
            "tipo": "entrada",
            "classificacao": "fixo",
            "is_anual": "true",
        },
    )
    assert resp_put.status_code == 200
    assert "Reembolso Médico" in resp_put.text
    assert "Moradia" in resp_put.text
    assert "Entrada" in resp_put.text
    assert "Anual (1/12)" in resp_put.text
    assert "Inativo" in resp_put.text

    session.refresh(item)
    assert item.nome == "Reembolso Médico"
    assert item.categoria_id == cats["moradia"].id
    assert item.tipo == TipoLancamento.ENTRADA
    assert item.classificacao == ClassificacaoGasto.FIXO
    assert item.is_anual is True
    assert item.ativo is False


def test_excluir_item_orcamento_htmx(client: TestClient, session: Session) -> None:
    cats = _setup_categorias(session)
    item = ItemOrcamento(
        nome="Farmácia",
        categoria_id=cats["saude"].id,
        tipo=TipoLancamento.SAIDA,
        classificacao=ClassificacaoGasto.VARIAVEL,
        is_anual=False,
        ativo=True,
    )
    session.add(item)
    session.commit()
    session.refresh(item)

    resp_del = client.delete(f"/configuracoes/itens/{item.id}")
    assert resp_del.status_code == 200
    assert resp_del.text == ""
    assert session.get(ItemOrcamento, item.id) is None


def test_rotas_item_orcamento_inexistente_retornam_404(client: TestClient) -> None:
    assert client.get("/configuracoes/itens/99999").status_code == 404
    assert client.get("/configuracoes/itens/99999/edit").status_code == 404
    assert (
        client.put(
            "/configuracoes/itens/99999",
            data={
                "nome": "Teste",
                "categoria_id": 1,
                "tipo": "saida",
                "classificacao": "fixo",
            },
        ).status_code
        == 404
    )
    assert client.delete("/configuracoes/itens/99999").status_code == 404
