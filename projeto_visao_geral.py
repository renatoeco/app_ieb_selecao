import streamlit as st
from bson import ObjectId
import re

from funcoes_auxiliares import conectar_mongo_ieb_selecao





###########################################################################################################
# CONEXÃO COM O MONGODB
###########################################################################################################

db_ieb_selecao = conectar_mongo_ieb_selecao()
col_projetos = db_ieb_selecao["projetos"]
col_editais = db_ieb_selecao["editais"]
col_pessoas = db_ieb_selecao["pessoas"]


###########################################################################################################
# NAVEGAÇÃO
###########################################################################################################

st.logo("images/logo_selecao.png", size="large")



# IDENTIFICAÇÃO DO USUÁRIO

# Recupera o identificador do usuário logado.
id_usuario = st.session_state.get("id_usuario")

if isinstance(id_usuario, str):
    resultado_id = re.search(r"[0-9a-fA-F]{24}", id_usuario)

    if resultado_id:
        id_usuario = ObjectId(resultado_id.group())
    else:
        id_usuario = None

tipo_usuario = st.session_state.get("tipo_usuario", "")

# Recupera o documento do usuário conectado.
documento_pessoa = col_pessoas.find_one(
    {"_id": id_usuario}
) if id_usuario else None


# SIDEBAR

with st.sidebar:


    # Botão para voltar para  Home
    if st.button(
        "Voltar para Home",
        icon=":material/home:",
        type="secondary",
        width="stretch"
    ):

        if tipo_usuario == "admin":
        
            st.session_state["pagina_atual"] = "home_admin"

        elif tipo_usuario == "equipe":
        
            st.session_state["pagina_atual"] = "home_equipe"

        elif tipo_usuario == "avaliador":
        
            st.session_state["pagina_atual"] = "home_avaliador"

        st.session_state.pop("edital_selecionado", None)
        st.rerun()



    # Botão de voltar para o Edital
    if st.button(
        "Voltar para o Edital", 
        icon=":material/campaign:",
        width="stretch"
        ):
        st.session_state["pagina_atual"] = "ver_projetos"
        st.rerun()














###########################################################################################################
# FUNÇÕES AUXILIARES
###########################################################################################################






###########################################################################################################
# RECUPERAÇÃO DO PROJETO
###########################################################################################################

# Recupera os dados do projeto carregados no session_state.
projeto = st.session_state.get("projeto_atual")








if not projeto:

    st.warning("Nenhum projeto foi selecionado.")

