import streamlit as st
import pandas as pd
import re
import time
from bson import ObjectId

from funcoes_auxiliares import (
    conectar_mongo_ieb_selecao,
    container_cinza,
    configurar_containers_cinza,
    renderizar_tag_css,
    enviar_email_gmail,
    sincronizar_conversas_gmail,
    ler_planilha_google_sheets
)

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build


configurar_containers_cinza()


###########################################################################################################
# NAVEGAÇÃO
###########################################################################################################

st.logo("images/logo_selecao.png", size='large')

tipo_usuario = st.session_state["tipo_usuario"]





###########################################################################################################
# CONEXÃO COM O BANCO DE DADOS
###########################################################################################################

db = conectar_mongo_ieb_selecao()
col_pessoas = db["pessoas"]
col_projetos = db["projetos"]
col_editais = db["editais"]



###########################################################################################################
# FUNÇÕES AUXILIARES
###########################################################################################################



@st.dialog("Enviar mensagem", width="medium")
def dialog_enviar_mensagem_projetos(projetos, id_edital):
    """
    Envia mensagens individuais para os projetos selecionados
    e registra cada conversa no respectivo documento do MongoDB.
    """


    chave_resultado = "_resultado_envio_mensagem_lote"

    # Exibe o resultado caso o envio já tenha sido concluído.
    resultado_anterior = st.session_state.get(chave_resultado)

    if resultado_anterior is not None:

        st.write("**Resultado do envio**")

        st.write(
            f"{resultado_anterior['enviados']} mensagens enviadas e "
            f"{resultado_anterior['falhas']} falhas."
        )

        for erro in resultado_anterior["detalhes"]:
            st.warning(erro)

        return

    # Prepara a identificação dos projetos selecionados.
    identificacao_projetos = [
        (
            f"{projeto.get('codigo_recebimento', 'Sem código')} - "
            f"{projeto.get('Sigla da organização', 'Sem sigla')}"
        )
        for projeto in projetos
    ]

    st.write("**Enviar mensagem para os projetos:**")

    st.write(", ".join(identificacao_projetos))


    # Formulário de composição da mensagem.
    with st.form("form_enviar_mensagem_projetos", border=False):

        assunto = st.text_input(
            "Assunto",
            placeholder="Informe o assunto do e-mail"
        )

        texto_mensagem = st.text_area(
            "Mensagem",
            height=200,
            placeholder="Digite a mensagem..."
        )

        enviar = st.form_submit_button(
            "Enviar mensagem",
            type="primary",
            icon=":material/mail:"
        )

    if enviar:

        # Valida os campos obrigatórios.
        if not assunto.strip():

            st.error("Informe o assunto da mensagem.")

        elif not texto_mensagem.strip():

            st.error("Escreva o conteúdo da mensagem.")

        else:

            autor_id = st.session_state.get("id_usuario")

            if autor_id is None:

                st.error("Não foi possível identificar o usuário logado.")

            else:

                quantidade_total = len(projetos)
                quantidade_enviados = 0
                detalhes_falhas = []

                # Executa o envio individual para cada projeto.
                with st.spinner("Enviando mensagens aos projetos..."):

                    barra_progresso = st.progress(
                        0,
                        text="Preparando o envio..."
                    )


                    for indice, projeto in enumerate(projetos, start=1):

                        codigo = str(
                            projeto.get("codigo_recebimento", "")
                        ).strip()

                        identificacao = (
                            f"{codigo} - "
                            f"{projeto.get('Sigla da organização', '')}"
                        )

                        try:

                            # Recupera o documento do projeto no MongoDB.
                            documento = col_projetos.find_one(
                                {
                                    "id_edital": str(id_edital),
                                    "codigo_recebimento": codigo
                                },
                                {
                                    "_id": 1
                                }
                            )

                            if not documento:

                                detalhes_falhas.append(
                                    f"{identificacao}: projeto não encontrado no MongoDB."
                                )

                            else:

                                # Recupera o endereço de e-mail diretamente da planilha.
                                destinatario = str(
                                    projeto.get("E-mail da organização", "") or ""
                                ).strip()

                                # Valida o endereço de e-mail.
                                if not re.fullmatch(
                                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                                    destinatario
                                ):

                                    detalhes_falhas.append(
                                        f"{identificacao}: endereço de e-mail ausente ou inválido."
                                    )

                                else:

                                    # Envia e registra a mensagem no projeto.
                                    resultado = enviar_email_gmail(
                                        projeto_id=documento["_id"],
                                        destinatarios=[destinatario],
                                        assunto=assunto.strip(),
                                        mensagem=texto_mensagem,
                                        autor_id=autor_id
                                    )

                                    # Diferencia o envio do registro no MongoDB.
                                    if resultado.get("enviado") and resultado.get("registrado"):

                                        quantidade_enviados += 1

                                    elif resultado.get("enviado"):

                                        quantidade_enviados += 1

                                        detalhes_falhas.append(
                                            f"{identificacao}: e-mail enviado, mas não foi possível "
                                            f"registrar a conversa. {resultado.get('erro', '')}"
                                        )

                                    else:

                                        detalhes_falhas.append(
                                            f"{identificacao}: "
                                            f"{resultado.get('erro', 'Falha no envio.')}"
                                        )

                        except Exception as erro:

                            detalhes_falhas.append(
                                f"{identificacao}: {str(erro)}"
                            )

                        # Atualiza o progresso após cada projeto processado.
                        barra_progresso.progress(
                            indice / quantidade_total,
                            text=(
                                f"Enviando mensagem {indice} de "
                                f"{quantidade_total}..."
                            )
                        )

                # Registra o resultado para impedir um segundo envio acidental.
                st.session_state[chave_resultado] = {
                    "enviados": quantidade_enviados,
                    "falhas": len(detalhes_falhas),
                    "detalhes": detalhes_falhas
                }

                # Exibe a confirmação do envio.
                if quantidade_enviados > 0:

                    texto_confirmacao = (
                        "Mensagem enviada com sucesso para 1 projeto."
                        if quantidade_enviados == 1
                        else (
                            f"Mensagens enviadas com sucesso para "
                            f"{quantidade_enviados} projetos."
                        )
                    )

                    st.toast(
                        texto_confirmacao,
                        icon=":material/check_circle:"
                    )

                # Informa a ocorrência de falhas.
                if detalhes_falhas:

                    st.warning(
                        f"{len(detalhes_falhas)} projeto(s) apresentaram falhas."
                    )

                    for erro in detalhes_falhas:
                        st.write(f"- {erro}")

                # Aguarda antes de atualizar a página.
                time.sleep(3)

                st.rerun()




