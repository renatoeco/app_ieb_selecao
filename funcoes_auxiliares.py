import streamlit as st
from pymongo import MongoClient
import re

from email.utils import formataddr


# Envio de e-mail
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr


import st_yled
from uuid import uuid4




# Renderiza as perguntas dos estágios do edital no sidebar.
def renderizar_perguntas_estagios_sidebar(
    documento_edital,
    documento_projeto,
    atribuicoes_usuario,
    col_projetos
):

    import streamlit as st

    # Identifica o projeto e o edital utilizados na verificação de atribuição.
    projeto_id = documento_projeto.get("_id")
    projeto_id_str = str(projeto_id)
    id_edital = str(documento_edital.get("_id"))

    if not projeto_id:
        st.sidebar.error("Não foi possível identificar o projeto.")
        return

    # Organiza os estágios conforme a ordem definida no edital.
    estagios = sorted(
        documento_edital.get("estagios", []),
        key=lambda item: item.get("ordem_estagio", 0)
    )

    if not estagios:
        st.sidebar.caption("Nenhum estágio cadastrado no edital.")
        return

    # Cria uma aba para cada estágio.
    with st.sidebar:

        abas_estagios = st.tabs(
            [
                f":material/description: {estagio.get('nome_estagio', 'Estágio')}"
                for estagio in estagios
            ]
        )

        for aba, estagio in zip(abas_estagios, estagios):

            with aba:

                id_estagio = estagio.get("id")

                # Verifica a atribuição do usuário para o projeto no estágio atual.
                pode_editar = False

                for edital_usuario in atribuicoes_usuario:

                    if str(edital_usuario.get("id_edital")) != id_edital:
                        continue

                    for estagio_usuario in edital_usuario.get("estagios", []):

                        if str(estagio_usuario.get("id_estagio")) != str(id_estagio):
                            continue

                        projetos_atribuidos = [
                            str(item)
                            for item in estagio_usuario.get("projetos", [])
                        ]

                        pode_editar = projeto_id_str in projetos_atribuidos
                        break

                    break

                # Organiza as perguntas conforme a ordem definida no edital.
                perguntas = sorted(
                    estagio.get("perguntas_estagio", []),
                    key=lambda item: item.get("ordem", 0)
                )

                # Recupera as respostas registradas para o estágio atual.
                respostas_estagio = next(
                    (
                        item
                        for item in documento_projeto.get("respostas_estagios", [])
                        if str(item.get("id_estagio")) == str(id_estagio)
                    ),
                    {}
                )

                # Organiza as respostas pelo identificador da pergunta.
                respostas_perguntas = {
                    str(item.get("id_pergunta")): item.get("resposta")
                    for item in respostas_estagio.get("respostas", [])
                }

                if not perguntas:
                    st.caption("Nenhuma pergunta cadastrada neste estágio.")
                    continue

                # Renderiza os campos conforme o tipo de pergunta.
                for pergunta in perguntas:

                    id_pergunta = pergunta.get("id")
                    texto_pergunta = pergunta.get("pergunta", "")
                    tipo_pergunta = pergunta.get("tipo")

                    if id_pergunta is None:
                        continue

                    resposta_salva = respostas_perguntas.get(
                        str(id_pergunta)
                    )

                    chave_resposta = (
                        f"resposta_{projeto_id}_{id_estagio}_{id_pergunta}"
                    )

                    if tipo_pergunta == "texto_curto":

                        st.text_input(
                            texto_pergunta,
                            value=(
                                resposta_salva
                                if isinstance(resposta_salva, str)
                                else ""
                            ),
                            key=chave_resposta,
                            disabled=not pode_editar
                        )

                    elif tipo_pergunta == "texto_longo":

                        st.text_area(
                            texto_pergunta,
                            value=(
                                resposta_salva
                                if isinstance(resposta_salva, str)
                                else ""
                            ),
                            key=chave_resposta,
                            disabled=not pode_editar
                        )


                    elif tipo_pergunta == "numero":

                        nota_minima = int(pergunta.get("nota_minima", 0))
                        nota_maxima = int(pergunta.get("nota_maxima", 10))

                        if nota_maxima < nota_minima:
                            st.warning(
                                f"Limites numéricos inválidos: {texto_pergunta}"
                            )
                            continue

                        # Gera as opções numéricas com limites inclusivos.
                        opcoes_numericas = list(
                            range(nota_minima, nota_maxima + 1)
                        )

                        # Recupera a resposta existente, quando disponível.
                        indice_resposta = (
                            opcoes_numericas.index(resposta_salva)
                            if (
                                isinstance(resposta_salva, int)
                                and not isinstance(resposta_salva, bool)
                                and resposta_salva in opcoes_numericas
                            )
                            else None
                        )

                        st.selectbox(
                            f"{texto_pergunta} *",
                            options=opcoes_numericas,
                            index=indice_resposta,
                            placeholder="Selecione uma nota",
                            width="stretch",
                            key=f"selectbox_{chave_resposta}",
                            disabled=not pode_editar
                        )



                    elif tipo_pergunta == "multipla_escolha":

                        opcoes = pergunta.get("opcoes", [])

                        st.multiselect(
                            texto_pergunta,
                            options=opcoes,
                            default=(
                                [
                                    item
                                    for item in resposta_salva
                                    if item in opcoes
                                ]
                                if isinstance(resposta_salva, list)
                                else []
                            ),
                            key=chave_resposta,
                            disabled=not pode_editar
                        )

                    elif tipo_pergunta == "escolha_unica":

                        opcoes = pergunta.get("opcoes", [])

                        st.radio(
                            texto_pergunta,
                            options=opcoes,
                            index=(
                                opcoes.index(resposta_salva)
                                if resposta_salva in opcoes
                                else None
                            ),
                            key=chave_resposta,
                            disabled=not pode_editar
                        )

                    elif tipo_pergunta == "titulo":

                        st.title(texto_pergunta)

                    elif tipo_pergunta == "subtitulo":

                        st.subheader(texto_pergunta)

                    elif tipo_pergunta == "paragrafo":

                        st.markdown(texto_pergunta)



                # Disponibiliza o salvamento somente para estágios atribuídos.
                if pode_editar:

                    if st.button(
                        "Salvar respostas",
                        key=f"salvar_{projeto_id}_{id_estagio}",
                        type="primary",
                        icon=":material/save:"
                    ):

                        try:

                            # Recupera a versão mais recente do projeto.
                            documento_atual = col_projetos.find_one(
                                {"_id": projeto_id}
                            )

                            if documento_atual is None:
                                st.error(
                                    "Projeto não encontrado no banco de dados."
                                )
                                st.stop()

                            # Recupera as respostas atuais do estágio no banco.
                            respostas_estagio_atual = next(
                                (
                                    item
                                    for item in documento_atual.get(
                                        "respostas_estagios", []
                                    )
                                    if str(item.get("id_estagio")) == str(id_estagio)
                                ),
                                {}
                            )

                            # Preserva respostas que não são editadas nesta tela.
                            respostas_existentes = {
                                str(item.get("id_pergunta")): item.copy()
                                for item in respostas_estagio_atual.get(
                                    "respostas", []
                                )
                                if item.get("id_pergunta") is not None
                            }

                            # Atualiza as respostas dos campos editáveis.
                            respostas_validas = True

                            for pergunta in perguntas:

                                id_pergunta = pergunta.get("id")
                                tipo_pergunta = pergunta.get("tipo")

                                if (
                                    id_pergunta is None
                                    or tipo_pergunta not in (
                                        "texto_curto",
                                        "texto_longo",
                                        "numero",
                                        "multipla_escolha",
                                        "escolha_unica"
                                    )
                                ):
                                    continue

                                chave_resposta = (
                                    f"resposta_{projeto_id}_{id_estagio}_{id_pergunta}"
                                )

                                # Recupera o valor conforme o tipo de pergunta.
                                if tipo_pergunta == "numero":

                                    valor_resposta = st.session_state.get(
                                        f"selectbox_{chave_resposta}"
                                    )

                                    # Valida o preenchimento das perguntas numéricas.
                                    if valor_resposta is None:
                                        st.error(
                                            f"A pergunta '{pergunta.get('pergunta', '')}' "
                                            "precisa ser respondida."
                                        )
                                        respostas_validas = False
                                        continue

                                else:

                                    valor_resposta = st.session_state.get(
                                        chave_resposta
                                    )

                                resposta_atual = respostas_existentes.get(
                                    str(id_pergunta),
                                    {}
                                ).copy()

                                resposta_atual["id_pergunta"] = id_pergunta
                                resposta_atual["resposta"] = valor_resposta

                                respostas_existentes[str(id_pergunta)] = (
                                    resposta_atual
                                )

                            # Impede a gravação enquanto houver perguntas obrigatórias sem resposta.
                            if not respostas_validas:
                                st.stop()

                            novas_respostas = list(
                                respostas_existentes.values()
                            )

                            # Atualiza somente o estágio correspondente.
                            resultado = col_projetos.update_one(
                                {
                                    "_id": projeto_id,
                                    "respostas_estagios.id_estagio": id_estagio
                                },
                                {
                                    "$set": {
                                        "respostas_estagios.$.respostas": novas_respostas
                                    }
                                }
                            )

                            # Cria o registro caso ainda não exista.
                            if resultado.matched_count == 0:

                                resultado = col_projetos.update_one(
                                    {
                                        "_id": projeto_id,
                                        "respostas_estagios.id_estagio": {
                                            "$ne": id_estagio
                                        }
                                    },
                                    {
                                        "$push": {
                                            "respostas_estagios": {
                                                "id_estagio": id_estagio,
                                                "respostas": novas_respostas
                                            }
                                        }
                                    }
                                )

                            if resultado.matched_count:

                                st.toast(
                                    "Respostas salvas com sucesso.",
                                    icon=":material/check:"
                                )
                                st.rerun()

                            else:

                                st.error(
                                    "Não foi possível salvar as respostas."
                                )

                        except Exception as erro:

                            st.error(
                                f"Erro ao salvar as respostas: {erro}"
                            )



