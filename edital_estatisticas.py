import streamlit as st
from bson import ObjectId
import re
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from funcoes_auxiliares import (
    conectar_mongo_ieb_selecao,
    ler_planilha_google_sheets
    )


###########################################################################################################
# CONEXÃO COM O MONGODB
###########################################################################################################
db = conectar_mongo_ieb_selecao()
col_projetos = db["projetos"]



###########################################################################################################
# NAVEGAÇÃO E IDENTIFICAÇÃO DO USUÁRIO
###########################################################################################################

st.logo("images/logo_selecao.png", size="large")

id_usuario = st.session_state.get("id_usuario")

if isinstance(id_usuario, str):

    resultado_id = re.search(r"[0-9a-fA-F]{24}", id_usuario)

    if resultado_id:
        id_usuario = ObjectId(resultado_id.group())
    else:
        id_usuario = None

tipo_usuario = st.session_state.get("tipo_usuario", "")



###########################################################################################################
# FUNÇÕES AUXILIARES
###########################################################################################################





###########################################################################################################
# INTERFACE PRINCIPAL
###########################################################################################################

st.logo("images/logo_selecao.png", size='large')
tipo_usuario = st.session_state["tipo_usuario"]


st.header('Estatísticas')




###########################################################################################################
# CARREGAMENTO DOS DADOS DA PLANILHA
###########################################################################################################

# Recupera o documento do edital associado ao projeto selecionado.
edital = db["editais"].find_one({
    "_id": ObjectId(st.session_state["edital_selecionado"]["_id"])
})

if edital:

    id_planilha = edital.get("id_planilha_recebimento")

    if id_planilha:

        # Carrega os dados da planilha Google Sheets.
        df = ler_planilha_google_sheets(id_planilha)



    else:
        st.warning("O edital não possui uma planilha de recebimento cadastrada.")

else:
    st.warning("Não foi possível localizar o edital.")



###########################################################################################################
# GRÁFICO DE EVOLUÇÃO DAS PROPOSTAS RECEBIDAS
###########################################################################################################

if not df.empty and "Submission Date" in df.columns:

    # Converte as datas para o formato datetime.
    df["Submission Date"] = pd.to_datetime(
        df["Submission Date"],
        format="%Y-%m-%d %H:%M:%S",
        errors="coerce"
    )

    # Remove registros sem data válida.
    df_datas = df.dropna(subset=["Submission Date"]).copy()

    if not df_datas.empty:

        # Agrupa as propostas por dia.
        propostas_dia = (
            df_datas
            .groupby(df_datas["Submission Date"].dt.date)
            .size()
            .reset_index(name="propostas")
        )

        propostas_dia.columns = ["data", "propostas"]

        # Organiza cronologicamente e calcula o acumulado de propostas.
        propostas_dia = propostas_dia.sort_values("data")

        propostas_dia["propostas_acumuladas"] = (
            propostas_dia["propostas"].cumsum()
        )

        # Inclui os dias sem recebimento de propostas.
        propostas_dia = (
            propostas_dia
            .set_index("data")
            .asfreq("D", fill_value=0)
            .rename_axis("data")
            .reset_index()
        )

        propostas_dia["propostas_acumuladas"] = (
            propostas_dia["propostas"].cumsum()
        )

        # Recupera a quantidade esperada de propostas.
        nro_propostas_esperadas = edital.get(
            "nro_propostas_esperadas", 0
        )



        # Exibe o total acumulado apenas no último dia do período.
        propostas_dia["rotulo"] = ""

        propostas_dia.loc[
            propostas_dia.index[-1],
            "rotulo"
        ] = propostas_dia["propostas_acumuladas"].iloc[-1]



        # Cria o gráfico temporal.
        fig = px.line(
            propostas_dia,
            x="data",
            y="propostas_acumuladas",
            text="rotulo",
            labels={
                "data": "Data",
                "propostas_acumuladas": "Propostas recebidas"
            },
            title="Evolução das propostas recebidas"
        )

        # Posiciona o rótulo do total no último dia.
        fig.update_traces(
            mode="lines+text",
            textposition="top right"
        )

        # Adiciona a linha horizontal de referência.
        fig.add_hline(
            y=nro_propostas_esperadas,
            line_dash="dot",
            line_color="#8D8D8D",
            line_width=2,
            annotation_text=f"{nro_propostas_esperadas} propostas esperadas",
            annotation_position="top right"
        )

        # Configura a apresentação do gráfico.
        fig.update_layout(
            xaxis_title="Data",
            yaxis_title="Número de propostas",
            hovermode="x unified",
            showlegend=False
        )

        fig.update_xaxes(
            tickformat="%d/%m/%Y"
        )

        # Define o início do eixo X como a data de lançamento do edital.
        data_lancamento = pd.to_datetime(
            edital.get("data_lancamento"),
            format="%d/%m/%Y",
            errors="coerce"
        )

        if pd.notna(data_lancamento):
            fig.update_xaxes(
                range=[
                    data_lancamento,
                    propostas_dia["data"].max()
                ],
                tickformat="%d/%m/%Y"
            )

        fig.update_yaxes(
            rangemode="tozero",
            dtick=1
        )

        st.plotly_chart(
            fig,
            width="stretch"
        )

    else:
        st.info("Não existem datas válidas para gerar o gráfico.")

