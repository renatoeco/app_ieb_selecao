import datetime
import streamlit as st
from bson import ObjectId
import re
from email.utils import parseaddr



from funcoes_auxiliares import (
    conectar_mongo_ieb_selecao,
    sincronizar_conversas_gmail,
    consultar_conversas_gmail,
    recuperar_anexo_gmail,
    enviar_email_gmail,
    responder_email_gmail,
    atualizar_status_leitura_gmail,
    conectar_gmail,
    renderizar_perguntas_estagios_sidebar
)


###########################################################################################################
# CONEXÃO COM O MONGODB
###########################################################################################################

db_ieb_selecao = conectar_mongo_ieb_selecao()

col_projetos = db_ieb_selecao["projetos"]
col_pessoas = db_ieb_selecao["pessoas"]
col_editais = db_ieb_selecao["editais"]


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


def atualizar_leitura_callback(
    chave,
    projeto_id,
    thread_id,
    message_id
):
    """Atualiza imediatamente o estado de leitura da mensagem."""

    resultado = atualizar_status_leitura_gmail(
        projeto_id=projeto_id,
        thread_id=thread_id,
        message_id=message_id,
        lida=st.session_state[chave]
    )

    if not resultado["sucesso"]:
        st.session_state[chave] = not st.session_state[chave]
        st.session_state["erro_atualizacao_leitura"] = resultado["erro"]



@st.dialog("Enviar mensagem", width="medium")
def dialog_enviar_mensagem(projeto_id, projeto):

    # Recupera o e-mail da organização e remove espaços externos.
    email_organizacao = str(
        projeto.get("E-mail da organização", "") or ""
    ).strip()

    with st.form("form_enviar_mensagem"):

        destinatarios_texto = st.text_input(
            "Destinatários (endereços separados por vírgula)",
            value=email_organizacao,
            placeholder="email1@exemplo.com, email2@exemplo.com"
        )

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

        # Separa os endereços, remove espaços externos e duplicidades.
        lista_destinatarios = list(dict.fromkeys(
            endereco.strip()
            for endereco in destinatarios_texto.split(",")
            if endereco.strip()
        ))

        autor_id = st.session_state.get("id_usuario")

        if not lista_destinatarios:

            st.error("Informe pelo menos um destinatário.")

        elif not assunto.strip():

            st.error("Informe o assunto da mensagem.")

        elif not texto_mensagem.strip():

            st.error("Escreva o conteúdo da mensagem.")

        elif autor_id is None:

            st.error("Não foi possível identificar o usuário logado.")

        else:

            # Verifica o formato dos endereços informados.
            emails_invalidos = [
                endereco
                for endereco in lista_destinatarios
                if not re.fullmatch(
                    r"[^@\s]+@[^@\s]+\.[^@\s]+",
                    endereco
                )
            ]

            if emails_invalidos:

                st.error(
                    "Verifique os seguintes endereços de e-mail: "
                    + ", ".join(emails_invalidos)
                )

            else:

                with st.spinner("Enviando e-mail, aguarde..."):

                    resultado = enviar_email_gmail(
                        projeto_id=projeto_id,
                        destinatarios=lista_destinatarios,
                        assunto=assunto.strip(),
                        mensagem=texto_mensagem,
                        autor_id=autor_id
                    )

                if resultado["sucesso"]:

                    st.toast(
                        "Mensagem enviada com sucesso!",
                        icon=":material/check_circle:"
                    )

                    st.rerun()

                elif resultado["enviado"] and not resultado["registrado"]:

                    st.warning(
                        "O e-mail foi enviado, mas não foi possível "
                        "registrar a conversa no sistema."
                    )

                    st.error(resultado["erro"])

                else:

                    st.error("Não foi possível enviar o e-mail.")
                    st.caption(resultado["erro"])


def preparar_anexo_callback(message_id, attachment_id, chave_anexo):
    """Recupera um anexo do Gmail e armazena o resultado na sessão."""

    chave_log = f"log_{chave_anexo}"

    st.session_state[chave_log] = [
        "Callback iniciado.",
        f"Message ID: {message_id}",
        f"Attachment ID: {attachment_id}"
    ]

    try:

        st.session_state[chave_log].append(
            "Executando recuperação do anexo."
        )

        resultado = recuperar_anexo_gmail(
            message_id,
            attachment_id
        )

        if resultado["sucesso"]:

            st.session_state[chave_anexo] = resultado["arquivo"]
            st.session_state[f"status_{chave_anexo}"] = "sucesso"

            st.session_state[chave_log].append(
                f"Arquivo armazenado: {len(resultado['arquivo'])} bytes."
            )

        else:

            st.session_state[f"status_{chave_anexo}"] = resultado["erro"]

            st.session_state[chave_log].append(
                f"Erro: {resultado['erro']}"
            )

    except Exception as erro:

        st.session_state[f"status_{chave_anexo}"] = str(erro)

        st.session_state[chave_log].append(
            f"Exceção: {type(erro).__name__}: {erro}"
        )