def atualizar_status_leitura_gmail(projeto_id, thread_id, message_id, lida):
    """Atualiza o estado de leitura de uma mensagem no MongoDB."""

    try:
        db_ieb_selecao = conectar_mongo_ieb_selecao()
        col_projetos = db_ieb_selecao["projetos"]

        resultado = col_projetos.update_one(
            {
                "_id": projeto_id,
                "conversas.gmail_thread_id": thread_id
            },
            {
                "$set": {
                    "conversas.$[conversa].mensagens.$[mensagem].lida": bool(lida)
                }
            },
            array_filters=[
                {"conversa.gmail_thread_id": thread_id},
                {"mensagem.id": message_id}
            ]
        )

        if resultado.matched_count == 0:
            return {
                "sucesso": False,
                "erro": "Projeto, conversa ou mensagem não encontrado."
            }

        return {
            "sucesso": True,
            "erro": None
        }

    except Exception as erro:
        return {
            "sucesso": False,
            "erro": str(erro)
        }






def responder_email_gmail(projeto_id, thread_id, mensagem, autor_id):
    """Envia uma resposta aos participantes externos e registra seu identificador."""

    import base64
    import re
    from bson import ObjectId
    from email.mime.text import MIMEText

    try:
        # Valida os dados da resposta.
        if not mensagem or not mensagem.strip():
            raise ValueError("A mensagem não pode estar vazia.")

        if autor_id is None:
            raise ValueError("Não foi possível identificar o usuário responsável.")

        if isinstance(autor_id, str):
            autor_id = ObjectId(autor_id)

        gmail = conectar_gmail()

        # Recupera todas as mensagens da conversa no Gmail.
        thread = gmail.users().threads().get(
            userId="me",
            id=thread_id,
            format="full"
        ).execute()

        mensagens_thread = thread.get("messages", [])

        if not mensagens_thread:
            raise Exception("A conversa não possui mensagens.")

        # Identifica a mensagem mais recente.
        ultima_mensagem = max(
            mensagens_thread,
            key=lambda item: int(item.get("internalDate", 0))
        )

        headers = {
            item["name"].lower(): item["value"]
            for item in ultima_mensagem.get("payload", {}).get("headers", [])
        }

        # Recupera o endereço da conta institucional.
        perfil = gmail.users().getProfile(
            userId="me"
        ).execute()

        email_proprio = perfil.get("emailAddress", "").strip().lower()

        if not email_proprio:
            raise Exception(
                "Não foi possível identificar o endereço da conta institucional."
            )

        # Identifica os participantes externos em todas as mensagens.
        participantes = set()

        padrao_email = (
            r"[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+"
            r"@[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?"
            r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?)+"
        )

        for mensagem_gmail in mensagens_thread:

            headers_mensagem = {
                item["name"].lower(): item["value"]
                for item in mensagem_gmail.get("payload", {}).get("headers", [])
            }

            campos = [
                headers_mensagem.get("from", ""),
                headers_mensagem.get("to", ""),
                headers_mensagem.get("cc", ""),
                headers_mensagem.get("reply-to", "")
            ]

            for campo in campos:

                enderecos = re.findall(
                    padrao_email,
                    campo,
                    flags=re.IGNORECASE
                )

                for endereco in enderecos:

                    endereco = endereco.strip().lower()

                    if endereco and endereco != email_proprio:
                        participantes.add(endereco)

        destinatarios = sorted(participantes)

        if not destinatarios:
            raise Exception(
                "Não foram encontrados participantes externos na conversa."
            )

        # Preserva o assunto e os cabeçalhos da conversa original.
        assunto_original = headers.get("subject", "")

        assunto_resposta = (
            assunto_original
            if assunto_original.lower().startswith("re:")
            else f"Re: {assunto_original}"
        )

        message_id_original = headers.get("message-id", "")
        referencias = headers.get("references", "").strip()

        if message_id_original and message_id_original not in referencias:
            referencias = f"{referencias} {message_id_original}".strip()

        # Monta a resposta vinculada à conversa original.
        email = MIMEText(mensagem, "plain", "utf-8")
        email["To"] = ", ".join(destinatarios)
        email["Subject"] = assunto_resposta

        if message_id_original:
            email["In-Reply-To"] = message_id_original

        if referencias:
            email["References"] = referencias

        mensagem_codificada = base64.urlsafe_b64encode(
            email.as_bytes()
        ).decode("utf-8")

        # Envia a resposta pelo Gmail.
        resposta = gmail.users().messages().send(
            userId="me",
            body={
                "raw": mensagem_codificada,
                "threadId": thread_id
            }
        ).execute()

        novo_message_id = resposta.get("id")

        if not novo_message_id:
            raise Exception(
                "O Gmail não retornou o identificador da mensagem."
            )

    except Exception as erro:
        return {
            "sucesso": False,
            "enviado": False,
            "registrado": False,
            "erro": str(erro)
        }

    try:
        # Registra a resposta na conversa correspondente do projeto.
        db_ieb_selecao = conectar_mongo_ieb_selecao()
        col_projetos = db_ieb_selecao["projetos"]

        resultado = col_projetos.update_one(
            {
                "_id": projeto_id,
                "conversas.gmail_thread_id": thread_id
            },
            {
                "$push": {
                    "conversas.$.mensagens": {
                        "id": novo_message_id,
                        "autor_id": autor_id
                    }
                }
            }
        )

        if resultado.matched_count == 0:
            return {
                "sucesso": False,
                "enviado": True,
                "registrado": False,
                "erro": (
                    "A resposta foi enviada, mas a conversa "
                    "não foi encontrada no MongoDB."
                )
            }

        return {
            "sucesso": True,
            "enviado": True,
            "registrado": True,
            "gmail_thread_id": thread_id,
            "gmail_message_id": novo_message_id
        }

    except Exception as erro:
        return {
            "sucesso": False,
            "enviado": True,
            "registrado": False,
            "gmail_thread_id": thread_id,
            "gmail_message_id": novo_message_id,
            "erro": str(erro)
        }