def salvar_ordenacao_projetos(chave_widget, chave_valor):
    """
    Mantém a ordenação selecionada em uma chave persistente.
    """
    st.session_state[chave_valor] = st.session_state.get(chave_widget)





def salvar_valor_filtro(chave_widget, chave_valor):
    """
    Mantém os valores dos filtros em chaves independentes dos widgets.
    """
    st.session_state[chave_valor] = st.session_state.get(chave_widget, [])




def renderizar_projeto(projeto, indice):
    """Renderiza o container individual de uma proposta recebida."""

    codigo = str(
        projeto.get("codigo_recebimento") or indice
    ).strip()

    chave_checkbox = f"selecionar_projeto_{codigo}"

    # Organiza o checkbox e o container do projeto na mesma linha.
    with st.container(horizontal=True, vertical_alignment="center"):

        # Exibe o checkbox somente no modo de seleção.
        if st.session_state.get("_modo_selecao_projetos") == "Selecionar":
            st.checkbox(
                "",
                key=chave_checkbox,
                label_visibility="collapsed"
            )

        with container_cinza():

            # Identificação do projeto.
            codigo_recebimento = projeto.get("codigo_recebimento", "Sem código")
            sigla = projeto.get("Sigla da organização", "Sem sigla")
            nome_org = projeto.get("Nome da organização", "Organização sem nome")



            st.markdown(
                f'<span style="color: #2F5AA1; font-weight: bold;">{codigo_recebimento}</span> - '
                f'**{sigla}** - {nome_org}',
                unsafe_allow_html=True
            )

            st.write(f"Projeto {projeto.get('Nome do projeto', 'Sem código')}")

            # Recupera estágio, tags e mensagens do projeto.
            documento_projeto = col_projetos.find_one(
                {
                    "id_edital": str(edital["_id"]),
                    "codigo_recebimento": codigo_recebimento
                },
                {
                    "_id": 0,
                    "id_estagio": 1,
                    "tags": 1,
                    "conversas.mensagens": 1,
                    "categorias": 1
                }
            ) or {}




            with st.container(horizontal=True, horizontal_alignment="distribute"):

                # Exibe o estágio e as tags do projeto.
                with st.container(horizontal=True, horizontal_alignment="left"):

                    # Recupera o nome do estágio a partir do ID armazenado no projeto.
                    id_estagio_projeto = documento_projeto.get("id_estagio")

                    # Identifica os estágios virtuais e cadastrados.
                    if id_estagio_projeto == "banco":
                        nome_estagio = "Banco"

                    elif id_estagio_projeto == "aprovado":
                        nome_estagio = "Aprovado"

                    else:
                        nome_estagio = next(
                            (
                                item.get("nome_estagio", "").strip()
                                for item in estagios_filtro
                                if str(item.get("id")) == str(id_estagio_projeto)
                            ),
                            ""
                        )

                    if nome_estagio:
                        st.markdown(nome_estagio.upper())

                    # Recupera os IDs das tags associadas ao projeto.
                    ids_tags_projeto = {
                        str(tag_id).strip()
                        for tag_id in (documento_projeto.get("tags") or [])
                        if tag_id is not None
                    }

                    # Renderiza as tags cadastradas no edital.
                    for tag in edital.get("tags", []):

                        tag_id = str(tag.get("id", "")).strip()

                        if tag_id in ids_tags_projeto:
                            renderizar_tag_css(tag)




                # Exibe os códigos das categorias em um container centralizado.
                with st.container(horizontal=True, horizontal_alignment="center"):

                    # Recupera os IDs das categorias associadas ao projeto.
                    ids_categorias_projeto = {
                        str(categoria_id).strip()
                        for categoria_id in (documento_projeto.get("categorias") or [])
                        if categoria_id is not None
                    }

                    # Recupera os códigos das categorias cadastradas no edital.
                    codigos_categorias = [
                        categoria.get("codigo_categoria", "").strip()
                        for categoria in edital.get("categorias", [])
                        if str(categoria.get("id_categoria", "")).strip() in ids_categorias_projeto
                        and categoria.get("codigo_categoria", "").strip()
                    ]

                    # Exibe os códigos separados por barra vertical.
                    if codigos_categorias:
                        st.caption(" | ".join(codigos_categorias))

                # Botão de Ver Projeto.
                with st.container(horizontal=True, horizontal_alignment="right"):

                    # Identifica mensagens externas ainda não lidas.
                    existe_nova_mensagem = any(
                        mensagem.get("autor_id") is None
                        and mensagem.get("lida", False) is False
                        for conversa in documento_projeto.get("conversas", [])
                        for mensagem in conversa.get("mensagens", [])
                    )

                    # Exibe o aviso quando houver mensagens externas não lidas.
                    if existe_nova_mensagem:
                        st.markdown(":material/mark_email_unread: Nova mensagem")

                    # Botão para abrir a página de detalhes do projeto.
                    if st.button(
                        "Ver projeto",
                        key=f"ver_projeto_{codigo}",
                        icon=":material/visibility:",
                        type="primary"
                    ):
                        # Recupera o identificador do documento no MongoDB.
                        documento_mongo = col_projetos.find_one(
                            {
                                "id_edital": str(edital["_id"]),
                                "codigo_recebimento": codigo_recebimento
                            },
                            {"_id": 1}
                        )

                        if documento_mongo:
                            projeto["_id"] = documento_mongo["_id"]
                        else:
                            st.error("Projeto não encontrado no MongoDB. Atualize a base de projetos. Acesse o menu 'Gerenciar', aba 'Carregar' e clique em 'Atualizar projetos'.")

                            st.stop()

                        st.session_state["projeto_atual"] = projeto
                        st.session_state["pagina_atual"] = "ver_projeto"
                        st.rerun()




# @st.cache_data()
# def ler_planilha_google_sheets(id_planilha):
#     """Lê os dados de uma planilha Google Sheets e retorna um DataFrame."""

#     # Configura as credenciais de acesso à API do Google Sheets.
#     scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]

#     credenciais = Credentials.from_service_account_info(
#         st.secrets["gcp_service_account"],
#         scopes=scopes
#     )

#     # Estabelece a conexão com a API.
#     service = build("sheets", "v4", credentials=credenciais)

#     # Recupera os dados da planilha.
#     resultado = service.spreadsheets().values().get(
#         spreadsheetId=id_planilha,
#         range="A:ZZ"
#     ).execute()

#     valores = resultado.get("values", [])

#     if not valores:
#         return pd.DataFrame()

#     # Utiliza a primeira linha como cabeçalho.
#     df = pd.DataFrame(
#         valores[1:],
#         columns=valores[0]
#     )

