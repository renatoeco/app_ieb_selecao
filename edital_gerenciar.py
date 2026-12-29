import streamlit as st
import pandas as pd
import time
from datetime import datetime, date
from funcoes_auxiliares import conectar_mongo_ieb_selecao
from streamlit_sortables import sort_items
import re
import uuid

from funcoes_auxiliares import(
    formatar_valor_brasileiro,
    converter_valor_brasileiro
)

# Conectar google drive
from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials


###########################################################################################################
# CONEXÃO COM O BANCO DE DADOS MONGODB
###########################################################################################################

# Conecta ao MongoDB usando a função auxiliar
db = conectar_mongo_ieb_selecao()

# Define a coleção de editais
colecao_editais = db.editais



###########################################################################################################
# FUNÇÕES
###########################################################################################################


def extrair_id_planilha(endereco_planilha):
    """
    Extrai o ID de uma planilha Google Sheets a partir do endereço informado.
    Retorna None se o endereço não corresponder ao formato esperado.
    """

    if not endereco_planilha:
        return None

    resultado = re.search(
        r"docs\.google\.com/spreadsheets/d/([^/]+)",
        endereco_planilha.strip()
    )

    if resultado:
        return resultado.group(1)

    return None



def ler_planilha_google_sheets(id_planilha):
    """
    Lê todas as linhas de uma planilha Google Sheets
    e retorna um DataFrame com os dados
    """

    creds = Credentials.from_service_account_info(
        st.secrets["gcp_service_account"],
        scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]
    )

    service = build("sheets", "v4", credentials=creds)

    sheet = service.spreadsheets()
    result = sheet.values().get(
        spreadsheetId=id_planilha,
        range="A:ZZ"
    ).execute()

    values = result.get("values", [])

    if not values:
        return pd.DataFrame()

    # Primeira linha vira header
    df = pd.DataFrame(values[1:], columns=values[0])
    return df


def carregar_projetos(df_recebidos_sheet, colecao_projetos, id_edital):
    """
    Carrega projetos a partir da planilha de recebimento.
    Retorna lista de códigos que foram adicionados.
    """

    # Busca projetos já existentes desse edital
    existentes = {
        p["codigo_recebimento"]
        for p in colecao_projetos.find(
            {"id_edital": id_edital},
            {"codigo_recebimento": 1}
        )
    }

    adicionados = []

    for _, linha in df_recebidos_sheet.iterrows():

        codigo = linha.get("codigo_recebimento")

        if not codigo:
            continue

        # Se já existe, ignora
        if codigo in existentes:
            continue

        # Insere novo projeto com os dados da organização
        colecao_projetos.insert_one({
            "codigo_recebimento": codigo,
            "id_edital": id_edital,
            "sigla_organizacao": linha.get("Sigla da organização"),
            "nome_organizacao": linha.get("Nome da organização")
        })

        adicionados.append(codigo)

    return adicionados







###########################################################################################################
# INTERFACE PRINCIPAL
###########################################################################################################

st.logo("images/logo_selecao.png", size='large')
tipo_usuario = st.session_state["tipo_usuario"]


st.header('Gerenciar Edital')

###########################################################################################################
# CONTAINER SUPERIOR COM SELECT E BOTÃO NOVO
###########################################################################################################


# Recupera o edital selecionado na navegação.
edital_selecionado = st.session_state.get("edital_selecionado")

if not edital_selecionado:
    st.error("Nenhum edital foi selecionado.")
    st.stop()

# Recupera os dados atualizados do edital no MongoDB.
edital_selecionado = colecao_editais.find_one(
    {"_id": edital_selecionado["_id"]}
)

if not edital_selecionado:
    st.error("O edital selecionado não foi encontrado no banco de dados.")
    st.stop()

# Define os identificadores utilizados nas demais abas.
codigo_edital = edital_selecionado["codigo_edital"]
id_edital = str(edital_selecionado["_id"])





###########################################################################################################
# ABAS PRINCIPAIS
###########################################################################################################

tabs = st.tabs(["Configurar", "Carregar", "Categorias"])


###########################################################################################################
# ABA CONFIGURAR
###########################################################################################################