# def responder_email_gmail(projeto_id, thread_id, mensagem, autor_id):
#     """Envia uma resposta e registra seu identificador e autor na conversa."""

#     import base64
#     from bson import ObjectId
#     from email.mime.text import MIMEText
#     from email.utils import getaddresses

#     try:
#         # Valida os dados da resposta.
#         if not mensagem.strip():
#             raise ValueError("A mensagem não pode estar vazia.")

#         if autor_id is None:
#             raise ValueError("Não foi possível identificar o usuário responsável.")

#         if isinstance(autor_id, str):
#             autor_id = ObjectId(autor_id)

#         gmail = conectar_gmail()

#         # Recupera a conversa existente no Gmail.
#         thread = gmail.users().threads().get(
#             userId="me",
#             id=thread_id,
#             format="full"
#         ).execute()

#         mensagens_thread = thread.get("messages", [])

#         if not mensagens_thread:
#             raise Exception("A conversa não possui mensagens.")

#         # Identifica a mensagem mais recente.
#         ultima_mensagem = max(
#             mensagens_thread,
#             key=lambda item: int(item.get("internalDate", 0))
#         )

#         payload = ultima_mensagem.get("payload", {})

#         headers = {
#             item["name"].lower(): item["value"]
#             for item in payload.get("headers", [])
#         }