#     return df







###########################################################################################################
# INTERFACE
###########################################################################################################


###########################################################################################################
# IDENTIFICAÇÃO DO EDITAL SELECIONADO
###########################################################################################################

edital = st.session_state.get("edital_selecionado")


# Recupera as definições de estágios e tags diretamente do MongoDB.
documento_edital = col_editais.find_one(
    {"codigo_edital": edital.get("codigo_edital")},
    {
        "_id": 1,
        "estagios": 1,
        "tags": 1
    }
) if edital else {}

if documento_edital and edital:
    edital["_id"] = documento_edital["_id"]

estagios_filtro = (
    documento_edital.get("estagios", [])
    if documento_edital else []
)

tags_filtro = (
    documento_edital.get("tags", [])
    if documento_edital else []
)

# Organiza os estágios conforme a ordem cadastrada no edital.
estagios_filtro = sorted(
    estagios_filtro,
    key=lambda item: item.get("ordem_estagio", 999999)
)

# Prepara as opções de tags utilizando seus IDs como valores.
tags_filtro = [
    tag for tag in tags_filtro
    if str(tag.get("id", "")).strip()
]

nomes_tags_filtro = {
    str(tag["id"]).strip(): tag.get("nome", "")
    for tag in tags_filtro
}




if not edital:
    st.warning("Nenhum edital foi selecionado.")

