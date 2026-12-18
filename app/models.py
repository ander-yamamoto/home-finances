from datetime import date
from decimal import Decimal
from enum import Enum

from sqlmodel import Field, Relationship, SQLModel


class TipoLancamento(str, Enum):
    ENTRADA = "entrada"
    SAIDA = "saida"


class Categoria(SQLModel, table=True):
    __tablename__ = "categorias"

    id: int | None = Field(default=None, primary_key=True)
    nome: str = Field(max_length=100, unique=True, index=True)
    icone: str = Field(default="tag", max_length=50)
    cor: str = Field(default="#0072B2", max_length=20)
    ativa: bool = Field(default=True)

    projecoes: list["ProjecaoCategoria"] = Relationship(back_populates="categoria")
    lancamentos: list["Lancamento"] = Relationship(back_populates="categoria")


class ModoPagamento(SQLModel, table=True):
    __tablename__ = "modos_pagamento"

    id: int | None = Field(default=None, primary_key=True)
    nome: str = Field(max_length=80, unique=True, index=True)
    ativo: bool = Field(default=True)

    lancamentos: list["Lancamento"] = Relationship(back_populates="modo_pagamento")


class ProjecaoMensal(SQLModel, table=True):
    __tablename__ = "projecoes_mensais"

    id: int | None = Field(default=None, primary_key=True)
    mes_referencia: str = Field(max_length=7, unique=True, index=True)  # Ex.: "2026-12"
    entradas_previstas: Decimal = Field(
        default=Decimal("0.00"), max_digits=12, decimal_places=2
    )

    itens: list["ProjecaoCategoria"] = Relationship(back_populates="projecao")


class ProjecaoCategoria(SQLModel, table=True):
    __tablename__ = "projecoes_categorias"

    id: int | None = Field(default=None, primary_key=True)
    projecao_id: int = Field(foreign_key="projecoes_mensais.id", index=True)
    categoria_id: int = Field(foreign_key="categorias.id", index=True)
    valor_projetado: Decimal = Field(
        default=Decimal("0.00"), max_digits=12, decimal_places=2
    )
    is_provisao_anual: bool = Field(default=False)

    projecao: ProjecaoMensal = Relationship(back_populates="itens")
    categoria: Categoria = Relationship(back_populates="projecoes")


class Lancamento(SQLModel, table=True):
    __tablename__ = "lancamentos"

    id: int | None = Field(default=None, primary_key=True)
    data: date = Field(index=True)
    descricao: str = Field(max_length=200)
    valor: Decimal = Field(max_digits=12, decimal_places=2)
    tipo: TipoLancamento = Field(index=True)
    categoria_id: int | None = Field(
        default=None, foreign_key="categorias.id", index=True
    )
    modo_pagamento_id: int | None = Field(
        default=None, foreign_key="modos_pagamento.id"
    )

    categoria: Categoria | None = Relationship(back_populates="lancamentos")
    modo_pagamento: ModoPagamento | None = Relationship(back_populates="lancamentos")