#         # Recupera o endereço da conta institucional.
#         perfil = gmail.users().getProfile(
#             userId="me"
#         ).execute()

#         email_proprio = perfil.get("emailAddress", "").strip().lower()



#         # Identifica todos os participantes externos da conversa.
#         participantes = set()

#         for mensagem_gmail in mensagens_thread:

#             headers_mensagem = {
#                 item["name"].lower(): item["value"]
#                 for item in mensagem_gmail.get("payload", {}).get("headers", [])
#             }

#             campos = [
#                 headers_mensagem.get("from", ""),
#                 headers_mensagem.get("to", ""),
#                 headers_mensagem.get("cc", ""),
#                 headers_mensagem.get("reply-to", "")
#             ]

#             for _, endereco in getaddresses(campos):

#                 endereco = endereco.strip().lower()

#                 if endereco and endereco != email_proprio:
#                     participantes.add(endereco)

#         destinatarios = sorted(participantes)



#         if not destinatarios:
#             raise Exception(
#                 "Não foram encontrados participantes externos na conversa."
#             )

#         # Preserva o assunto e os cabeçalhos da conversa original.
#         assunto_original = headers.get("subject", "")

#         assunto_resposta = (
#             assunto_original
#             if assunto_original.lower().startswith("re:")
#             else f"Re: {assunto_original}"
#         )

#         message_id_original = headers.get("message-id", "")
#         referencias = headers.get("references", "").strip()

#         if message_id_original and message_id_original not in referencias:
#             referencias = f"{referencias} {message_id_original}".strip()

#         # Monta e envia a resposta vinculada à conversa.
#         email = MIMEText(mensagem, "plain", "utf-8")
#         email["To"] = ", ".join(destinatarios)
#         email["Subject"] = assunto_resposta

#         if message_id_original:
#             email["In-Reply-To"] = message_id_original

#         if referencias:
#             email["References"] = referencias