###########################################################################################################
# RECUPERAÇÃO DO PROJETO
###########################################################################################################

projeto = st.session_state.get("projeto_atual")

if not projeto:

    st.warning("Nenhum projeto foi selecionado.")

else:

    codigo_recebimento = projeto.get("codigo_recebimento")

    if not codigo_recebimento:

        st.error("Não foi possível identificar o código de recebimento do projeto.")

    else:

        # Recupera o documento completo do projeto.
        documento_mongo = col_projetos.find_one(
            {"codigo_recebimento": codigo_recebimento}
        )

        if not documento_mongo:

            st.error("Projeto não encontrado no MongoDB.")

        else:

            projeto_id = documento_mongo["_id"]


            # Recupera o edital relacionado ao projeto.
            id_edital = documento_mongo.get("id_edital")

            if isinstance(id_edital, str):
                id_edital = ObjectId(id_edital)

            documento_edital = (
                col_editais.find_one({"_id": id_edital})
                if id_edital else None
            )

            # Recupera os dados da pessoa responsável pela avaliação.
            documento_pessoa = (
                col_pessoas.find_one({"_id": id_usuario})
                if id_usuario else None
            )






            ###########################################################################################################
            # IDENTIFICAÇÃO DO PROJETO
            ###########################################################################################################

            codigo = projeto.get("codigo_recebimento", "")
            sigla = projeto.get("Sigla da organização", "")
            organizacao = projeto.get("Nome da organização", "")
            nome_projeto = projeto.get("Nome do projeto", "")

            st.markdown(
                f"""
                <h2>
                    <span style="color: #1e5aa6;">{codigo}</span> {sigla}
                </h2>
                """,
                unsafe_allow_html=True
            )

            if organizacao:
                st.markdown(
                    f"<h3 style='color: #1e5aa6;'>{organizacao}</h3>",
                    unsafe_allow_html=True
                )

            if nome_projeto:
                st.write(f"**{nome_projeto}**")

            st.write('')




            ###########################################################################################################
            # FORMULÁRIOS DE AVALIAÇÃO
            ###########################################################################################################

            # Renderiza os formulários conforme as atribuições do usuário.
            renderizar_perguntas_estagios_sidebar(
                documento_edital=documento_edital,
                documento_projeto=documento_mongo,
                atribuicoes_usuario=(
                    documento_pessoa.get("editais", [])
                    if documento_pessoa else []
                ),
                col_projetos=col_projetos
            )






            ###########################################################################################################
            # ENVIO DE NOVA MENSAGEM
            ###########################################################################################################

            if tipo_usuario not in ("visitante", "avaliador"):
                
                if st.button(
                    "Enviar mensagem",
                    icon=":material/mail:",
                    type="primary"
                ):

                    dialog_enviar_mensagem(
                        projeto_id,
                        projeto
                    )

            st.write("")

            ###########################################################################################################
            # SINCRONIZAÇÃO INICIAL DAS CONVERSAS
            ###########################################################################################################

            # Controla a sincronização inicial por projeto durante a sessão.
            chave_sincronizacao = f"gmail_sincronizado_{projeto_id}"

            if not st.session_state.get(chave_sincronizacao, False):

                with st.spinner("Sincronizando conversas..."):

                    resultado_sync = sincronizar_conversas_gmail(projeto_id)

                # Evita repetir a sincronização em atualizações da página.
                st.session_state[chave_sincronizacao] = True

                if not resultado_sync["sucesso"]:

                    for erro in resultado_sync["erros"]:
                        st.warning(erro)

            ###########################################################################################################
            # CONSULTA DAS CONVERSAS
            ###########################################################################################################

            with st.spinner("Carregando mensagens..."):

                resultado_consulta = consultar_conversas_gmail(projeto_id)

            if not resultado_consulta["sucesso"]:

                st.error(
                    "Não foi possível carregar as mensagens: "
                    + str(resultado_consulta["erro"])
                )

            elif not resultado_consulta["conversas"]:

                st.caption(
                    "Este projeto ainda não possui conversas registradas."
                )

            else:

                # Normaliza os endereços utilizados na identificação dos remetentes.
                email_organizacao = str(
                    projeto.get("E-mail da organização", "") or ""
                ).strip().lower()

                perfil_gmail = conectar_gmail().users().getProfile(
                    userId="me"
                ).execute()

                email_institucional = perfil_gmail.get(
                    "emailAddress", ""
                ).strip().lower()

                ###########################################################################################################
                # EXIBIÇÃO DAS CONVERSAS
                ###########################################################################################################

                # Ordena as conversas pela data da mensagem mais recente.
                conversas_ordenadas = sorted(
                    resultado_consulta["conversas"],
                    key=lambda conversa: max(
                        (
                            datetime.datetime.strptime(
                                mensagem["data_mensagem"],
                                "%d/%m/%Y %H:%M"
                            )
                            for mensagem in conversa.get("mensagens", [])
                            if mensagem.get("data_mensagem")
                        ),
                        default=datetime.datetime.min
                    ),
                    reverse=True
                )

                for conversa in conversas_ordenadas:

                    with st.container(border=True):

                        mensagens = conversa.get("mensagens", [])

                        assunto = (
                            mensagens[0].get("assunto", "Conversa")
                            if mensagens
                            else "Conversa"
                        )

                        st.markdown(f"**{assunto}**")

                        st.caption(
                            f"{len(mensagens)} "
                            f"{'mensagem' if len(mensagens) == 1 else 'mensagens'}"
                        )

                        # Exibe as mensagens na ordem retornada pelo Gmail.
                        for mensagem in mensagens:

                            # Normaliza o endereço do remetente.
                            remetente = parseaddr(
                                mensagem.get("remetente", "")
                            )[1].strip().lower()

                            # Define a posição da mensagem conforme o endereço da organização.
                            tipo_chat = (
                                "user"
                                if remetente == email_organizacao
                                else "assistant"
                            )

                            with st.chat_message(tipo_chat):

                                # Prioriza o nome registrado no MongoDB.
                                autor_exibicao = (
                                    mensagem.get("autor_nome")
                                    or mensagem.get("remetente", "")
                                )

                                # Organiza a identificação do remetente e o controle de leitura.
                                with st.container(
                                    horizontal=True,
                                    horizontal_alignment="distribute",
                                    vertical_alignment="center"
                                ):

                                    st.markdown(
                                        f"**{autor_exibicao}**"
                                    )

                                    # Exibe o controle de leitura para mensagens não institucionais.
                                    if remetente != email_institucional:

                                        chave_lida = (
                                            f"lida_{projeto_id}_"
                                            f"{conversa['gmail_thread_id']}_"
                                            f"{mensagem['gmail_message_id']}"
                                        )

                                        # Inicializa o estado com o valor persistido no MongoDB.
                                        if chave_lida not in st.session_state:
                                            st.session_state[chave_lida] = mensagem.get(
                                                "lida", False
                                            )

                                        st.checkbox(
                                            "Mensagem lida",
                                            key=chave_lida,
                                            on_change=atualizar_leitura_callback,
                                            args=(
                                                chave_lida,
                                                projeto_id,
                                                conversa["gmail_thread_id"],
                                                mensagem["gmail_message_id"]
                                            ),
                                            disabled=tipo_usuario not in ("admin", "equipe")
                                        )

                                # Exibe a data, a hora e todos os destinatários.
                                data_mensagem = mensagem.get("data_mensagem", "")
                                destinatarios = mensagem.get("destinatarios", "")

                                if destinatarios:

                                    st.caption(
                                        f"{data_mensagem} · Para: {destinatarios}"
                                    )

                                else:

                                    st.caption(data_mensagem)

                                # Exibe o conteúdo conforme o formato retornado pelo Gmail.
                                if mensagem.get("corpo"):

                                    if mensagem.get("tipo_conteudo") == "text/plain":

                                        st.text(mensagem["corpo"])

                                    elif mensagem.get("tipo_conteudo") == "text/html":

                                        st.html(mensagem["corpo"])

                                else:

                                    st.caption("Mensagem sem conteúdo textual.")

                                ###########################################################################################################
                                # ANEXOS
                                ###########################################################################################################

                                anexos = mensagem.get("anexos", [])

                                if anexos:

                                    for indice, anexo in enumerate(anexos):

                                        # A chave utiliza o projeto, a mensagem e a posição do anexo.
                                        chave_anexo = (
                                            f"anexo_{projeto_id}_"
                                            f"{mensagem['gmail_message_id']}_"
                                            f"{indice}"
                                        )

                                        status_anexo = st.session_state.get(
                                            f"status_{chave_anexo}"
                                        )

                                        arquivo_anexo = st.session_state.get(
                                            chave_anexo
                                        )

                                        # Organiza as informações e ações do anexo em três colunas.
                                        col1, col2, col3 = st.columns([1, 3, 2])

                                        with col1:

                                            if indice == 0:
                                                st.markdown("**Anexos:**")

                                        with col2:

                                            tamanho = anexo.get("tamanho", 0)

                                            if tamanho < 1024:
                                                tamanho_formatado = f"{tamanho} B"

                                            elif tamanho < 1024 * 1024:
                                                tamanho_formatado = f"{tamanho / 1024:.1f} KB"

                                            else:
                                                tamanho_formatado = (
                                                    f"{tamanho / (1024 * 1024):.1f} MB"
                                                )

                                            st.markdown(
                                                f"{anexo['nome']} ({tamanho_formatado})"
                                            )

                                        with col3:

                                            with st.container(
                                                horizontal=True,
                                                horizontal_alignment="right"
                                            ):

                                                st.button(
                                                    "Preparar download",
                                                    key=f"preparar_{chave_anexo}",
                                                    type="secondary",
                                                    on_click=preparar_anexo_callback,
                                                    args=(
                                                        mensagem["gmail_message_id"],
                                                        anexo["attachment_id"],
                                                        chave_anexo
                                                    )
                                                )

                                                if (
                                                    status_anexo == "sucesso"
                                                    and arquivo_anexo is not None
                                                ):

                                                    st.download_button(
                                                        label="Baixar anexo",
                                                        data=arquivo_anexo,
                                                        file_name=anexo["nome"],
                                                        mime=anexo["mime_type"],
                                                        key=f"download_{chave_anexo}",
                                                        type="primary"
                                                    )

                                                elif status_anexo:

                                                    st.error(
                                                        f"Erro: {status_anexo}"
                                                    )

                        ###########################################################################################################
                        # RESPOSTA À CONVERSA
                        ###########################################################################################################

                        if tipo_usuario not in ("visitante", "avaliador"):

                            with st.form(
                                key=f"form_resposta_{conversa['gmail_thread_id']}",
                                border=False,
                                clear_on_submit=True
                            ):

                                texto_resposta = st.text_area(
                                    "Responder à conversa",
                                    height=120,
                                    placeholder="Escreva sua resposta..."
                                )

                                enviar_resposta = st.form_submit_button(
                                    "Enviar e-mail",
                                    type="primary",
                                    icon=":material/mail:"
                                )

                            if enviar_resposta:

                                autor_id = st.session_state.get("id_usuario")

                                if not texto_resposta.strip():

                                    st.warning(
                                        "Escreva uma mensagem antes de enviar."
                                    )

                                elif autor_id is None:

                                    st.error(
                                        "Não foi possível identificar o usuário logado."
                                    )

                                else:

                                    with st.spinner("Enviando resposta..."):

                                        resultado_resposta = responder_email_gmail(
                                            projeto_id=projeto_id,
                                            thread_id=conversa["gmail_thread_id"],
                                            mensagem=texto_resposta,
                                            autor_id=autor_id
                                        )

                                    if resultado_resposta["sucesso"]:

                                        st.toast(
                                            "Resposta enviada e registrada com sucesso!",
                                            icon=":material/check_circle:"
                                        )

                                        st.rerun()

                                    elif (
                                        resultado_resposta["enviado"]
                                        and not resultado_resposta["registrado"]
                                    ):

                                        st.warning(
                                            "A resposta foi enviada, mas não "
                                            "foi possível registrar no sistema."
                                        )

                                        st.error(
                                            resultado_resposta["erro"]
                                        )

                                    else:

                                        st.error(
                                            "Não foi possível enviar a resposta."
                                        )

                                        st.caption(
                                            resultado_resposta["erro"]
                                        )

                # Exibe eventuais erros ocorridos na atualização do estado de leitura.
                if st.session_state.get("erro_atualizacao_leitura"):
                    st.error(st.session_state.pop("erro_atualizacao_leitura"))
