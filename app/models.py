from datetime import date
from decimal import Decimal
from enum import Enum

from sqlmodel import Field, Relationship, SQLModel


class TipoLancamento(str, Enum):
    ENTRADA = "entrada"
    SAIDA = "saida"


class ClassificacaoGasto(str, Enum):
    FIXO = "fixo"
    VARIAVEL = "variavel"


class Categoria(SQLModel, table=True):
    __tablename__ = "categorias"

    id: int | None = Field(default=None, primary_key=True)
    nome: str = Field(max_length=100, unique=True, index=True)
    icone: str = Field(default="tag", max_length=50)
    cor: str = Field(default="#0072B2", max_length=20)
    ativa: bool = Field(default=True)

    itens: list["ItemOrcamento"] = Relationship(back_populates="categoria")
    lancamentos: list["Lancamento"] = Relationship(back_populates="categoria")


class ItemOrcamento(SQLModel, table=True):
    """Catálogo de nomes fixos (ex.: Condomínio, Telefone Mell, Mercado)."""

    __tablename__ = "itens_orcamento"

    id: int | None = Field(default=None, primary_key=True)
    nome: str = Field(max_length=120, unique=True, index=True)
    categoria_id: int = Field(foreign_key="categorias.id", index=True)
    tipo: TipoLancamento = Field(default=TipoLancamento.SAIDA)
    classificacao: ClassificacaoGasto = Field(default=ClassificacaoGasto.FIXO)
    is_anual: bool = Field(default=False)
    ativo: bool = Field(default=True)

    categoria: Categoria = Relationship(back_populates="itens")
    projecoes: list["ProjecaoItem"] = Relationship(back_populates="item")
    lancamentos: list["Lancamento"] = Relationship(back_populates="item")


class ModoPagamento(SQLModel, table=True):
    __tablename__ = "modos_pagamento"

    id: int | None = Field(default=None, primary_key=True)
    nome: str = Field(max_length=80, unique=True, index=True)
    ativo: bool = Field(default=True)

    lancamentos: list["Lancamento"] = Relationship(back_populates="modo_pagamento")


class ProjecaoMensal(SQLModel, table=True):
    __tablename__ = "projecoes_mensais"

    id: int | None = Field(default=None, primary_key=True)
    mes_referencia: str = Field(max_length=7, unique=True, index=True)  # Ex.: "2026-08"

    itens: list["ProjecaoItem"] = Relationship(back_populates="projecao")


class ProjecaoItem(SQLModel, table=True):
    """Valor previsto de cada item em um mês específico."""

    __tablename__ = "projecoes_itens"

    id: int | None = Field(default=None, primary_key=True)
    projecao_id: int = Field(foreign_key="projecoes_mensais.id", index=True)
    item_id: int = Field(foreign_key="itens_orcamento.id", index=True)

    # Se is_anual=True no item, informamos valor_anual e o sistema calcula valor_mensal = valor_anual / 12
    valor_anual: Decimal | None = Field(default=None, max_digits=12, decimal_places=2)
    valor_mensal: Decimal = Field(
        default=Decimal("0.00"), max_digits=12, decimal_places=2
    )

    projecao: ProjecaoMensal = Relationship(back_populates="itens")
    item: ItemOrcamento = Relationship(back_populates="projecoes")


class Lancamento(SQLModel, table=True):
    __tablename__ = "lancamentos"

    id: int | None = Field(default=None, primary_key=True)
    data: date = Field(index=True)
    descricao: str = Field(default="", max_length=200)
    valor: Decimal = Field(max_digits=12, decimal_places=2)
    tipo: TipoLancamento = Field(index=True)

    item_id: int | None = Field(
        default=None, foreign_key="itens_orcamento.id", index=True
    )
    categoria_id: int | None = Field(
        default=None, foreign_key="categorias.id", index=True
    )
    modo_pagamento_id: int | None = Field(
        default=None, foreign_key="modos_pagamento.id"
    )

    item: ItemOrcamento | None = Relationship(back_populates="lancamentos")
    categoria: Categoria | None = Relationship(back_populates="lancamentos")
    modo_pagamento: ModoPagamento | None = Relationship(back_populates="lancamentos")