#         mensagem_codificada = base64.urlsafe_b64encode(
#             email.as_bytes()
#         ).decode("utf-8")

#         resposta = gmail.users().messages().send(
#             userId="me",
#             body={
#                 "raw": mensagem_codificada,
#                 "threadId": thread_id
#             }
#         ).execute()

#         novo_message_id = resposta.get("id")

#         if not novo_message_id:
#             raise Exception("O Gmail não retornou o identificador da mensagem.")

#     except Exception as erro:
#         return {
#             "sucesso": False,
#             "enviado": False,
#             "registrado": False,
#             "erro": str(erro)
#         }

#     try:
#         # Registra a resposta na conversa correspondente do projeto.
#         db_ieb_selecao = conectar_mongo_ieb_selecao()
#         col_projetos = db_ieb_selecao["projetos"]

#         resultado = col_projetos.update_one(
#             {
#                 "_id": projeto_id,
#                 "conversas.gmail_thread_id": thread_id
#             },
#             {
#                 "$push": {
#                     "conversas.$.mensagens": {
#                         "id": novo_message_id,
#                         "autor_id": autor_id
#                     }
#                 }
#             }
#         )

#         if resultado.matched_count == 0:
#             return {
#                 "sucesso": False,
#                 "enviado": True,
#                 "registrado": False,
#                 "erro": "A resposta foi enviada, mas a conversa não foi encontrada no MongoDB."
#             }

#         return {
#             "sucesso": True,
#             "enviado": True,
#             "registrado": True,
#             "gmail_thread_id": thread_id,
#             "gmail_message_id": novo_message_id
#         }

#     except Exception as erro:
#         return {
#             "sucesso": False,
#             "enviado": True,
#             "registrado": False,
#             "gmail_thread_id": thread_id,
#             "gmail_message_id": novo_message_id,
#             "erro": str(erro)
#         }



def extrair_anexos_gmail(payload):
    """Identifica os anexos presentes na estrutura de uma mensagem Gmail."""

    anexos = []

    def percorrer_partes(parte):
        nome = parte.get("filename", "")
        corpo = parte.get("body", {})
        attachment_id = corpo.get("attachmentId")

        # Registra arquivos que possuem identificador de anexo no Gmail.
        if nome and attachment_id:
            anexos.append({
                "nome": nome,
                "mime_type": parte.get("mimeType", "application/octet-stream"),
                "attachment_id": attachment_id,
                "tamanho": corpo.get("size", 0)
            })

        # Percorre também as partes internas de mensagens multipart.
        for subparte in parte.get("parts", []):
            percorrer_partes(subparte)

    percorrer_partes(payload)

    return anexos





def recuperar_anexo_gmail(message_id, attachment_id):
    """Recupera o conteúdo de um anexo diretamente da API Gmail."""

    import base64

    try:
        gmail = conectar_gmail()

        resposta = gmail.users().messages().attachments().get(
            userId="me",
            messageId=message_id,
            id=attachment_id
        ).execute()

        dados = resposta.get("data", "")

        # Decodifica o conteúdo codificado em Base64 URL-safe.
        dados += "=" * (-len(dados) % 4)
        arquivo = base64.urlsafe_b64decode(dados)

        return {
            "sucesso": True,
            "arquivo": arquivo,
            "erro": None
        }

    except Exception as erro:
        return {
            "sucesso": False,
            "arquivo": None,
            "erro": str(erro)
        }






def remover_historico_resposta(texto):
    """Remove o histórico de mensagens anteriores do corpo de uma resposta."""

    if not texto:
        return texto

    # Identifica separadores de respostas do Gmail em português e inglês.
    padroes = [
        r"\bEm\s+[\s\S]{1,1500}?\bescreveu\s*:",
        r"\bOn\s+[\s\S]{1,1500}?\bwrote\s*:",
        r"(?im)^[- ]*Original Message[- ]*$",
        r"(?im)^[- ]*Mensagem original[- ]*$",
        r"(?im)^De:\s+.+$"
    ]

    # Interrompe o conteúdo no primeiro separador encontrado.
    for padrao in padroes:

        resultado = re.search(
            padrao,
            texto,
            flags=re.IGNORECASE
        )

        if resultado:
            texto = texto[:resultado.start()]
            break

    # Remove linhas de citação iniciadas pelo sinal de maior.
    linhas = texto.splitlines()
    linhas_limpas = []

    for linha in linhas:

        if linha.lstrip().startswith(">"):
            break

        linhas_limpas.append(linha)

    return "\n".join(linhas_limpas).strip()





