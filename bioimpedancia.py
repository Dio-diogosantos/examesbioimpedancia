import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

st.set_page_config(
    page_title="Painel de Bioimpedância",
    page_icon="🧬",
    layout="wide",
)


def carregar_dados_bioimpedancia(arquivo_carregado):
    xls = pd.ExcelFile(arquivo_carregado)
    aba = xls.sheet_names[0]
    df_raw = pd.read_excel(arquivo_carregado, sheet_name=aba)

    # Identifica a primeira coluna como nome dos indicadores
    col_indicador = df_raw.columns[0]
    df_raw[col_indicador] = df_raw[col_indicador].astype(str).str.strip()

    # Corrige rótulos de gordura segmentar que vieram como (kg) mas são (%)
    mapa_rotulos = {
        "Proporção de gordura do braço esquerdo (kg)": "Proporção de gordura do braço esquerdo (%)",
        "Proporção de gordura do braço direito (kg)": "Proporção de gordura do braço direito (%)",
        "Proporção de gordura da perna esquerdo (kg)": "Proporção de gordura da perna esquerda (%)",
        "Proporção de gordura da perna direito (kg)": "Proporção de gordura da perna direita (%)",
        "Massa muscular da perna esquerdo (kg)": "Massa muscular da perna esquerda (kg)",
        "Massa muscular da perna direito (kg)": "Massa muscular da perna direita (kg)",
        "Massa muscular da perna esquerdo (%)": "Massa muscular da perna esquerda (%)",
        "Massa muscular da perna direito (%)": "Massa muscular da perna direita (%)",
    }
    df_raw[col_indicador] = df_raw[col_indicador].replace(mapa_rotulos)

    # Transpõe: datas passam a ser linhas e indicadores passam a ser colunas
    df_t = df_raw.set_index(col_indicador).T
    df_t.index = pd.to_datetime(df_t.index, errors="coerce")
    df_t = df_t[df_t.index.notna()].sort_index()

    for col in df_t.columns:
        df_t[col] = pd.to_numeric(df_t[col], errors="coerce")

    df_t = df_t.reset_index().rename(columns={"index": "Data_Avaliacao"})
    df_t["Data_Str"] = df_t["Data_Avaliacao"].dt.strftime("%d/%m/%Y")

    # Calcula componente residual (ósseo + órgãos/fluidos não musculares) para composição completa
    if all(
        c in df_t.columns
        for c in ["Massa (kg)", "Massa adiposa (kg)", "Massa muscular (kg)"]
    ):
        df_t["Outros_Tecidos_kg"] = (
            df_t["Massa (kg)"] - df_t["Massa adiposa (kg)"] - df_t["Massa muscular (kg)"]
        ).clip(lower=0)

    return df_t


def fmt_br(valor: float, casas: int = 2) -> str:
    if pd.isna(valor):
        return "—"
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# --- CABEÇALHO E UPLOAD ---
st.title("🧬 Painel de Evolução — Bioimpedância")
st.markdown(
    "Carregue sua planilha `.xlsx` de avaliações para acompanhar a recomposição corporal, "
    "simetria muscular e indicadores metabólicos. **Nenhum dado é armazenado no servidor.**"
)

arquivo = st.file_uploader(
    "Selecione o arquivo Excel de Bioimpedância (.xlsx):",
    type=["xlsx"],
    key="upload_bioimpedancia",
)

if arquivo is None:
    st.info("👆 Carregue sua planilha **Bioimpedância.xlsx** acima para gerar os gráficos e diagnósticos.")
    st.stop()

df = carregar_dados_bioimpedancia(arquivo)

if len(df) < 2:
    st.warning("São necessárias pelo menos duas datas de avaliação na planilha para calcular variações.")
    st.stop()