else:
    st.subheader(
        f"{edital.get('codigo_edital', 'Não informado')} - "
        f"{edital.get('nome_edital', 'Edital sem nome')}"
    )

    st.write('')


    # Inicializa o estado do toggle.
    if "_toggle_minhas_avaliacoes" not in st.session_state:
        st.session_state["_toggle_minhas_avaliacoes"] = False

    # Define o modo de visualização conforme o tipo de usuário.
    if tipo_usuario in ["admin", "equipe"]:
        if st.session_state["_toggle_minhas_avaliacoes"]:
            modo_projetos = "minhas_avaliacoes"
        else:
            modo_projetos = "todos_projetos"

    elif tipo_usuario == "avaliador":
        modo_projetos = "minhas_avaliacoes"

    else:
        modo_projetos = "sem_acesso"

    st.session_state["modo_projetos"] = modo_projetos






    ###########################################################################################################
    # CARREGAMENTO DAS PROPOSTAS RECEBIDAS
    ###########################################################################################################


    id_planilha = edital.get("id_planilha_recebimento")

    if not id_planilha:
        st.warning("Este edital não possui uma planilha de recebimento cadastrada.")

    else:
        try:
            df_propostas = ler_planilha_google_sheets(id_planilha)


            # Recupera estágio e tags dos projetos cadastrados no edital.
            documentos_projetos = list(
                col_projetos.find(
                    {"id_edital": str(edital["_id"])},
                    {
                        "_id": 0,
                        "codigo_recebimento": 1,
                        "id_estagio": 1,
                        "tags": 1,
                    }
                )
            )

            # Organiza os metadados por código de recebimento.
            metadados_por_codigo = {
                str(documento.get("codigo_recebimento", "")).strip(): {
                    "id_estagio": documento.get("id_estagio"),
                    "tags": [
                        str(tag_id).strip()
                        for tag_id in (documento.get("tags") or [])
                        if tag_id is not None
                    ]
                }
                for documento in documentos_projetos
            }


            # Identifica o nome do estágio, incluindo os estágios virtuais.
            def obter_nome_estagio_filtro(codigo):

                id_estagio = str(
                    metadados_por_codigo.get(codigo, {}).get("id_estagio", "")
                ).strip()

                if id_estagio == "banco":
                    return "Banco"

                if id_estagio == "aprovado":
                    return "Aprovado"

                return next(
                    (
                        item.get("nome_estagio")
                        for item in estagios_filtro
                        if str(item.get("id")) == id_estagio
                    ),
                    None
                )


            df_propostas["_estagio_filtro"] = (
                df_propostas["codigo_recebimento"]
                .astype(str)
                .str.strip()
                .map(obter_nome_estagio_filtro)
            )


            # # Acrescenta os campos utilizados exclusivamente pelos filtros.
            # df_propostas["_estagio_filtro"] = (
            #     df_propostas["codigo_recebimento"]
            #     .astype(str)
            #     .str.strip()
            #     .map(
            #         lambda codigo: next(
            #             (
            #                 item.get("nome_estagio")
            #                 for item in estagios_filtro
            #                 if str(item.get("id")) == str(
            #                     metadados_por_codigo.get(codigo, {}).get("id_estagio")
            #                 )
            #             ),
            #             None
            #         )
            #     )
            # )

            df_propostas["_tags_filtro"] = (
                df_propostas["codigo_recebimento"]
                .astype(str)
                .str.strip()
                .map(
                    lambda codigo: metadados_por_codigo.get(codigo, {}).get("tags", [])
                )
            )

            if df_propostas.empty:
                st.info("Nenhuma proposta encontrada na planilha.")

            else:



                ###########################################################################################################
                # FILTRAGEM DE PROJETOS CONFORME O MODO DE VISUALIZAÇÃO
                ###########################################################################################################

                # Todos os projetos do edital.
                if modo_projetos == "todos_projetos":

                    df_projetos = df_propostas.copy()

                # Somente projetos atribuídos ao usuário conectado.
                elif modo_projetos == "minhas_avaliacoes":

                    # Recupera o documento da pessoa conectada.
                    pessoa = col_pessoas.find_one(
                        {"_id": st.session_state.get("id_usuario")},
                        {"editais": 1}
                    )

                    ids_projetos = set()

                    if pessoa:

                        # Localiza o edital selecionado no documento da pessoa.
                        edital_pessoa = next(
                            (
                                item for item in pessoa.get("editais", [])
                                if item.get("id_edital") == str(edital["_id"])
                            ),
                            None
                        )

                        if edital_pessoa:

                            # Recupera os projetos atribuídos ao usuário no estágio atual de cada projeto.
                            for estagio in edital_pessoa.get("estagios", []):

                                id_estagio_atribuicao = str(
                                    estagio.get("id_estagio", "")
                                ).strip()

                                for projeto_id in estagio.get("projetos", []):

                                    if projeto_id is None:
                                        continue

                                    try:
                                        documento_projeto = col_projetos.find_one(
                                            {
                                                "_id": ObjectId(str(projeto_id)),
                                                "id_edital": edital_pessoa.get("id_edital"),
                                                "id_estagio": id_estagio_atribuicao
                                            },
                                            {
                                                "_id": 1
                                            }
                                        )

                                        if documento_projeto:
                                            ids_projetos.add(str(documento_projeto["_id"]))

                                    except Exception:
                                        continue

                    # Recupera os códigos de recebimento correspondentes aos IDs atribuídos.
                    codigos_projetos = {
                        str(documento.get("codigo_recebimento", "")).strip()
                        for documento in col_projetos.find(
                            {"id_edital": str(edital["_id"])},
                            {
                                "_id": 1,
                                "codigo_recebimento": 1
                            }
                        )
                        if str(documento["_id"]) in ids_projetos
                        and documento.get("codigo_recebimento") is not None
                    }

                    # Filtra a planilha pelos códigos atribuídos à pessoa.
                    if "codigo_recebimento" in df_propostas.columns:

                        df_projetos = df_propostas[
                            df_propostas["codigo_recebimento"]
                            .astype(str)
                            .str.strip()
                            .isin(codigos_projetos)
                        ].copy()

                    else:
                        df_projetos = pd.DataFrame()

                # Outros tipos de usuário não possuem acesso à listagem.
                else:
                    df_projetos = pd.DataFrame()



                # Exibe a quantidade total de propostas e o toggle de minhas avaliações.
                with st.container(horizontal=True, horizontal_alignment="distribute"):

                    st.markdown(
                        f"##### {len(df_propostas)} propostas recebidas"
                    )

                    # Apenas administradores e equipe podem alternar a visualização.
                    if tipo_usuario in ["admin", "equipe"]:
                        st.toggle(
                            "Minhas avaliações",
                            key="_toggle_minhas_avaliacoes"
                        )

                st.write("")






                # Exibe os filtros, seleção e ordenação para administradores e equipe.
                if tipo_usuario in ["admin", "equipe"]:

                    # Identifica o edital para manter filtros independentes.
                    codigo_edital_filtro = str(edital.get("codigo_edital", "")).strip()

                    chave_filtro_estagios = f"_filtro_estagios_valores_{codigo_edital_filtro}"
                    chave_filtro_tags = f"_filtro_tags_valores_{codigo_edital_filtro}"

                    chave_widget_estagios = f"_filtro_estagios_widget_{codigo_edital_filtro}"
                    chave_widget_tags = f"_filtro_tags_widget_{codigo_edital_filtro}"

                    # Recupera valores anteriores da implementação dos filtros, quando existentes.
                    if chave_filtro_estagios not in st.session_state:
                        st.session_state[chave_filtro_estagios] = st.session_state.get(
                            f"_filtro_estagios_{codigo_edital_filtro}", []
                        )

                    if chave_filtro_tags not in st.session_state:
                        st.session_state[chave_filtro_tags] = st.session_state.get(
                            f"_filtro_tags_{codigo_edital_filtro}", []
                        )





                    # Controla a exibição dos filtros, seleção e ordenação.
                    modo_interface = st.segmented_control(
                        "Modo de visualização",
                        options=["Filtros", "Selecionar", "Ordenar"],
                        # default=False,
                        key="_modo_selecao_projetos",
                        label_visibility="collapsed"
                    )

                    # Prepara as opções de estágios, incluindo os estágios virtuais.
                    nomes_estagios_filtro = [
                        estagio.get("nome_estagio", "").strip()
                        for estagio in estagios_filtro
                        if estagio.get("nome_estagio", "").strip()
                    ]

                    for nome_virtual in ["Banco", "Aprovado"]:
                        if nome_virtual not in nomes_estagios_filtro:
                            nomes_estagios_filtro.append(nome_virtual)

                    # Inicializa a ordenação persistente.
                    chave_ordenacao = "_ordenacao_projetos"
                    chave_widget_ordenacao = "_ordenacao_projetos_widget"

                    if chave_ordenacao not in st.session_state:
                        st.session_state[chave_ordenacao] = "Código de recebimento"

                    # Exibe os campos somente no modo Filtros.
                    if modo_interface == "Filtros":

                        # Restaura os valores persistentes nos widgets.
                        if chave_widget_estagios not in st.session_state:
                            st.session_state[chave_widget_estagios] = (
                                st.session_state[chave_filtro_estagios]
                            )

                        if chave_widget_tags not in st.session_state:
                            st.session_state[chave_widget_tags] = (
                                st.session_state[chave_filtro_tags]
                            )

                        col_filtro_estagio, col_filtro_tags = st.columns(2)

                        with col_filtro_estagio:
                            st.multiselect(
                                "Filtrar por estágio",
                                options=nomes_estagios_filtro,
                                key=chave_widget_estagios,
                                placeholder="Todos os estágios",
                                on_change=salvar_valor_filtro,
                                args=(
                                    chave_widget_estagios,
                                    chave_filtro_estagios
                                )
                            )

                        with col_filtro_tags:
                            st.multiselect(
                                "Filtrar por tags",
                                options=list(nomes_tags_filtro.keys()),
                                format_func=lambda tag_id: nomes_tags_filtro.get(tag_id, tag_id),
                                key=chave_widget_tags,
                                placeholder="Todas as tags",
                                on_change=salvar_valor_filtro,
                                args=(
                                    chave_widget_tags,
                                    chave_filtro_tags
                                )
                            )

                    # Exibe as opções de ordenação.
                    elif modo_interface == "Ordenar":

                        if chave_widget_ordenacao not in st.session_state:
                            st.session_state[chave_widget_ordenacao] = (
                                st.session_state[chave_ordenacao]
                            )

                        st.radio(
                            "Ordenar por",
                            options=[
                                "Código de recebimento",
                                "Sigla da organização",
                                "Nome da organização"
                            ],
                            horizontal=True,
                            key=chave_widget_ordenacao,
                            label_visibility="collapsed",
                            on_change=salvar_ordenacao_projetos,
                            args=(
                                chave_widget_ordenacao,
                                chave_ordenacao
                            )
                        )

                    # Recupera os valores persistentes dos filtros.
                    estagios_selecionados = st.session_state.get(
                        chave_filtro_estagios, []
                    )

                    tags_selecionadas = st.session_state.get(
                        chave_filtro_tags, []
                    )

                    # Aplica o filtro por estágio.
                    if estagios_selecionados:
                        df_projetos = df_projetos[
                            df_projetos["_estagio_filtro"].isin(estagios_selecionados)
                        ].copy()

                    # Aplica o filtro por tags.
                    if tags_selecionadas:
                        tags_selecionadas_set = set(tags_selecionadas)

                        df_projetos = df_projetos[
                            df_projetos["_tags_filtro"].apply(
                                lambda tags: bool(
                                    set(tags or []) & tags_selecionadas_set
                                )
                            )
                        ].copy()

                    # Exibe a quantidade de projetos quando houver filtros ativos.
                    if estagios_selecionados or tags_selecionadas:

                        quantidade_filtrada = len(df_projetos)

                        texto_filtrado = (
                            "1 projeto filtrado"
                            if quantidade_filtrada == 1
                            else f"{quantidade_filtrada} projetos filtrados"
                        )

                        st.write(texto_filtrado)





                ###########################################################################################################
                # LISTAGEM DE PROJETOS
                ###########################################################################################################

                if df_projetos.empty:

                    if modo_projetos == "minhas_avaliacoes":
                        st.info("Nenhum projeto está atribuído a este usuário neste edital.")
                    else:
                        st.warning("Nenhum projeto encontrado.")

                else:

                    # Recupera a ordenação selecionada.
                    ordenacao_selecionada = st.session_state.get(
                        "_ordenacao_projetos",
                        "Código de recebimento"
                    )

                    # Relaciona as opções de ordenação aos campos do DataFrame.
                    campos_ordenacao = {
                        "Código de recebimento": "codigo_recebimento",
                        "Sigla da organização": "Sigla da organização",
                        "Nome da organização": "Nome da organização"
                    }

                    campo_ordenacao = campos_ordenacao.get(ordenacao_selecionada)

                    # Aplica a ordenação crescente à lista já filtrada.
                    if campo_ordenacao in df_projetos.columns:
                        df_projetos = df_projetos.sort_values(
                            by=campo_ordenacao,
                            ascending=True,
                            key=lambda coluna: coluna.astype(str).str.strip().str.casefold(),
                            na_position="last"
                        ).copy()

                    else:
                        st.warning(
                            f"Não foi possível ordenar por "
                            f"{ordenacao_selecionada}: campo não encontrado."
                        )

                    # Converte os registros do DataFrame em uma lista de dicionários.
                    propostas = df_projetos.to_dict(orient="records")


                    # Sincroniza as conversas dos projetos antes da exibição dos cards.
                    codigos_projetos = [
                        str(projeto.get("codigo_recebimento", "")).strip()
                        for projeto in propostas
                        if projeto.get("codigo_recebimento")
                    ]

                    documentos_gmail = list(
                        col_projetos.find(
                            {
                                "id_edital": str(edital["_id"]),
                                "codigo_recebimento": {
                                    "$in": codigos_projetos
                                }
                            },
                            {
                                "_id": 1,
                                "codigo_recebimento": 1,
                                "id_estagio": 1
                            }
                        )
                    )

                    for documento in documentos_gmail:

                        projeto_id = documento["_id"]

                        # Evita repetir a sincronização durante a sessão.
                        chave_sincronizacao = (
                            f"gmail_sincronizado_listagem_{projeto_id}"
                        )

                        if not st.session_state.get(chave_sincronizacao, False):

                            with st.spinner(
                                f"Sincronizando mensagens..."
                            ):

                                resultado_sync = sincronizar_conversas_gmail(
                                    projeto_id
                                )

                            st.session_state[chave_sincronizacao] = True

                            if not resultado_sync.get("sucesso"):

                                for erro in resultado_sync.get("erros", []):
                                    st.warning(erro)


                    # #########################################################################################################
                    # LINHA DE BOTÕES DE AÇÃO
                    # #########################################################################################################

                    if tipo_usuario in ["admin", "equipe"]:




                        # Exibe a confirmação de operações realizadas.
                        mensagem_acao = st.session_state.pop("_mensagem_acao_projetos", None)

                        if mensagem_acao:
                            st.toast(mensagem_acao, icon=":material/check_circle:", duration="long")



                        # Exibe as ações de seleção quando o modo estiver ativado.
                        if st.session_state.get("_modo_selecao_projetos") == "Selecionar":

                            with st.container(horizontal=True, horizontal_alignment="left"):

                                # Seleciona todos os projetos da listagem atual.
                                if st.button(
                                    "Selecionar todos",
                                    type="tertiary",
                                    key="selecionar_todos_projetos"
                                ):

                                    for indice, projeto in enumerate(propostas):

                                        codigo = str(
                                            projeto.get("codigo_recebimento") or indice
                                        ).strip()

                                        st.session_state[f"selecionar_projeto_{codigo}"] = True

                                # Limpa a seleção de todos os projetos da listagem atual.
                                if st.button(
                                    "Limpar seleção",
                                    type="tertiary",
                                    key="limpar_selecao_projetos"
                                ):

                                    for indice, projeto in enumerate(propostas):

                                        codigo = str(
                                            projeto.get("codigo_recebimento") or indice
                                        ).strip()

                                        st.session_state[f"selecionar_projeto_{codigo}"] = False


                            # Recupera os projetos selecionados.
                            projetos_selecionados = []
                            codigos_selecionados = []

                            for indice, projeto in enumerate(propostas):

                                codigo = str(
                                    projeto.get("codigo_recebimento") or indice
                                ).strip()

                                chave_checkbox = f"selecionar_projeto_{codigo}"

                                if st.session_state.get(chave_checkbox, False):

                                    projetos_selecionados.append(projeto)
                                    codigos_selecionados.append(codigo)


                            ###########################################################################################################
                            # PREPARAÇÃO DOS ESTÁGIOS
                            ###########################################################################################################

                            # Recupera os estágios cadastrados no edital.
                            estagios_edital = sorted(
                                edital.get("estagios", []),
                                key=lambda item: item.get("ordem_estagio", 999999)
                            )

                            # Remove eventuais estágios virtuais da lista original.
                            estagios_edital = [
                                estagio for estagio in estagios_edital
                                if str(estagio.get("id", "")).strip().lower() not in ("aprovado", "banco")
                                and estagio.get("nome_estagio", "").strip().lower() not in ("aprovado", "banco")
                            ]

                            # Adiciona os estágios virtuais às opções de mudança.
                            estagios_edital.append({
                                "id": "banco",
                                "nome_estagio": "Banco",
                                "ordem_estagio": 999999
                            })

                            estagios_edital.append({
                                "id": "aprovado",
                                "nome_estagio": "Aprovado",
                                "ordem_estagio": 1000000
                            })



                            ###########################################################################################################
                            # PREPARAÇÃO DAS TAGS
                            ###########################################################################################################

                            # Recupera as tags atualizadas diretamente do MongoDB.
                            edital_atualizado = col_editais.find_one(
                                {"_id": edital["_id"]},
                                {"tags": 1}
                            )

                            tags_edital = [
                                tag for tag in (edital_atualizado or {}).get("tags", [])
                                if str(tag.get("id", "")).strip()
                            ]

                            ids_tags_edital = [
                                str(tag["id"]).strip()
                                for tag in tags_edital
                            ]

                            # Recupera novamente os documentos dos projetos selecionados no MongoDB.
                            documentos_selecionados = list(
                                col_projetos.find(
                                    {
                                        "id_edital": str(edital["_id"]),
                                        "codigo_recebimento": {
                                            "$in": codigos_selecionados
                                        }
                                    },
                                    {
                                        "_id": 0,
                                        "codigo_recebimento": 1,
                                        "tags": 1
                                    }
                                )
                            ) if codigos_selecionados else []

                            # Recupera os conjuntos de IDs das tags de cada projeto.
                            conjuntos_tags_projetos = [
                                {
                                    str(tag_id).strip()
                                    for tag_id in (projeto.get("tags") or [])
                                    if tag_id is not None
                                }
                                for projeto in documentos_selecionados
                            ]

                            # Identifica as tags comuns a todos os projetos selecionados.
                            if conjuntos_tags_projetos:
                                tags_comuns = set.intersection(*conjuntos_tags_projetos)
                            else:
                                tags_comuns = set()

                            # Guarda as tags que estavam comuns antes das alterações no formulário.
                            tags_comuns_iniciais = set(tags_comuns)

                            # Inicializa os checkboxes sempre que a seleção ou as tags comuns mudarem.
                            assinatura_selecao_tags = (
                                tuple(sorted(codigos_selecionados)),
                                tuple(sorted(tags_comuns)),
                                tuple(sorted(ids_tags_edital))
                            )

                            if st.session_state.get("_assinatura_selecao_tags") != assinatura_selecao_tags:

                                for tag_id in ids_tags_edital:

                                    chave_tag = f"checkbox_tag_{tag_id}"

                                    st.session_state[chave_tag] = tag_id in tags_comuns

                                st.session_state["_assinatura_selecao_tags"] = assinatura_selecao_tags






                            ###########################################################################################################
                            # PREPARAÇÃO DAS CATEGORIAS
                            ###########################################################################################################

                            # Recupera as categorias atualizadas diretamente do MongoDB.
                            edital_atualizado = col_editais.find_one(
                                {"_id": edital["_id"]},
                                {"categorias": 1}
                            )

                            categorias_edital = [
                                categoria for categoria in (edital_atualizado or {}).get("categorias", [])
                                if str(categoria.get("id_categoria", "")).strip()
                            ]

                            # Mantém as categorias atualizadas disponíveis para a renderização dos projetos.
                            edital["categorias"] = categorias_edital

                            ids_categorias_edital = [
                                str(categoria["id_categoria"]).strip()
                                for categoria in categorias_edital
                            ]

                            # Recupera os documentos dos projetos selecionados no MongoDB.
                            documentos_selecionados_categorias = list(
                                col_projetos.find(
                                    {
                                        "id_edital": str(edital["_id"]),
                                        "codigo_recebimento": {
                                            "$in": codigos_selecionados
                                        }
                                    },
                                    {
                                        "_id": 0,
                                        "codigo_recebimento": 1,
                                        "categorias": 1
                                    }
                                )
                            ) if codigos_selecionados else []

                            # Recupera os conjuntos de IDs das categorias de cada projeto.
                            conjuntos_categorias_projetos = [
                                {
                                    str(categoria_id).strip()
                                    for categoria_id in (projeto.get("categorias") or [])
                                    if categoria_id is not None
                                }
                                for projeto in documentos_selecionados_categorias
                            ]

                            # Identifica as categorias comuns a todos os projetos selecionados.
                            if conjuntos_categorias_projetos:
                                categorias_comuns = set.intersection(*conjuntos_categorias_projetos)
                            else:
                                categorias_comuns = set()

                            # Guarda as categorias que estavam comuns antes das alterações no formulário.
                            categorias_comuns_iniciais = set(categorias_comuns)

                            # Inicializa os checkboxes sempre que a seleção ou as categorias comuns mudarem.
                            assinatura_selecao_categorias = (
                                tuple(sorted(codigos_selecionados)),
                                tuple(sorted(categorias_comuns)),
                                tuple(sorted(ids_categorias_edital))
                            )

                            if st.session_state.get("_assinatura_selecao_categorias") != assinatura_selecao_categorias:

                                for categoria_id in ids_categorias_edital:

                                    chave_categoria = f"checkbox_categoria_{categoria_id}"

                                    st.session_state[chave_categoria] = categoria_id in categorias_comuns

                                st.session_state["_assinatura_selecao_categorias"] = assinatura_selecao_categorias








                            ###########################################################################################################
                            # CONTADOR E POPOVERS DE AÇÕES
                            ###########################################################################################################

                            quantidade_selecionados = len(codigos_selecionados)

                            texto_selecionados = (
                                "1 projeto selecionado"
                                if quantidade_selecionados == 1
                                else f"{quantidade_selecionados} projetos selecionados"
                            )

                            with st.container(
                                horizontal=True,
                                horizontal_alignment="distribute",
                                vertical_alignment="center"
                            ):

                                st.write(texto_selecionados)

                                # Agrupa os popovers à direita.
                                with st.container(
                                    horizontal=True,
                                    horizontal_alignment="right",
                                    vertical_alignment="center"
                                ):

                                    ###########################################################################################################
                                    # Envia uma mensagem individual para cada projeto selecionado.
                                    ###########################################################################################################
                                    if st.button(
                                        "Enviar mensagem",
                                        icon=":material/mail:",
                                        disabled=quantidade_selecionados == 0,
                                        key="enviar_mensagem_projetos"
                                    ):

                                        st.session_state.pop(
                                            "_resultado_envio_mensagem_lote",
                                            None
                                        )

                                        dialog_enviar_mensagem_projetos(
                                            projetos=projetos_selecionados,
                                            id_edital=edital["_id"]
                                        )




                                    ###########################################################################################################
                                    # POPOVER: CATEGORIAS
                                    ###########################################################################################################

                                    with st.popover(
                                        "Mudar categorias",
                                        disabled=quantidade_selecionados == 0
                                    ):
                                        if not categorias_edital:

                                            st.caption("Nenhuma categoria cadastrada neste edital.")

                                        else:

                                            with st.form("form_alterar_categorias_projetos", border=False):

                                                # Apresenta o código de cada categoria com o nome disponível no tooltip.
                                                for categoria in categorias_edital:

                                                    categoria_id = str(categoria["id_categoria"]).strip()

                                                    st.checkbox(
                                                        categoria.get("codigo_categoria", ""),
                                                        key=f"checkbox_categoria_{categoria_id}",
                                                        help=categoria.get("nome_categoria", ""),
                                                        disabled=quantidade_selecionados == 0
                                                    )

                                                st.write("")

                                                with st.container(horizontal=True, horizontal_alignment="right"):
                                                    # Salva as alterações das categorias nos projetos selecionados.
                                                    salvar_categorias = st.form_submit_button(
                                                        "Salvar",
                                                        type="primary",
                                                        icon=":material/save:",
                                                        disabled=quantidade_selecionados == 0
                                                    )

                                                if salvar_categorias:

                                                    # Separa os IDs marcados e desmarcados.
                                                    ids_categorias_marcadas = [
                                                        categoria_id
                                                        for categoria_id in ids_categorias_edital
                                                        if st.session_state.get(
                                                            f"checkbox_categoria_{categoria_id}",
                                                            False
                                                        )
                                                    ]

                                                    # Identifica somente as categorias anteriormente comuns que foram desmarcadas.
                                                    ids_categorias_desmarcadas = [
                                                        categoria_id
                                                        for categoria_id in categorias_comuns_iniciais
                                                        if not st.session_state.get(
                                                            f"checkbox_categoria_{categoria_id}",
                                                            False
                                                        )
                                                    ]

                                                    # Identifica os documentos dos projetos selecionados.
                                                    filtro_projetos = {
                                                        "id_edital": str(edital["_id"]),
                                                        "codigo_recebimento": {
                                                            "$in": codigos_selecionados
                                                        }
                                                    }

                                                    total_projetos = col_projetos.count_documents(
                                                        filtro_projetos
                                                    )

                                                    # Adiciona as categorias marcadas, sem duplicar IDs existentes.
                                                    if ids_categorias_marcadas:

                                                        col_projetos.update_many(
                                                            filtro_projetos,
                                                            {
                                                                "$addToSet": {
                                                                    "categorias": {
                                                                        "$each": ids_categorias_marcadas
                                                                    }
                                                                }
                                                            }
                                                        )

                                                    # Remove somente as categorias comuns que foram desmarcadas.
                                                    if ids_categorias_desmarcadas:

                                                        col_projetos.update_many(
                                                            filtro_projetos,
                                                            {
                                                                "$pull": {
                                                                    "categorias": {
                                                                        "$in": ids_categorias_desmarcadas
                                                                    }
                                                                }
                                                            }
                                                        )

                                                    st.session_state["_mensagem_acao_projetos"] = (
                                                        f"Categorias atualizadas em {total_projetos} projeto(s)."
                                                    )

                                                    st.session_state["_tipo_mensagem_acao_projetos"] = (
                                                        "success" if total_projetos > 0 else "warning"
                                                    )

                                                    st.rerun()






                                    ###########################################################################################################
                                    # MENU: MUDAR ESTÁGIO
                                    ###########################################################################################################

                                    # Recupera os nomes dos estágios disponíveis.
                                    opcoes_estagios = [
                                        estagio.get("nome_estagio", "").strip()
                                        for estagio in estagios_edital
                                        if estagio.get("nome_estagio", "").strip()
                                    ]

                                    # Exibe o menu de alteração de estágio.
                                    nome_estagio_selecionado = st.menu_button(
                                        "Mudar estágio",
                                        options=opcoes_estagios,
                                        disabled=quantidade_selecionados == 0,
                                        key="menu_mudar_estagio"
                                    )

                                    if nome_estagio_selecionado:

                                        # Recupera o documento do estágio selecionado.
                                        estagio_selecionado = next(
                                            (
                                                estagio
                                                for estagio in estagios_edital
                                                if estagio.get("nome_estagio", "").strip() == nome_estagio_selecionado
                                            ),
                                            None
                                        )

                                        if estagio_selecionado:

                                            # Atualiza somente o estágio dos projetos selecionados.
                                            resultado = col_projetos.update_many(
                                                {
                                                    "id_edital": str(edital["_id"]),
                                                    "codigo_recebimento": {
                                                        "$in": codigos_selecionados
                                                    }
                                                },
                                                {
                                                    "$set": {
                                                        "id_estagio": estagio_selecionado["id"]
                                                    },
                                                    "$unset": {
                                                        "estagio": ""
                                                    }
                                                }
                                            )

                                            st.session_state["_mensagem_acao_projetos"] = (
                                                f"Estágio '**{nome_estagio_selecionado}**' aplicado a "
                                                f"{resultado.matched_count} projeto(s)."
                                            )

                                            st.session_state["_tipo_mensagem_acao_projetos"] = (
                                                "success" if resultado.matched_count > 0 else "warning"
                                            )

                                            st.rerun()









                                    ###########################################################################################################
                                    # POPOVER: TAGS
                                    ###########################################################################################################

                                    with st.popover(
                                        "Tags",
                                        disabled=quantidade_selecionados == 0
                                    ):
                                        if not tags_edital:

                                            st.caption("Nenhuma tag cadastrada neste edital.")

                                        else:

                                            with st.form("form_alterar_tags_projetos"):

                                                # Apresenta cada tag com sua cor e respectivo checkbox.
                                                for tag in tags_edital:

                                                    tag_id = str(tag["id"]).strip()

                                                    with st.container(
                                                        horizontal=True,
                                                        horizontal_alignment="distribute",
                                                        vertical_alignment="center"
                                                    ):

                                                        renderizar_tag_css(tag)

                                                        st.checkbox(
                                                            f"Selecionar tag {tag.get('nome', '')}",
                                                            key=f"checkbox_tag_{tag_id}",
                                                            disabled=quantidade_selecionados == 0,
                                                            label_visibility="collapsed"
                                                        )

                                                st.write("")

                                                with st.container(horizontal=True, horizontal_alignment="right"):
                                                    # Salva as alterações das tags nos projetos selecionados.
                                                    salvar_tags = st.form_submit_button(
                                                        "Salvar",
                                                        type="primary",
                                                        icon=":material/save:",
                                                        disabled=quantidade_selecionados == 0
                                                    )

                                                if salvar_tags:

                                                    # Separa os IDs marcados e desmarcados.
                                                    ids_tags_marcadas = [
                                                        tag_id
                                                        for tag_id in ids_tags_edital
                                                        if st.session_state.get(f"checkbox_tag_{tag_id}", False)
                                                    ]

                                                    # Identifica somente as tags anteriormente comuns que foram desmarcadas.
                                                    ids_tags_desmarcadas = [
                                                        tag_id
                                                        for tag_id in tags_comuns_iniciais
                                                        if not st.session_state.get(f"checkbox_tag_{tag_id}", False)
                                                    ]

                                                    # Identifica os documentos dos projetos selecionados.
                                                    filtro_projetos = {
                                                        "id_edital": str(edital["_id"]),
                                                        "codigo_recebimento": {
                                                            "$in": codigos_selecionados
                                                        }
                                                    }

                                                    total_projetos = col_projetos.count_documents(
                                                        filtro_projetos
                                                    )

                                                    # Adiciona as tags marcadas, sem duplicar IDs existentes.
                                                    if ids_tags_marcadas:

                                                        col_projetos.update_many(
                                                            filtro_projetos,
                                                            {
                                                                "$addToSet": {
                                                                    "tags": {
                                                                        "$each": ids_tags_marcadas
                                                                    }
                                                                }
                                                            }
                                                        )

                                                    # Remove as tags desmarcadas dos projetos selecionados.
                                                    if ids_tags_desmarcadas:

                                                        col_projetos.update_many(
                                                            filtro_projetos,
                                                            {
                                                                "$pull": {
                                                                    "tags": {
                                                                        "$in": ids_tags_desmarcadas
                                                                    }
                                                                }
                                                            }
                                                        )

                                                    st.session_state["_mensagem_acao_projetos"] = (
                                                        f"Tags atualizadas em {total_projetos} projeto(s)."
                                                    )

                                                    st.session_state["_tipo_mensagem_acao_projetos"] = (
                                                        "success" if total_projetos > 0 else "warning"
                                                    )

                                                    st.rerun()



                    # #########################################################################################################
                    # RENDERIZAÇÃO DOS PROJETOS POR ESTÁGIO
                    # #########################################################################################################

                    st.write("")

                    # Relaciona os documentos do MongoDB aos códigos de recebimento.
                    documentos_por_codigo = {
                        str(documento.get("codigo_recebimento", "")).strip(): documento
                        for documento in documentos_gmail
                    }

                    # Recupera os estágios cadastrados no edital.
                    estagios_edital = edital.get("estagios", [])

                    # Relaciona os IDs dos estágios aos seus nomes e respectivas ordens.
                    informacoes_estagios = {
                        str(estagio.get("id", "")).strip(): {
                            "nome": estagio.get("nome_estagio", "Sem estágio"),
                            "ordem": estagio.get("ordem_estagio", 0)
                        }
                        for estagio in estagios_edital
                    }



                    # Agrupa os projetos conforme o estágio atual registrado no MongoDB.
                    projetos_por_estagio = {}

                    for projeto in propostas:

                        codigo = str(projeto.get("codigo_recebimento", "")).strip()

                        # Recupera o estágio diretamente do documento do projeto.
                        documento = col_projetos.find_one(
                            {
                                "id_edital": str(edital["_id"]),
                                "codigo_recebimento": codigo
                            },
                            {
                                "_id": 0,
                                "id_estagio": 1
                            }
                        ) or {}

                        id_estagio = str(documento.get("id_estagio") or "").strip().casefold()

                        projetos_por_estagio.setdefault(id_estagio, []).append(projeto)



                    # Identifica os estágios cadastrados que possuem projetos.
                    ids_estagios_exibicao = [
                        id_estagio
                        for id_estagio in projetos_por_estagio
                        if id_estagio not in ("", "aprovado", "banco")
                    ]

                    # Ordena os estágios cadastrados em ordem decrescente.
                    ids_estagios_exibicao.sort(
                        key=lambda id_estagio: informacoes_estagios.get(
                            id_estagio,
                            {}
                        ).get("ordem", 0),
                        reverse=True
                    )

                    # Adiciona Aprovado na primeira posição, quando houver projetos.
                    if "aprovado" in projetos_por_estagio:
                        ids_estagios_exibicao.insert(0, "aprovado")

                    # Adiciona Banco antes de Sem estágio.
                    if "banco" in projetos_por_estagio:
                        ids_estagios_exibicao.append("banco")

                    # Mantém Sem estágio sempre na última posição.
                    if "" in projetos_por_estagio:
                        ids_estagios_exibicao.append("")



                    # Renderiza cada seção e seus respectivos projetos.
                    indice_global = 0

                    for id_estagio in ids_estagios_exibicao:

                        # Recupera o nome do estágio.
                        if id_estagio == "aprovado":
                            nome_estagio = "Aprovados"

                        elif id_estagio == "banco":
                            nome_estagio = "Banco"

                        elif id_estagio == "":
                            nome_estagio = "Sem estágio"

                        else:
                            nome_estagio = informacoes_estagios.get(
                                id_estagio,
                                {}
                            ).get("nome", "Sem estágio")

                        projetos_estagio = projetos_por_estagio[id_estagio]

                        quantidade_projetos = len(projetos_estagio)

                        # Exibe o título e os indicadores do estágio.
                        st.markdown(f"### {nome_estagio}")

                        # Conta os projetos que possuem respostas registradas no estágio.
                        projetos_avaliados = 0

                        for projeto in projetos_estagio:

                            codigo = str(projeto.get("codigo_recebimento", "")).strip()

                            documento = col_projetos.find_one(
                                {
                                    "id_edital": str(edital["_id"]),
                                    "codigo_recebimento": codigo,
                                    "respostas_estagios": {
                                        "$elemMatch": {
                                            "id_estagio": id_estagio,
                                            "respostas": {
                                                "$elemMatch": {
                                                    "resposta": {"$nin": ["", None]}
                                                }
                                            }
                                        }
                                    }
                                },
                                {"_id": 1}
                            )

                            if documento:
                                projetos_avaliados += 1

                        # O total de projetos na seção representa os que não avançaram.
                        projetos_nao_avancaram = quantidade_projetos

                        # Exibe os indicadores conforme o tipo de estágio.
                        # if nome_estagio.strip().casefold() == "banco":
                        if nome_estagio.strip().casefold() in ("banco", "aprovados", "sem estágio"):


                            st.write(
                                f"{quantidade_projetos} "
                                f"{'projeto' if quantidade_projetos == 1 else 'projetos'}"
                            )

                        else:

                            st.write(
                                f"{projetos_avaliados} "
                                f"{'projeto avaliado' if projetos_avaliados == 1 else 'projetos avaliados'}"
                                f" | "
                                f"{projetos_nao_avancaram} "
                                f"{'não avançou' if projetos_nao_avancaram == 1 else 'não avançaram'}"
                            )

                        # Renderiza os projetos mantendo a ordenação previamente selecionada.
                        for projeto in projetos_estagio:

                            renderizar_projeto(projeto, indice_global)

                            indice_global += 1





        except Exception as e:
            st.error(f"Erro ao carregar a planilha de propostas: {e}")