def sincronizar_conversas_gmail(projeto_id):
    """Sincroniza as mensagens das conversas registradas no projeto."""

    try:
        # Recupera as conversas registradas no projeto.
        db_ieb_selecao = conectar_mongo_ieb_selecao()
        col_projetos = db_ieb_selecao["projetos"]

        projeto = col_projetos.find_one(
            {"_id": projeto_id},
            {"conversas": 1}
        )

        if not projeto:
            return {
                "sucesso": False,
                "conversas_consultadas": 0,
                "mensagens_novas": 0,
                "erros": ["Projeto não encontrado no MongoDB."]
            }

        conversas_registradas = projeto.get("conversas", [])

        if not conversas_registradas:
            return {
                "sucesso": True,
                "conversas_consultadas": 0,
                "mensagens_novas": 0,
                "erros": []
            }

        gmail = conectar_gmail()

        conversas_consultadas = 0
        total_mensagens_novas = 0
        erros = []

        # Consulta as conversas previamente registradas.
        for conversa in conversas_registradas:

            thread_id = conversa.get("gmail_thread_id")

            if not thread_id:
                continue

            try:
                thread = gmail.users().threads().get(
                    userId="me",
                    id=thread_id,
                    format="minimal"
                ).execute()

                conversas_consultadas += 1

                # Identifica os IDs das mensagens já armazenadas.
                ids_registrados = {
                    item.get("id")
                    for item in conversa.get("mensagens", [])
                    if item.get("id")
                }

                # Identifica as mensagens ainda não registradas.
                mensagens_novas = [
                    {
                        "id": mensagem["id"],
                        "autor_id": None
                    }
                    for mensagem in thread.get("messages", [])
                    if (
                        mensagem.get("id")
                        and mensagem["id"] not in ids_registrados
                    )
                ]

                if mensagens_novas:

                    # Acrescenta somente as novas mensagens à conversa.
                    resultado = col_projetos.update_one(
                        {
                            "_id": projeto_id,
                            "conversas.gmail_thread_id": thread_id
                        },
                        {
                            "$push": {
                                "conversas.$.mensagens": {
                                    "$each": mensagens_novas
                                }
                            }
                        }
                    )

                    if resultado.matched_count:
                        total_mensagens_novas += len(mensagens_novas)
                    else:
                        erros.append(
                            f"Não foi possível atualizar a conversa {thread_id}."
                        )

            except Exception as erro_thread:
                erros.append(
                    f"Erro na conversa {thread_id}: {str(erro_thread)}"
                )

        return {
            "sucesso": len(erros) == 0,
            "conversas_consultadas": conversas_consultadas,
            "mensagens_novas": total_mensagens_novas,
            "erros": erros
        }

    except Exception as erro:
        return {
            "sucesso": False,
            "conversas_consultadas": 0,
            "mensagens_novas": 0,
            "erros": [str(erro)]
        }




def enviar_email_gmail(
    projeto_id,
    destinatarios,
    assunto,
    mensagem,
    autor_id
):
    """Envia uma mensagem e registra a conversa no documento do projeto."""

    import base64
    from email.mime.text import MIMEText
    from bson import ObjectId

    try:
        # Valida o identificador do autor.
        if autor_id is None:
            return {
                "sucesso": False,
                "enviado": False,
                "registrado": False,
                "erro": "Não foi possível identificar o usuário responsável."
            }

        if isinstance(autor_id, str):
            autor_id = ObjectId(autor_id)

        # Normaliza os endereços e remove valores vazios e duplicados.
        destinatarios = list(dict.fromkeys(
            str(email).strip()
            for email in destinatarios
            if email and str(email).strip()
        ))

        if not destinatarios:
            return {
                "sucesso": False,
                "enviado": False,
                "registrado": False,
                "erro": "Nenhum destinatário informado."
            }

        # Obtém o serviço autenticado do Gmail.
        gmail = conectar_gmail()

        # Monta uma única mensagem para todos os destinatários.
        email = MIMEText(mensagem, "plain", "utf-8")
        email["To"] = ", ".join(destinatarios)
        email["Subject"] = assunto

        mensagem_codificada = base64.urlsafe_b64encode(
            email.as_bytes()
        ).decode("utf-8")

        # Envia a mensagem pela conta institucional.
        resposta = gmail.users().messages().send(
            userId="me",
            body={"raw": mensagem_codificada}
        ).execute()

        thread_id = resposta.get("threadId")
        message_id = resposta.get("id")

        if not thread_id or not message_id:
            return {
                "sucesso": False,
                "enviado": True,
                "registrado": False,
                "erro": "O Gmail não retornou os identificadores esperados."
            }

    except Exception as erro:
        return {
            "sucesso": False,
            "enviado": False,
            "registrado": False,
            "erro": str(erro)
        }

    try:
        # Registra a conversa e a primeira mensagem no projeto.
        db_ieb_selecao = conectar_mongo_ieb_selecao()
        col_projetos = db_ieb_selecao["projetos"]

        resultado = col_projetos.update_one(
            {"_id": projeto_id},
            {
                "$push": {
                    "conversas": {
                        "gmail_thread_id": thread_id,
                        "mensagens": [
                            {
                                "id": message_id,
                                "autor_id": autor_id
                            }
                        ]
                    }
                }
            }
        )

        if resultado.matched_count == 0:
            return {
                "sucesso": False,
                "enviado": True,
                "registrado": False,
                "erro": "E-mail enviado, mas o projeto não foi encontrado no MongoDB."
            }

        return {
            "sucesso": True,
            "enviado": True,
            "registrado": True,
            "gmail_thread_id": thread_id,
            "gmail_message_id": message_id
        }

    except Exception as erro:
        return {
            "sucesso": False,
            "enviado": True,
            "registrado": False,
            "gmail_thread_id": thread_id,
            "gmail_message_id": message_id,
            "erro": str(erro)
        }







