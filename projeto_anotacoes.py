
import streamlit as st
from bson import ObjectId
from datetime import datetime
import re

from funcoes_auxiliares import (
    conectar_mongo_ieb_selecao,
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
# IDENTIFICAÇÃO DO USUÁRIO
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
# RECUPERAÇÃO DO PROJETO
###########################################################################################################

projeto = st.session_state.get("projeto_atual")

documento_mongo = None
documento_edital = None
documento_pessoa = None
projeto_id = None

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
            documento_edital = col_editais.find_one(
                {"_id": ObjectId(documento_mongo["id_edital"])}
            )

            if not documento_edital:
                st.error("Edital relacionado ao projeto não encontrado.")

            # Recupera os dados do usuário responsável pela avaliação.
            if id_usuario:
                documento_pessoa = col_pessoas.find_one(
                    {"_id": id_usuario}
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
# Navegação entre os estágios do edital.
###########################################################################################################

# Renderiza as perguntas dos estágios conforme as atribuições do usuário.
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
# DIÁLOGO DE CADASTRO E EDIÇÃO DE ANOTAÇÕES
###########################################################################################################

@st.dialog("Anotação", width="small")
def dialog_anotacao(anotacao=None):

    editando = anotacao is not None

    id_anotacao = (
        anotacao.get("_id_anotacao")
        if editando else None
    )

    chave_texto = (
        f"campo_texto_anotacao_{id_anotacao}"
        if editando else "campo_texto_anotacao_nova"
    )

    texto_atual = (
        anotacao.get("texto_anotacao", "")
        if editando else ""
    )

    texto = st.text_area(
        "Texto da anotação",
        value=texto_atual,
        height=180,
        key=chave_texto
    )

    if st.button(
        "Salvar",
        type="primary"
    ):

        if not texto.strip():

            st.warning("Informe o texto da anotação.")

        elif not id_usuario:

            st.error("Não foi possível identificar o usuário logado.")

        else:

            dados_anotacao = {
                "texto_anotacao": texto.strip(),
                "data_anotacao": datetime.now().strftime("%d/%m/%Y"),
                "autor_anotacao": id_usuario
            }

            if editando:

                # Restringe a edição ao administrador ou ao autor da anotação.
                if tipo_usuario == "admin":

                    filtro_edicao = {
                        "_id": projeto_id,
                        "anotacoes._id_anotacao": id_anotacao
                    }

                else:

                    filtro_edicao = {
                        "_id": projeto_id,
                        "anotacoes": {
                            "$elemMatch": {
                                "_id_anotacao": id_anotacao,
                                "autor_anotacao": id_usuario
                            }
                        }
                    }

                # Atualiza somente os campos da anotação selecionada.
                resultado = col_projetos.update_one(
                    filtro_edicao,
                    {
                        "$set": {
                            "anotacoes.$.texto_anotacao": dados_anotacao["texto_anotacao"],
                            "anotacoes.$.data_anotacao": dados_anotacao["data_anotacao"],
                            "anotacoes.$.autor_anotacao": dados_anotacao["autor_anotacao"]
                        }
                    }
                )

                if resultado.matched_count > 0:

                    st.toast(
                        "Anotação atualizada com sucesso!",
                        icon=":material/check_circle:"
                    )
                    st.rerun()

                else:

                    st.error(
                        "Não foi possível atualizar a anotação. "
                        "Verifique as permissões."
                    )

            else:

                # Adiciona uma nova anotação sem alterar os registros existentes.
                nova_anotacao = {
                    "_id_anotacao": ObjectId(),
                    **dados_anotacao
                }

                resultado = col_projetos.update_one(
                    {"_id": projeto_id},
                    {
                        "$push": {
                            "anotacoes": nova_anotacao
                        }
                    }
                )

                if resultado.modified_count > 0:

                    st.toast(
                        "Anotação adicionada com sucesso!",
                        icon=":material/check_circle:"
                    )
                    st.rerun()

                else:

                    st.error("Não foi possível salvar a anotação.")

###########################################################################################################
# DIÁLOGO DE CONFIRMAÇÃO DE EXCLUSÃO
###########################################################################################################

@st.dialog("Excluir anotação", width="small")
def dialog_excluir_anotacao(id_anotacao, autor_anotacao):

    st.write("Tem certeza?")

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "Sim, excluir",
            type="primary",
            width="stretch"
        ):

            # Restringe a exclusão ao administrador ou ao autor da anotação.
            if tipo_usuario == "admin":

                filtro_exclusao = {
                    "_id": projeto_id
                }

            else:

                filtro_exclusao = {
                    "_id": projeto_id,
                    "anotacoes": {
                        "$elemMatch": {
                            "_id_anotacao": id_anotacao,
                            "autor_anotacao": id_usuario
                        }
                    }
                }

            # Remove exclusivamente a anotação selecionada.
            resultado = col_projetos.update_one(
                filtro_exclusao,
                {
                    "$pull": {
                        "anotacoes": {
                            "_id_anotacao": id_anotacao
                        }
                    }
                }
            )

            if resultado.modified_count > 0:

                st.toast(
                    "Anotação excluída com sucesso!",
                    icon=":material/check_circle:"
                )
                st.rerun()

            else:

                st.error("Não foi possível excluir a anotação.")

    with col2:

        if st.button(
            "Cancelar",
            width="stretch"
        ):
            st.rerun()

###########################################################################################################
# LISTAGEM DAS ANOTAÇÕES
###########################################################################################################

with st.container(
    horizontal=True,
    horizontal_alignment="left"
):

    if st.button(
        "Nova anotação",
        icon=":material/add:",
        type="primary"
    ):

        st.session_state.pop(
            "campo_texto_anotacao_nova",
            None
        )

        dialog_anotacao()

st.write("")

documento_anotacoes = col_projetos.find_one(
    {"_id": projeto_id},
    {"anotacoes": 1}
)

anotacoes = (
    documento_anotacoes.get("anotacoes", [])
    if documento_anotacoes else []
)

# Apresenta as anotações mais recentes primeiro.
anotacoes = list(reversed(anotacoes))

if not anotacoes:

    st.caption("Nenhuma anotação registrada para este projeto.")

else:

    # Normaliza os identificadores dos autores antes da consulta.
    ids_autores = set()

    for anotacao in anotacoes:

        autor = anotacao.get("autor_anotacao")

        if isinstance(autor, str):

            resultado_autor = re.search(
                r"[0-9a-fA-F]{24}",
                autor
            )

            if resultado_autor:
                try:
                    autor = ObjectId(resultado_autor.group())
                except Exception:
                    autor = None

        if isinstance(autor, ObjectId):
            ids_autores.add(autor)

    pessoas = col_pessoas.find(
        {"_id": {"$in": list(ids_autores)}},
        {"nome_completo": 1}
    )

    nomes_autores = {
        str(pessoa["_id"]): pessoa.get(
            "nome_completo",
            "Usuário não identificado"
        )
        for pessoa in pessoas
    }

    for anotacao in anotacoes:

        id_anotacao = anotacao.get("_id_anotacao")
        texto_anotacao = anotacao.get("texto_anotacao", "")
        data_anotacao = anotacao.get("data_anotacao", "")
        autor_anotacao = anotacao.get("autor_anotacao")

        # Normaliza o identificador do autor.
        if isinstance(autor_anotacao, str):

            resultado_autor = re.search(
                r"[0-9a-fA-F]{24}",
                autor_anotacao
            )

            if resultado_autor:
                try:
                    autor_anotacao = ObjectId(resultado_autor.group())
                except Exception:
                    autor_anotacao = None

        nome_autor = nomes_autores.get(
            str(autor_anotacao),
            "Usuário não identificado"
        )

        # Verifica as permissões de edição e exclusão.
        pode_editar = (
            tipo_usuario == "admin"
            or (
                id_usuario is not None
                and autor_anotacao == id_usuario
            )
        )

        with st.container(border=True):

            st.write(texto_anotacao)

            col1, col2 = st.columns(2)

            with col1:
                st.caption(f"{data_anotacao} - {nome_autor}")

            with col2:

                if pode_editar and id_anotacao is not None:

                    with st.container(
                        horizontal=True,
                        horizontal_alignment="right",
                        gap="small"
                    ):

                        if st.button(
                            "Editar",
                            icon=":material/edit:",
                            key=f"editar_anotacao_{id_anotacao}",
                            type="tertiary"
                        ):

                            # Prepara o formulário com o conteúdo atual.
                            chave_texto = (
                                f"campo_texto_anotacao_{id_anotacao}"
                            )

                            st.session_state[chave_texto] = (
                                texto_anotacao
                            )

                            dialog_anotacao(anotacao)

                        if st.button(
                            "Excluir",
                            icon=":material/delete:",
                            key=f"excluir_anotacao_{id_anotacao}",
                            type="tertiary"
                        ):

                            dialog_excluir_anotacao(
                                id_anotacao,
                                autor_anotacao
                            )
