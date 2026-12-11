import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import CATEGORY_MAP, PROCESSED_PARQUET_PATH
from src.prepare_data import build_clean_dataset

st.set_page_config(
    page_title="Central Texas AP Analytics Explorer (Leander & Round Rock ISDs)",
    page_icon="🎓",
    layout="wide",
)

# Human-readable column headers for all summary tables
FRIENDLY_COLS = {
    "DistName": "District",
    "CampName": "Campus",
    "Group": "Student Group",
    "Students_Mskd": "Gr. 11–12 Students",
    "Exnees_Mskd": "AP Examinees",
    "Part_Rate": "Participation Rate (%)",
    "Exnees_Crit_Mskd": "Examinees Scoring ≥ 3",
    "Exnees_Above_Crit_Rate": "Examinees ≥ 3 (%)",
    "Exams_Mskd": "Total AP Exams",
    "Exams_Crit_Mskd": "Exams Scoring ≥ 3",
    "Exams_Above_Crit_Rate": "Exams ≥ 3 (%)",
}


def format_summary_table(frame: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Select display columns, format percentages cleanly, and rename to intuitive headers."""
    out = frame[cols].copy()
    for rate_col in ["Part_Rate", "Exnees_Above_Crit_Rate", "Exams_Above_Crit_Rate"]:
        if rate_col in out.columns:
            out[rate_col] = out[rate_col].apply(
                lambda v: "Suppressed" if pd.isna(v) else (f"{v:.1f}%" if isinstance(v, (int, float)) else str(v))
            )
    return out.rename(columns=FRIENDLY_COLS)


@st.cache_data
def load_data() -> pd.DataFrame:
    if not PROCESSED_PARQUET_PATH.exists():
        df = build_clean_dataset()
    else:
        df = pd.read_parquet(PROCESSED_PARQUET_PATH)

    # Ensure estimated exam intensity is always available even if older Parquet exists
    if "Exams_Per_Examinee_Est" not in df.columns:
        df["Exams_Per_Examinee_Est"] = np.where(
            df["Exnees_upper"] > 0, df["Exams_upper"] / df["Exnees_upper"], np.nan
        )
    return df


df = load_data()

# --- Sidebar Controls ---
st.sidebar.header("District & Campus Controls")
districts = sorted(df["DistName"].unique())
selected_district = st.sidebar.selectbox("Primary District", districts, index=0)

dist_campuses = sorted(df[df["DistName"] == selected_district]["CampName"].unique())
selected_campus = st.sidebar.selectbox("Primary Campus (Deep Dive)", dist_campuses, index=0)

selected_category = st.sidebar.selectbox("Subgroup Dimension", list(CATEGORY_MAP.keys()), index=0)

rate_metric = st.sidebar.radio(
    "Pass Rate Metric Definition",
    options=["Exnees_Above_Crit_Rate_num", "Exams_Above_Crit_Rate_num"],
    format_func=lambda x: (
        "% of Examinees Scoring ≥ 3 (Student-Level)"
        if x == "Exnees_Above_Crit_Rate_num"
        else "% of Total AP Exams Scoring ≥ 3 (Exam-Level)"
    ),
)

# --- Header & FERPA One-Liner ---
st.title("🎓 Central Texas AP Participation & Mastery Explorer (2024–25)")
st.caption(
    "Comparing Leander ISD & Round Rock ISD Campuses using Texas Education Agency (TEA) Grades 11–12 AP Data. "
    "Under federal FERPA student-privacy rules, TEA masks small subgroup counts as `<N` (an upper-bound ceiling) rather than citing exact headcounts."
)

with st.expander("ℹ️ How to Read TEA Metrics & FERPA Masking"):
    st.markdown(
        """
        - **Participation Rate (%):** Share of Grades 11–12 students taking at least one AP exam.
        - **Examinees ≥ 3 (%):** Share of AP test-takers who earned a college-credit-eligible score of **3 or higher** on at least one AP exam.
        - **Exams ≥ 3 (%):** Share of **all AP exams taken** that scored **3 or higher**.
        - **Why `<N` appears alongside exact `%`:** To protect student privacy under FERPA, TEA replaces exact counts with upper bounds (e.g., `<225` means fewer than 225 students) while still reporting the group's pass percentage when safe to do so.
        """
    )

tab1, tab2, tab3, tab4 = st.tabs([
    "🏫 Within campus: Deep Dive",
    "📊 Within-District Campus Comparison",
    "🌐 Cross-District Regional Comparison",
    "🔍 Data Hygiene & FERPA Audit",
])

# ==============================================================================
# TAB 1: WITHIN CAMPUS: DEEP DIVE
# ==============================================================================
with tab1:
    c_df = df[(df["DistName"] == selected_district) & (df["CampName"] == selected_campus)].copy()
    overall = c_df[c_df["Group"] == "All Students"].iloc[0]

    st.subheader(f"{selected_campus} ({selected_district}) — 2024–25 Snapshot")
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Grades 11–12 Students", overall["Students_Mskd"])
    k2.metric("AP Examinees", overall["Exnees_Mskd"], f"{overall['Part_Rate_num']:.1f}% Participation")
    k3.metric("Examinees Scoring ≥ 3", f"{overall['Exnees_Above_Crit_Rate_num']:.1f}%", f"Count: {overall['Exnees_Crit_Mskd']}")
    k4.metric("Exams Scoring ≥ 3", f"{overall['Exams_Above_Crit_Rate_num']:.1f}%", f"{overall['Exams_Crit_Mskd']} / {overall['Exams_Mskd']} exams")
    load_val = overall["Exams_Per_Examinee"] if pd.notna(overall["Exams_Per_Examinee"]) else overall["Exams_Per_Examinee_Est"]
    load_suffix = "" if pd.notna(overall["Exams_Per_Examinee"]) else " (est.)"
    k5.metric("Avg Exams / Examinee", f"{load_val:.2f}{load_suffix}")

    st.divider()
    col_l, col_r = st.columns(2)

    sub_df = c_df[c_df["Category"] == selected_category].copy()
    sub_df["Count_Label"] = np.where(
        sub_df["Exnees_is_masked"],
        sub_df["Exnees_Mskd"] + " (FERPA masked)",
        sub_df["Exnees_Mskd"],
    )

    with col_l:
        st.markdown(f"**1. Distribution of AP Examinees by {selected_category}**")
        plot_dist = sub_df.sort_values("Exnees_upper", ascending=True)
        max_x = max(plot_dist["Exnees_upper"].max() * 1.38, 10)

        fig_dist = px.bar(
            plot_dist,
            x="Exnees_upper",
            y="Group",
            orientation="h",
            color="Exnees_is_masked",
            color_discrete_map={False: "#1f77b4", True: "#9ecae1"},
            text="Count_Label",
            labels={
                "Exnees_upper": "AP Examinees (Upper Bound if Masked)",
                "Group": "",
                "Exnees_is_masked": "FERPA Masked (<N)",
            },
        )
        fig_dist.update_traces(textposition="outside", cliponaxis=False)
        fig_dist.update_layout(
            height=430,
            xaxis_range=[0, max_x],
            margin=dict(l=10, r=30, t=20, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_dist, use_container_width=True)

    with col_r:
        st.markdown(f"**2. % Scoring ≥ 3 vs. Participation Rate by {selected_category}**")
        valid_rates = sub_df.dropna(subset=[rate_metric]).copy()
        if valid_rates.empty:
            st.info("Pass rates for all groups in this dimension are suppressed by TEA under FERPA.")
        else:
            fig_pass = go.Figure()
            fig_pass.add_trace(go.Bar(
                name="Participation Rate (%)",
                x=valid_rates["Group"],
                y=valid_rates["Part_Rate_num"],
                marker_color="#6baed6",
                text=valid_rates["Part_Rate_num"].round(1).astype(str) + "%",
                textposition="outside",
                cliponaxis=False,
            ))
            fig_pass.add_trace(go.Bar(
                name="Score ≥ 3 Rate (%)",
                x=valid_rates["Group"],
                y=valid_rates[rate_metric],
                marker_color="#08519c",
                text=valid_rates[rate_metric].round(1).astype(str) + "%",
                textposition="outside",
                cliponaxis=False,
            ))
            fig_pass.add_hline(
                y=overall[rate_metric],
                line_dash="dash",
                line_color="#d95f02",
                annotation_text=f"Campus Overall: {overall[rate_metric]:.1f}%",
                annotation_position="top left",
                annotation_font_color="#d95f02",
                annotation_bgcolor="rgba(255, 255, 255, 0.85)",
            )
            fig_pass.update_layout(
                barmode="group",
                yaxis_range=[0, 118],
                height=430,
                margin=dict(l=10, r=10, t=35, b=20),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig_pass, use_container_width=True)

    st.markdown(f"**3. Subgroup Performance Summary — {selected_campus}**")
    st.caption("Note: Percentages reflect exact TEA rates even when student/exam headcounts are shown as `<N` upper bounds.")
    t1_cols = [
        "Group", "Students_Mskd", "Exnees_Mskd", "Part_Rate",
        "Exnees_Crit_Mskd", "Exnees_Above_Crit_Rate",
        "Exams_Mskd", "Exams_Crit_Mskd", "Exams_Above_Crit_Rate",
    ]
    st.dataframe(format_summary_table(sub_df, t1_cols), use_container_width=True, hide_index=True)

# ==============================================================================
# TAB 2: WITHIN-DISTRICT CAMPUS COMPARISON
# ==============================================================================
with tab2:
    st.subheader(f"{selected_district} — Campus-to-Campus Comparison")
    comp_group_d = st.selectbox(
        "Select Student Group (Within-District):",
        ["All Students"] + [g for grp_list in CATEGORY_MAP.values() for g in grp_list],
        key="within_dist_grp",
    )

    d_comp = df[(df["DistName"] == selected_district) & (df["Group"] == comp_group_d)].copy()
    d_valid = d_comp.dropna(subset=["Part_Rate_num", rate_metric]).copy()

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Participation vs. Score ≥ 3 Matrix**")
        if d_valid.empty:
            st.warning("No campuses in this district have unmasked rates for this subgroup.")
        else:
            fig_sc = px.scatter(
                d_valid,
                x="Part_Rate_num",
                y=rate_metric,
                size="Exams_upper",
                color="CampName",
                text="CampName",
                labels={
                    "Part_Rate_num": "AP Participation Rate (%)",
                    rate_metric: "Score ≥ 3 Rate (%)",
                    "Exams_upper": "Total AP Exams",
                },
            )
            fig_sc.update_traces(textposition="top center", cliponaxis=False)
            fig_sc.update_layout(height=430, showlegend=False, yaxis_range=[0, 108])
            st.plotly_chart(fig_sc, use_container_width=True)

    with c2:
        st.markdown("**Score ≥ 3 Ranking Across Campuses**")
        d_sorted = d_valid.sort_values(rate_metric, ascending=True)
        fig_rk = px.bar(
            d_sorted,
            x=rate_metric,
            y="CampName",
            orientation="h",
            text=d_sorted[rate_metric].round(1).astype(str) + "%",
            color=rate_metric,
            color_continuous_scale="Blues",
            labels={rate_metric: "Score ≥ 3 Rate (%)", "CampName": ""},
        )
        fig_rk.update_traces(textposition="outside", cliponaxis=False)
        fig_rk.update_layout(height=430, coloraxis_showscale=False, xaxis_range=[0, 112])
        st.plotly_chart(fig_rk, use_container_width=True)

    st.markdown(f"**Campus Summary Table — {selected_district} ({comp_group_d})**")
    t2_cols = [
        "CampName", "Students_Mskd", "Exnees_Mskd", "Part_Rate",
        "Exnees_Crit_Mskd", "Exnees_Above_Crit_Rate",
        "Exams_Mskd", "Exams_Crit_Mskd", "Exams_Above_Crit_Rate",
    ]
    st.dataframe(format_summary_table(d_comp, t2_cols), use_container_width=True, hide_index=True)

# ==============================================================================
# TAB 3: CROSS-DISTRICT REGIONAL COMPARISON (LEANDER ISD vs. ROUND ROCK ISD)
# ==============================================================================
with tab3:
    st.subheader("Cross-District Benchmark: Leander ISD vs. Round Rock ISD")
    selected_districts_multi = st.multiselect(
        "Districts Included in Benchmark:",
        options=districts,
        default=districts,
    )
    comp_group_x = st.selectbox(
        "Select Student Group (Cross-District):",
        ["All Students"] + [g for grp_list in CATEGORY_MAP.values() for g in grp_list],
        key="cross_dist_grp",
    )

    x_df = df[(df["DistName"].isin(selected_districts_multi)) & (df["Group"] == comp_group_x)].copy()
    x_valid = x_df.dropna(subset=["Part_Rate_num", rate_metric]).copy()

    if x_valid.empty:
        st.warning("No unmasked records available for this subgroup across selected districts.")
    else:
        col_x1, col_x2 = st.columns(2)
        with col_x1:
            st.markdown("**All Campuses: Participation vs. Mastery by District**")
            fig_x_sc = px.scatter(
                x_valid,
                x="Part_Rate_num",
                y=rate_metric,
                size="Exams_upper",
                color="DistName",
                text="CampName",
                color_discrete_map={"Leander ISD": "#1b9e77", "Round Rock ISD": "#d95f02"},
                labels={
                    "Part_Rate_num": "AP Participation Rate (%)",
                    rate_metric: "Score ≥ 3 Rate (%)",
                    "DistName": "District",
                },
            )
            fig_x_sc.update_traces(textposition="top center", cliponaxis=False)
            fig_x_sc.update_layout(height=460, yaxis_range=[0, 108])
            st.plotly_chart(fig_x_sc, use_container_width=True)

        with col_x2:
            st.markdown("**Combined Campus Leaderboard (Score ≥ 3 Rate)**")
            x_sorted = x_valid.sort_values(rate_metric, ascending=True)
            fig_x_bar = px.bar(
                x_sorted,
                x=rate_metric,
                y="CampName",
                color="DistName",
                orientation="h",
                text=x_sorted[rate_metric].round(1).astype(str) + "%",
                color_discrete_map={"Leander ISD": "#1b9e77", "Round Rock ISD": "#d95f02"},
                labels={rate_metric: "Score ≥ 3 Rate (%)", "CampName": "", "DistName": "District"},
            )
            fig_x_bar.update_traces(textposition="outside", cliponaxis=False)
            fig_x_bar.update_layout(height=460, xaxis_range=[0, 112])
            st.plotly_chart(fig_x_bar, use_container_width=True)

        st.markdown("**District-Level Summary (Unmasked Campus Medians & Estimated Totals)**")
        dist_summary = (
            x_valid.groupby("DistName", as_index=False)
            .agg(
                Campuses_Reported=("CampName", "count"),
                Median_Participation_Pct=("Part_Rate_num", "median"),
                Median_Score_3Plus_Pct=(rate_metric, "median"),
                Total_Exams_Est=("Exams_upper", "sum"),
                Avg_Exams_Per_Examinee_Est=("Exams_Per_Examinee_Est", "mean"),
            )
            .round(2)
            .rename(columns={
                "DistName": "District",
                "Campuses_Reported": "Campuses Reported",
                "Median_Participation_Pct": "Median Participation (%)",
                "Median_Score_3Plus_Pct": "Median Score ≥ 3 (%)",
                "Total_Exams_Est": "Total AP Exams (Upper Est.)",
                "Avg_Exams_Per_Examinee_Est": "Avg Exams / Examinee (Est.)",
            })
        )
        st.dataframe(dist_summary, use_container_width=True, hide_index=True)

# ==============================================================================
# TAB 4: DATA HYGIENE & FERPA AUDIT
# ==============================================================================
with tab4:
    st.subheader("Data Hygiene & FERPA Suppression Audit")
    total_rows = len(df)
    masked_exnees = df["Exnees_is_masked"].sum()
    suppressed_rates = df["Exnees_Above_Crit_Rate_num"].isna().sum()
    unmatched = df[df["is_unmatched_peims"]]

    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Total Audited Rows", f"{total_rows:,}")
    a2.metric("FERPA-Masked Examinees", f"{masked_exnees:,} ({masked_exnees/total_rows*100:.1f}%)")
    a3.metric("Suppressed Pass Rates", f"{suppressed_rates:,} ({suppressed_rates/total_rows*100:.1f}%)")
    a4.metric("Unmatched PEIMS 'Missing*' Rows", f"{len(unmatched)}")

    st.info(
        "**Why `Missing Migratory` shows exact counts (e.g., `1` or `2`) while `Migratory` is masked as `<25`:** "
        "TEA applies `<25` FERPA masking to protected student groups (like `Migratory`) so individual student identities cannot be deduced. "
        "`Missing *` rows represent administrative PEIMS data-linkage gaps (records missing that indicator in PEIMS) and are only masked by TEA if publishing the exact number would allow back-calculating a protected group."
    )

    if not unmatched.empty:
        st.markdown("**Rows Where College Board Examinees Exceeded PEIMS Student Counts (`Missing *` Buckets):**")
        t4_cols = ["DistName", "CampName", "Group", "Students_Mskd", "Exnees_Mskd", "Exams_Mskd"]
        st.dataframe(format_summary_table(unmatched, t4_cols), use_container_width=True, hide_index=True)






# RUN 1
# import numpy as np
# import pandas as pd
# import plotly.express as px
# import plotly.graph_objects as go
# import streamlit as st

# from src.config import CATEGORY_MAP, PROCESSED_PARQUET_PATH
# from src.prepare_data import build_clean_dataset

# st.set_page_config(
#     page_title="Central Texas AP Analytics Explorer (Leander & Round Rock ISDs)",
#     page_icon="🎓",
#     layout="wide",
# )


# @st.cache_data
# def load_data() -> pd.DataFrame:
#     if not PROCESSED_PARQUET_PATH.exists():
#         return build_clean_dataset()
#     return pd.read_parquet(PROCESSED_PARQUET_PATH)


# df = load_data()

# # --- Sidebar: Cascading District & Campus Filters ---
# st.sidebar.header("District & Campus Controls")
# districts = sorted(df["DistName"].unique())
# selected_district = st.sidebar.selectbox("Primary District", districts, index=0)

# dist_campuses = sorted(df[df["DistName"] == selected_district]["CampName"].unique())
# selected_campus = st.sidebar.selectbox("Primary Campus (Within-Campus View)", dist_campuses, index=0)

# selected_category = st.sidebar.selectbox("Subgroup Dimension", list(CATEGORY_MAP.keys()), index=0)

# rate_metric = st.sidebar.radio(
#     "Pass Rate Metric Definition",
#     options=["Exnees_Above_Crit_Rate_num", "Exams_Above_Crit_Rate_num"],
#     format_func=lambda x: (
#         "% of Examinees Scoring ≥ 3 (Student-Level)"
#         if x == "Exnees_Above_Crit_Rate_num"
#         else "% of Total AP Exams Scoring ≥ 3 (Exam-Level)"
#     ),
# )

# # --- Header ---
# st.title("🎓 Central Texas AP Participation & Mastery Explorer (2024–25)")
# st.caption(
#     "Comparing Leander ISD & Round Rock ISD Campuses using Texas Education Agency (TEA) Grades 11–12 AP Data. "
#     "FERPA-masked values (`<N`) are explicitly flagged."
# )

# tab1, tab2, tab3, tab4 = st.tabs([
#     "🏫 Within-Campus Deep-Dive",
#     "📊 Within-District Campus Comparison",
#     "🌐 Cross-District Regional Comparison",
#     "🔍 Data Hygiene & FERPA Audit",
# ])

# # ==============================================================================
# # TAB 1: WITHIN-CAMPUS DEEP DIVE
# # ==============================================================================
# with tab1:
#     c_df = df[(df["DistName"] == selected_district) & (df["CampName"] == selected_campus)].copy()
#     overall = c_df[c_df["Group"] == "All Students"].iloc[0]

#     st.subheader(f"{selected_campus} ({selected_district}) — 2024–25 Snapshot")
#     k1, k2, k3, k4, k5 = st.columns(5)
#     k1.metric("Grades 11–12 Students", overall["Students_Mskd"])
#     k2.metric("AP Examinees", overall["Exnees_Mskd"], f"{overall['Part_Rate_num']:.1f}% Participation")
#     k3.metric("Examinees Scoring ≥ 3", f"{overall['Exnees_Above_Crit_Rate_num']:.1f}%", f"Count: {overall['Exnees_Crit_Mskd']}")
#     k4.metric("Exams Scoring ≥ 3", f"{overall['Exams_Above_Crit_Rate_num']:.1f}%", f"{overall['Exams_Crit_Mskd']} / {overall['Exams_Mskd']} exams")
#     load_val = overall["Exams_Per_Examinee"] if pd.notna(overall["Exams_Per_Examinee"]) else overall["Exams_Per_Examinee_Est"]
#     load_suffix = "" if pd.notna(overall["Exams_Per_Examinee"]) else " (est.)"
#     k5.metric("Avg Exams / Examinee", f"{load_val:.2f}{load_suffix}")

#     st.divider()
#     col_l, col_r = st.columns(2)

#     sub_df = c_df[c_df["Category"] == selected_category].copy()
#     sub_df["Count_Label"] = np.where(
#         sub_df["Exnees_is_masked"],
#         sub_df["Exnees_Mskd"] + " (FERPA masked)",
#         sub_df["Exnees_Mskd"],
#     )

#     with col_l:
#         st.markdown(f"**1. Distribution of AP Examinees by {selected_category}**")
#         fig_dist = px.bar(
#             sub_df.sort_values("Exnees_upper", ascending=True),
#             x="Exnees_upper",
#             y="Group",
#             orientation="h",
#             color="Exnees_is_masked",
#             color_discrete_map={False: "#1f77b4", True: "#9ecae1"},
#             text="Count_Label",
#             labels={
#                 "Exnees_upper": "AP Examinees (Upper Bound if Masked)",
#                 "Group": "",
#                 "Exnees_is_masked": "FERPA Masked (<N)",
#             },
#         )
#         fig_dist.update_traces(textposition="outside")
#         fig_dist.update_layout(height=420, margin=dict(l=10, r=40, t=20, b=20))
#         st.plotly_chart(fig_dist, use_container_width=True)

#     with col_r:
#         st.markdown(f"**2. % Scoring ≥ 3 vs. Participation Rate by {selected_category}**")
#         valid_rates = sub_df.dropna(subset=[rate_metric]).copy()
#         if valid_rates.empty:
#             st.info("Pass rates for all groups in this dimension are suppressed by TEA under FERPA.")
#         else:
#             fig_pass = go.Figure()
#             fig_pass.add_trace(go.Bar(
#                 name="Participation Rate (%)",
#                 x=valid_rates["Group"],
#                 y=valid_rates["Part_Rate_num"],
#                 marker_color="#6baed6",
#                 text=valid_rates["Part_Rate_num"].round(1).astype(str) + "%",
#                 textposition="outside",
#             ))
#             fig_pass.add_trace(go.Bar(
#                 name="Score ≥ 3 Rate (%)",
#                 x=valid_rates["Group"],
#                 y=valid_rates[rate_metric],
#                 marker_color="#08519c",
#                 text=valid_rates[rate_metric].round(1).astype(str) + "%",
#                 textposition="outside",
#             ))
#             fig_pass.add_hline(
#                 y=overall[rate_metric],
#                 line_dash="dash",
#                 line_color="#d95f02",
#                 annotation_text=f"Campus Overall ({overall[rate_metric]:.1f}%)",
#             )
#             fig_pass.update_layout(barmode="group", yaxis_range=[0, 114], height=420)
#             st.plotly_chart(fig_pass, use_container_width=True)

#     st.dataframe(
#         sub_df[[
#             "Group", "Students_Mskd", "Exnees_Mskd", "Part_Rate",
#             "Exnees_Crit_Mskd", "Exnees_Above_Crit_Rate",
#             "Exams_Mskd", "Exams_Crit_Mskd", "Exams_Above_Crit_Rate",
#         ]],
#         use_container_width=True,
#         hide_index=True,
#     )

# # ==============================================================================
# # TAB 2: WITHIN-DISTRICT CAMPUS COMPARISON
# # ==============================================================================
# with tab2:
#     st.subheader(f"{selected_district} — Campus-to-Campus Comparison")
#     comp_group_d = st.selectbox(
#         "Select Student Group (Within-District):",
#         ["All Students"] + [g for grp_list in CATEGORY_MAP.values() for g in grp_list],
#         key="within_dist_grp",
#     )

#     d_comp = df[(df["DistName"] == selected_district) & (df["Group"] == comp_group_d)].copy()
#     d_valid = d_comp.dropna(subset=["Part_Rate_num", rate_metric]).copy()

#     c1, c2 = st.columns(2)
#     with c1:
#         st.markdown("**Participation vs. Score ≥ 3 Matrix**")
#         if d_valid.empty:
#             st.warning("No campuses in this district have unmasked rates for this subgroup.")
#         else:
#             fig_sc = px.scatter(
#                 d_valid,
#                 x="Part_Rate_num",
#                 y=rate_metric,
#                 size="Exams_upper",
#                 color="CampName",
#                 text="CampName",
#                 labels={
#                     "Part_Rate_num": "AP Participation Rate (%)",
#                     rate_metric: "Score ≥ 3 Rate (%)",
#                     "Exams_upper": "Total AP Exams",
#                 },
#             )
#             fig_sc.update_traces(textposition="top center")
#             fig_sc.update_layout(height=430, showlegend=False)
#             st.plotly_chart(fig_sc, use_container_width=True)

#     with c2:
#         st.markdown("**Score ≥ 3 Ranking Across Campuses**")
#         fig_rk = px.bar(
#             d_valid.sort_values(rate_metric, ascending=True),
#             x=rate_metric,
#             y="CampName",
#             orientation="h",
#             text=d_valid.sort_values(rate_metric, ascending=True)[rate_metric].round(1).astype(str) + "%",
#             color=rate_metric,
#             color_continuous_scale="Blues",
#             labels={rate_metric: "Score ≥ 3 Rate (%)", "CampName": ""},
#         )
#         fig_rk.update_traces(textposition="outside")
#         fig_rk.update_layout(height=430, coloraxis_showscale=False, xaxis_range=[0, 108])
#         st.plotly_chart(fig_rk, use_container_width=True)

#     st.dataframe(
#         d_comp[[
#             "CampName", "Students_Mskd", "Exnees_Mskd", "Part_Rate",
#             "Exnees_Crit_Mskd", "Exnees_Above_Crit_Rate",
#             "Exams_Mskd", "Exams_Crit_Mskd", "Exams_Above_Crit_Rate",
#         ]],
#         use_container_width=True,
#         hide_index=True,
#     )

# # ==============================================================================
# # TAB 3: CROSS-DISTRICT REGIONAL COMPARISON (LEANDER ISD vs. ROUND ROCK ISD)
# # ==============================================================================
# with tab3:
#     st.subheader("Cross-District Benchmark: Leander ISD vs. Round Rock ISD")
#     selected_districts_multi = st.multiselect(
#         "Districts Included in Benchmark:",
#         options=districts,
#         default=districts,
#     )
#     comp_group_x = st.selectbox(
#         "Select Student Group (Cross-District):",
#         ["All Students"] + [g for grp_list in CATEGORY_MAP.values() for g in grp_list],
#         key="cross_dist_grp",
#     )

#     x_df = df[(df["DistName"].isin(selected_districts_multi)) & (df["Group"] == comp_group_x)].copy()
#     x_valid = x_df.dropna(subset=["Part_Rate_num", rate_metric]).copy()

#     if x_valid.empty:
#         st.warning("No unmasked records available for this subgroup across selected districts.")
#     else:
#         col_x1, col_x2 = st.columns(2)
#         with col_x1:
#             st.markdown("**All 12 Campuses: Participation vs. Mastery by District**")
#             fig_x_sc = px.scatter(
#                 x_valid,
#                 x="Part_Rate_num",
#                 y=rate_metric,
#                 size="Exams_upper",
#                 color="DistName",
#                 text="CampName",
#                 color_discrete_map={"Leander ISD": "#1b9e77", "Round Rock ISD": "#d95f02"},
#                 labels={
#                     "Part_Rate_num": "AP Participation Rate (%)",
#                     rate_metric: "Score ≥ 3 Rate (%)",
#                     "DistName": "District",
#                 },
#             )
#             fig_x_sc.update_traces(textposition="top center")
#             fig_x_sc.update_layout(height=460)
#             st.plotly_chart(fig_x_sc, use_container_width=True)

#         with col_x2:
#             st.markdown("**Combined Campus Leaderboard (Score ≥ 3 Rate)**")
#             x_sorted = x_valid.sort_values(rate_metric, ascending=True)
#             fig_x_bar = px.bar(
#                 x_sorted,
#                 x=rate_metric,
#                 y="CampName",
#                 color="DistName",
#                 orientation="h",
#                 text=x_sorted[rate_metric].round(1).astype(str) + "%",
#                 color_discrete_map={"Leander ISD": "#1b9e77", "Round Rock ISD": "#d95f02"},
#                 labels={rate_metric: "Score ≥ 3 Rate (%)", "CampName": "", "DistName": "District"},
#             )
#             fig_x_bar.update_traces(textposition="outside")
#             fig_x_bar.update_layout(height=460, xaxis_range=[0, 108])
#             st.plotly_chart(fig_x_bar, use_container_width=True)

#         st.markdown("**District-Level Summary (Unmasked Campus Averages & Totals)**")
#         dist_summary = (
#             x_valid.groupby("DistName", as_index=False)
#             .agg(
#                 Campuses_Reported=("CampName", "count"),
#                 Median_Participation_Pct=("Part_Rate_num", "median"),
#                 Median_Score_3Plus_Pct=(rate_metric, "median"),
#                 Total_Exams_Est=("Exams_upper", "sum"),
#                 Avg_Exams_Per_Examinee=("Exams_Per_Examinee_Est", "mean"),
#             )
#             .round(2)
#         )
#         st.dataframe(dist_summary, use_container_width=True, hide_index=True)

# # ==============================================================================
# # TAB 4: DATA HYGIENE & FERPA AUDIT
# # ==============================================================================
# with tab4:
#     st.subheader("Data Hygiene & FERPA Suppression Audit")
#     total_rows = len(df)
#     masked_exnees = df["Exnees_is_masked"].sum()
#     suppressed_rates = df["Exnees_Above_Crit_Rate_num"].isna().sum()
#     unmatched = df[df["is_unmatched_peims"]]

#     a1, a2, a3, a4 = st.columns(4)
#     a1.metric("Total Audited Rows", f"{total_rows:,}")
#     a2.metric("FERPA-Masked Examinees", f"{masked_exnees:,} ({masked_exnees/total_rows*100:.1f}%)")
#     a3.metric("Suppressed Pass Rates", f"{suppressed_rates:,} ({suppressed_rates/total_rows*100:.1f}%)")
#     a4.metric("Unmatched PEIMS 'Missing*' Rows", f"{len(unmatched)}")

#     if not unmatched.empty:
#         st.markdown("**Rows Where College Board Examinees Exceeded PEIMS Student Counts (`Missing *` Buckets):**")
#         st.dataframe(
#             unmatched[["DistName", "CampName", "Group", "Students_Mskd", "Exnees_Mskd", "Exams_Mskd"]],
#             use_container_width=True,
#             hide_index=True,
#         )