def consultar_conversas_gmail(projeto_id):
    """Consulta as conversas do Gmail e identifica os autores das mensagens."""

    import base64
    from datetime import datetime, timezone

    def extrair_corpo(payload):
        """Extrai o conteúdo textual de uma mensagem."""

        mime_type = payload.get("mimeType", "")
        dados = payload.get("body", {}).get("data")

        if dados and mime_type in ("text/plain", "text/html"):
            conteudo = base64.urlsafe_b64decode(dados).decode(
                "utf-8",
                errors="replace"
            )
            return mime_type, conteudo

        partes = payload.get("parts", [])

        # Prioriza conteúdo em texto simples.
        for parte in partes:
            if parte.get("mimeType") == "text/plain":
                resultado = extrair_corpo(parte)
                if resultado[1]:
                    return resultado

        # Utiliza HTML quando não houver conteúdo em texto simples.
        for parte in partes:
            if parte.get("mimeType") == "text/html":
                resultado = extrair_corpo(parte)
                if resultado[1]:
                    return resultado

        # Percorre estruturas multipart aninhadas.
        for parte in partes:
            if parte.get("mimeType", "").startswith("multipart/"):
                resultado = extrair_corpo(parte)
                if resultado[1]:
                    return resultado

        return None, ""

    def recuperar_nome_autor(autor_id):
        """Recupera o nome do usuário pelo identificador armazenado."""

        if autor_id is None:
            return None

        pessoa = col_pessoas.find_one(
            {"_id": autor_id},
            {"nome_completo": 1}
        )

        if pessoa:
            return pessoa.get(
                "nome_completo",
                "Usuário não identificado"
            )

        return "Usuário não identificado"

    try:
        # Recupera as conversas registradas no projeto.
        db_ieb_selecao = conectar_mongo_ieb_selecao()
        col_projetos = db_ieb_selecao["projetos"]
        col_pessoas = db_ieb_selecao["pessoas"]

        projeto = col_projetos.find_one(
            {"_id": projeto_id},
            {"conversas": 1}
        )

        if not projeto:
            return {
                "sucesso": False,
                "conversas": [],
                "erro": "Projeto não encontrado no MongoDB."
            }

        conversas_registradas = projeto.get("conversas", [])

        if not conversas_registradas:
            return {
                "sucesso": True,
                "conversas": [],
                "erro": None
            }

        gmail = conectar_gmail()
        conversas = []

        # Consulta exclusivamente as conversas registradas no projeto.
        for conversa_registrada in conversas_registradas:

            thread_id = conversa_registrada.get("gmail_thread_id")

            if not thread_id:
                continue

            registros_mensagens = {
                item["id"]: item
                for item in conversa_registrada.get("mensagens", [])
                if item.get("id")
            }

            thread = gmail.users().threads().get(
                userId="me",
                id=thread_id,
                format="full"
            ).execute()

            mensagens = []

            for mensagem in thread.get("messages", []):

                payload = mensagem.get("payload", {})

                headers = {
                    item["name"].lower(): item["value"]
                    for item in payload.get("headers", [])
                }

                mime_type, corpo = extrair_corpo(payload)

                # Formata a data e a hora da mensagem.
                data_mensagem = mensagem.get("internalDate")

                if data_mensagem:
                    data_mensagem = datetime.fromtimestamp(
                        int(data_mensagem) / 1000,
                        tz=timezone.utc
                    ).astimezone().strftime("%d/%m/%Y %H:%M")
                else:
                    data_mensagem = headers.get("date", "")

                # Remove o histórico citado em mensagens de texto simples.
                if mime_type == "text/plain":
                    corpo = remover_historico_resposta(corpo)

                # Reúne os destinatários dos cabeçalhos To e Cc.
                destinatarios = ", ".join(
                    endereco
                    for endereco in [
                        headers.get("to", ""),
                        headers.get("cc", "")
                    ]
                    if endereco
                )

                gmail_message_id = mensagem.get("id")

                registro_mensagem = registros_mensagens.get(
                    gmail_message_id,
                    {}
                )

                autor_id = registro_mensagem.get("autor_id")

                autor_mensagem = recuperar_nome_autor(autor_id)

                lida = registro_mensagem.get("lida", False)

                mensagens.append({
                    "gmail_message_id": gmail_message_id,
                    "remetente": headers.get("from", ""),
                    "destinatario": headers.get("to", ""),
                    "destinatarios": destinatarios,
                    "assunto": headers.get("subject", ""),
                    "data_mensagem": data_mensagem,
                    "corpo": corpo,
                    "tipo_conteudo": mime_type,
                    "autor_nome": autor_mensagem,
                    "anexos": extrair_anexos_gmail(payload),
                    "lida": lida,
                })

            conversas.append({
                "gmail_thread_id": thread_id,
                "mensagens": mensagens
            })

        return {
            "sucesso": True,
            "conversas": conversas,
            "erro": None
        }

    except Exception as erro:
        return {
            "sucesso": False,
            "conversas": [],
            "erro": str(erro)
        }










