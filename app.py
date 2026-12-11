# -*- coding: utf-8 -*-
"""
Sistema de Analise de Energia Solar Fotovoltaica - versao Streamlit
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


# Funções de formatação
# O Python formata números no padrão americano (1,234.56), então trocamos
# vírgula e ponto de lugar usando um "X" como auxiliar.

def brl(valor):
    """Formata em reais: 1234.5 -> R$ 1.234,50"""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def num(valor, casas=2):
    """Formata número comum no padrão brasileiro: 7829.25 -> 7.829,25"""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------- Cálculos ----------------

def investimento(paineis, preco_painel, custo_instalacao):
    """Custo total do sistema: painéis + inversor/estrutura/mão de obra.

    Os painéis costumam ser só uma parte do valor de um sistema solar,
    por isso o resto (inversor, estrutura, instalação) entra separado.
    """
    custo_paineis = paineis * preco_painel
    total = custo_paineis + custo_instalacao

    # lista usada para montar a tabela e o gráfico da aba Investimento

    detalhes = [
        {"item": "Painéis", "valor": custo_paineis},
        {"item": "Inversor, estrutura e instalação", "valor": custo_instalacao},
    ]
    return total, detalhes


def energia(irradiancia, capacidade_painel, paineis, taxa_desempenho):
    """Energia gerada por ano em três cenários de irradiância.

    Fórmula usada:
        energia (kWh/ano) = irradiância x potência total (kW) x 365 x taxa de desempenho

    A irradiância em kWh/m²/dia equivale às "horas de sol pleno" do local,
    ou seja, quantas horas por dia o painel trabalha na potência máxima.
    A taxa de desempenho desconta as perdas do sistema
    (inversor, temperatura, sujeira, cabos etc.).
    """
    # irradiância varia com clima e ano, então simulamos 10% para cima e para baixo
    irradiancias = (irradiancia, irradiancia * 1.1, irradiancia * 0.9)
    rotulos = ["Normal", "+10%", "-10%"]

    potencia_total = capacidade_painel * paineis  # em kW

    detalhes = []
    for rotulo, irr in zip(rotulos, irradiancias):
        detalhes.append({
            "cenario": rotulo,
            "irradiancia": irr,
            "energia_gerada": irr * potencia_total * 365 * taxa_desempenho,
        })

    # média dos três cenários, usada no resumo do topo da página
    media = sum(d["energia_gerada"] for d in detalhes) / len(detalhes)
    return media, detalhes


def retorno_financeiro(valor_investimento, det_ene, custo_kwh):
    """Economia anual e payback usando a energia de cada cenário.

    Economia = energia gerada x preço do kWh (o que deixa de ser pago na conta).
    Payback  = investimento / economia anual (anos até o sistema se pagar).
    """
    # liga cada cenário de irradiância a um cenário financeiro:
    # pouco sol = conservador, sol normal = moderado, muito sol = otimista
    cenarios = {"-10%": "Conservador", "Normal": "Moderado", "+10%": "Otimista"}
    por_cenario = {d["cenario"]: d["energia_gerada"] for d in det_ene}

    detalhes = []
    for chave, rotulo in cenarios.items():
        energia_ano = por_cenario[chave]
        economia_anual = energia_ano * custo_kwh
        # evita divisão por zero se não houver geração (ex.: kWh = 0)
        payback = valor_investimento / economia_anual if economia_anual > 0 else float("inf")
        detalhes.append({
            "cenario": rotulo,
            "energia": energia_ano,
            "economia_anual": economia_anual,
            "payback": payback,
        })

    media = sum(d["economia_anual"] for d in detalhes) / len(detalhes)
    return media, detalhes


# ---------------- Gráficos ----------------

def grafico_investimento(det_inv):
    itens = [d["item"] for d in det_inv]
    valores = [d["valor"] for d in det_inv]

    fig = go.Figure(go.Bar(x=itens, y=valores, text=[brl(v) for v in valores],
                           textposition="auto"))
    fig.update_layout(
        title="Composição do Investimento",
        yaxis_title="Valor (R$)",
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
    cen = [d["cenario"] for d in det_ret]
    eco = [d["economia_anual"] for d in det_ret]
    pay = [d["payback"] for d in det_ret]

    fig = make_subplots(rows=1, cols=2,
                        subplot_titles=("Economia Anual (R$)", "Tempo de Payback (anos)"))
    fig.add_trace(go.Bar(x=cen, y=eco, text=[brl(v) for v in eco],
                         textposition="auto", name="Economia Anual"), row=1, col=1)
    fig.add_trace(go.Bar(x=cen, y=[0 if v == float("inf") else v for v in pay],
                         text=["∞" if v == float("inf") else f"{num(v, 1)} anos" for v in pay],
                         textposition="auto", name="Payback"), row=1, col=2)
    fig.update_layout(title="Retorno Financeiro por Cenário",
                      showlegend=False, template="plotly_white")
    return fig


# ---------------- Interface ----------------
# O Streamlit roda o arquivo inteiro de novo toda vez que um valor muda,
# por isso os cálculos e gráficos se atualizam sozinhos.

st.title("Sistema de Análise de Energia Solar Fotovoltaica")

# barra lateral com os dados de entrada
with st.sidebar:
    st.header("Dados do sistema")
    paineis = st.number_input("Número de painéis solares", min_value=1, value=10, step=1)
    preco_painel = st.number_input("Preço por painel (R$)", min_value=0.0, value=1500.0, step=50.0)
    custo_instalacao = st.number_input("Inversor, estrutura e instalação (R$)", min_value=0.0,
                                       value=15000.0, step=500.0)
    capacidade_painel = st.number_input("Capacidade de cada painel (kW)", min_value=0.0,
                                        value=0.55, step=0.05, format="%.2f")
    custo_kwh = st.number_input("Custo do kWh (R$)", min_value=0.0, value=0.85,
                                step=0.01, format="%.2f")
    irradiancia = st.number_input("Irradiância média local (kWh/m²/dia)", min_value=0.0,
                                  value=5.0, step=0.1, format="%.2f")
    taxa_desempenho = st.slider("Taxa de desempenho do sistema (%)", min_value=60,
                                max_value=90, value=78,
                                help="Desconta perdas no inversor, temperatura, sujeira e cabos. "
                                     "O normal fica entre 75% e 80%.") / 100  # vira 0,78

# Cálculos (a ordem importa: o retorno depende da energia, que depende dos dados acima)
valor_investimento, det_inv = investimento(paineis, preco_painel, custo_instalacao)
energia_media, det_ene = energia(irradiancia, capacidade_painel, paineis, taxa_desempenho)
economia_media, det_ret = retorno_financeiro(valor_investimento, det_ene, custo_kwh)

if valor_investimento > 30000:
    st.warning(f"O investimento é alto (maior que R$ 30.000): {brl(valor_investimento)}")
else:
    st.success(f"O investimento é baixo (menor ou igual a R$ 30.000): {brl(valor_investimento)}")

# Resumo
st.subheader("Resumo final")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Investimento total", brl(valor_investimento))
c2.metric("Energia média gerada", f"{num(energia_media)} kWh/ano")
c3.metric("Economia anual média", brl(economia_media))
c4.metric("Payback médio", f"{num(valor_investimento / economia_media, 1)} anos"
          if economia_media > 0 else "-")

# cada aba mostra uma tabela com os números formatados e o gráfico correspondente
aba_inv, aba_ene, aba_ret = st.tabs(["Investimento", "Energia gerada", "Retorno financeiro"])

with aba_inv:
    df = pd.DataFrame(det_inv).rename(columns={"item": "Item", "valor": "Valor"})
    df["Valor"] = df["Valor"].map(brl)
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
        "cenario": "Cenário", "energia": "Energia (kWh/ano)",
        "economia_anual": "Economia anual", "payback": "Payback (anos)"})
    df["Energia (kWh/ano)"] = df["Energia (kWh/ano)"].map(num)
    df["Economia anual"] = df["Economia anual"].map(brl)
    df["Payback (anos)"] = df["Payback (anos)"].map(
        lambda v: "∞" if v == float("inf") else num(v, 1))
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.plotly_chart(grafico_retorno(det_ret), use_container_width=True)
