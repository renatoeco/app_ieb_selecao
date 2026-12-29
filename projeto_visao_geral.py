import streamlit as st
from bson import ObjectId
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

            st.error("Projeto não encontrado no MongoDB. Atualize a base de projetos. No edital, acesse o menu 'Gerenciar', aba 'Carregar' e clique em 'Atualizar projetos'.")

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
            # IDENTIFICAÇÃO DO PROJETO
            ###########################################################################################################

            codigo = projeto.get("codigo_recebimento", "")
            sigla = projeto.get("Sigla da organização", "")
            organizacao = projeto.get("Nome da organização", "")
            nome_projeto = projeto.get("Nome do projeto", "")

            st.markdown(
                f"""
                <h2>
                    <span style="color: #1e5aa6;">{codigo}</span> - {sigla}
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


            # Recupera e organiza os códigos das categorias do projeto.
            categorias = projeto.get("Categoria", "")

            if categorias:
                codigos_categorias = [
                    categoria.strip()
                    for categoria in str(categorias).splitlines()
                    if categoria.strip()
                ]

                if codigos_categorias:
                    st.write(" | ".join(codigos_categorias))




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

