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

        # Organiza cronologicamente.
        propostas_dia = propostas_dia.sort_values("data")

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








        # Prepara o rótulo somente para o último ponto da série.
        propostas_dia["rotulo"] = None
        propostas_dia.loc[
            propostas_dia.index[-1],
            "rotulo"
        ] = str(propostas_dia["propostas_acumuladas"].iloc[-1])

        # Recupera a cor principal definida no tema do Streamlit.
        cor_principal = st.get_option("theme.primaryColor")

        # Cria o gráfico temporal com o rótulo do último ponto.
        fig = px.line(
            propostas_dia,
            x="data",
            y="propostas_acumuladas",
            text="rotulo",
            color_discrete_sequence=[cor_principal],
            labels={
                "data": "Data de recebimento",
                "propostas_acumuladas": "Total de propostas recebidas"
            },
            title="Evolução do recebimento de propostas"
        )

        # Configura a linha e a apresentação do rótulo.
        fig.update_traces(
            mode="lines+text",
            textposition="top left",
            textfont=dict(size=17)
        )


        # Configura a apresentação geral do gráfico.
        fig.update_layout(
            font=dict(size=17),
            title=dict(font=dict(size=20)),
            xaxis_title="Data",
            yaxis_title="Propostas recebidas",
            hovermode="x unified",
            showlegend=False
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



        # Configura a apresentação dos eixos.
        fig.update_xaxes(
            tickformat="%d/%m/%Y",
            tickfont=dict(size=16),
            tickangle=-45,
            title_text=""
        )

        fig.update_yaxes(
            tickfont=dict(size=16),
            title_font=dict(size=16),
            rangemode="tozero",
            dtick=1
        )

        # Define o início do eixo X como a data de lançamento do edital.
        data_lancamento = pd.to_datetime(
            edital.get("data_lancamento"),
            format="%d/%m/%Y",
            errors="coerce"
        )


        # Configura a apresentação do eixo X.
        fig.update_xaxes(
            tickformat="%d/%m/%Y",
            tickfont=dict(size=14),
            tickangle=-45,
            title_text=""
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
                ]
            )



        st.plotly_chart(
            fig,
            width="stretch"
        )

    else:
        st.info("Não existem datas válidas para gerar o gráfico.")

else:
    st.info("Não existem dados ou a coluna 'Submission Date' não foi encontrada.")





st.write('')
st.write('')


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
            id_estagio_atual = id_estagio_atual.strip().lower()

        projetos_por_estagio[projeto["_id"]] = id_estagio_atual

    #######################################################################################################
    # CONTAGEM DOS PROJETOS POR ESTÁGIO
    #######################################################################################################

    # Conta os projetos que chegaram a cada estágio ou avançaram para os seguintes.
    quantidades_estagios = []

    for indice, id_estagio in enumerate(ids_estagios):

        quantidade = sum(
            1
            for id_atual in projetos_por_estagio.values()
            if (
                id_atual in ids_estagios[indice:]
                or id_atual in ["aprovado", "banco"]
            )
        )

        quantidades_estagios.append(quantidade)

    # Conta os projetos aprovados.
    quantidade_aprovados = sum(
        1
        for id_atual in projetos_por_estagio.values()
        if id_atual == "aprovado"
    )

    # Conta os projetos encaminhados ao Banco.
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

    # Inclui os dois estágios virtuais no nível final.
    nomes_etapas.extend([
        "Aprovados",
        "Banco"
    ])

    # Define as quantidades apresentadas em cada etapa.
    quantidades_etapas = [
        total_projetos,
        *quantidades_estagios,
        quantidade_aprovados,
        quantidade_banco
    ]

    # Inclui a quantidade de projetos nos rótulos dos nós.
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

    # Inicializa as conexões entre os nós.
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

    # Identifica a posição do último estágio cadastrado.
    indice_ultimo_estagio = len(estagios)

    # Define as posições dos dois estágios virtuais.
    indice_aprovados = len(estagios) + 1
    indice_banco = len(estagios) + 2

    # Conecta o último estágio aos projetos aprovados.
    fontes.append(indice_ultimo_estagio)
    destinos.append(indice_aprovados)
    valores.append(quantidade_aprovados)

    # Conecta o último estágio aos projetos encaminhados ao Banco.
    fontes.append(indice_ultimo_estagio)
    destinos.append(indice_banco)
    valores.append(quantidade_banco)



###########################################################################################################
# CRIAÇÃO DO GRÁFICO SANKEY
###########################################################################################################