with tabs[0]:

    if not edital_selecionado:
        st.caption("Nenhum edital disponível para edição.")

    else:

        # Recupera o valor do edital, mantendo compatibilidade com registros antigos
        valor_edital_atual = formatar_valor_brasileiro(
            edital_selecionado.get("valor_edital", 0)
        )

        # Recupera as datas cadastradas no edital
        data_lancamento = datetime.strptime(
            edital_selecionado["data_lancamento"], "%d/%m/%Y"
        ).date()

        data_encerramento = edital_selecionado.get("data_encerramento")

        data_encerramento = (
            datetime.strptime(data_encerramento, "%d/%m/%Y").date()
            if data_encerramento
            else None
        )



        # Recupera o número de propostas esperadas, considerando zero como padrão.
        nro_propostas_esperadas_atual = int(
            edital_selecionado.get("nro_propostas_esperadas") or 0
        )

        nro_propostas_esperadas_atual = (
            int(nro_propostas_esperadas_atual)
            if nro_propostas_esperadas_atual is not None
            else None
        )



        # Recupera o ID da planilha salvo no banco de dados
        id_planilha_atual = edital_selecionado.get(
            "id_planilha_recebimento", ""
        )

        # Reconstrói o endereço completo para exibição no formulário
        endereco_planilha_atual = (
            f"https://docs.google.com/spreadsheets/d/{id_planilha_atual}/edit"
            if id_planilha_atual
            else ""
        )
        
        
        st.write('')
        with st.form("form_editar_edital", clear_on_submit=False, border=False):

            codigo_edital_edit = st.text_input(
                "Código do Edital",
                value=edital_selecionado["codigo_edital"],
                width=400
            )

            nome_edital_edit = st.text_input(
                "Nome do Edital",
                value=edital_selecionado["nome_edital"]
            )

            valor_edital_edit = st.text_input(
                "Valor do edital (R$)",
                value=valor_edital_atual,
                placeholder="Ex.: 1.234.567,89",
                width=250
            )


            col1, col2, col3 = st.columns(3)

            # Data de lançamento do edital
            data_lancamento_edit = col1.date_input(
                "Data de lançamento",
                value=data_lancamento,
                format="DD/MM/YYYY"
            )

            # Data de encerramento do edital
            data_encerramento_edit = col2.date_input(
                "Data de encerramento",
                value=data_encerramento,
                format="DD/MM/YYYY"
            )

            # Número de propostas esperadas
            nro_propostas_esperadas_edit = col3.number_input(
                "Número de propostas esperadas",
                min_value=0,
                step=1,
                value=nro_propostas_esperadas_atual,
            )




            endereco_planilha_edit = st.text_input(
                "Endereço da Planilha de Recebimento",
                value=endereco_planilha_atual
            )

            botao_atualizar = st.form_submit_button(
                "Salvar Alterações",
                type="primary",
                icon=":material/save:"
            )

            if botao_atualizar:

                if (
                    not codigo_edital_edit
                    or not nome_edital_edit
                    or not data_lancamento_edit
                ):
                    st.error("Todos os campos obrigatórios devem ser preenchidos.")

                else:
                    try:
                        # Converte o valor monetário para float
                        valor_edital = converter_valor_brasileiro(
                            valor_edital_edit
                        )

                        # Extrai o ID da planilha a partir do endereço informado
                        id_planilha_recebimento_edit = extrair_id_planilha(
                            endereco_planilha_edit
                        )

                        if not id_planilha_recebimento_edit:
                            st.error(
                                "Informe um endereço válido de uma planilha Google Sheets."
                            )

                        else:
                            # Atualiza somente os campos do formulário
                            colecao_editais.update_one(
                                {"_id": edital_selecionado["_id"]},
                                {
                                    "$set": {
                                        "codigo_edital": codigo_edital_edit,
                                        "nome_edital": nome_edital_edit,
                                        "data_lancamento": (
                                            data_lancamento_edit.strftime("%d/%m/%Y")
                                            if data_lancamento_edit
                                            else None
                                        ),
                                        "data_encerramento": (
                                            data_encerramento_edit.strftime("%d/%m/%Y")
                                            if data_encerramento_edit
                                            else None
                                        ),
                                        "id_planilha_recebimento": (
                                            id_planilha_recebimento_edit
                                        ),
                                        "valor_edital": float(valor_edital),
                                        "nro_propostas_esperadas": int(nro_propostas_esperadas_edit),
                                    }
                                }
                            )

                            st.toast(
                                "Edital atualizado com sucesso.",
                                icon=":material/check:"
                            )

                            time.sleep(3)
                            st.rerun()

                    except ValueError as erro:
                        st.error(str(erro))