else:

    ###########################################################################################################
    # IDENTIFICAÇÃO DO DOCUMENTO NO MONGODB
    ###########################################################################################################

    # Recupera o identificador do projeto no MongoDB.
    projeto_id = projeto.get("_id")

    if isinstance(projeto_id, str):
        projeto_id = ObjectId(projeto_id)

    if not projeto_id:

        st.error("Não foi possível identificar o projeto no MongoDB.")

    else:

        # Localiza o documento no MongoDB utilizando o identificador do projeto.
        documento_mongo = col_projetos.find_one(
            {"_id": projeto_id}
        )

        if not documento_mongo:

            st.error("Projeto não encontrado no MongoDB.")

        else:

            # O identificador do MongoDB será utilizado nas operações seguintes.
            projeto_id = documento_mongo["_id"]


            ###########################################################################################################
            # RECUPERAÇÃO DO EDITAL E DOS ESTÁGIOS
            ###########################################################################################################

            # Recupera o identificador do edital vinculado ao projeto.
            id_edital = documento_mongo.get("id_edital")



            if isinstance(id_edital, str):
                id_edital = ObjectId(id_edital)

            # Recupera o documento do edital pelo identificador.
            documento_edital = col_editais.find_one(
                {"_id": id_edital}
            ) if id_edital else None

            if not documento_edital:

                st.error("Edital não encontrado.")

            else:

                # Organiza os estágios conforme a ordem definida no edital.
                estagios = sorted(
                    documento_edital.get("estagios", []),
                    key=lambda item: item.get("ordem_estagio", 0)
                )


                # Localiza as atribuições do usuário no edital atual.
                atribuicao_edital = next(
                    (
                        edital
                        for edital in documento_pessoa.get("editais", [])
                        if edital.get("id_edital") == str(id_edital)
                    ),
                    {}
                ) if documento_pessoa else {}



                ###########################################################################################################
                # Navegação entre os estágios do edital.
                ###########################################################################################################

                with st.sidebar:

                    abas_estagios = st.tabs(
                        [
                            f":material/description: {estagio.get('nome_estagio', 'Estágio')}"
                            for estagio in estagios
                        ]
                    )

                    # Exibe as perguntas correspondentes a cada estágio.
                    for aba, estagio in zip(abas_estagios, estagios):



                        with aba:

                            # Verifica se o usuário está atribuído ao projeto no estágio atual.
                            atribuicao_estagio = next(
                                (
                                    item
                                    for item in atribuicao_edital.get("estagios", [])
                                    if item.get("id_estagio") == estagio.get("id")
                                ),
                                {}
                            )

                            pode_editar = str(projeto_id) in atribuicao_estagio.get("projetos", [])


                            perguntas = sorted(
                                estagio.get("perguntas_estagio", []),
                                key=lambda item: item.get("ordem", 0)
                            )





                            # Recupera todas as respostas registradas para o estágio atual.
                            respostas_estagios = [
                                item
                                for item in documento_mongo.get("respostas_estagios", [])
                                if item.get("id_estagio") == estagio.get("id")
                            ]

                            # Organiza as respostas por pergunta, identificando cada respondente.
                            respostas_por_pergunta = {}

                            for resposta_estagio in respostas_estagios:

                                id_usuario_resposta = resposta_estagio.get("id_usuario")

                                pessoa_resposta = None

                                if id_usuario_resposta:
                                    try:
                                        pessoa_resposta = col_pessoas.find_one(
                                            {"_id": ObjectId(str(id_usuario_resposta))},
                                            {"nome_completo": 1}
                                        )
                                    except Exception:
                                        pessoa_resposta = None

                                nome_respondente = (
                                    pessoa_resposta.get("nome_completo")
                                    if pessoa_resposta
                                    else "Usuário não identificado"
                                )

                                for resposta in resposta_estagio.get("respostas", []):

                                    id_pergunta = resposta.get("id_pergunta")

                                    respostas_por_pergunta.setdefault(
                                        id_pergunta,
                                        []
                                    ).append({
                                        "nome": nome_respondente,
                                        "resposta": resposta.get("resposta")
                                    })







                            if not perguntas:

                                st.caption("Nenhuma pergunta cadastrada neste estágio.")


                            # Modo edição
                            elif pode_editar:

                                with st.form(
                                    key=f"form_estagio_{projeto_id}_{estagio.get('id')}"
                                ):

                                    for pergunta in perguntas:

                                        id_pergunta = pergunta.get("id")
                                        texto_pergunta = pergunta.get("pergunta", "")
                                        tipo_pergunta = pergunta.get("tipo")

                                        # Recupera somente as respostas do usuário atual.
                                        id_usuario_atual = str(st.session_state.get("id_usuario"))

                                        resposta_estagio_usuario = next(
                                            (
                                                item
                                                for item in respostas_estagios
                                                if item.get("id_usuario") == id_usuario_atual
                                            ),
                                            {}
                                        )

                                        respostas_usuario = {
                                            item.get("id_pergunta"): item.get("resposta")
                                            for item in resposta_estagio_usuario.get("respostas", [])
                                        }

                                        resposta_salva = respostas_usuario.get(id_pergunta)

                                        if tipo_pergunta == "texto_curto":

                                            st.text_input(
                                                texto_pergunta,
                                                value=resposta_salva if isinstance(resposta_salva, str) else "",
                                                key=f"resposta_{projeto_id}_{estagio.get('id')}_{id_pergunta}"
                                            )

                                        elif tipo_pergunta == "texto_longo":

                                            st.text_area(
                                                texto_pergunta,
                                                value=resposta_salva if isinstance(resposta_salva, str) else "",
                                                key=f"resposta_{projeto_id}_{estagio.get('id')}_{id_pergunta}"
                                            )

                                        elif tipo_pergunta == "numero":

                                            st.number_input(
                                                texto_pergunta,
                                                value=resposta_salva if isinstance(resposta_salva, (int, float)) else 0.0,
                                                key=f"resposta_{projeto_id}_{estagio.get('id')}_{id_pergunta}"
                                            )

                                        elif tipo_pergunta == "multipla_escolha":

                                            opcoes = pergunta.get("opcoes", [])

                                            st.multiselect(
                                                texto_pergunta,
                                                options=opcoes,
                                                default=resposta_salva if isinstance(resposta_salva, list) else [],
                                                key=f"resposta_{projeto_id}_{estagio.get('id')}_{id_pergunta}"
                                            )

                                        elif tipo_pergunta == "escolha_unica":

                                            opcoes = pergunta.get("opcoes", [])

                                            st.radio(
                                                texto_pergunta,
                                                options=opcoes,
                                                index=opcoes.index(resposta_salva)
                                                if resposta_salva in opcoes else None,
                                                key=f"resposta_{projeto_id}_{estagio.get('id')}_{id_pergunta}"
                                            )

                                        elif tipo_pergunta == "titulo":

                                            st.title(texto_pergunta)

                                        elif tipo_pergunta == "subtitulo":

                                            st.subheader(texto_pergunta)

                                        elif tipo_pergunta == "paragrafo":

                                            st.markdown(texto_pergunta)

                                    salvar = st.form_submit_button("Salvar respostas")


                                    if salvar:

                                        # Recupera as respostas preenchidas no formulário.
                                        respostas_novas = []

                                        for pergunta in perguntas:

                                            tipo_pergunta = pergunta.get("tipo")

                                            # Ignora os elementos que possuem apenas conteúdo informativo.
                                            if tipo_pergunta in ["titulo", "subtitulo", "paragrafo"]:
                                                continue

                                            id_pergunta = pergunta.get("id")

                                            chave_resposta = (
                                                f"resposta_{projeto_id}_{estagio.get('id')}_{id_pergunta}"
                                            )

                                            resposta = st.session_state.get(chave_resposta)

                                            respostas_novas.append({
                                                "id_pergunta": id_pergunta,
                                                "resposta": resposta
                                            })

                                        # Recupera a versão mais recente do documento do projeto.
                                        documento_atualizado = col_projetos.find_one(
                                            {"_id": projeto_id}
                                        )

                                        respostas_estagios = documento_atualizado.get(
                                            "respostas_estagios", []
                                        )

                                        # Identifica o usuário responsável pelas respostas.
                                        id_usuario = str(st.session_state.get("id_usuario"))

                                        # Substitui somente as respostas do estágio atual e do usuário atual.
                                        respostas_estagios = [
                                            item
                                            for item in respostas_estagios
                                            if not (
                                                item.get("id_estagio") == estagio.get("id")
                                                and item.get("id_usuario") == id_usuario
                                            )
                                        ]

                                        # Registra as respostas do usuário para o estágio atual.
                                        respostas_estagios.append({
                                            "id_estagio": estagio.get("id"),
                                            "id_usuario": id_usuario,
                                            "respostas": respostas_novas
                                        })

                                        # Atualiza as respostas no MongoDB.
                                        resultado = col_projetos.update_one(
                                            {"_id": projeto_id},
                                            {
                                                "$set": {
                                                    "respostas_estagios": respostas_estagios
                                                }
                                            }
                                        )

                                        if resultado.modified_count > 0 or resultado.matched_count > 0:
                                            st.toast(
                                                "Respostas salvas com sucesso!",
                                                icon=":material/check:",
                                                duration=6
                                                )
                                        else:
                                            st.error("Não foi possível salvar as respostas.")


                            # Modo visualização
                            else:

                                for pergunta in perguntas:

                                    id_pergunta = pergunta.get("id")
                                    texto_pergunta = pergunta.get("pergunta", "")
                                    tipo_pergunta = pergunta.get("tipo")

                                    if tipo_pergunta == "titulo":

                                        st.title(texto_pergunta)

                                    elif tipo_pergunta == "subtitulo":

                                        st.subheader(texto_pergunta)

                                    elif tipo_pergunta == "paragrafo":

                                        st.markdown(texto_pergunta)

                                    else:

                                        st.write(f"**{texto_pergunta}**")

                                        respostas_pergunta = respostas_por_pergunta.get(
                                            id_pergunta,
                                            []
                                        )

                                        if respostas_pergunta:

                                            for item in respostas_pergunta:

                                                nome = item.get("nome", "Usuário não identificado")
                                                resposta = item.get("resposta")

                                                if resposta is not None:
                                                    st.markdown(
                                                        f'<span style="color: #1e5aa6;">{nome}:</span> {resposta}',
                                                        unsafe_allow_html=True
                                                    )
                                                else:
                                                    st.caption(f"{nome}: Sem resposta registrada.")

                                        else:

                                            st.caption("Sem resposta registrada.")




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




            ###########################################################################################################
            # ABAS
            ###########################################################################################################

            aba_projeto, aba_anexos = st.tabs(
                [
                    ":material/description: Projeto",
                    ":material/attachment: Anexos",
                ],
                key="abas_projeto",
                on_change="rerun"
            )





            ###########################################################################################################
            # ABA 1 - PROJETO
            ###########################################################################################################

            with aba_projeto:

                # Campos já apresentados no cabeçalho.
                campos_cabecalho = [
                    "codigo_recebimento",
                    "Sigla da organização",
                    "Nome da organização",
                    "Nome do projeto"
                ]

                # Exibe os demais campos carregados do Google Sheets.
                campos_projeto = [
                    (campo, valor)
                    for campo, valor in projeto.items()
                    if campo not in campos_cabecalho
                    and valor is not None
                    and str(valor).strip().lower() not in ["", "nan", "none"]
                ]

                for campo, valor in campos_projeto:
                    st.write(f"**{campo}**: {valor}")