# Define cores suaves para as etapas do fluxo.
cores_etapas = px.colors.qualitative.Pastel

# Repete a paleta caso existam mais etapas que cores disponíveis.
cores_nos = [
    cores_etapas[indice % len(cores_etapas)]
    for indice in range(len(rotulos))
]

# Define a cor dos fluxos em cinza claro.
cores_fluxos = [
    "rgba(190, 190, 190, 0.25)"
    for _ in valores
]

# Cria o gráfico Sankey.
fig_sankey = go.Figure(
    data=[
        go.Sankey(
            arrangement="snap",
            node=dict(
                pad=30,
                thickness=25,
                label=rotulos,
                color=cores_nos,
                line=dict(
                    color="#D5D5D5",
                    width=0.8
                )
            ),
            link=dict(
                source=fontes,
                target=destinos,
                value=valores,
                color=cores_fluxos
            )
        )
    ]
)

# Configura a apresentação do gráfico.
fig_sankey.update_layout(
    title=dict(
        text="Fluxo de projetos entre estágios",
        font=dict(size=20)
    ),
    font=dict(
        size=16,
        color="#404040"
    ),
    height=600,
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(
        l=20,
        r=20,
        t=60,
        b=20
    )
)

# Apresenta o gráfico na página.
st.plotly_chart(
    fig_sankey,
    width="stretch"
)









st.write('')
st.write('')


###########################################################################################################
# GRÁFICO DE BARRAS - PROJETOS POR CATEGORIA
###########################################################################################################

if not df.empty and "Categoria" in df.columns:

    # Separa as categorias individuais de cada projeto.
    df_categorias = df[["Categoria"]].copy()

    df_categorias["Categoria"] = (
        df_categorias["Categoria"]
        .fillna("")
        .astype(str)
        .str.split("\n")
    )

    df_categorias = df_categorias.explode("Categoria")

    # Remove espaços e categorias vazias.
    df_categorias["Categoria"] = (
        df_categorias["Categoria"].str.strip()
    )

    df_categorias = df_categorias[
        df_categorias["Categoria"] != ""
    ]

    # Relaciona os nomes das categorias aos respectivos códigos do edital.
    mapa_categorias = {
        categoria.get("nome_categoria", "").strip(): categoria.get("codigo_categoria", "")
        for categoria in edital.get("categorias", [])
    }

    # Conta os projetos por categoria.
    projetos_categoria = (
        df_categorias["Categoria"]
        .value_counts()
        .reset_index()
    )

    projetos_categoria.columns = [
        "categoria",
        "quantidade"
    ]

    # Ordena as categorias pela quantidade de projetos.
    projetos_categoria = projetos_categoria.sort_values(
        "quantidade",
        ascending=False
    )



    # Substitui os nomes pelos códigos das categorias no eixo X.
    projetos_categoria["codigo_categoria"] = (
        projetos_categoria["categoria"].map(mapa_categorias)
    )

    projetos_categoria["codigo_categoria"] = (
        projetos_categoria["codigo_categoria"].fillna(
            projetos_categoria["categoria"]
        )
    )


    # Cria o gráfico de barras.
    fig_categoria = px.bar(
        projetos_categoria,
        x="codigo_categoria",
        y="quantidade",
        text="quantidade",
        color="categoria",
        color_discrete_sequence=px.colors.qualitative.Pastel1,
        labels={
            "categoria": "Categoria",
            "quantidade": "Número de projetos",
            "codigo_categoria": "Código"
        },
        title="Projetos por categoria",
        hover_data={
            "categoria": True,
            "quantidade": True,
            "codigo_categoria": True
        }
    )

    # Configura a apresentação do gráfico.
    fig_categoria.update_layout(
        title=dict(
            font=dict(size=20)
        ),
        showlegend=False,
        xaxis_title="",
        yaxis_title="Número de projetos",
        bargap=0.3
    )

    # Configura os rótulos e a escala dos eixos.
    fig_categoria.update_traces(
        textposition="outside",
        textfont=dict(size=14)
    )

    fig_categoria.update_xaxes(
        tickfont=dict(size=14)
    )

    fig_categoria.update_yaxes(
        tickfont=dict(size=16),
        title_font=dict(size=16),
        rangemode="tozero",
        dtick=1
    )

    # Apresenta o gráfico na página.
    st.plotly_chart(
        fig_categoria,
        width="stretch"
    )

else:

    st.info("Não existem dados para gerar o gráfico de projetos por categoria.")