# -*- coding: utf-8 -*-
"""
Sistema de Análise de Energia Solar Fotovoltaica — versão Streamlit
Execute com:  streamlit run app.py
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(
    page_title="Análise de Energia Solar",
    page_icon="☀️",
    layout="wide",
)


def brl(valor):
    """Formata número no padrão brasileiro: R$ 1.234,56"""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def num(valor, casas=2):
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ─────────────────────────────────────────────
# Funções de cálculo (mesma lógica do original, sem prints)
# ─────────────────────────────────────────────
def investimento(paineis, preco_painel, custo_kwh, capacidade_painel, irradiancia):
    """Custo total do sistema em três cenários de capacidade."""
    capacidades = (capacidade_painel, capacidade_painel * 1.2, capacidade_painel * 0.8)
    rotulos = ["Normal", "+20%", "-20%"]
    valor_investimento = paineis * preco_painel

    detalhes = []
    for rotulo, cap in zip(rotulos, capacidades):
        custo_ano = custo_kwh * (irradiancia * 365) * cap * paineis
        detalhes.append({
            "cenario": rotulo,
            "custo_ano": custo_ano,
            "custo_total": valor_investimento + custo_ano,
        })

    media = sum(d["custo_total"] for d in detalhes) / len(detalhes)
    return media, detalhes


def energia(irradiancia, capacidade_painel, paineis):
    """Energia gerada por ano em três cenários de irradiância."""
    irradiancias = (irradiancia, irradiancia * 1.1, irradiancia * 0.9)
    rotulos = ["Normal", "+10%", "-10%"]

    detalhes = []
    for rotulo, irr in zip(rotulos, irradiancias):
        detalhes.append({
            "cenario": rotulo,
            "irradiancia": irr,
            "energia_gerada": irr * capacidade_painel * paineis * 365,
        })

    media = sum(d["energia_gerada"] for d in detalhes) / len(detalhes)
    return media, detalhes


def retorno_financeiro(valor_investimento, energia_gerada, custo_kwh):
    """Economia anual e payback em três cenários de eficiência."""
    taxas = (0.8, 1.0, 1.2)
    rotulos = ["Conservador", "Moderado", "Otimista"]

    detalhes = []
    for taxa, rotulo in zip(taxas, rotulos):
        economia_anual = energia_gerada * custo_kwh * taxa
        payback = valor_investimento / economia_anual if economia_anual > 0 else float("inf")
        detalhes.append({
            "cenario": rotulo,
            "eficiencia": int(taxa * 100),
            "economia_anual": economia_anual,
            "payback": payback,
        })

    media = sum(d["economia_anual"] for d in detalhes) / len(detalhes)
    return media, detalhes


# ─────────────────────────────────────────────
# Gráficos (retornam a figura em vez de chamar .show())
# ─────────────────────────────────────────────
def grafico_investimento(det_inv):
    cen = [d["cenario"] for d in det_inv]
    ano = [d["custo_ano"] for d in det_inv]
    tot = [d["custo_total"] for d in det_inv]

    fig = go.Figure()
    fig.add_trace(go.Bar(name="Custo Anual (R$)", x=cen, y=ano,
                         text=[brl(v) for v in ano], textposition="auto"))
    fig.add_trace(go.Bar(name="Custo Total no Cenário (R$)", x=cen, y=tot,
                         text=[brl(v) for v in tot], textposition="auto"))
    fig.update_layout(
        title="Análise de Investimento e Custos por Cenário de Capacidade",
        xaxis_title="Cenário de Capacidade do Painel",
        yaxis_title="Valor (R$)",
        barmode="group",
        template="plotly_white",
    )
    return fig


def grafico_energia(det_ene):
    cen = [d["cenario"] for d in det_ene]
    ene = [d["energia_gerada"] for d in det_ene]

    fig = go.Figure(go.Bar(x=cen, y=ene, text=[f"{num(v)} kWh" for v in ene],
                           textposition="auto"))
    fig.update_layout(
        title="Energia Gerada Anualmente por Cenário de Irradiância",
        xaxis_title="Cenário de Irradiância",
        yaxis_title="Energia Gerada (kWh/ano)",
        template="plotly_white",
    )
    return fig


def grafico_retorno(det_ret):
    cen = [f"{d['cenario']} ({d['eficiencia']}%)" for d in det_ret]
    eco = [d["economia_anual"] for d in det_ret]
    pay = [d["payback"] for d in det_ret]

    fig = make_subplots(rows=1, cols=2,
                        subplot_titles=("Economia Anual (R$)", "Tempo de Payback (anos)"))
    fig.add_trace(go.Bar(x=cen, y=eco, text=[brl(v) for v in eco],
                         textposition="auto", name="Economia Anual"), row=1, col=1)
    fig.add_trace(go.Bar(x=cen, y=[0 if v == float("inf") else v for v in pay],
                         text=["∞" if v == float("inf") else f"{num(v, 1)} anos" for v in pay],
                         textposition="auto", name="Payback"), row=1, col=2)
    fig.update_layout(title="Retorno Financeiro por Cenário de Eficiência",
                      showlegend=False, template="plotly_white")
    return fig


# ─────────────────────────────────────────────
# Interface
# ─────────────────────────────────────────────
st.title("☀️ Sistema de Análise de Energia Solar Fotovoltaica")

with st.sidebar:
    st.header("Dados do sistema")
    paineis = st.number_input("Número de painéis solares", min_value=1, value=10, step=1)
    preco_painel = st.number_input("Preço por painel (R$)", min_value=0.0, value=1500.0, step=50.0)
    capacidade_painel = st.number_input("Capacidade de cada painel (kW)", min_value=0.0,
                                        value=0.55, step=0.05, format="%.2f")
    custo_kwh = st.number_input("Custo do kWh (R$)", min_value=0.0, value=0.85,
                                step=0.01, format="%.2f")
    irradiancia = st.number_input("Irradiância média local (kWh/m²/dia)", min_value=0.0,
                                  value=5.0, step=0.1, format="%.2f")

# Cálculos (refeitos automaticamente sempre que um valor muda)
valor_investimento = paineis * preco_painel
custo_medio, det_inv = investimento(paineis, preco_painel, custo_kwh, capacidade_painel, irradiancia)
energia_media, det_ene = energia(irradiancia, capacidade_painel, paineis)
economia_media, det_ret = retorno_financeiro(valor_investimento, energia_media, custo_kwh)

# Aviso de investimento alto/baixo
if valor_investimento > 30000:
    st.warning(f"O investimento é alto (maior que R$ 30.000): {brl(valor_investimento)}")
else:
    st.success(f"O investimento é baixo (menor ou igual a R$ 30.000): {brl(valor_investimento)}")

# Resumo final
st.subheader("Resumo final")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Valor do investimento", brl(valor_investimento))
c2.metric("Custo médio projetado", brl(custo_medio))
c3.metric("Energia média gerada", f"{num(energia_media)} kWh/ano")
c4.metric("Economia anual média", brl(economia_media))
c5.metric("Payback médio", f"{num(valor_investimento / economia_media, 1)} anos"
          if economia_media > 0 else "—")

# Abas com tabela + gráfico de cada análise
aba_inv, aba_ene, aba_ret = st.tabs(["💰 Investimento", "⚡ Energia gerada", "📈 Retorno financeiro"])

with aba_inv:
    df = pd.DataFrame(det_inv).rename(columns={
        "cenario": "Cenário", "custo_ano": "Custo Anual", "custo_total": "Total"})
    df["Custo Anual"] = df["Custo Anual"].map(brl)
    df["Total"] = df["Total"].map(brl)
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.plotly_chart(grafico_investimento(det_inv), use_container_width=True)

with aba_ene:
    df = pd.DataFrame(det_ene).rename(columns={
        "cenario": "Cenário", "irradiancia": "Irradiância (kWh/m²/dia)",
        "energia_gerada": "Energia (kWh)"})
    df["Irradiância (kWh/m²/dia)"] = df["Irradiância (kWh/m²/dia)"].map(num)
    df["Energia (kWh)"] = df["Energia (kWh)"].map(num)
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.plotly_chart(grafico_energia(det_ene), use_container_width=True)

with aba_ret:
    df = pd.DataFrame(det_ret).rename(columns={
        "cenario": "Cenário", "eficiencia": "Eficiência (%)",
        "economia_anual": "Economia anual", "payback": "Payback (anos)"})
    df["Economia anual"] = df["Economia anual"].map(brl)
    df["Payback (anos)"] = df["Payback (anos)"].map(
        lambda v: "∞" if v == float("inf") else num(v, 1))
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.plotly_chart(grafico_retorno(det_ret), use_container_width=True)
