import base64
from pathlib import Path
import streamlit as st
import altair as alt


# 1. Define the theme OUTSIDE apply_global_styles
def cfpb_cream_theme():
    return {
        "config": {
            "background": "#F8F5EB",
            "view": {
                "fill": "#F8F5EB",
                "stroke": None
            },
            "axis": {
                "labelColor": "#687168",
                "titleColor": "#263B32",
                "gridColor": "#E5DFD0",
                "domainColor": "#B8B5A8",
                "tickColor": "#B8B5A8"
            }
        }
    }


# 2. Apply global styles
def apply_global_styles():

    try:
        alt.themes.register("cfpb_cream", cfpb_cream_theme)
    except ValueError:
        pass

    alt.themes.enable("cfpb_cream")  # Apply a consistent cream theme to all Altair charts

    image_path = (
        Path(__file__).resolve().parents[1]
        / "static"
        / "complaint-background.webp"
    )

    image_css = ""

    if image_path.exists():
        with open(image_path, "rb") as image_file:
            encoded_image = base64.b64encode(image_file.read()).decode()

        image_css = f"""
            background-image:
                linear-gradient(
                    rgba(238, 234, 224, 0.48),
                    rgba(238, 234, 224, 0.48)
                ),
                url("data:image/webp;base64,{encoded_image}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
            background-repeat: no-repeat;
        """

    st.markdown(
        f"""
        <style>

        :root {{
            --forest: #263b32;
            --forest-light: #3d5747;
            --olive: #78866b;
            --sage: #aab49b;
            --cream: #eeeae0;
            --charcoal: #303832;
            --muted: #687168;
            --border: rgba(65, 78, 65, 0.18);
        }}

        /* MAIN BACKGROUND */

        .stApp {{
            background: transparent !important;
            color: var(--charcoal);
        }}

        .stApp::before {{
            content: "";
            position: fixed;
            inset: 0;
            z-index: 0;
            pointer-events: none;
            {image_css}
        }}

        [data-testid="stHeader"] {{
            background: transparent !important;
        }}

        [data-testid="stAppViewContainer"] {{
            background: transparent !important;
        }}

        [data-testid="stMain"] {{
            background: transparent !important;
        }}

        [data-testid="stMainBlockContainer"] {{
            position: relative;
            z-index: 1;
            max-width: 1550px;
            padding-top: 2rem;
            padding-bottom: 3rem;
        }}

        /* TYPOGRAPHY */

        h1, h2, h3 {{
            color: var(--forest) !important;
            font-family: Georgia, serif !important;
        }}

        h1 {{
            font-weight: 600 !important;
            letter-spacing: -0.7px;
        }}

        p, label, [data-testid="stMarkdownContainer"] {{
            color: var(--charcoal);
        }}

        /* SIDEBAR */

        [data-testid="stSidebar"] {{
            background: linear-gradient(
                180deg,
                #263b32 0%,
                #344b3e 100%
            ) !important;
        }}

        [data-testid="stSidebar"] * {{
            color: #f3f0e8 !important;
        }}

        [data-testid="stSidebar"] hr {{
            border-color: rgba(255,255,255,0.2);
        }}

        /* KPI CARDS */

        [data-testid="stMetric"] {{
            background: rgba(248, 246, 239, 0.88);
            border: 1px solid var(--border);
            border-left: 4px solid var(--olive);
            border-radius: 12px;
            padding: 18px 20px;
            box-shadow: 0 4px 14px rgba(38, 59, 50, 0.07);
            min-height: 110px;
        }}

        [data-testid="stMetricLabel"] {{
            color: var(--muted) !important;
        }}

        [data-testid="stMetricValue"] {{
            color: var(--forest) !important;
            font-weight: 700 !important;
        }}

        /* PANELS */

        [data-testid="stVerticalBlockBorderWrapper"] {{
            background: rgba(248, 246, 239, 0.72);
            border-color: var(--border) !important;
            border-radius: 14px;
        }}

        /* BUTTONS: forest-green background with white text */

        .stButton > button,
        .stDownloadButton > button,
        .stFormSubmitButton > button,
        .stLinkButton > a,
        button[kind="primary"],
        button[kind="secondary"] {{
            background: var(--forest) !important;
            color: #FFFFFF !important;
            border: 1px solid var(--forest) !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
        }}

        .stButton > button *,
        .stDownloadButton > button *,
        .stFormSubmitButton > button *,
        .stLinkButton > a * {{
            color: #FFFFFF !important;
            fill: #FFFFFF !important;
        }}

        .stButton > button:hover,
        .stDownloadButton > button:hover,
        .stFormSubmitButton > button:hover,
        .stLinkButton > a:hover,
        button[kind="primary"]:hover,
        button[kind="secondary"]:hover {{
            background: var(--forest-light) !important;
            color: #FFFFFF !important;
            border-color: var(--forest-light) !important;
        }}

        .stButton > button:disabled,
        .stDownloadButton > button:disabled,
        .stFormSubmitButton > button:disabled {{
            background: #687168 !important;
            color: #FFFFFF !important;
            opacity: 0.65 !important;
        }}

        /* INPUTS */

        div[data-baseweb="select"] > div,
        div[data-baseweb="input"] > div,
        div[data-baseweb="textarea"] {{
            background: rgba(250, 249, 245, 0.94);
            border-radius: 8px;
        }}

        /* TABLES */

        [data-testid="stDataFrame"] {{
            background: rgba(248, 246, 239, 0.88);
            border: 1px solid var(--border);
            border-radius: 10px;
            overflow: hidden;
        }}

        /* CHART BACKGROUNDS */

        /* CHART BACKGROUNDS */

        /* CHART BACKGROUNDS */

        [data-testid="stVegaLiteChart"],
        [data-testid="stArrowVegaLiteChart"],
        [data-testid="stPlotlyChart"],
        [data-testid="stPyplotChart"] {{
            background: rgba(248, 245, 235, 0.88) !important;
            border: 1px solid rgba(65, 78, 65, 0.12) !important;
            border-radius: 14px !important;
             box-shadow: 0 3px 12px rgba(38, 59, 50, 0.04) !important;
            padding: 10px !important;
        }}

        [data-testid="stVegaLiteChart"] iframe,
        [data-testid="stPlotlyChart"] iframe {{
            background: transparent !important;
        }}
        

        /* ALERTS AND EXPANDERS */

        [data-testid="stAlert"] {{
            border-radius: 10px;
        }}

        [data-testid="stExpander"] {{
            background: rgba(248, 246, 239, 0.82);
            border: 1px solid var(--border);
            border-radius: 10px;
        }}

        hr {{
            border-color: var(--border);
        }}

        </style>
        """,
        unsafe_allow_html=True
    )



# Reusable table display helper.
# Keep Streamlit's native interactive dataframe renderer so tables remain visible,
# scrollable, sortable, and selectable. The surrounding container receives the
# shared cream treatment from the CSS above.
def style_table(dataframe):
    """Return the dataframe unchanged for Streamlit's native grid renderer."""
    return dataframe


def display_table(dataframe, **kwargs):
    """Display a visible, interactive dataframe using Streamlit's native grid."""
    st.dataframe(dataframe, **kwargs)