# Filtro de intervalo de avaliações na barra lateral
with st.sidebar:
    st.header("⚙️ Filtros de Avaliação")
    datas_disponiveis = df["Data_Str"].tolist()

    data_ini = st.selectbox(
        "Avaliação inicial (referência):",
        options=datas_disponiveis,
        index=0,
    )
    idx_ini = datas_disponiveis.index(data_ini)

    datas_fim_validas = datas_disponiveis[idx_ini + 1 :]
    data_fim = st.selectbox(
        "Avaliação final (atual):",
        options=datas_fim_validas,
        index=len(datas_fim_validas) - 1,
    )

    idx_fim = datas_disponiveis.index(data_fim)
    df_periodo = df.iloc[idx_ini : idx_fim + 1].copy().reset_index(drop=True)

    st.divider()
    st.caption(f"Exibindo **{len(df_periodo)} avaliações** entre **{data_ini}** e **{data_fim}**.")

row_ini = df_periodo.iloc[0]
row_fim = df_periodo.iloc[-1]
row_ant = df_periodo.iloc[-2]

# --- ABAS DO PAINEL ---
aba_geral, aba_segmentos, aba_metabolismo, aba_explorador, aba_correlacao = st.tabs(
    [
        "📊 Visão Geral & Recomposição",
        "💪 Análise Segmentada (Membros & Tronco)",
        "🔥 Metabolismo & Hidratação",
        "🔎 Explorador & Dados Completos",
        "🌡️ Matriz de Correlação",
    ]
)