else:
    st.info("Não existem dados ou a coluna 'Submission Date' não foi encontrada.")









###########################################################################################################
# GRÁFICO SANKEY - FLUXO DE PROJETOS ENTRE ESTÁGIOS
###########################################################################################################

# Recupera os estágios cadastrados no edital.
estagios = edital.get("estagios", [])

# Organiza os estágios conforme a ordem definida no edital.
estagios = sorted(
    estagios,
    key=lambda x: x.get("ordem_estagio", 0)
)

if estagios:

    #######################################################################################################
    # RECUPERAÇÃO DOS PROJETOS
    #######################################################################################################

    # Recupera os projetos vinculados ao edital selecionado.
    projetos_edital = list(
        col_projetos.find(
            {
                "id_edital": str(edital["_id"])
            },
            {
                "_id": 1,
                "id_estagio": 1
            }
        )
    )

    # Recupera a quantidade total de projetos.
    total_projetos = len(projetos_edital)

    #######################################################################################################
    # CLASSIFICAÇÃO DOS PROJETOS POR ESTÁGIO
    #######################################################################################################

    # Recupera os identificadores dos estágios na ordem de progressão.
    ids_estagios = [
        estagio.get("id")
        for estagio in estagios
    ]

    # Identifica o estágio atual de cada projeto.
    projetos_por_estagio = {}

    for projeto in projetos_edital:

        id_estagio_atual = projeto.get("id_estagio")

        if isinstance(id_estagio_atual, str):

            id_estagio_atual = id_estagio_atual.strip()

            if id_estagio_atual.lower() == "banco":
                id_estagio_atual = "banco"

        projetos_por_estagio[projeto["_id"]] = id_estagio_atual

    # Conta os projetos em cada estágio.
    quantidades_estagios = []

    for indice, id_estagio in enumerate(ids_estagios):

        # Considera os projetos que já chegaram ao estágio atual
        # ou avançaram para algum estágio posterior.
        quantidade = sum(
            1
            for id_atual in projetos_por_estagio.values()
            if (
                id_atual in ids_estagios[indice:]
                or id_atual == "banco"
            )
        )

        quantidades_estagios.append(quantidade)

    # Conta os projetos que chegaram ao Banco.
    quantidade_banco = sum(
        1
        for id_atual in projetos_por_estagio.values()
        if id_atual == "banco"
    )

    #######################################################################################################
    # CONFIGURAÇÃO DOS NÓS DO SANKEY
    #######################################################################################################

    # Define os nomes das etapas do fluxo.
    nomes_etapas = ["Todos os projetos"]

    nomes_etapas.extend([
        estagio.get("nome_estagio", "Estágio sem nome")
        for estagio in estagios
    ])

    nomes_etapas.append("Banco")

    # Define as quantidades apresentadas em cada etapa.
    quantidades_etapas = [
        total_projetos,
        *quantidades_estagios,
        quantidade_banco
    ]

    # Inclui a quantidade de projetos em cada rótulo.
    rotulos = [
        f"{nome} ({quantidade})"
        for nome, quantidade in zip(
            nomes_etapas,
            quantidades_etapas
        )
    ]

    #######################################################################################################
    # CONFIGURAÇÃO DOS FLUXOS
    #######################################################################################################

    # Define as conexões entre as etapas.
    fontes = []
    destinos = []
    valores = []

    # Conecta todos os projetos ao primeiro estágio.
    fontes.append(0)
    destinos.append(1)
    valores.append(total_projetos)

    # Conecta os estágios consecutivos.
    for indice in range(len(estagios) - 1):

        fontes.append(indice + 1)
        destinos.append(indice + 2)
        valores.append(quantidades_estagios[indice + 1])

    # Conecta o último estágio ao Banco.
    fontes.append(len(estagios))
    destinos.append(len(estagios) + 1)
    valores.append(quantidade_banco)

    #######################################################################################################
    # CRIAÇÃO DO GRÁFICO SANKEY
    #######################################################################################################

    fig_sankey = go.Figure(
        data=[
            go.Sankey(
                arrangement="snap",
                node=dict(
                    pad=25,
                    thickness=20,
                    label=rotulos,
                    line=dict(
                        color="#8D8D8D",
                        width=0.5
                    )
                ),
                link=dict(
                    source=fontes,
                    target=destinos,
                    value=valores
                )
            )
        ]
    )

    # Configura a apresentação do gráfico.
    fig_sankey.update_layout(
        title="Fluxo de projetos entre estágios",
        font=dict(
            size=12
        ),
        height=550
    )

    # Apresenta o gráfico na página.
    st.plotly_chart(
        fig_sankey,
        width="stretch"
    )

else:

    st.info("O edital não possui estágios cadastrados.")