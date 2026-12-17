from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings

app = FastAPI(title=settings.app_name, version=settings.app_version)

BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "version": settings.app_version,
        "environment": settings.environment,
    }


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    # Dados mockados (Sprint 1) - serão substituídos pelo banco na Sprint 2
    resumo = {
        "mes_referencia": "Dezembro / 2026",
        "entradas": 12500.00,
        "saidas_reais": 6840.50,
        "projecao_mensal": 7500.00,
        "provisao_anual_mes": 650.00,  # Ex.: 1/12 de IPTU, IPVA, seguros
        "saldo_operacional": 5009.50,
    }

    categorias = [
        {"nome": "Moradia & Contas", "projetado": 2800.00, "real": 2720.00},
        {"nome": "Alimentação", "projetado": 1800.00, "real": 1940.50},
        {"nome": "Transporte", "projetado": 900.00, "real": 680.00},
        {"nome": "Pet", "projetado": 450.00, "real": 410.00},
        {"nome": "Lazer & Outros", "projetado": 900.00, "real": 440.00},
        {"nome": "Provisão Anual (1/12)", "projetado": 650.00, "real": 650.00},
    ]

    for c in categorias:
        c["percentual"] = (
            min(round((c["real"] / c["projetado"]) * 100), 100)
            if c["projetado"] > 0
            else 0
        )
        c["estourou"] = c["real"] > c["projetado"]

    return templates.TemplateResponse(
        request=request,
        name="pages/dashboard.html",
        context={
            "app_name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "active_page": "dashboard",
            "resumo": resumo,
            "categorias": categorias,
        },
    )


@app.get("/projecoes", response_class=HTMLResponse)
def projecoes(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="pages/projecoes.html",
        context={
            "app_name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "active_page": "projecoes",
        },
    )


@app.get("/lancamentos", response_class=HTMLResponse)
def lancamentos(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="pages/lancamentos.html",
        context={
            "app_name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "active_page": "lancamentos",
        },
    )


@app.get("/configuracoes", response_class=HTMLResponse)
def configuracoes(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="pages/configuracoes.html",
        context={
            "app_name": settings.app_name,
            "version": settings.app_version,
            "environment": settings.environment,
            "active_page": "configuracoes",
        },
    )
