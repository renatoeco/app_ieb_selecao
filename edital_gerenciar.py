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
# DIÁLOGOS PARA CADASTRO E EDIÇÃO DE TAGS
###########################################################################################################


@st.dialog("Nova tag")
def dialog_nova_tag(id_edital):

    @st.fragment
    def formulario_nova_tag():

        nome_tag = st.text_input(
            "Nome da tag",
            key="nova_tag_nome"
        )

        descricao_tag = st.text_area(
            "Descrição",
            height=100,
            key="nova_tag_descricao"
        )

        cor_tag = st.color_picker(
            "Cor da tag",
            value="#10A37F",
            key="nova_tag_cor"
        )



        if st.button(
            "Salvar tag",
            type="primary",
            icon=":material/save:"
        ):
            if not nome_tag.strip():
                st.error("Informe o nome da tag.")
            else:
                tag = {
                    "id": uuid.uuid4().hex,
                    "nome": nome_tag.strip(),
                    "descricao": descricao_tag.strip(),
                    "cor": cor_tag
                }

                resultado = colecao_editais.update_one(
                    {"_id": id_edital},
                    {"$push": {"tags": tag}}
                )

                if resultado.matched_count:
                    st.toast(
                        "Tag cadastrada com sucesso.",
                        icon=":material/check:"
                    )
                    time.sleep(3)
                    st.rerun()
                else:
                    st.error("Não foi possível localizar o edital.")

    formulario_nova_tag()



@st.dialog("Editar tag")
def dialog_editar_tag(id_edital, id_tag):

    # Busca o edital atualizado no banco de dados
    edital = colecao_editais.find_one({"_id": id_edital})

    if not edital:
        st.error("Edital não encontrado.")
        return

    tag_atual = next(
        (
            tag for tag in edital.get("tags", [])
            if tag.get("id") == id_tag
        ),
        None
    )

    if not tag_atual:
        st.error("Tag não encontrada.")
        return

    with st.form("form_editar_tag", clear_on_submit=False):

        nome_tag = st.text_input(
            "Nome da tag",
            value=tag_atual.get("nome", "")
        )

        descricao_tag = st.text_area(
            "Descrição",
            value=tag_atual.get("descricao", ""),
            height=100
        )

        cor_tag = st.color_picker(
            "Cor da tag",
            value=tag_atual.get("cor", "#10A37F")
        )

        botao_salvar = st.form_submit_button(
            "Salvar alterações",
            type="primary",
            icon=":material/save:"
        )

        if botao_salvar:

            if not nome_tag.strip():
                st.error("Informe o nome da tag.")

            else:
                # Atualiza somente os campos da tag selecionada
                resultado = colecao_editais.update_one(
                    {
                        "_id": id_edital,
                        "tags.id": id_tag
                    },
                    {
                        "$set": {
                            "tags.$.nome": nome_tag.strip(),
                            "tags.$.descricao": descricao_tag.strip(),
                            "tags.$.cor": cor_tag
                        }
                    }
                )

                if resultado.matched_count:
                    st.success(
                        "Tag atualizada com sucesso.",
                        icon=":material/check:"
                    )
                    time.sleep(3)
                    st.rerun()

                else:
                    st.error("Não foi possível atualizar a tag.")





###########################################################################################################
# DIALOG PARA CADASTRO DE NOVO EDITAL
###########################################################################################################

@st.dialog("Cadastrar Novo Edital")
def dialog_novo_edital():
    with st.form("form_novo_edital_dialog", clear_on_submit=False):

        codigo_edital = st.text_input("Código do Edital")

        nome_edital = st.text_input("Nome do Edital")

        valor_edital_texto = st.text_input(
            "Valor do edital (R$)",
            value="0,00",
            placeholder="Ex.: 1.234.567,89"
        )

        col1, col2 = st.columns(2)

        # Data de lançamento do edital
        data_lancamento = col1.date_input(
            "Data de lançamento",
            value=None,
            format="DD/MM/YYYY",
            key="novo_edital_data_lancamento"
        )

        # Data de encerramento do edital
        data_encerramento = col2.date_input(
            "Data de encerramento",
            value=None,
            format="DD/MM/YYYY",
            key="novo_edital_data_encerramento"
        )

        endereco_planilha = st.text_input("Endereço da Planilha de Recebimento")

        botao_salvar = st.form_submit_button(
            "Salvar Edital",
            type="primary",
            icon=":material/save:"
        )

        if botao_salvar:

            if not codigo_edital or not nome_edital or not data_lancamento:
                st.error("Todos os campos obrigatórios devem ser preenchidos.")

            else:
                try:
                    # Converte o valor monetário para float
                    valor_edital = converter_valor_brasileiro(
                        valor_edital_texto
                    )

                    # Extrai o ID da planilha a partir do endereço informado
                    id_planilha_recebimento = extrair_id_planilha(
                        endereco_planilha
                    )

                    if not id_planilha_recebimento:
                        st.error(
                            "Informe um endereço válido de uma planilha Google Sheets."
                        )

                    else:
                        documento = {
                            "codigo_edital": codigo_edital,
                            "nome_edital": nome_edital,
                            "data_lancamento": data_lancamento.strftime("%d/%m/%Y"),
                            "data_encerramento": (
                                data_encerramento.strftime("%d/%m/%Y")
                                if data_encerramento
                                else None
                            ),
                            "id_planilha_recebimento": id_planilha_recebimento,
                            "valor_edital": float(valor_edital)
                        }

                        colecao_editais.insert_one(documento)

                        st.success(
                            "Edital salvo com sucesso.",
                            icon=":material/check:"
                        )

                        time.sleep(3)
                        st.rerun()

                except ValueError as erro:
                    st.error(str(erro))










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