###########################################################################################################
# ABA CARREGAR
###########################################################################################################
with tabs[1]:

    if not edital_selecionado:
        st.caption("Nenhum edital disponível para carregar os dados.")

    else:
        # Recupera os dados do edital selecionado.
        edital = edital_selecionado
        id_edital = str(edital["_id"])

        if not edital.get("id_planilha_recebimento"):
            st.caption("Este edital não possui ID de planilha configurado.")
        else:
            # Contagem inicial
            total_inicial = db.projetos.count_documents(
                {"id_edital": id_edital}
            )

            # Inicializa estados
            if "total_projetos_exibido" not in st.session_state:
                st.session_state.total_projetos_exibido = total_inicial

            if "carregou_projetos" not in st.session_state:
                st.session_state.carregou_projetos = False

            # Botão
            st.write('')
            label_botao = (
                "Atualizar projetos"
                if total_inicial > 0
                else "Carregar projetos"
            )

            if st.button(
                label_botao,
                icon=":material/download:",
                type="primary"
            ):
                df_recebidos_sheet = ler_planilha_google_sheets(
                    edital["id_planilha_recebimento"]
                )

                if df_recebidos_sheet.empty:
                    st.warning("A planilha não possui dados.")
                else:
                    adicionados = carregar_projetos(
                        df_recebidos_sheet,
                        db.projetos,
                        id_edital
                    )

                    # Atualiza contagem exibida
                    st.session_state.total_projetos_exibido = (
                        total_inicial + len(adicionados)
                    )

                    st.session_state.carregou_projetos = True

                    # Mensagens
                    if not adicionados:
                        st.success(
                            "Nenhum projeto novo foi encontrado na planilha.",
                            icon=":material/check:"
                        )
                    else:
                        st.success(
                            f"{str(len(adicionados))} projetos recebidos e cadastrados no sistema.",
                            icon=":material/check:"
                        )

                        st.write("Projetos adicionados:")
                        for i, codigo in enumerate(adicionados, start=1):
                            st.write(f"{i} - {codigo}")

            # EXIBE CONTAGEM (apenas uma vez)
            st.write(
                f"**{str(st.session_state.total_projetos_exibido)} "
                "projetos cadastrados neste edital.**"
            )




###########################################################################################################
# ABA CATEGORIAS DE PROJETO
###########################################################################################################

with tabs[2]:

    # Recupera as categorias cadastradas no edital selecionado.
    categorias_cadastradas = edital_selecionado.get("categorias", [])

    # Prepara os dados para exibição no editor, preservando os identificadores existentes.
    df_categorias = pd.DataFrame(
        [
            {
                "id_categoria": categoria.get("id_categoria") or uuid.uuid4().hex,
                "Código da categoria": categoria.get("codigo_categoria", ""),
                "Nome da categoria": categoria.get("nome_categoria", "")
            }
            for categoria in categorias_cadastradas
        ],
        columns=[
            "id_categoria",
            "Código da categoria",
            "Nome da categoria"
        ]
    )

    st.write("**Categorias de projeto**")

    df_categorias_editado = st.data_editor(
        df_categorias,
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        key=f"editor_categorias_{edital_selecionado['_id']}",
        column_config={
            "id_categoria": None,
            "Código da categoria": st.column_config.TextColumn(
                "Código da categoria",
                width="small"
            ),
            "Nome da categoria": st.column_config.TextColumn(
                "Nome da categoria",
                width="large"
            )
        }
    )

    st.write("")

    if st.button(
        "Salvar categorias",
        type="primary",
        icon=":material/save:",
        key=f"salvar_categorias_{edital_selecionado['_id']}"
    ):

        # Converte os dados preenchidos para a estrutura do MongoDB.
        novas_categorias = []

        for _, linha in df_categorias_editado.iterrows():

            codigo_categoria = str(linha["Código da categoria"]).strip()
            nome_categoria = str(linha["Nome da categoria"]).strip()

            # Ignora linhas sem código ou nome.
            if not codigo_categoria or not nome_categoria:
                continue

            # Gera um identificador para categorias novas ou sem ID.
            id_categoria = linha.get("id_categoria")

            if pd.isna(id_categoria) or not str(id_categoria).strip() or str(id_categoria) == "None":
                id_categoria = uuid.uuid4().hex

            novas_categorias.append(
                {
                    "id_categoria": str(id_categoria),
                    "codigo_categoria": codigo_categoria,
                    "nome_categoria": nome_categoria
                }
            )

        # Atualiza somente a chave de categorias do edital.
        colecao_editais.update_one(
            {"_id": edital_selecionado["_id"]},
            {"$set": {"categorias": novas_categorias}}
        )

        st.toast(
            "Categorias salvas com sucesso.",
            icon=":material/check:"
        )

        time.sleep(3)
        st.rerun()