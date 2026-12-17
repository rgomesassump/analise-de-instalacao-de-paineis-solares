import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(
    page_title="Análise de Energia Solar",
    page_icon="☀️",
    layout="wide",
)


def brl(valor):
    """Formata em reais: 1234.5 -> R$ 1.234,50"""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def num(valor, casas=2):
    """Formata número comum no padrão brasileiro: 7829.25 -> 7.829,25"""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


@st.cache_data(ttl=3600, show_spinner=False)
def buscar_irradiancia(lat, lon):
    """Busca irradiação média diária (kWh/m²/dia) no Open-Meteo."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "shortwave_radiation_sum",
        "past_days": 30,
        "forecast_days": 1,
        "timezone": "auto",
    }
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        valores = resp.json().get("daily", {}).get("shortwave_radiation_sum", [])
        validos = [v for v in valores if isinstance(v, (int, float))]
        if not validos:
            return None
        return round((sum(validos) / len(validos)) / 3.6, 2)
    except requests.RequestException:
        return None


# Cálculos

def investimento(paineis, preco_painel, custo_instalacao):
    """Custo total do sistema: painéis + inversor, estrutura e instalação."""
    custo_paineis = paineis * preco_painel
    total = custo_paineis + custo_instalacao

    # dados da tabela e do gráfico da aba investimento

    detalhes = [
        {"item": "Painéis", "valor": custo_paineis},
        {"item": "Inversor, estrutura e instalação", "valor": custo_instalacao},
    ]
    return total, detalhes


def energia(irradiancia, capacidade_painel, paineis, taxa_desempenho):
    """Energia gerada por ano em três cenários de irradiância.

    energia (kWh/ano) = irradiância x potência total (kW) x 365 x taxa de desempenho
    A taxa de desempenho desconta as perdas (inversor, temperatura, sujeira, cabos).
    """
    # cenários: irradiância normal, 10% maior e 10% menor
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

    # média dos três cenários
    media = sum(d["energia_gerada"] for d in detalhes) / len(detalhes)
    return media, detalhes


def calcular_payback(valor_investimento, economias):
    """Ano em que a economia acumulada cobre o investimento.

    Dentro do ano em que isso acontece, faz uma interpolação linear
    """
    acumulado = 0.0
    for ano, economia in enumerate(economias, start=1):
        if economia > 0 and acumulado + economia >= valor_investimento:
            falta = valor_investimento - acumulado
            return (ano - 1) + falta / economia
        acumulado += economia
    return float("inf")


def retorno_financeiro(valor_investimento, det_ene, custo_kwh,
                       degradacao, reajuste, vida_util):
    """Economia ano a ano e payback de cada cenário.

    economia no ano n = energia do 1º ano x (1 - degradação)^(n-1)
                        x preço do kWh x (1 + reajuste)^(n-1)
    Os painéis geram um pouco menos a cada ano, mas a energia fica mais cara,
    então cada kWh gerado vale mais com o tempo.
    """
    # menos sol = conservador, sol normal = moderado, mais sol = otimista
    cenarios = {"-10%": "Conservador", "Normal": "Moderado", "+10%": "Otimista"}
    por_cenario = {d["cenario"]: d["energia_gerada"] for d in det_ene}

    detalhes = []
    for chave, rotulo in cenarios.items():
        energia_ano = por_cenario[chave]
        economias = [
            energia_ano * (1 - degradacao) ** (n - 1) * custo_kwh * (1 + reajuste) ** (n - 1)
            for n in range(1, vida_util + 1)
        ]
        detalhes.append({
            "cenario": rotulo,
            "energia": energia_ano,
            "economia_anual": economias[0],          # economia no 1º ano
            "economia_total": sum(economias),        # economia em toda a vida útil
            "payback": calcular_payback(valor_investimento, economias),
            "economias": economias,                  # usada no gráfico acumulado
        })

    media = sum(d["economia_anual"] for d in detalhes) / len(detalhes)
    return media, detalhes


# Gráficos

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


def grafico_acumulado(det_ret, valor_investimento):
    """Economia acumulada ao longo dos anos; o payback é onde a linha cruza o investimento."""
    fig = go.Figure()
    for d in det_ret:
        acumulado, total = [], 0.0
        for e in d["economias"]:
            total += e
            acumulado.append(total)
        anos = list(range(1, len(acumulado) + 1))
        fig.add_trace(go.Scatter(
            x=anos, y=acumulado, mode="lines+markers", name=d["cenario"],
            hovertemplate="Ano %{x}<br>%{customdata}<extra></extra>",
            customdata=[brl(v) for v in acumulado],
        ))
    fig.add_hline(y=valor_investimento, line_dash="dash",
                  annotation_text=f"Investimento: {brl(valor_investimento)}",
                  annotation_position="top left")
    fig.update_layout(
        title="Economia Acumulada ao Longo dos Anos",
        xaxis_title="Ano",
        yaxis_title="Economia acumulada (R$)",
        template="plotly_white",
        hovermode="x unified",
    )
    return fig


# Interface

st.title("Sistema de Análise de Energia Solar Fotovoltaica")

# dados de entrada na barra lateral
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

    with st.expander("Buscar irradiância pela API"):
        lat = st.number_input("Latitude", value=-22.9068, format="%.4f")
        lon = st.number_input("Longitude", value=-43.1729, format="%.4f")
        irr_api = buscar_irradiancia(lat, lon)
        if irr_api is not None:
            st.caption(f"API: {num(irr_api)} kWh/m²/dia")

    valor_inicial_irr = float(irr_api) if irr_api is not None else 5.0
    irradiancia = st.number_input("Irradiância média local (kWh/m²/dia)", min_value=0.0,
                                  value=valor_inicial_irr, step=0.1, format="%.2f")
    taxa_desempenho = st.slider("Taxa de desempenho do sistema (%)", min_value=60,
                                max_value=90, value=78,
                                help="Desconta perdas no inversor, temperatura, sujeira e cabos. "
                                     "O normal fica entre 75% e 80%.") / 100  # converte % para decimal

    st.header("Projeção no tempo")
    degradacao = st.number_input("Perda de rendimento dos painéis por ano (%)", min_value=0.0,
                                 max_value=5.0, value=0.5, step=0.1, format="%.1f",
                                 help="Os painéis geram um pouco menos a cada ano. "
                                      "Confira o valor na garantia do fabricante.") / 100
    reajuste = st.number_input("Reajuste anual da tarifa de energia (%)", min_value=0.0,
                               max_value=30.0, value=5.0, step=0.5, format="%.1f",
                               help="Quanto a conta de luz sobe por ano, em média. "
                                    "Use 0 para ignorar o reajuste.") / 100
    vida_util = st.number_input("Vida útil do sistema (anos)", min_value=1, max_value=40,
                                value=25, step=1)

# Cálculos
valor_investimento, det_inv = investimento(paineis, preco_painel, custo_instalacao)
energia_media, det_ene = energia(irradiancia, capacidade_painel, paineis, taxa_desempenho)
economia_media, det_ret = retorno_financeiro(valor_investimento, det_ene, custo_kwh,
                                             degradacao, reajuste, vida_util)
moderado = next(d for d in det_ret if d["cenario"] == "Moderado")

if valor_investimento > 30000:
    st.warning(f"O investimento é alto (maior que R$ 30.000): {brl(valor_investimento)}")
else:
    st.success(f"O investimento é baixo (menor ou igual a R$ 30.000): {brl(valor_investimento)}")

# Resumo
st.subheader("Resumo final")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Investimento total", brl(valor_investimento))
c2.metric("Energia média gerada", f"{num(energia_media)} kWh/ano")
c3.metric("Economia no 1º ano", brl(economia_media))
c4.metric("Payback (cenário moderado)",
          f"{num(moderado['payback'], 1)} anos" if moderado["payback"] != float("inf")
          else f"mais de {vida_util} anos")

# abas com tabela e gráfico de cada análise
aba_inv, aba_ene, aba_ret = st.tabs(["Investimento", "Energia gerada", "Retorno financeiro"])

with aba_inv:
    df = pd.DataFrame(det_inv).rename(columns={"item": "Item", "valor": "Valor"})
    df["Valor"] = df["Valor"].map(brl)
    st.dataframe(df, hide_index=True, width="stretch")
    st.plotly_chart(grafico_investimento(det_inv), width="stretch")

with aba_ene:
    df = pd.DataFrame(det_ene).rename(columns={
        "cenario": "Cenário", "irradiancia": "Irradiância (kWh/m²/dia)",
        "energia_gerada": "Energia (kWh)"})
    df["Irradiância (kWh/m²/dia)"] = df["Irradiância (kWh/m²/dia)"].map(num)
    df["Energia (kWh)"] = df["Energia (kWh)"].map(num)
    st.dataframe(df, hide_index=True, width="stretch")
    st.plotly_chart(grafico_energia(det_ene), width="stretch")

with aba_ret:
    df = pd.DataFrame(det_ret).drop(columns="economias").rename(columns={
        "cenario": "Cenário", "energia": "Energia no 1º ano (kWh)",
        "economia_anual": "Economia no 1º ano",
        "economia_total": f"Economia em {vida_util} anos", "payback": "Payback (anos)"})
    df["Energia no 1º ano (kWh)"] = df["Energia no 1º ano (kWh)"].map(num)
    df["Economia no 1º ano"] = df["Economia no 1º ano"].map(brl)
    df[f"Economia em {vida_util} anos"] = df[f"Economia em {vida_util} anos"].map(brl)
    df["Payback (anos)"] = df["Payback (anos)"].map(
        lambda v: "∞" if v == float("inf") else num(v, 1))
    st.dataframe(df, hide_index=True, width="stretch")
    st.plotly_chart(grafico_retorno(det_ret), width="stretch")