# Botão para abrir o dialog de novo edital.
abrir_dialog = st.button(
    "Novo Edital",
    type="secondary",
    icon=":material/add:",
    width=200
)






# Abre o dialog ao clicar no botão
if abrir_dialog:
    dialog_novo_edital()

###########################################################################################################
# ABAS PRINCIPAIS
###########################################################################################################

tabs = st.tabs(["Editar", "Carregar", "Tags"])


###########################################################################################################
# ABA EDITAR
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

        with st.form("form_editar_edital", clear_on_submit=False):

            codigo_edital_edit = st.text_input(
                "Código do Edital",
                value=edital_selecionado["codigo_edital"],
                # disabled=True
            )

            nome_edital_edit = st.text_input(
                "Nome do Edital",
                value=edital_selecionado["nome_edital"]
            )

            valor_edital_edit = st.text_input(
                "Valor do edital (R$)",
                value=valor_edital_atual,
                placeholder="Ex.: 1.234.567,89"
            )


            col1, col2 = st.columns(2)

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
                                        "valor_edital": float(valor_edital)
                                    }
                                }
                            )

                            st.success(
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

            st.caption("Clique no botão acima para buscar novos projetos na planilha de recebimento.")






###########################################################################################################
# ABA TAGS
###########################################################################################################

# Controla a confirmação de exclusão de uma tag
if "tag_excluir_pendente" not in st.session_state:
    st.session_state.tag_excluir_pendente = None

with tabs[2]:

    if not edital_selecionado:
        st.caption("Nenhum edital disponível para gerenciar suas tags.")

    else:
        st.write("")

        # Recupera o identificador do edital selecionado.
        id_edital_tags = edital_selecionado["_id"]


        # Cabeçalho da aba
        with st.container(horizontal=True, horizontal_alignment="distribute"):

            st.write("**Tags do edital**")

            if st.button(
                "Nova tag",
                type="primary",
                icon=":material/add:",
                width=160
            ):
                dialog_nova_tag(id_edital_tags)

        # Busca novamente as tags para refletir os dados atuais
        edital_tags_atualizado = colecao_editais.find_one(
            {"_id": id_edital_tags},
            {"tags": 1}
        )

        tags = (
            edital_tags_atualizado.get("tags", [])
            if edital_tags_atualizado
            else []
        )

        if not tags:
            st.caption("Nenhuma tag cadastrada para este edital.")

        else:

            st.write('')
            st.write('')


            # Lista as tags cadastradas
            for tag in tags:

                col_nome, col_descricao, col_botoes = st.columns(
                    [2, 5, 2],
                    vertical_alignment="center"
                )

                with col_nome:
                    # Renderiza a tag com a cor personalizada
                    cor = tag.get("cor", "#808080")

                    st.markdown(
                        f"""
                        <span style="
                            display: inline-block;
                            background-color: {cor};
                            color: #FFFFFF;
                            padding: 4px 10px;
                            border-radius: 999px;
                            font-size: 0.875rem;
                            font-weight: 500;
                        ">
                            {tag.get("nome", "")}
                        </span>
                        """,
                        unsafe_allow_html=True
                    )

                with col_descricao:
                    st.write(tag.get("descricao", "") or "*Sem descrição*")



                with col_botoes:

                    with st.container(horizontal=True, horizontal_alignment="right"):

                        if st.button(
                            "",
                            key=f"editar_tag_{tag['id']}",
                            icon=":material/edit:",
                        ):
                            dialog_editar_tag(
                                id_edital_tags,
                                tag["id"]
                            )

                        if st.button(
                            "",
                            key=f"excluir_tag_{tag['id']}",
                            icon=":material/delete:",
                            type="secondary",
                        ):
                            st.session_state.tag_excluir_pendente = tag["id"]

                # Exibe a confirmação somente para a tag selecionada
                if st.session_state.tag_excluir_pendente == tag["id"]:

                    with st.container(border=True):

                        st.warning(
                            "Deseja mesmo excluir a tag? "
                            "Ela será removida de todos os projetos."
                        )

                        # Botões
                        with st.container(horizontal=True):
                            if st.button(
                                "Confirmar exclusão",
                                key=f"confirmar_exclusao_tag_{tag['id']}",
                                # type="primary",
                                icon=":material/delete:",
                            ):
                                resultado = colecao_editais.update_one(
                                    {"_id": id_edital_tags},
                                    {
                                        "$pull": {
                                            "tags": {"id": tag["id"]}
                                        }
                                    }
                                )

                                if resultado.matched_count:
                                    st.session_state.tag_excluir_pendente = None

                                    st.success(
                                        "Tag excluída com sucesso.",
                                        icon=":material/check:"
                                    )
                                    time.sleep(3)
                                    st.rerun()
                                else:
                                    st.error(
                                        "Não foi possível excluir a tag."
                                    )

                            if st.button(
                                "Cancelar",
                                key=f"cancelar_exclusao_tag_{tag['id']}",
                                type="secondary",
                                icon=":material/close:",
                            ):
                                st.session_state.tag_excluir_pendente = None
                                st.rerun()

                st.divider()