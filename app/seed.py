from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlmodel import Session, select

from app.database import engine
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


def seed() -> None:
    with Session(engine) as session:
        # 1. Categorias (agrupadores visuais para o dropdown)
        categorias_data = [
            {"nome": "Entradas", "icone": "wallet", "cor": "#009E73"},
            {"nome": "Moradia & Contas", "icone": "home", "cor": "#0072B2"},
            {"nome": "Mercado", "icone": "shopping-cart", "cor": "#009E73"},
            {"nome": "Restaurante", "icone": "utensils", "cor": "#E69F00"},
            {"nome": "Educação & Ferramentas", "icone": "book", "cor": "#56B4E9"},
            {"nome": "Saúde", "icone": "heart", "cor": "#D55E00"},
            {"nome": "Pet (Julika)", "icone": "paw", "cor": "#E69F00"},
            {"nome": "Transporte", "icone": "car", "cor": "#56B4E9"},
            {"nome": "Lazer", "icone": "smile", "cor": "#009E73"},
            {"nome": "Outros", "icone": "layers", "cor": "#64748b"},
            {"nome": "Cartões", "icone": "credit-card", "cor": "#0072B2"},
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

        # 3. Catálogo de Itens de Orçamento (baseado na planilha)
        # Tupla: (nome, categoria, tipo, classificacao, is_anual, valor_ref)
        # Se is_anual=True, valor_ref é o VALOR ANUAL e o seed divide por 12.
        itens_data = [
            # Entradas
            (
                "Renda Mensal",
                "Entradas",
                TipoLancamento.ENTRADA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("12500.00"),
            ),
            # Gastos Fixos
            (
                "Condomínio",
                "Moradia & Contas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("400.00"),
            ),
            (
                "Água",
                "Moradia & Contas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("60.00"),
            ),
            (
                "Luz",
                "Moradia & Contas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("180.00"),
            ),
            (
                "Gás",
                "Moradia & Contas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("50.00"),
            ),
            (
                "Internet",
                "Moradia & Contas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("130.00"),
            ),
            (
                "Telefone Mell",
                "Moradia & Contas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("75.00"),
            ),
            (
                "Telefone Anderson",
                "Moradia & Contas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("50.00"),
            ),
            (
                "Educação Anderson",
                "Educação & Ferramentas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("596.00"),
            ),
            (
                "Educação Mellory",
                "Educação & Ferramentas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("179.00"),
            ),
            (
                "Ferramentas (Canva, IA) Mell",
                "Educação & Ferramentas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("36.00"),
            ),
            (
                "Plano de Saúde Anderson",
                "Saúde",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("516.07"),
            ),
            (
                "Mercado",
                "Mercado",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("1200.00"),
            ),
            (
                "Restaurante",
                "Restaurante",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("300.00"),
            ),
            (
                "Alimentação Julika",
                "Pet (Julika)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("300.00"),
            ),
            (
                "Remédio Julika",
                "Pet (Julika)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("300.00"),
            ),
            (
                "Extras Julika (tapete)",
                "Pet (Julika)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("103.00"),
            ),
            (
                "Vet Julika (anual)",
                "Pet (Julika)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                True,
                Decimal("420.00"),
            ),
            # Provisões anuais separadas (valor_ref = valor anual; seed divide por 12)
            (
                "Seguro",
                "Provisão Anual (IPTU/IPVA)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                True,
                Decimal("3600.00"),
            ),
            (
                "IPVA",
                "Provisão Anual (IPTU/IPVA)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                True,
                Decimal("2600.00"),
            ),
            (
                "IPTU",
                "Provisão Anual (IPTU/IPVA)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                True,
                Decimal("1200.00"),
            ),
            (
                "Licenciamento",
                "Provisão Anual (IPTU/IPVA)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.FIXO,
                True,
                Decimal("196.96"),
            ),
            # Gastos Variáveis
            (
                "Vet emergência",
                "Pet (Julika)",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("300.00"),
            ),
            (
                "Concurso",
                "Educação & Ferramentas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("0.00"),
            ),
            (
                "Combustível",
                "Transporte",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("200.00"),
            ),
            (
                "Manutenção carro",
                "Transporte",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("50.00"),
            ),
            (
                "Manutenção casa",
                "Moradia & Contas",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("50.00"),
            ),
            (
                "Lazer",
                "Lazer",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("150.00"),
            ),
            (
                "Netflix / Streaming",
                "Lazer",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("50.00"),
            ),
            (
                "Programação de viagem",
                "Lazer",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("100.00"),
            ),
            (
                "Presentes",
                "Outros",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("100.00"),
            ),
            (
                "Emergências",
                "Outros",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("50.00"),
            ),
            (
                "Reserva",
                "Outros",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("50.00"),
            ),
            (
                "Cartão Mell",
                "Cartões",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("300.00"),
            ),
            (
                "Cartão Anderson",
                "Cartões",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("300.00"),
            ),
            (
                "Farmácia",
                "Saúde",
                TipoLancamento.SAIDA,
                ClassificacaoGasto.VARIAVEL,
                False,
                Decimal("50.00"),
            ),
        ]

        itens_db: dict[str, ItemOrcamento] = {}
        for nome, cat_nome, tipo, classif, is_anual, _ in itens_data:
            item_obj = session.exec(
                select(ItemOrcamento).where(ItemOrcamento.nome == nome)
            ).first()
            if not item_obj:
                item_obj = ItemOrcamento(
                    nome=nome,
                    categoria_id=categorias[cat_nome].id,
                    tipo=tipo,
                    classificacao=classif,
                    is_anual=is_anual,
                )
                session.add(item_obj)
                session.flush()
            itens_db[nome] = item_obj

        # 4. Projeção mensal de referência (Dezembro / 2026)
        mes_ref = "2026-12"
        projecao = session.exec(
            select(ProjecaoMensal).where(ProjecaoMensal.mes_referencia == mes_ref)
        ).first()
        if not projecao:
            projecao = ProjecaoMensal(mes_referencia=mes_ref)
            session.add(projecao)
            session.flush()

        for nome, _, _, _, is_anual, valor_ref in itens_data:
            item_obj = itens_db[nome]
            existe = session.exec(
                select(ProjecaoItem).where(
                    ProjecaoItem.projecao_id == projecao.id,
                    ProjecaoItem.item_id == item_obj.id,
                )
            ).first()
            if not existe:
                if is_anual:
                    valor_anual = valor_ref
                    valor_mensal = (valor_ref / Decimal(12)).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                else:
                    valor_anual = None
                    valor_mensal = valor_ref

                session.add(
                    ProjecaoItem(
                        projecao_id=projecao.id,
                        item_id=item_obj.id,
                        valor_anual=valor_anual,
                        valor_mensal=valor_mensal,
                    )
                )

        # 5. Lançamentos iniciais de exemplo (só insere se a tabela estiver vazia)
        if not session.exec(select(Lancamento)).first():
            session.add_all(
                [
                    Lancamento(
                        data=date(2026, 12, 5),
                        descricao="Recebimento mensal",
                        valor=Decimal("12200.00"),
                        tipo=TipoLancamento.ENTRADA,
                        item_id=itens_db["Renda Mensal"].id,
                        categoria_id=categorias["Entradas"].id,
                        modo_pagamento_id=modos["PIX"].id,
                    ),
                    Lancamento(
                        data=date(2026, 12, 10),
                        descricao="Condomínio dez/26",
                        valor=Decimal("400.00"),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Condomínio"].id,
                        categoria_id=categorias["Moradia & Contas"].id,
                        modo_pagamento_id=modos["PIX"].id,
                    ),
                    Lancamento(
                        data=date(2026, 12, 12),
                        descricao="Compras do mês",
                        valor=Decimal("1400.00"),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Mercado"].id,
                        categoria_id=categorias["Mercado"].id,
                        modo_pagamento_id=modos["Cartão de Crédito"].id,
                    ),
                    Lancamento(
                        data=date(2026, 12, 14),
                        descricao="Conta de celular Mell",
                        valor=Decimal("71.41"),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Telefone Mell"].id,
                        categoria_id=categorias["Moradia & Contas"].id,
                        modo_pagamento_id=modos["PIX"].id,
                    ),
                ]
            )

        session.commit()
    print("Seed concluído com sucesso!")


if __name__ == "__main__":
    seed()
