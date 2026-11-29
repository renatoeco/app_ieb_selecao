import streamlit as st
from bson import ObjectId
import re

from funcoes_auxiliares import conectar_mongo_ieb_selecao





###########################################################################################################
# CONEXÃO COM O MONGODB
###########################################################################################################

db_ieb_selecao = conectar_mongo_ieb_selecao()
col_projetos = db_ieb_selecao["projetos"]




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

    codigo_recebimento = projeto.get("codigo_recebimento")

    if not codigo_recebimento:

        st.error("Não foi possível identificar o código de recebimento do projeto.")

    else:

        # Localiza o documento no MongoDB utilizando o código de recebimento.
        documento_mongo = col_projetos.find_one(
            {"codigo_recebimento": codigo_recebimento},
            {"_id": 1}
        )

        if not documento_mongo:

            st.error("Projeto não encontrado no MongoDB.")

        else:

            # O identificador do MongoDB será utilizado nas operações seguintes.
            projeto_id = documento_mongo["_id"]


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

