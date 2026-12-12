
import streamlit as st
import time
import uuid

from funcoes_auxiliares import conectar_mongo_ieb_selecao


###########################################################################################################
# CONEXÃO COM O BANCO DE DADOS MONGODB
###########################################################################################################

db = conectar_mongo_ieb_selecao()

colecao_editais = db.editais
colecao_projetos = db.projetos


###########################################################################################################
# IDENTIFICAÇÃO DO EDITAL
###########################################################################################################

st.logo("images/logo_selecao.png", size="large")

# Recupera o edital selecionado na navegação.
edital_selecionado = st.session_state.get("edital_selecionado")

if not edital_selecionado:
    st.error("Nenhum edital foi selecionado.")
    st.stop()

# Recupera os dados atualizados do edital no MongoDB.
edital = colecao_editais.find_one(
    {"_id": edital_selecionado["_id"]}
)

if not edital:
    st.error("O edital selecionado não foi encontrado no banco de dados.")
    st.stop()

id_edital_tags = edital["_id"]

st.header("Tags")


###########################################################################################################
# CONTROLE DE ESTADO DA INTERFACE
###########################################################################################################

# Mantém o estado de exclusão isolado por edital.
chave_tag_excluir = f"tag_excluir_pendente_{id_edital_tags}"

if chave_tag_excluir not in st.session_state:
    st.session_state[chave_tag_excluir] = None




###########################################################################################################
# FUNÇÕES AUXILIARES
###########################################################################################################


# DIÁLOGOS PARA CADASTRO E EDIÇÃO DE TAGS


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


        with st.container(horizontal=True, horizontal_alignment="right"):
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
# INTERFACE GRÁFICA — LISTAGEM E GERENCIAMENTO DE TAGS
###########################################################################################################

st.write("")

# Cabeçalho da página.
with st.container(horizontal=True, horizontal_alignment="distribute"):

    st.write("**Tags do edital**")

    if st.button(
        "Nova tag",
        type="primary",
        icon=":material/add:",
        width=160
    ):
        dialog_nova_tag(id_edital_tags)


# Recupera as tags atualizadas diretamente do MongoDB.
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

    st.write("")
    st.write("")

    # Lista as tags cadastradas.
    for tag in tags:

        col_nome, col_descricao, col_botoes = st.columns(
            [2, 5, 2],
            vertical_alignment="center"
        )

        with col_nome:

            # Renderiza a tag com a cor personalizada.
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
                    st.session_state[chave_tag_excluir] = tag["id"]

        # Exibe a confirmação somente para a tag selecionada.
        if st.session_state[chave_tag_excluir] == tag["id"]:

            with st.container(border=True):

                st.warning(
                    "Deseja mesmo excluir a tag? "
                    "Ela será removida de todos os projetos."
                )

                # Botões de confirmação e cancelamento.
                with st.container(horizontal=True):


                    if st.button(
                        "Confirmar exclusão",
                        key=f"confirmar_exclusao_tag_{tag['id']}",
                        icon=":material/delete:",
                    ):

                        # Remove a referência da tag somente nos projetos do edital atual.
                        resultado_projetos = colecao_projetos.update_many(
                            {
                                "id_edital": str(id_edital_tags),
                                "tags": tag["id"]
                            },
                            {
                                "$pull": {
                                    "tags": tag["id"]
                                }
                            }
                        )

                        # Remove a definição da tag do cadastro do edital.
                        resultado_edital = colecao_editais.update_one(
                            {
                                "_id": id_edital_tags,
                                "tags.id": tag["id"]
                            },
                            {
                                "$pull": {
                                    "tags": {
                                        "id": tag["id"]
                                    }
                                }
                            }
                        )

                        if resultado_edital.modified_count:

                            st.session_state[chave_tag_excluir] = None

                            st.toast(
                                "Tag excluída com sucesso.",
                                icon=":material/check:"
                            )

                            time.sleep(3)
                            st.rerun()

                        else:
                            st.error(
                                "Não foi possível excluir a tag do cadastro do edital."
                            )



                    if st.button(
                        "Cancelar",
                        key=f"cancelar_exclusao_tag_{tag['id']}",
                        type="secondary",
                        icon=":material/close:",
                    ):

                        st.session_state[chave_tag_excluir] = None
                        st.rerun()

        st.divider()