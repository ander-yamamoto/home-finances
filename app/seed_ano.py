import random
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


def seed_ano(anos: tuple[int, ...] = (2025, 2026)) -> None:
    rng = random.Random(42)  # seed fixa para resultados reprodutíveis

    with Session(engine) as session:
        # 1. Categorias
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

        # 3. Catálogo de Itens de Orçamento
        itens_data = [
            (
                "Renda Mensal",
                "Entradas",
                TipoLancamento.ENTRADA,
                ClassificacaoGasto.FIXO,
                False,
                Decimal("12500.00"),
            ),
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

        # 4. Projeções e Lançamentos para os 2 anos
        meses_curtos = [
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

        for ano in anos:
            # Pequeno reajuste realista entre 2025 e 2026
            fator_ano = Decimal("0.94") if ano == 2025 else Decimal("1.00")

            for mes in range(1, 13):
                mes_ref = f"{ano:04d}-{mes:02d}"
                mes_lbl = f"{meses_curtos[mes - 1]}/{str(ano)[-2:]}"

                projecao = session.exec(
                    select(ProjecaoMensal).where(
                        ProjecaoMensal.mes_referencia == mes_ref
                    )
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
                        val_ajustado = (valor_ref * fator_ano).quantize(
                            Decimal("0.01"), rounding=ROUND_HALF_UP
                        )
                        if is_anual:
                            valor_anual = val_ajustado
                            valor_mensal = (val_ajustado / Decimal(12)).quantize(
                                Decimal("0.01"), rounding=ROUND_HALF_UP
                            )
                        else:
                            valor_anual = None
                            valor_mensal = val_ajustado

                        session.add(
                            ProjecaoItem(
                                projecao_id=projecao.id,
                                item_id=item_obj.id,
                                valor_anual=valor_anual,
                                valor_mensal=valor_mensal,
                            )
                        )

                # Evita duplicar lançamentos se o script for rodado mais de uma vez
                data_ini = date(ano, mes, 1)
                data_fim = date(ano + 1, 1, 1) if mes == 12 else date(ano, mes + 1, 1)
                ja_tem_lanc = session.exec(
                    select(Lancamento).where(
                        Lancamento.data >= data_ini,
                        Lancamento.data < data_fim,
                    )
                ).first()
                if ja_tem_lanc:
                    continue

                # Entrada mensal com leve variação (bônus/extra em dezembro)
                renda_base = (Decimal("12200.00") * fator_ano).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                renda = renda_base + Decimal(rng.randint(-300, 600))
                if mes == 12:
                    renda += Decimal("4500.00")

                lancamentos_mes = [
                    Lancamento(
                        data=date(ano, mes, 5),
                        descricao=f"Recebimento {mes_lbl}",
                        valor=renda,
                        tipo=TipoLancamento.ENTRADA,
                        item_id=itens_db["Renda Mensal"].id,
                        categoria_id=categorias["Entradas"].id,
                        modo_pagamento_id=modos["PIX"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 10),
                        descricao=f"Condomínio {mes_lbl}",
                        valor=(Decimal("400.00") * fator_ano).quantize(Decimal("0.01")),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Condomínio"].id,
                        categoria_id=categorias["Moradia & Contas"].id,
                        modo_pagamento_id=modos["PIX"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 11),
                        descricao=f"Água / Luz / Gás {mes_lbl}",
                        valor=Decimal(rng.randint(250, 360)),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Luz"].id,
                        categoria_id=categorias["Moradia & Contas"].id,
                        modo_pagamento_id=modos["Boleto"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 12),
                        descricao=f"Mercado {mes_lbl}",
                        valor=Decimal(rng.randint(1050, 1480)),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Mercado"].id,
                        categoria_id=categorias["Mercado"].id,
                        modo_pagamento_id=modos["Cartão de Crédito"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 14),
                        descricao=f"Conta de celular Mell {mes_lbl}",
                        valor=Decimal("71.41"),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Telefone Mell"].id,
                        categoria_id=categorias["Moradia & Contas"].id,
                        modo_pagamento_id=modos["PIX"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 15),
                        descricao=f"Educação Anderson {mes_lbl}",
                        valor=Decimal("596.00"),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Educação Anderson"].id,
                        categoria_id=categorias["Educação & Ferramentas"].id,
                        modo_pagamento_id=modos["Boleto"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 16),
                        descricao=f"Plano de Saúde {mes_lbl}",
                        valor=Decimal("516.07"),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Plano de Saúde Anderson"].id,
                        categoria_id=categorias["Saúde"].id,
                        modo_pagamento_id=modos["Boleto"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 18),
                        descricao=f"Restaurante {mes_lbl}",
                        valor=Decimal(rng.randint(180, 460)),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Restaurante"].id,
                        categoria_id=categorias["Restaurante"].id,
                        modo_pagamento_id=modos["Cartão de Crédito"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 20),
                        descricao=f"Ração e remédios Julika {mes_lbl}",
                        valor=Decimal(rng.randint(560, 720)),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Alimentação Julika"].id,
                        categoria_id=categorias["Pet (Julika)"].id,
                        modo_pagamento_id=modos["Cartão de Crédito"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 22),
                        descricao=f"Combustível {mes_lbl}",
                        valor=Decimal(rng.randint(160, 290)),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Combustível"].id,
                        categoria_id=categorias["Transporte"].id,
                        modo_pagamento_id=modos["Débito"].id,
                    ),
                    Lancamento(
                        data=date(ano, mes, 25),
                        descricao=f"Lazer {mes_lbl}",
                        valor=Decimal(rng.randint(120, 420)),
                        tipo=TipoLancamento.SAIDA,
                        item_id=itens_db["Lazer"].id,
                        categoria_id=categorias["Lazer"].id,
                        modo_pagamento_id=modos["Cartão de Crédito"].id,
                    ),
                ]

                # Carga maior de impostos em janeiro de cada ano
                if mes == 1:
                    lancamentos_mes.extend(
                        [
                            Lancamento(
                                data=date(ano, mes, 20),
                                descricao=f"IPVA anual {ano}",
                                valor=(Decimal("2600.00") * fator_ano).quantize(
                                    Decimal("0.01")
                                ),
                                tipo=TipoLancamento.SAIDA,
                                item_id=itens_db["IPVA"].id,
                                categoria_id=categorias[
                                    "Provisão Anual (IPTU/IPVA)"
                                ].id,
                                modo_pagamento_id=modos["PIX"].id,
                            ),
                            Lancamento(
                                data=date(ano, mes, 21),
                                descricao=f"IPTU anual {ano}",
                                valor=(Decimal("1200.00") * fator_ano).quantize(
                                    Decimal("0.01")
                                ),
                                tipo=TipoLancamento.SAIDA,
                                item_id=itens_db["IPTU"].id,
                                categoria_id=categorias[
                                    "Provisão Anual (IPTU/IPVA)"
                                ].id,
                                modo_pagamento_id=modos["Boleto"].id,
                            ),
                            Lancamento(
                                data=date(ano, mes, 22),
                                descricao=f"Licenciamento anual {ano}",
                                valor=Decimal("196.96"),
                                tipo=TipoLancamento.SAIDA,
                                item_id=itens_db["Licenciamento"].id,
                                categoria_id=categorias[
                                    "Provisão Anual (IPTU/IPVA)"
                                ].id,
                                modo_pagamento_id=modos["PIX"].id,
                            ),
                        ]
                    )
                elif mes == 6:
                    lancamentos_mes.append(
                        Lancamento(
                            data=date(ano, mes, 15),
                            descricao=f"Seguro carro anual {ano}",
                            valor=(Decimal("3600.00") * fator_ano).quantize(
                                Decimal("0.01")
                            ),
                            tipo=TipoLancamento.SAIDA,
                            item_id=itens_db["Seguro"].id,
                            categoria_id=categorias["Provisão Anual (IPTU/IPVA)"].id,
                            modo_pagamento_id=modos["Cartão de Crédito"].id,
                        )
                    )

                session.add_all(lancamentos_mes)

        session.commit()
    print(f"Seed dos anos {anos[0]}–{anos[-1]} concluído com sucesso!")


if __name__ == "__main__":
    seed_ano()
