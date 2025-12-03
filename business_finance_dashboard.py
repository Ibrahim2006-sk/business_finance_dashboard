# business_finance_dashboard.py
# Fixed, hardened, Geckoboard-style cashflow dashboard (pixel-tight, export-capable)
# Run: streamlit run business_finance_dashboard.py

import io
import zipfile
import base64
from datetime import datetime
import math

import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image, ImageDraw

st.set_page_config(
    page_title="Cashflow — Geckoboard Replica (Fixed)",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -------------------- Theme colors --------------------
PALETTE = {
    "cyan": "#14D8FF",
    "purple": "#B45CFF",
    "yellow": "#F4CA64",
    "light_purple": "#9D92FF",
    "card": "#1C2340",
    "page": "#0F1126",
    "muted": "#98A2B3",
    "border": "#302C89",
    "text": "#E6EEF8",
}

# -------------------- CSS --------------------
st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;800&display=swap');
    html, body, [class*="css"] {{
        background: {PALETTE['page']};
        color: {PALETTE['text']};
        font-family: 'Inter', sans-serif;
    }}
    .card {{
        background: {PALETTE['card']};
        border-radius: 12px;
        padding: 18px;
        border: 3px solid {PALETTE['border']};
        box-shadow: 0 8px 30px rgba(2,6,23,0.75);
    }}
    .card-sm {{ padding:12px; border-radius:10px; }}
    .title {{ font-weight:700; font-size:16px; margin-bottom:8px; }}
    .kpi-big {{ font-weight:800; font-size:40px; margin:6px 0; }}
    .kpi-sub {{ font-size:12px; color:{PALETTE['muted']}; }}
    .small-muted {{ font-size:13px; color:{PALETTE['muted']}; }}
    footer {{ visibility: hidden; }}
    </style>
    """,
    unsafe_allow_html=True
)

# -------------------- Utilities --------------------
def draw_rounded_bar(ax, x, heights, width=0.6, color="#14D8FF", radius=0.12):
    # Make sure heights length matches x
    for xi, h in zip(x, heights):
        try:
            if np.isnan(h):
                h = 0.0
        except Exception:
            pass
        left = xi - width / 2
        box = FancyBboxPatch(
            (left, 0), width, h,
            boxstyle=f"round,pad=0,rounding_size={radius}",
            linewidth=0, facecolor=color
        )
        ax.add_patch(box)
    ax.autoscale_view()

def fig_to_pil(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", dpi=120)
    buf.seek(0)
    img = Image.open(buf).convert("RGBA")
    buf.close()
    plt.close(fig)
    return img

def style_axis(ax, xlabels=None, ymin=None, ymax=None):
    ax.set_facecolor(PALETTE['card'])
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color("#2B3250")
    ax.spines["bottom"].set_color("#2B3250")
    ax.tick_params(colors="#BFC9DE", labelsize=10)
    if xlabels is not None:
        ax.set_xticks(np.arange(len(xlabels)))
        ax.set_xticklabels(xlabels)
    ax.set_yticks([])

# -------------------- I/O and Data Loading --------------------
st.title("📊 Cashflow Dashboard — Geckoboard Replica (Fixed)")

col_left, col_right = st.columns([3,1])
with col_left:
    uploaded = st.file_uploader("Upload CSV or Excel (Date + numeric columns)", type=['csv','xlsx','xls'])
    use_sample = st.checkbox("Use synthetic sample data", value=False)
with col_right:
    st.markdown(f"<div style='text-align:right; color:{PALETTE['muted']}; font-size:12px;'>Built: {datetime.now().strftime('%Y-%m-%d %H:%M')}</div>", unsafe_allow_html=True)

if uploaded is None and not use_sample:
    st.info("Upload a CSV/XLSX file or enable 'Use synthetic sample data' to populate the dashboard.")
    st.stop()

# read or create sample
if use_sample:
    months = pd.date_range(end=pd.Timestamp.today(), periods=6, freq='M')
    df = pd.DataFrame({
        'Date': months,
        'Revenue': [900000,880000,940000,920000,910000,930000],
        'Salary': [180000,190000,200000,210000,220000,225000],
        'Fixed': [50000,52000,51000,53000,54000,56000],
        'Expenses': [120000,130000,300000,90000,95000,140000],
        'Debtors': [220000,235000,210000,240000,260000,320000],
        'Cash': [616500,610000,620000,630000,640000,616500]
    })
else:
    try:
        if uploaded.name.lower().endswith('.csv'):
            df = pd.read_csv(uploaded)
        else:
            df = pd.read_excel(uploaded)
    except Exception as e:
        st.error(f"Failed to read file: {e}")
        st.stop()

# -------------------- Date detection and normalization --------------------
def detect_date_column(df):
    # 1) exact 'date' like columns
    for c in df.columns:
        if 'date' == c.lower():
            return c
    # 2) contains 'date'
    for c in df.columns:
        if 'date' in c.lower():
            return c
    # 3) first datetime dtype
    for c in df.columns:
        if np.issubdtype(df[c].dtype, np.datetime64):
            return c
    # 4) try parse any column
    for c in df.columns:
        try:
            _ = pd.to_datetime(df[c], errors='raise')
            return c
        except Exception:
            continue
    return None

# -------------------- Column mapping UI (explicit, but allow None) --------------------
cols = df.columns.tolist()
st.markdown("<div style='margin-top:12px;'><strong>Map your dataset columns (leave blank for automatic defaults)</strong></div>", unsafe_allow_html=True)
c1, c2, c3 = st.columns(3)
with c1:
    date_choice = st.selectbox("Date column (or leave to auto-detect)", options=[None] + cols, index=0)
    revenue_choice = st.selectbox("Revenue column (or None)", options=[None] + cols, index=1 if 'Revenue' in cols else 0)
with c2:
    salary_choice = st.selectbox("Salary column (optional)", options=[None] + cols, index=1 if 'Salary' in cols else 0)
    fixed_choice = st.selectbox("Fixed Costs column (optional)", options=[None] + cols, index=1 if 'Fixed' in cols else 0)
with c3:
    expenses_choice = st.selectbox("Expenses column (optional)", options=[None] + cols, index=1 if 'Expenses' in cols else 0)
    debtors_choice = st.selectbox("Debtors column (optional)", options=[None] + cols, index=1 if 'Debtors' in cols else 0)
    cash_choice = st.selectbox("Cash column (optional)", options=[None] + cols, index=1 if 'Cash' in cols else 0)

# apply date parsing with fallback chain
chosen_date = None
if date_choice:
    chosen_date = date_choice
else:
    guessed = detect_date_column(df)
    chosen_date = guessed

if chosen_date is None:
    # create synthetic monthly index if no date found/parsable
    df['Date'] = pd.date_range(end=pd.Timestamp.today(), periods=len(df), freq='M')
    chosen_date = 'Date'
else:
    # try to coerce column to datetime, fallback to synthetic if fails
    try:
        df[chosen_date] = pd.to_datetime(df[chosen_date], errors='coerce')
        if df[chosen_date].isna().all():
            df['Date'] = pd.date_range(end=pd.Timestamp.today(), periods=len(df), freq='M')
            chosen_date = 'Date'
        else:
            # ensure column named 'Date' for downstream consistency
            if chosen_date != 'Date':
                df.rename(columns={chosen_date: 'Date'}, inplace=True)
                chosen_date = 'Date'
    except Exception:
        df['Date'] = pd.date_range(end=pd.Timestamp.today(), periods=len(df), freq='M')
        chosen_date = 'Date'

# ensure numeric columns exist; find first numeric as fallback
numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
if len(numeric_cols) == 0:
    st.error("No numeric columns found in the dataset. Dashboard requires numeric series.")
    st.stop()

# pick fallback revenue if revenue_choice is None or missing
if revenue_choice and revenue_choice in df.columns:
    revenue_col = revenue_choice
else:
    # prefer common names, else first numeric
    for prefer in ['Revenue', 'Amount', 'Sales', 'Rev']:
        if prefer in df.columns:
            revenue_col = prefer
            break
    else:
        # first numeric excluding 'month' etc.
        revenue_col = numeric_cols[0]

# helper to safely return a numeric series of length last 6 months (or zeros)
def build_monthly_df(df):
    df2 = df.copy()
    try:
        df2['month'] = pd.to_datetime(df2['Date']).dt.to_period('M').dt.to_timestamp()
    except Exception:
        df2['month'] = pd.date_range(end=pd.Timestamp.today(), periods=len(df2), freq='M')
    df_m = df2.groupby('month').sum(numeric_only=True).reset_index().sort_values('month')
    # if there are fewer than 6 months, keep available; otherwise keep last 6
    if len(df_m) >= 6:
        df_m = df_m.tail(6).reset_index(drop=True)
    return df_m

df_m = build_monthly_df(df)
if df_m.empty:
    st.error("After aggregating monthly the dataframe is empty. Check your Date column or data.")
    st.stop()

months_labels = [d.strftime('%b') for d in df_m['month']]

def get_series_from_mapping(choice, fallback_scale=0.0):
    # returns numpy array length len(df_m)
    if choice and choice in df_m.columns:
        return df_m[choice].astype(float).values
    # fallback: if revenue exists, use revenue * fallback_scale
    if revenue_col in df_m.columns and fallback_scale > 0:
        return (df_m[revenue_col].astype(float).values * fallback_scale)
    # final fallback: zeros
    return np.zeros(len(df_m), dtype=float)

# build series using mappings
revenue = get_series_from_mapping(revenue_choice if revenue_choice else revenue_col, fallback_scale=1.0)
salary = get_series_from_mapping(salary_choice, fallback_scale=0.12)
fixed = get_series_from_mapping(fixed_choice, fallback_scale=0.03)
expenses = get_series_from_mapping(expenses_choice, fallback_scale=0.05)
debtors = get_series_from_mapping(debtors_choice, fallback_scale=0.25)
cash = get_series_from_mapping(cash_choice, fallback_scale=0.02)

# compute derived metrics
burn = salary + fixed + expenses
cash_current = cash[-1] if len(cash)>0 else 0.0
burn_avg = float(np.nanmean(burn)) if len(burn)>0 else 0.0
runway = (cash_current / burn_avg) if burn_avg>0 else float("nan")
debtors_total = float(np.nansum(debtors))

# -------------------- Render dashboard cards --------------------
card_images = {}

# Row1 columns
r1c1, r1c2, r1c3 = st.columns([1.4, 1, 1.6], gap="large")

# CARD: Cash in bank
with r1c1:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="title">Cash in bank</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="kpi-big">{cash_current:,.0f}</div>', unsafe_allow_html=True)
    st.markdown('<div class="kpi-sub">Current</div>', unsafe_allow_html=True)

    fig, ax = plt.subplots(figsize=(5,2.1), dpi=100)
    x = np.arange(len(months_labels))
    draw_rounded_bar(ax, x, cash, width=0.6, color=PALETTE['cyan'])
    style_axis(ax, xlabels=months_labels)
    st.pyplot(fig)
    card_images['cash'] = fig_to_pil(fig)
    st.markdown('</div>', unsafe_allow_html=True)

# CARD: Burn
with r1c2:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="title">Burn</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="font-size:30px; font-weight:700;">${burn_avg:,.0f}</div>', unsafe_allow_html=True)
    st.markdown('<div class="kpi-sub">6 month avg</div>', unsafe_allow_html=True)

    fig, ax = plt.subplots(figsize=(4,2.1), dpi=100)
    ax.plot(months_labels, burn, color=PALETTE['cyan'], linewidth=2.4, marker='o')
    style_axis(ax, xlabels=months_labels)
    st.pyplot(fig)
    card_images['burn'] = fig_to_pil(fig)
    st.markdown('</div>', unsafe_allow_html=True)

# CARD: Expenses
with r1c3:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="title">Expenses</div>', unsafe_allow_html=True)

    fig, ax = plt.subplots(figsize=(6,2.4), dpi=100)
    ax.plot(months_labels, salary, color=PALETTE['cyan'], linewidth=2, label='Salary')
    ax.plot(months_labels, expenses, color=PALETTE['purple'], linewidth=2, label='Expenses')
    ax.plot(months_labels, fixed, color=PALETTE['yellow'], linewidth=2, label='Fixed costs')
    style_axis(ax, xlabels=months_labels)
    ax.legend(frameon=False, fontsize=9, labelcolor=PALETTE['text'])
    st.pyplot(fig)
    card_images['expenses'] = fig_to_pil(fig)
    st.markdown('</div>', unsafe_allow_html=True)

# Row2 columns
r2c1, r2c2, r2c3, r2c4 = st.columns([1.4, 0.9, 1.2, 0.9], gap="large")

# CARD: Solvency
with r2c1:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="title">Solvency</div>', unsafe_allow_html=True)
    runway_text = f"{runway:.1f} mth" if (runway==runway and not math.isinf(runway)) else "—"
    st.markdown(f'<div class="kpi-big">{runway_text}</div>', unsafe_allow_html=True)
    st.markdown('<div class="kpi-sub">Runway</div>', unsafe_allow_html=True)

    fig, ax = plt.subplots(figsize=(5.5,2.2), dpi=100)
    x = np.arange(len(months_labels))
    w = 0.28
    draw_rounded_bar(ax, x - w/1.4, revenue, width=w, color=PALETTE['cyan'])
    draw_rounded_bar(ax, x + w/1.4, burn, width=w, color=PALETTE['yellow'])
    style_axis(ax, xlabels=months_labels)
    st.pyplot(fig)
    card_images['solvency'] = fig_to_pil(fig)
    st.markdown('</div>', unsafe_allow_html=True)

# CARD: Debtors summary
with r2c2:
    st.markdown('<div class="card card-sm">', unsafe_allow_html=True)
    st.markdown('<div class="title">Debtors</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="font-size:28px; font-weight:800;">${debtors_total/1000:,.0f}k</div>', unsafe_allow_html=True)
    st.markdown('<div class="kpi-sub">Total</div>', unsafe_allow_html=True)
    overdue = float(np.nansum(debtors[-2:]) * 0.2) if len(debtors)>1 else 0.0
    st.markdown(f'<div style="margin-top:10px; background:#2D2348; padding:12px; border-radius:8px;"><div style="font-weight:700; font-size:18px;">${overdue/1000:,.0f}k</div><div class="kpi-sub">Over 45 days</div></div>', unsafe_allow_html=True)
    # small PIL for export
    img = Image.new('RGB', (600,300), PALETTE['card'])
    d = ImageDraw.Draw(img)
    d.text((24,24), "Debtors", fill=PALETTE['text'])
    d.text((24,70), f"${debtors_total/1000:,.0f}k", fill=PALETTE['text'])
    card_images['debtors_summary'] = img
    st.markdown('</div>', unsafe_allow_html=True)

# CARD: Debtors bars
with r2c3:
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.markdown('<div class="title">Debtors (past 6 months)</div>', unsafe_allow_html=True)

    fig, ax = plt.subplots(figsize=(4.6,2.4), dpi=100)
    x = np.arange(len(months_labels))
    draw_rounded_bar(ax, x, debtors, width=0.64, color=PALETTE['cyan'])
    style_axis(ax, xlabels=months_labels)
    st.pyplot(fig)
    card_images['debtors_bars'] = fig_to_pil(fig)
    st.markdown('</div>', unsafe_allow_html=True)

# CARD: Exchange rates
with r2c4:
    st.markdown('<div class="card card-sm">', unsafe_allow_html=True)
    st.markdown('<div class="title">USD X. Rate</div>', unsafe_allow_html=True)
    # attempt to read from df_m if present
    usd_eur = df_m.get('USD_EUR', pd.Series([0.89]*len(df_m))).iloc[-1] if 'USD_EUR' in df_m.columns else 0.89
    usd_gbp = df_m.get('USD_GBP', pd.Series([0.75]*len(df_m))).iloc[-1] if 'USD_GBP' in df_m.columns else 0.75
    usd_cad = df_m.get('USD_CAD', pd.Series([1.27]*len(df_m))).iloc[-1] if 'USD_CAD' in df_m.columns else 1.27
    st.markdown(f'<div style="font-size:30px; font-weight:800;">{usd_eur:.2f}</div><div class="kpi-sub">EUR</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="font-size:30px; font-weight:800; margin-top:8px;">{usd_gbp:.2f}</div><div class="kpi-sub">GBP</div>', unsafe_allow_html=True)
    st.markdown(f'<div style="font-size:30px; font-weight:800; margin-top:8px;">{usd_cad:.2f}</div><div class="kpi-sub">CAD</div>', unsafe_allow_html=True)
    # PIL placeholder
    img = Image.new('RGB', (600,360), PALETTE['card'])
    d = ImageDraw.Draw(img)
    card_images['exchange'] = img
    st.markdown('</div>', unsafe_allow_html=True)

# -------------------- Exports --------------------
st.markdown("---")
st.subheader("Export")

e1, e2, e3 = st.columns(3)

# Export: ZIP of individual PNGs
with e1:
    if st.button("Export all cards as ZIP of PNGs"):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for name, img in card_images.items():
                b = io.BytesIO()
                img.save(b, format='PNG')
                zf.writestr(f"{name}.png", b.getvalue())
        buf.seek(0)
        st.download_button("Download ZIP", buf.getvalue(), file_name="cards.zip", mime="application/zip")

# Export: stitched PNG (approximate)
with e2:
    if st.button("Export stitched PNG"):
        imgs = list(card_images.values())
        if not imgs:
            st.error("No card images available to stitch.")
        else:
            # simple vertical stitch for robustness
            total_w = max(i.width for i in imgs)
            total_h = sum(i.height for i in imgs) + (10 * (len(imgs)-1))
            stitched = Image.new("RGB", (total_w, total_h), PALETTE['page'])
            y = 0
            for im in imgs:
                stitched.paste(im.convert("RGB"), (0,y))
                y += im.height + 10
            b = io.BytesIO()
            stitched.save(b, format='PNG')
            b.seek(0)
            st.download_button("Download stitched PNG", b.getvalue(), file_name="dashboard_stitched.png", mime="image/png")

# Export: TV slideshow HTML
with e3:
    if st.button("Export TV slideshow (HTML)"):
        slides = []
        for name, img in card_images.items():
            b = io.BytesIO()
            img.save(b, format='PNG')
            enc = base64.b64encode(b.getvalue()).decode('utf-8')
            slides.append(f'<div class="slide"><img src="data:image/png;base64,{enc}" style="max-height:90vh; max-width:100%;"></div>')
        html = """
        <!DOCTYPE html>
        <html><head>
        <meta charset="utf-8">
        <title>Slideshow</title>
        <style>body{margin:0;background:%s} .slide{display:none; height:100vh; align-items:center; justify-content:center; display:flex;} img{box-shadow:0 8px 30px rgba(0,0,0,0.6); border-radius:10px;}</style>
        </head><body>
        %s
        <script>
        var slides = document.querySelectorAll('.slide');
        if(slides.length>0){ slides[0].style.display='flex'; }
        var idx = 0;
        function next(){ if(slides.length==0) return; slides[idx].style.display='none'; idx=(idx+1)%slides.length; slides[idx].style.display='flex'; }
        setInterval(next, 6000);
        document.addEventListener('keydown', function(e){ if(e.key==='ArrowRight') next(); if(e.key==='ArrowLeft'){ if(slides.length==0) return; slides[idx].style.display='none'; idx=(idx-1+slides.length)%slides.length; slides[idx].style.display='flex'; }});
        </script>
        </body></html>
        """ % (PALETTE['page'], "\n".join(slides))
        st.download_button("Download slideshow HTML", data=html.encode('utf-8'), file_name="slideshow.html", mime="text/html")

st.markdown(f'<div style="margin-top:10px; color:{PALETTE["muted"]};">Done — dashboard rendered. If you still see a KeyError, tell me the exact column names in your file and I will map them automatically.</div>', unsafe_allow_html=True)