# ==============================================================================
# ABA 1: VISÃO GERAL & RECOMPOSIÇÃO CORPORAL
# ==============================================================================
with aba_geral:
    st.subheader(f"Resumo Comparativo ({row_ini['Data_Str']} → {row_fim['Data_Str']})")

    k1, k2, k3, k4, k5, k6 = st.columns(6)

    with k1:
        d_peso = row_fim["Massa (kg)"] - row_ini["Massa (kg)"]
        st.metric(
            "Massa Total",
            f"{fmt_br(row_fim['Massa (kg)'])} kg",
            f"{fmt_br(d_peso)} kg",
            delta_color="off",
        )
        st.caption(f"Inicial: {fmt_br(row_ini['Massa (kg)'])} kg")

    with k2:
        d_gord_pct = row_fim["Nível de gordura (%)"] - row_ini["Nível de gordura (%)"]
        st.metric(
            "Gordura (%)",
            f"{fmt_br(row_fim['Nível de gordura (%)'])}%",
            f"{fmt_br(d_gord_pct)} p.p.",
            delta_color="inverse",
        )
        st.caption(f"Inicial: {fmt_br(row_ini['Nível de gordura (%)'])}%")

    with k3:
        d_gord_kg = row_fim["Massa adiposa (kg)"] - row_ini["Massa adiposa (kg)"]
        st.metric(
            "Massa Adiposa",
            f"{fmt_br(row_fim['Massa adiposa (kg)'])} kg",
            f"{fmt_br(d_gord_kg)} kg",
            delta_color="inverse",
        )
        st.caption(f"Inicial: {fmt_br(row_ini['Massa adiposa (kg)'])} kg")

    with k4:
        d_musc_kg = row_fim["Massa muscular (kg)"] - row_ini["Massa muscular (kg)"]
        st.metric(
            "Massa Muscular",
            f"{fmt_br(row_fim['Massa muscular (kg)'])} kg",
            f"{fmt_br(d_musc_kg)} kg",
            delta_color="normal",
        )
        st.caption(f"Proporção: {fmt_br(row_fim['Massa muscular (%)'])}%")

    with k5:
        d_visc = row_fim["Gordura visceral"] - row_ini["Gordura visceral"]
        st.metric(
            "Gordura Visceral",
            f"{fmt_br(row_fim['Gordura visceral'], 0)}",
            f"{fmt_br(d_visc, 0)} pts",
            delta_color="inverse",
        )
        st.caption(f"Inicial: {fmt_br(row_ini['Gordura visceral'], 0)}")

    with k6:
        d_idade = row_fim["Idade metabólica (anos)"] - row_ini["Idade metabólica (anos)"]
        st.metric(
            "Idade Metabólica",
            f"{fmt_br(row_fim['Idade metabólica (anos)'], 0)} anos",
            f"{fmt_br(d_idade, 0)} anos",
            delta_color="inverse",
        )
        st.caption(f"Inicial: {fmt_br(row_ini['Idade metabólica (anos)'], 0)} anos")

    st.divider()

    # Gráfico 1: Evolução Peso Total vs % Gordura vs % Músculo (Eixo Duplo)
    col_g1, col_g2 = st.columns(2)

    with col_g1:
        fig_recomp = make_subplots(specs=[[{"secondary_y": True}]])

        fig_recomp.add_trace(
            go.Scatter(
                x=df_periodo["Data_Str"],
                y=df_periodo["Massa (kg)"],
                name="Massa Total (kg)",
                mode="lines+markers+text",
                text=[f"{v:.1f}" for v in df_periodo["Massa (kg)"]],
                textposition="top center",
                line=dict(color="#2C3E50", width=3),
            ),
            secondary_y=False,
        )

        fig_recomp.add_trace(
            go.Scatter(
                x=df_periodo["Data_Str"],
                y=df_periodo["Nível de gordura (%)"],
                name="Gordura (%)",
                mode="lines+markers",
                line=dict(color="#E74C3C", width=2.5, dash="dot"),
            ),
            secondary_y=True,
        )

        fig_recomp.add_trace(
            go.Scatter(
                x=df_periodo["Data_Str"],
                y=df_periodo["Massa muscular (%)"],
                name="Massa Muscular (%)",
                mode="lines+markers",
                line=dict(color="#27AE60", width=2.5, dash="dash"),
            ),
            secondary_y=True,
        )

        fig_recomp.update_layout(
            title="Trajetória: Massa Total (kg) vs. Proporção Gordura/Músculo (%)",
            hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        fig_recomp.update_xaxes(type="category")
        fig_recomp.update_yaxes(title_text="Massa Total (kg)", secondary_y=False)
        fig_recomp.update_yaxes(title_text="Proporção (%)", secondary_y=True)
        st.plotly_chart(fig_recomp, use_container_width=True)

    with col_g2:
        # Gráfico 2: Composição da Massa Corporal Empilhada (kg)
        df_comp = df_periodo[
            ["Data_Str", "Massa muscular (kg)", "Massa adiposa (kg)", "Outros_Tecidos_kg"]
        ].melt(
            id_vars="Data_Str",
            var_name="Componente",
            value_name="Massa (kg)",
        )
        mapa_comp = {
            "Massa muscular (kg)": "Massa Muscular",
            "Massa adiposa (kg)": "Massa Adiposa (Gordura)",
            "Outros_Tecidos_kg": "Massa Óssea / Outros Tecidos",
        }
        df_comp["Componente"] = df_comp["Componente"].map(mapa_comp)

        fig_stack = px.bar(
            df_comp,
            x="Data_Str",
            y="Massa (kg)",
            color="Componente",
            text_auto=".1f",
            color_discrete_map={
                "Massa Muscular": "#27AE60",
                "Massa Adiposa (Gordura)": "#E74C3C",
                "Massa Óssea / Outros Tecidos": "#95A5A6",
            },
            title="Decomposição da Massa Corporal por Avaliação (kg)",
            labels={"Data_Str": "Data da Avaliação"},
        )
        fig_stack.update_xaxes(type="category")
        fig_stack.update_layout(
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        st.plotly_chart(fig_stack, use_container_width=True)

    # Balanço líquido entre primeira e última avaliação selecionada
    st.divider()
    st.subheader("🎯 Balanço Líquido de Recomposição no Período")
    var_gord = row_fim["Massa adiposa (kg)"] - row_ini["Massa adiposa (kg)"]
    var_musc = row_fim["Massa muscular (kg)"] - row_ini["Massa muscular (kg)"]
    var_ffm = row_fim["Massa não adiposa/FFM (kg)"] - row_ini["Massa não adiposa/FFM (kg)"]

    b1, b2, b3 = st.columns(3)
    with b1:
        st.info(
            f"**Gordura Eliminada:** {fmt_br(abs(var_gord))} kg "
            f"({'redução' if var_gord <= 0 else 'aumento'} de {fmt_br(var_gord)} kg)"
        )
    with b2:
        st.info(
            f"**Variação Muscular:** {fmt_br(var_musc)} kg "
            f"(FFM total: {fmt_br(var_ffm)} kg)"
        )
    with b3:
        eficiencia = (abs(var_gord) / abs(d_peso) * 100) if d_peso != 0 else 0
        st.info(
            f"**Qualidade da Perda de Peso:** {fmt_br(eficiencia, 1)}% "
            f"da redução total veio diretamente de gordura."
        )


# ==============================================================================
# ABA 2: ANÁLISE SEGMENTADA (TRONCO, BRAÇOS E PERNAS)
# ==============================================================================
with aba_segmentos:
    st.subheader("Distribuição Regional de Gordura e Massa Muscular")

    col_seg1, col_seg2 = st.columns(2)

    with col_seg1:
        cols_gord_seg = [
            "Proporção de gordura do tronco (%)",
            "Proporção de gordura do braço esquerdo (%)",
            "Proporção de gordura do braço direito (%)",
            "Proporção de gordura da perna esquerda (%)",
            "Proporção de gordura da perna direita (%)",
        ]
        cols_gord_ok = [c for c in cols_gord_seg if c in df_periodo.columns]

        df_gord_seg = df_periodo[["Data_Str"] + cols_gord_ok].melt(
            id_vars="Data_Str", var_name="Região", value_name="Gordura (%)"
        )
        df_gord_seg["Região"] = (
            df_gord_seg["Região"]
            .str.replace("Proporção de gordura d[oa] ", "", regex=True)
            .str.replace(" (%)", "", regex=False)
            .str.capitalize()
        )

        fig_g_seg = px.line(
            df_gord_seg,
            x="Data_Str",
            y="Gordura (%)",
            color="Região",
            markers=True,
            title="Evolução do Percentual de Gordura por Região (%)",
            labels={"Data_Str": "Data da Avaliação"},
        )
        fig_g_seg.update_xaxes(type="category")
        st.plotly_chart(fig_g_seg, use_container_width=True)

    with col_seg2:
        cols_musc_seg = [
            "Massa muscular do tronco (kg)",
            "Massa muscular do braço esquerdo (kg)",
            "Massa muscular do braço direito (kg)",
            "Massa muscular da perna esquerda (kg)",
            "Massa muscular da perna direita (kg)",
        ]
        cols_musc_ok = [c for c in cols_musc_seg if c in df_periodo.columns]

        df_musc_seg = df_periodo[["Data_Str"] + cols_musc_ok].melt(
            id_vars="Data_Str", var_name="Região", value_name="Massa Muscular (kg)"
        )
        df_musc_seg["Região"] = (
            df_musc_seg["Região"]
            .str.replace("Massa muscular d[oa] ", "", regex=True)
            .str.replace(" (kg)", "", regex=False)
            .str.capitalize()
        )

        fig_m_seg = px.line(
            df_musc_seg,
            x="Data_Str",
            y="Massa Muscular (kg)",
            color="Região",
            markers=True,
            title="Evolução da Massa Muscular por Segmento (kg)",
            labels={"Data_Str": "Data da Avaliação"},
        )
        fig_m_seg.update_xaxes(type="category")
        st.plotly_chart(fig_m_seg, use_container_width=True)

    # Quadro de Simetria Bilateral na última avaliação
    st.divider()
    st.subheader(f"⚖️ Check-up de Simetria Bilateral ({row_fim['Data_Str']})")

    s1, s2, s3, s4 = st.columns(4)
    with s1:
        be_m = row_fim.get("Massa muscular do braço esquerdo (kg)", np.nan)
        bd_m = row_fim.get("Massa muscular do braço direito (kg)", np.nan)
        st.metric("Músculo Braço Esq. vs. Dir.", f"{fmt_br(be_m)} / {fmt_br(bd_m)} kg", f"Dif: {fmt_br(be_m - bd_m)} kg", delta_color="off")

    with s2:
        pe_m = row_fim.get("Massa muscular da perna esquerda (kg)", np.nan)
        pd_m = row_fim.get("Massa muscular da perna direita (kg)", np.nan)
        st.metric("Músculo Perna Esq. vs. Dir.", f"{fmt_br(pe_m)} / {fmt_br(pd_m)} kg", f"Dif: {fmt_br(pe_m - pd_m)} kg", delta_color="off")

    with s3:
        be_g = row_fim.get("Proporção de gordura do braço esquerdo (%)", np.nan)
        bd_g = row_fim.get("Proporção de gordura do braço direito (%)", np.nan)
        st.metric("Gordura Braço Esq. vs. Dir.", f"{fmt_br(be_g)}% / {fmt_br(bd_g)}%", f"Dif: {fmt_br(be_g - bd_g)} p.p.", delta_color="off")

    with s4:
        pe_g = row_fim.get("Proporção de gordura da perna esquerda (%)", np.nan)
        pd_g = row_fim.get("Proporção de gordura da perna direita (%)", np.nan)
        st.metric("Gordura Perna Esq. vs. Dir.", f"{fmt_br(pe_g)}% / {fmt_br(pd_g)}%", f"Dif: {fmt_br(pe_g - pd_g)} p.p.", delta_color="off")


# ==============================================================================
# ABA 3: METABOLISMO & HIDRATAÇÃO
# ==============================================================================
with aba_metabolismo:
    st.subheader("Energia Basal, Hidratação e Índice de Sarcopenia")

    cm1, cm2 = st.columns(2)

    with cm1:
        fig_cal = go.Figure()
        fig_cal.add_trace(
            go.Scatter(
                x=df_periodo["Data_Str"],
                y=df_periodo["Ingestão Calórica"],
                name="Ingestão Calórica Estimada (kcal)",
                mode="lines+markers+text",
                text=[f"{v:.0f}" for v in df_periodo["Ingestão Calórica"]],
                textposition="top center",
                line=dict(color="#2980B9", width=3),
            )
        )
        fig_cal.add_trace(
            go.Scatter(
                x=df_periodo["Data_Str"],
                y=df_periodo["Taxa metabólica basal (kcal)"],
                name="Taxa Metabólica Basal — TMB (kcal)",
                mode="lines+markers+text",
                text=[f"{v:.0f}" for v in df_periodo["Taxa metabólica basal (kcal)"]],
                textposition="bottom center",
                line=dict(color="#E67E22", width=3),
            )
        )
        fig_cal.update_layout(
            title="Ingestão Calórica vs. Taxa Metabólica Basal (kcal)",
            hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        fig_cal.update_xaxes(type="category")
        st.plotly_chart(fig_cal, use_container_width=True)

    with cm2:
        fig_agua = make_subplots(specs=[[{"secondary_y": True}]])
        fig_agua.add_trace(
            go.Bar(
                x=df_periodo["Data_Str"],
                y=df_periodo["Água corporal total / TBW (kg)"],
                name="Água Corporal Total — TBW (kg)",
                marker_color="#3498DB",
                opacity=0.75,
            ),
            secondary_y=False,
        )
        fig_agua.add_trace(
            go.Scatter(
                x=df_periodo["Data_Str"],
                y=df_periodo["Proporção de água corporal (%)"],
                name="Proporção de Água (%)",
                mode="lines+markers+text",
                text=[f"{v:.1f}%" for v in df_periodo["Proporção de água corporal (%)"]],
                textposition="top center",
                line=dict(color="#1B4F72", width=3),
            ),
            secondary_y=True,
        )
        fig_agua.update_layout(
            title="Hidratação: Água Corporal Total (kg) vs. Proporção (%)",
            hovermode="x unified",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        fig_agua.update_xaxes(type="category")
        fig_agua.update_yaxes(title_text="TBW (kg)", secondary_y=False)
        fig_agua.update_yaxes(title_text="Proporção (%)", secondary_y=True)
        st.plotly_chart(fig_agua, use_container_width=True)

    st.divider()
    cm3, cm4 = st.columns(2)

    with cm3:
        fig_sarc = px.line(
            df_periodo,
            x="Data_Str",
            y=["Sarcopenia (kg/m²)", "IMC (kg/m²)"],
            markers=True,
            title="Evolução do IMC vs. Índice de Sarcopenia (kg/m²)",
            labels={"Data_Str": "Data da Avaliação", "value": "kg/m²", "variable": "Indicador"},
        )
        fig_sarc.update_xaxes(type="category")
        st.plotly_chart(fig_sarc, use_container_width=True)

    with cm4:
        fig_prot = px.line(
            df_periodo,
            x="Data_Str",
            y=["Proteína (kg)", "Massa óssea (kg)"],
            markers=True,
            title="Proteína Corporal e Massa Óssea (kg)",
            labels={"Data_Str": "Data da Avaliação", "value": "kg", "variable": "Indicador"},
        )
        fig_prot.update_xaxes(type="category")
        st.plotly_chart(fig_prot, use_container_width=True)


# ==============================================================================
# ABA 4: EXPLORADOR LIVRE & TABELA HISTÓRICA
# ==============================================================================
with aba_explorador:
    st.subheader("Comparador Customizado de Indicadores")

    indicadores_numericos = [
        c for c in df_periodo.columns if c not in ("Data_Avaliacao", "Data_Str", "Outros_Tecidos_kg")
    ]

    selecionados = st.multiselect(
        "Selecione até 4 indicadores para visualizar lado a lado:",
        options=indicadores_numericos,
        default=["Massa adiposa (kg)", "Massa muscular (kg)", "Proporção de água corporal (%)"],
        max_selections=4,
    )

    if selecionados:
        cols_cards = st.columns(len(selecionados))
        for idx_s, ind in enumerate(selecionados):
            df_ind = df_periodo[["Data_Str", ind]].copy()
            fig_ind = px.line(
                df_ind,
                x="Data_Str",
                y=ind,
                markers=True,
                title=ind,
                labels={"Data_Str": "Data"},
            )
            fig_ind.update_xaxes(type="category")
            fig_ind.update_layout(height=320, margin=dict(l=20, r=20, t=40, b=20))
            with cols_cards[idx_s]:
                st.plotly_chart(fig_ind, use_container_width=True)

    st.divider()
    st.subheader("📋 Histórico Completo Consolidado")

    df_tabela = df_periodo.set_index("Data_Str")[indicadores_numericos].T
    df_tabela["Variação Total"] = df_tabela.iloc[:, -1] - df_tabela.iloc[:, 0]
    df_tabela["Variação (%)"] = (
        (df_tabela.iloc[:, -2] / df_tabela.iloc[:, 0] - 1) * 100
    ).replace([np.inf, -np.inf], np.nan)

    st.dataframe(
        df_tabela.style.format("{:.2f}", na_rep="—"),
        use_container_width=True,
    )

# ==============================================================================
# ABA 5: MATRIZ DE CORRELAÇÃO (MAPA DE CALOR)
# ==============================================================================
with aba_correlacao:
    st.subheader("🌡️ Mapa de Calor — Correlação entre Variáveis")
    st.markdown(
        "Valores próximos de **+1,00** (azul escuro) indicam que os indicadores sobem ou descem juntos; "
        "valores próximos de **-1,00** (vermelho escuro) indicam comportamento inverso."
    )

    if len(df_periodo) < 3:
        st.warning(
            "Para calcular correlações estatísticas confiáveis, selecione um intervalo com pelo menos **3 avaliações** na barra lateral."
        )
    else:
        grupos_corr = {
            "Indicadores Principais (Visão Macro)": [
                "Massa (kg)",
                "Nível de gordura (%)",
                "Massa adiposa (kg)",
                "Massa muscular (kg)",
                "Massa muscular (%)",
                "Massa não adiposa/FFM (kg)",
                "Gordura visceral",
                "Idade metabólica (anos)",
                "Taxa metabólica basal (kcal)",
                "Ingestão Calórica",
                "Proporção de água corporal (%)",
                "Água corporal total / TBW (kg)",
                "IMC (kg/m²)",
                "Sarcopenia (kg/m²)",
            ],
            "Gordura vs. Músculo por Segmento": [
                "Massa adiposa (kg)",
                "Massa muscular (kg)",
                "Proporção de gordura do tronco (%)",
                "Proporção de gordura do braço esquerdo (%)",
                "Proporção de gordura do braço direito (%)",
                "Proporção de gordura da perna esquerda (%)",
                "Proporção de gordura da perna direita (%)",
                "Massa muscular do tronco (kg)",
                "Massa muscular do braço esquerdo (kg)",
                "Massa muscular do braço direito (kg)",
                "Massa muscular da perna esquerda (kg)",
                "Massa muscular da perna direita (kg)",
            ],
            "Seleção Personalizada": [],
        }

        c_corr1, c_corr2 = st.columns([2, 1])
        with c_corr1:
            grupo_escolhido = st.selectbox(
                "Conjunto de variáveis:",
                options=list(grupos_corr.keys()),
                index=0,
                key="corr_grupo",
            )
        with c_corr2:
            metodo_corr = st.selectbox(
                "Método de correlação:",
                options=["pearson", "spearman"],
                format_func=lambda m: "Pearson (Linear)" if m == "pearson" else "Spearman (Tendência / Ordem)",
                index=0,
                key="corr_metodo",
            )

        todos_ind = [
            c
            for c in df_periodo.columns
            if c not in ("Data_Avaliacao", "Data_Str", "Outros_Tecidos_kg")
        ]

        if grupo_escolhido == "Seleção Personalizada":
            vars_corr = st.multiselect(
                "Escolha as variáveis para cruzar (mínimo 2):",
                options=todos_ind,
                default=[
                    "Massa (kg)",
                    "Nível de gordura (%)",
                    "Massa muscular (kg)",
                    "Proporção de água corporal (%)",
                    "Ingestão Calórica",
                    "Gordura visceral",
                ],
                key="corr_custom_vars",
            )
        else:
            vars_corr = [c for c in grupos_corr[grupo_escolhido] if c in df_periodo.columns]

        if len(vars_corr) < 2:
            st.info("Selecione pelo menos **2 variáveis** para gerar o mapa de calor.")
        else:
            # Remove colunas constantes no período selecionado (desvio padrão = 0)
            df_num_corr = df_periodo[vars_corr].copy()
            cols_validas = [c for c in df_num_corr.columns if df_num_corr[c].nunique(dropna=True) > 1]
            cols_constantes = [c for c in vars_corr if c not in cols_validas]

            if cols_constantes:
                st.caption(
                    f"Variáveis sem variação no período (omitidas da matriz): {', '.join(cols_constantes)}"
                )

            if len(cols_validas) < 2:
                st.warning("Não há variáveis suficientes com variação neste recorte de datas.")
            else:
                matriz_corr = df_num_corr[cols_validas].corr(method=metodo_corr)

                fig_heat = px.imshow(
                    matriz_corr,
                    text_auto=".2f",
                    aspect="auto",
                    color_continuous_scale="RdBu",
                    zmin=-1,
                    zmax=1,
                    title=f"Matriz de Correlação ({metodo_corr.capitalize()}) — {len(df_periodo)} avaliações",
                )
                fig_heat.update_layout(
                    height=max(520, len(cols_validas) * 38),
                    xaxis_tickangle=-35,
                )
                st.plotly_chart(fig_heat, use_container_width=True)

                # Inspecionar um par específico em gráfico de dispersão
                st.divider()
                st.subheader("🔍 Detalhar Relação entre Duas Variáveis")
                cp1, cp2 = st.columns(2)
                with cp1:
                    var_x = st.selectbox(
                        "Eixo X (variável explicativa):",
                        options=cols_validas,
                        index=0,
                        key="corr_var_x",
                    )
                with cp2:
                    idx_y_default = 1 if len(cols_validas) > 1 else 0
                    var_y = st.selectbox(
                        "Eixo Y (variável resposta):",
                        options=cols_validas,
                        index=idx_y_default,
                        key="corr_var_y",
                    )

                r_par = matriz_corr.loc[var_x, var_y]
                fig_scatter = px.scatter(
                    df_periodo,
                    x=var_x,
                    y=var_y,
                    text="Data_Str",
                    title=f"{var_x} × {var_y} (r = {r_par:.2f})",
                )
                fig_scatter.update_traces(
                    textposition="top center",
                    marker=dict(size=11, color="#2C3E50"),
                )
                fig_scatter.update_layout(height=380)
                st.plotly_chart(fig_scatter, use_container_width=True)
