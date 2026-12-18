from datetime import date
from decimal import Decimal

from sqlmodel import Session, select

from app.database import engine
from app.models import (
    Categoria,
    Lancamento,
    ModoPagamento,
    ProjecaoCategoria,
    ProjecaoMensal,
    TipoLancamento,
)


def seed() -> None:
    with Session(engine) as session:
        # 1. Categorias
        categorias_data = [
            {"nome": "Moradia & Contas", "icone": "home", "cor": "#0072B2"},
            {"nome": "Alimentação", "icone": "shopping-cart", "cor": "#009E73"},
            {"nome": "Transporte", "icone": "car", "cor": "#56B4E9"},
            {"nome": "Lazer & Outros", "icone": "smile", "cor": "#E69F00"},
            {"nome": "Saúde & Pet", "icone": "heart", "cor": "#D55E00"},
            {
                "nome": "Provisão Anual (IPTU/IPVA)",
                "icone": "calendar",
                "cor": "#CC79A7",
            },
        ]

        categorias: dict[str, Categoria] = {}
        for item in categorias_data:
            cat = session.exec(
                select(Categoria).where(Categoria.nome == item["nome"])
            ).first()
            if not cat:
                cat = Categoria(**item)
                session.add(cat)
                session.flush()
            categorias[cat.nome] = cat

        # 2. Modos de pagamento
        modos_data = ["PIX", "Cartão de Crédito", "Débito", "Dinheiro", "Boleto"]
        modos: dict[str, ModoPagamento] = {}
        for nome in modos_data:
            modo = session.exec(
                select(ModoPagamento).where(ModoPagamento.nome == nome)
            ).first()
            if not modo:
                modo = ModoPagamento(nome=nome)
                session.add(modo)
                session.flush()
            modos[nome] = modo

        # 3. Projeção mensal de referência (Dezembro / 2026)
        mes_ref = "2026-12"
        projecao = session.exec(
            select(ProjecaoMensal).where(ProjecaoMensal.mes_referencia == mes_ref)
        ).first()
        if not projecao:
            projecao = ProjecaoMensal(
                mes_referencia=mes_ref,
                entradas_previstas=Decimal("12500.00"),
            )
            session.add(projecao)
            session.flush()

        # 4. Projeções por categoria
        proj_cats_data = [
            ("Moradia & Contas", Decimal("2800.00"), False),
            ("Alimentação", Decimal("1800.00"), False),
            ("Transporte", Decimal("900.00"), False),
            ("Lazer & Outros", Decimal("800.00"), False),
            ("Saúde & Pet", Decimal("600.00"), False),
            ("Provisão Anual (IPTU/IPVA)", Decimal("600.00"), True),
        ]
        for nome_cat, valor, is_provisao in proj_cats_data:
            cat = categorias[nome_cat]
            existe = session.exec(
                select(ProjecaoCategoria).where(
                    ProjecaoCategoria.projecao_id == projecao.id,
                    ProjecaoCategoria.categoria_id == cat.id,
                )
            ).first()
            if not existe:
                session.add(
                    ProjecaoCategoria(
                        projecao_id=projecao.id,
                        categoria_id=cat.id,
                        valor_projetado=valor,
                        is_provisao_anual=is_provisao,
                    )
                )

        # 5. Lançamentos iniciais (só insere se a tabela estiver vazia)
        if not session.exec(select(Lancamento)).first():
            lancamentos_iniciais = [
                Lancamento(
                    data=date(2026, 12, 5),
                    descricao="Recebimento mensal",
                    valor=Decimal("12500.00"),
                    tipo=TipoLancamento.ENTRADA,
                    modo_pagamento_id=modos["PIX"].id,
                ),
                Lancamento(
                    data=date(2026, 12, 10),
                    descricao="Condomínio + Energia + Internet",
                    valor=Decimal("2720.00"),
                    tipo=TipoLancamento.SAIDA,
                    categoria_id=categorias["Moradia & Contas"].id,
                    modo_pagamento_id=modos["PIX"].id,
                ),
                Lancamento(
                    data=date(2026, 12, 12),
                    descricao="Supermercado e restaurante",
                    valor=Decimal("1940.50"),
                    tipo=TipoLancamento.SAIDA,
                    categoria_id=categorias["Alimentação"].id,
                    modo_pagamento_id=modos["Cartão de Crédito"].id,
                ),
                Lancamento(
                    data=date(2026, 12, 14),
                    descricao="Combustível e manutenção",
                    valor=Decimal("680.00"),
                    tipo=TipoLancamento.SAIDA,
                    categoria_id=categorias["Transporte"].id,
                    modo_pagamento_id=modos["Cartão de Crédito"].id,
                ),
            ]
            session.add_all(lancamentos_iniciais)

        session.commit()
    print("Seed concluído com sucesso!")


if __name__ == "__main__":
    seed()