@st.cache_resource
def conectar_gmail():
    """Estabelece a conexão autenticada com a API Gmail."""

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    configuracao = st.secrets["gmail"]

    escopos = [
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.send",
    ]

    credenciais = Credentials(
        token=None,
        refresh_token=configuracao["refresh_token"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=configuracao["client_id"],
        client_secret=configuracao["client_secret"],
        scopes=escopos,
    )

    credenciais.refresh(Request())

    servico = build(
        "gmail",
        "v1",
        credentials=credenciais,
        cache_discovery=False,
    )

    return servico






# ###########################################################################################

def enviar_email(
    corpo_html: str,
    destinatarios: list[str],
    assunto: str,
    nome_remetente: str = "IEB - Seleção de Projetos"
):
    """
    Envia e-mail em HTML usando configurações do st.secrets
    """

    smtp_server = st.secrets["senhas"]["smtp_server"]
    port = st.secrets["senhas"]["port"]
    endereco_email = st.secrets["senhas"]["endereco_email"]
    senha_email = st.secrets["senhas"]["senha_email"]

    msg = MIMEMultipart()
    msg["From"] = formataddr((nome_remetente, endereco_email))
    msg["To"] = ", ".join(destinatarios)
    msg["Subject"] = assunto

    msg.attach(MIMEText(corpo_html, "html"))

    try:
        with smtplib.SMTP(smtp_server, port) as server:
            server.starttls()
            server.login(endereco_email, senha_email)
            server.send_message(msg)
        return True

    except Exception as e:
        print(f"Erro ao enviar e-mail: {e}")
        return False








def renderizar_tag_css(tag):
    """Renderiza uma tag individual com sua cor cadastrada."""

    nome = tag.get("nome", "")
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
            white-space: nowrap;
        ">
            {nome}
        </span>
        """,
        unsafe_allow_html=True
    )





def configurar_containers_cinza():
    """
    Configura o arredondamento e o espaçamento interno dos containers.
    """

    st.markdown("""
        <style>
            /* Containers personalizados */
            div[data-testid="stVerticalBlock"][class*="st-key-container_cinza"] {
                border-radius: 0.5rem !important;
                padding: 1rem !important;
                box-sizing: border-box;
                box-shadow: 0 4px 8px 0 rgba(0, 0, 0, 0.1);
                # box-shadow: 0 4px 8px 0 rgba(0, 0, 0, 0.1), 0 6px 20px 0 rgba(0, 0, 0, 0.1);

            }
        </style>
    """, unsafe_allow_html=True)

def container_cinza(width="stretch"):
    """
    Cria um container com fundo personalizado, borda e largura configurável.
    """

    return st_yled.container(
        key=f"container_cinza_{uuid4().hex}",
        width=width,
        background_color="#fefefe",
        border_style="solid",
        border_color="#d0d0d0",
        border_width="1px",
    )




def formatar_valor_brasileiro(valor):
    """
    Formata um valor numérico no padrão brasileiro, com duas casas decimais.
    """

    valor = float(valor or 0)

    return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def converter_valor_brasileiro(valor_texto):
    """
    Converte um valor monetário no padrão brasileiro para float.
    Aceita valores como 1234,56 e 1.234,56.
    """

    valor_texto = valor_texto.strip()

    if not valor_texto:
        raise ValueError("Informe o valor do edital.")

    # Valida o padrão brasileiro, com até duas casas decimais
    padrao = r"^(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{1,2})?$"

    if not re.fullmatch(padrao, valor_texto):
        raise ValueError(
            "Informe um valor válido. Insira somente números."
        )

    valor = float(
        valor_texto.replace(".", "").replace(",", ".")
    )

    # Garante duas casas decimais na precisão monetária
    return round(valor, 2)


@st.cache_resource
def conectar_mongo_ieb_selecao():
    # CONEXÃO LOCAL
    cliente = MongoClient(st.secrets["senhas"]["senha_mongo_ieb_selecao"])
    db_ieb_selecao = cliente["ieb_selecao"] 
    return db_ieb_selecao




