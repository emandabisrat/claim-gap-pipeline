import os, re, duckdb, streamlit as st, plotly.express as px
from html import escape

st.set_page_config(page_title="Label Check", layout="wide")
GREEN, ORANGE, RED = "#1B7F3B", "#F28C28", "#D8452B"
GAP = "read_parquet('data/gold/fact_claim_gap/*.parquet')"
DIM = "read_parquet('data/silver/dim_product/*.parquet')"
NUT = "read_parquet('data/silver/fact_nutrition/*.parquet')"
CL = "read_parquet('data/silver/bridge_claim/*.parquet')"
ING = "read_parquet('data/gold/ing_flags.parquet')"
ING_PATH = "data/gold/ing_flags.parquet"
PAT = r"\b(sugar|sucre|azucar|zucker|glucose syrup|glucose-fructose|fructose|dextrose|honey|miel|invert sugar|agave|molasses|sirop de glucose|sirop d''agave)\b"
WORDS = ["sugar", "sucre", "azucar", "zucker", "glucose syrup", "glucose-fructose", "fructose", "dextrose",
         "honey", "miel", "invert sugar", "agave", "molasses", "sirop de glucose"]
HL = re.compile(r"\b(" + "|".join(re.escape(w) for w in WORDS) + r")\b", re.I)

# Approximate list of retailer / private-label brands that appear in the data
PRIVATE_LABEL = ["carrefour", "auchan", "leader price", "marque repère", "u", "cora", "hacendado", "aldi", "lidl",
                 "tesco", "waitrose", "intermarché", "monoprix", "casino", "franprix", "coop", "migros", "edeka",
                 "rewe", "kaufland", "mercadona", "dia", "sainsbury's", "asda", "morrisons", "m&s", "365",
                 "great value", "kirkland signature", "trader joe's", "good & gather", "market pantry", "o organics"]

AISLE = {"no_added_sugar": "No added sugar", "low_sugar": "Low sugar", "low_fat": "Low fat",
         "low_salt": "Low salt", "high_protein": "High protein"}
UNIT = {"no_added_sugar": "g sugar", "low_sugar": "g sugar", "low_fat": "g fat",
        "low_salt": "g salt", "high_protein": "% protein"}
CLAIM_NUTRIENT = {"no_added_sugar": "sugars", "low_sugar": "sugars", "low_fat": "fat",
                  "low_salt": "salt", "high_protein": "proteins"}
INFO = {
    "no_added_sugar": ("Packs that say 'no added sugar'.", ""),
    "low_sugar": ("Packs that say 'low sugar'.", "Rule: more than 5 g of sugar per 100 g gets flagged (the usual low-sugar limit)."),
    "low_fat": ("Packs that say 'low fat'.", "Rule: more than 3 g of fat per 100 g gets flagged (the usual low-fat limit)."),
    "low_salt": ("Packs that say 'low salt'.", "Rule: more than 0.3 g of salt per 100 g gets flagged (the usual low-salt limit)."),
    "high_protein": ("Packs that say 'high protein'.", "Rule: protein must supply at least 20% of the calories. Below that, the pack gets flagged."),
}
NF_ROWS = [("energy-kcal", "Energy (kcal)", False), ("fat", "Fat (g)", False), ("saturated-fat", "of which saturates (g)", True),
           ("carbohydrates", "Carbohydrate (g)", False), ("sugars", "of which sugars (g)", True),
           ("fiber", "Fibre (g)", False), ("proteins", "Protein (g)", False), ("salt", "Salt (g)", False)]

ICON = {
 "apple": '<svg viewBox="0 0 64 64"><path d="M32 18c-6-6-20-4-20 12 0 14 9 26 16 26 2 0 3-1 4-1s2 1 4 1c7 0 16-12 16-26 0-16-14-18-20-12z" fill="#E5484D"/><path d="M32 18c0-6 3-10 8-12-1 6-3 10-8 12z" fill="#2E9E4F"/></svg>',
 "carrot": '<svg viewBox="0 0 64 64"><path d="M14 50L46 18Q52 22 50 28L22 56Q16 56 14 50Z" fill="#F28C28"/><path d="M46 18Q50 8 58 10Q54 16 52 22Z" fill="#2E9E4F"/><path d="M46 18Q38 10 40 4Q46 8 50 16Z" fill="#2E9E4F"/></svg>',
 "milk": '<svg viewBox="0 0 64 64"><path d="M20 22L32 10L44 22V56H20Z" fill="#fff" stroke="#4A90D9" stroke-width="3" stroke-linejoin="round"/><rect x="20" y="32" width="24" height="12" fill="#4A90D9"/></svg>',
 "bread": '<svg viewBox="0 0 64 64"><path d="M12 28C12 18 22 12 32 12S52 18 52 28c0 3-2 4-4 4v20H16V32c-2 0-4-1-4-4z" fill="#E8B96A"/><path d="M24 24v6M32 22v8M40 24v6" stroke="#B98A3E" stroke-width="3" stroke-linecap="round"/></svg>',
 "tomato": '<svg viewBox="0 0 64 64"><circle cx="32" cy="36" r="20" fill="#E5484D"/><path d="M32 16l-7 7 7-2 7 2z" fill="#2E9E4F"/><path d="M32 11v9" stroke="#2E9E4F" stroke-width="3" stroke-linecap="round"/></svg>',
 "lemon": '<svg viewBox="0 0 64 64"><ellipse cx="32" cy="34" rx="22" ry="15" fill="#F5D547" transform="rotate(-20 32 34)"/><path d="M52 24l6-4" stroke="#D9B92E" stroke-width="3" stroke-linecap="round"/></svg>',
 "banana": '<svg viewBox="0 0 64 64"><path d="M12 20C14 44 34 54 56 44C46 48 30 42 22 18Z" fill="#F5D547" stroke="#C9A92E" stroke-width="2" stroke-linejoin="round"/></svg>',
 "cheese": '<svg viewBox="0 0 64 64"><path d="M8 42L56 24V48H8Z" fill="#F5C24A"/><circle cx="22" cy="42" r="3" fill="#E0A82E"/><circle cx="38" cy="38" r="3" fill="#E0A82E"/><circle cx="47" cy="42" r="2.5" fill="#E0A82E"/></svg>',
 "basket": '<svg viewBox="0 0 64 64"><path d="M10 26h44l-5 28H15z" fill="#C79A5B"/><path d="M20 26l8-12M44 26l-8-12" stroke="#8C6A34" stroke-width="3" stroke-linecap="round"/></svg>',
}
CLAIM_ICON = {"no_added_sugar": "apple", "low_sugar": "lemon", "low_fat": "milk", "low_salt": "bread", "high_protein": "carrot"}

st.markdown("""
<style>
[data-testid="stAppViewContainer"], .stApp { background-color: #E9D9BD; }
#MainMenu, footer, [data-testid="stToolbar"] { display: none; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 1150px; }
[data-testid="stSidebar"] { border-right: 1px solid #CDB98F; }
.awning { height: 30px; border-radius: 16px 16px 0 0; position: relative; z-index: 2;
  background: repeating-linear-gradient(90deg, #1B7F3B 0, #1B7F3B 48px, #F8FCF8 48px, #F8FCF8 96px); }
.awning:after { content: ""; position: absolute; left: 0; right: 0; bottom: -13px; height: 14px;
  background: radial-gradient(circle at 24px 0, #1B7F3B 23px, transparent 24px) 0 0 / 96px 14px repeat-x,
              radial-gradient(circle at 72px 0, #F8FCF8 23px, transparent 24px) 0 0 / 96px 14px repeat-x; }
.hero { background: #fff; border: 1.5px solid #CFE3D3; border-top: none; border-radius: 0 0 22px 22px; padding: 34px 34px 24px 34px;
  margin-bottom: 16px; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 6px 16px rgba(27,127,59,0.10); }
.hero .kicker { color: #F28C28; font-size: 0.78rem; letter-spacing: 2px; font-weight: 800; }
.hero h1 { margin: 2px 0 6px 0; font-size: 2.5rem; font-weight: 800; color: #1B7F3B; }
.hero p { margin: 0; font-size: 1.02rem; color: #4A6354; max-width: 600px; }
.hero-art svg { width: 62px; height: 62px; margin-left: 8px; background: #F4EAD5; border-radius: 50%; padding: 9px; }
.risks { display: flex; gap: 14px; margin-bottom: 14px; }
.risk { flex: 1; background: #fff; border: 1.5px solid #CFE3D3; border-radius: 16px; padding: 12px 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
.risk b { color: #D8452B; display: block; }
.risk span { color: #5C7266; font-size: 0.88rem; }
.steps { display: flex; gap: 14px; margin-bottom: 18px; }
.step { flex: 1; background: #fff; border: 1.5px solid #CFE3D3; border-radius: 16px; padding: 14px 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
.step .n { background: #F28C28; color: #fff; width: 26px; height: 26px; border-radius: 50%; text-align: center; font-weight: 800; line-height: 26px; margin-bottom: 6px; }
.step b { display: block; font-size: 1rem; }
.step span { color: #5C7266; font-size: 0.9rem; }
.aisle { background: #FFF8EC; border: 1.5px dashed #F28C28; border-radius: 14px; padding: 12px 18px; margin: 10px 0 16px 0; }
.aisle b { color: #C96A00; }
.shelf { display: flex; gap: 22px; align-items: flex-end; padding: 6px 22px 2px 22px; border-bottom: 10px solid #C79A5B; border-radius: 6px; margin: 4px 0 18px 0; }
.shelf svg { width: 46px; height: 46px; }
div[role="radiogroup"] label { background: #fff; border: 1.5px solid #CFE3D3; border-radius: 999px; padding: 6px 16px; margin-right: 6px; }
[data-testid="stMetric"] { background: #fff; border: 1.5px solid #CFE3D3; border-radius: 16px; padding: 14px 20px; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
[data-testid="stMetricValue"] { color: #1B7F3B; font-weight: 800; }
button[role="tab"] { font-weight: 700; }
.card { background: #fff; border: 1.5px solid #D9E8DC; border-radius: 18px; padding: 16px 18px; margin-bottom: 14px; box-shadow: 0 3px 10px rgba(0,0,0,0.06); min-height: 168px; position: relative; }
.card svg { width: 34px; height: 34px; }
.card .brand { font-size: 0.72rem; text-transform: uppercase; letter-spacing: 1px; color: #7A8F82; font-weight: 700; margin-top: 4px; }
.card .name { font-size: 1.02rem; font-weight: 700; margin: 3px 0 12px 0; line-height: 1.25; }
.tag { display: inline-block; background: #FFF3E0; border: 1.5px dashed #F28C28; border-radius: 10px; padding: 6px 12px; }
.tag .val { font-size: 1.05rem; font-weight: 800; color: #C96A00; }
.tag .lim { font-size: 0.8rem; color: #8A6A3A; margin-left: 8px; }
.pill { position: absolute; top: 16px; right: 16px; font-size: 0.7rem; font-weight: 800; color: #fff; border-radius: 999px; padding: 3px 10px; text-transform: uppercase; }
.pill.high { background: #D8452B; } .pill.medium { background: #F28C28; }
.big { background: #fff; border: 1.5px solid #CFE3D3; border-radius: 20px; padding: 26px; text-align: center; box-shadow: 0 2px 8px rgba(0,0,0,0.05); }
.big .num { font-size: 3.4rem; font-weight: 800; }
.big .lbl { color: #5C7266; font-weight: 600; margin-top: 4px; }
.front { background: #fff; border: 2px solid #1B7F3B; border-radius: 18px; padding: 22px; text-align: center; box-shadow: 0 3px 10px rgba(0,0,0,0.08); }
.front .tagline { color: #7A8F82; font-size: 0.72rem; letter-spacing: 2px; font-weight: 800; }
.front .badge { display: inline-block; margin: 14px 0; background: #1B7F3B; color: #fff; font-weight: 800; border-radius: 999px; padding: 12px 22px; font-size: 1.1rem; }
.front .pname { font-size: 1.15rem; font-weight: 800; }
.front .pbrand { color: #7A8F82; text-transform: uppercase; letter-spacing: 1px; font-size: 0.8rem; margin-top: 4px; }
.nf { background: #fff; border: 2px solid #1F2D24; padding: 10px 14px; font-family: Helvetica, Arial, sans-serif; }
.nf .t { font-size: 1.5rem; font-weight: 900; border-bottom: 8px solid #1F2D24; padding-bottom: 2px; }
.nf .s { font-size: 0.8rem; border-bottom: 3px solid #1F2D24; padding: 3px 0; }
.nf .r { display: flex; justify-content: space-between; border-bottom: 1px solid #1F2D24; padding: 3px 0; font-size: 0.92rem; }
.nf .r.sub { padding-left: 16px; color: #3B473F; }
.nf .r.key { background: #FFF3E0; font-weight: 800; color: #C96A00; }
.ing { background: #fff; border: 1.5px solid #CFE3D3; border-radius: 12px; padding: 12px 14px; margin-top: 10px; font-size: 0.9rem; line-height: 1.5; }
mark { background: #FFD9A0; color: #8A3B00; padding: 0 3px; border-radius: 4px; font-weight: 700; }
.verdict { background: #FFF8EC; border: 1.5px dashed #F28C28; border-radius: 12px; padding: 10px 14px; margin-top: 10px; }
</style>
""", unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def q(sql, params=()):
    return duckdb.connect().execute(sql, list(params)).fetchdf()

@st.cache_data(show_spinner=False)
def pack_details(code):
    n = q(f"select nutrient, value_100g from {NUT} where code = ?", [code])
    d = q(f"select ingredients_text from {DIM} where code = ?", [code])
    return n, d

def pretty_country(tag):
    t = str(tag).split(":", 1)[-1]
    if t == "world":
        return "Worldwide (unspecified)"
    return " ".join(w if w in ("of", "and") else w.capitalize() for w in t.replace("-", " ").split())

def style_bar(fig, xt, yt):
    fig.update_traces(marker_color=GREEN)
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white", margin=dict(l=10, r=10, t=10, b=10), height=420,
                      xaxis_title=xt, yaxis_title=yt, hoverlabel=dict(bgcolor="white"))
    fig.update_xaxes(gridcolor="#E8EFE9", range=[0, 100])
    return fig

# One-time helper: which 'no added sugar' packs list an added-sugar ingredient (the ingredient check)
if not os.path.exists(ING_PATH):
    with st.spinner("First run: preparing the ingredient check (about a minute)..."):
        duckdb.connect().execute(f"""copy (
            select c.code, regexp_matches(lower(left(d.ingredients_text, 3000)), '{PAT}') as ing_flag,
                   left(d.ingredients_text, 700) as ing
            from {CL} c join {DIM} d using (code)
            where c.claim_type = 'no_added_sugar' and d.ingredients_text is not null and d.ingredients_text <> ''
        ) to '{ING_PATH}' (format parquet)""")

# ---------- header ----------
art = "".join(ICON[k] for k in ["apple", "carrot", "milk", "bread"])
st.markdown(f'<div class="awning"></div><div class="hero"><div><div class="kicker">FOR COMPLIANCE AND PRIVATE-LABEL TEAMS</div><h1>Label Check</h1>'
            f'<p>Which packs on your shelves make health claims that their own ingredients and nutrition contradict? '
            f'Label Check checked 4.9 million products and ranks the ones to review first, because your team can only look at a handful by hand.</p></div>'
            f'<div class="hero-art">{art}</div></div>', unsafe_allow_html=True)
st.markdown('<div class="risks">'
            '<div class="risk"><b>Regulator attention</b><span>Claims that contradict the label draw scrutiny from regulators.</span></div>'
            '<div class="risk"><b>Class-action lawsuits</b><span>A misleading "healthy" claim can turn into a consumer lawsuit.</span></div>'
            '<div class="risk"><b>Lost shopper trust</b><span>Shoppers who read the back of the pack stop believing the front.</span></div></div>'
            '<div class="steps">'
            '<div class="step"><div class="n">1</div><b>Read the front</b><span>We collect claims printed on packs, like "no added sugar" or "low fat".</span></div>'
            '<div class="step"><div class="n">2</div><b>Check the back</b><span>We compare each claim with the pack\'s own nutrition numbers and ingredient list.</span></div>'
            '<div class="step"><div class="n">3</div><b>Review the riskiest first</b><span>Packs with the biggest gap rise to the top. These are review flags, not legal findings.</span></div>'
            '</div>', unsafe_allow_html=True)

# ---------- controls ----------
claims = q(f"select distinct claim_type from {GAP} order by 1")["claim_type"].tolist()
order = [c for c in AISLE if c in claims]
claim = st.radio("Pick an aisle (the claim on the pack)", order, format_func=lambda c: AISLE[c], horizontal=True)

top = q(f"""select country, count(*) as n from (select unnest(countries_tags) as country from {GAP})
            group by 1 having count(*) >= 200 order by n desc limit 40""")
opts = {"All countries": None}
for t in top["country"]:
    opts[pretty_country(t)] = t
country_label = st.sidebar.selectbox("Country where the pack is sold", list(opts), index=0,
                                     help="Show only products sold in this country, for example the United States. A pack sold in several countries counts under each.")
ct_tag = opts[country_label]
method = "Sugar limit"
if claim == "no_added_sugar":
    method = st.sidebar.radio("Review list for 'no added sugar'", ["Ingredient check (recommended)", "Sugar limit"],
                              help="Ingredient check: flag packs whose ingredient list contains an added sugar. Sugar limit: flag packs with more than 5 g sugar per 100 g.")
ingmode = claim == "no_added_sugar" and method.startswith("Ingredient")
min_n = st.sidebar.slider("Minimum products per brand or country", 10, 200, 30,
                          help="Hides brands and countries with too few products to compare fairly.")
clean = st.sidebar.checkbox("Hide impossible values (over 100 per 100 g)", True,
                            help="Some crowd-sourced entries are typos. Tick to leave them out.")
private = st.sidebar.checkbox("Private-label (retailer) brands only", False,
                              help="Show only store brands such as Carrefour, Auchan, Aldi, Lidl and Hacendado (approximate list).")
st.sidebar.caption("Data: Open Food Facts (crowd-sourced, ODbL licence). Results are review flags for compliance teams, not legal conclusions.")

# Query building blocks (they switch between the sugar-limit rule and the ingredient check)
if ingmode:
    FROM = f"{GAP} g join {ING} i using (code)"
    FLAG = "ing_flag"
    NOTNULL = "true"
    ORDER = "metric_value desc nulls last, code"
    extra = "and (metric_value is null or metric_value <= 100)" if clean else ""
else:
    FROM = GAP
    FLAG = "gap_flag"
    NOTNULL = "gap_flag is not null"
    ORDER = "ratio desc, code"
    extra = "and metric_value <= 100" if clean else ""
pl_sql = "and brand in (" + ",".join("?" * len(PRIVATE_LABEL)) + ")" if private else ""
pl_par = PRIVATE_LABEL if private else []
ct_sql = "and list_contains(countries_tags, ?)" if ct_tag else ""
ct_par = [ct_tag] if ct_tag else []
flt = f"{pl_sql} {ct_sql}"
flt_par = pl_par + ct_par

what, rule = INFO[claim]
if ingmode:
    rule = ("Ingredient check: a pack is flagged when its ingredient list contains an added sugar, such as sugar, glucose syrup or honey. "
            "This is the list a reviewer should work from. It covers packs that have an ingredient list.")
elif claim == "no_added_sugar":
    rule = ("Sugar limit: more than 5 g of sugar per 100 g gets flagged. This is crude, because fruit has natural sugar, "
            "so most of these flags are false alarms. Switch back to the ingredient check in the sidebar.")
st.markdown(f'<div class="aisle"><b>{AISLE[claim]}.</b> {what} {rule}</div>', unsafe_allow_html=True)

# ---------- headline numbers ----------
if ingmode:
    k = q(f"""select (select count(*) from {GAP} where claim_type = 'no_added_sugar' {flt}) as n,
              count(*) as wd, count(*) filter (where ing_flag) as fl
              from {GAP} g join {ING} i using (code) where claim_type = 'no_added_sugar' {flt}""", flt_par + flt_par).iloc[0]
else:
    k = q(f"""select count(*) n, count(*) filter (where gap_flag is not null) wd,
              count(*) filter (where gap_flag) fl from {GAP} where claim_type = ? {flt}""", [claim] + flt_par).iloc[0]
if int(k["wd"]) == 0:
    st.warning("No products match these filters. Pick another country or aisle, or untick the private-label box.")
    st.stop()
if ct_tag or private:
    scope = []
    if ct_tag:
        scope.append(f"sold in {country_label}")
    if private:
        scope.append("from retailer (private-label) brands")
    st.info("Showing products " + " and ".join(scope) + ".")
c1, c2, c3 = st.columns(3)
c1.metric("Products with this claim", f"{int(k['n']):,}", help="Packs in the database that carry this claim.")
if ingmode:
    c2.metric("With an ingredient list to check", f"{int(k['wd']):,}", help="Packs that have an ingredient list the check can read.")
    c3.metric("Flagged: lists an added sugar", f"{int(k['fl']):,}  ({100*k['fl']/k['wd']:.1f}%)", help="Packs that say 'no added sugar' but list an added sugar.")
else:
    c2.metric("Enough data to check", f"{int(k['wd']):,}", help="Packs that also list the nutrition value needed to test the claim.")
    c3.metric("Flagged for review", f"{int(k['fl']):,}  ({100*k['fl']/k['wd']:.1f}%)", help="Packs whose numbers do not support the claim under the rule above.")
days = int(k["fl"]) * 5 / 60 / 8
if ingmode:
    sl = int(q(f"select count(*) filter (where gap_flag) as f from {GAP} where claim_type = 'no_added_sugar' {flt}", flt_par)["f"][0])
    st.caption(f"At an assumed 5 minutes per pack, this list is about {days:,.0f} working days of review, "
               f"compared with about {sl*5/60/8:,.0f} working days for the sugar-limit list.")
else:
    st.caption(f"At an assumed 5 minutes per pack, reviewing every flagged pack by hand would take about {days:,.0f} working days. "
               f"That is why the list is ranked.")

t1, t2, t3, t4 = st.tabs(["Review queue", "Brands", "Countries", "Key finding: no added sugar"])

# ---------- review queue + pack inspector ----------
with t1:
    st.subheader("Your review queue: check these first")
    st.caption("The packs most worth a reviewer's time, one per brand so the list stays varied. "
               + ("Each card shows the added sugars found in the ingredient list." if ingmode
                  else "The orange tag shows the pack's value against the limit."))
    shelf = "".join(ICON[k2] for k2 in ["tomato", "banana", "lemon", "cheese", "apple", "basket", "carrot", "milk", "bread"])
    st.markdown(f'<div class="shelf">{shelf}</div>', unsafe_allow_html=True)
    ing_col = ", ing" if ingmode else ""
    cards = q(f"""select code, product_name, brand, round(metric_value, 1) as value_per_100g, threshold, severity{ing_col}
                  from {FROM} where claim_type = ? and {FLAG} {extra} {flt}
                  qualify row_number() over (partition by coalesce(brand, code) order by {ORDER}) = 1
                  order by {ORDER} limit 12""", [claim] + flt_par)
    def card(r):
        name = escape(str(r["product_name"] or "Unnamed product"))
        brand = escape(str(r["brand"] or "Unknown brand"))
        v = r["value_per_100g"]
        if ingmode:
            found = sorted({m.group(0).lower() for m in HL.finditer(str(r.get("ing") or ""))})
            val = "Lists: " + ", ".join(found[:3]) if found else "Lists an added sugar"
            lim = f"{v:g} g sugar per 100 g" if v == v else "sugar value not recorded"
            pill_cls, pill_txt = "high", "added sugar listed"
        else:
            val = f"{v:g} {UNIT[claim]}"
            lim = f"needs at least {r['threshold']:g}" if claim == "high_protein" else f"limit {r['threshold']:g}"
            pill_cls, pill_txt = r["severity"], r["severity"]
        return (f'<div class="card"><span class="pill {pill_cls}">{pill_txt}</span>{ICON[CLAIM_ICON[claim]]}'
                f'<div class="brand">{brand}</div><div class="name">{name}</div>'
                f'<div class="tag"><span class="val">{escape(val)}</span><span class="lim">{lim}</span></div></div>')
    rows = cards.to_dict("records")
    if not rows:
        st.info("No flagged packs match these filters.")
    for i in range(0, len(rows), 3):
        for col, r in zip(st.columns(3), rows[i:i + 3]):
            col.markdown(card(r), unsafe_allow_html=True)

    st.subheader("Inspect a pack: front vs. back")
    st.caption("Pick a flagged pack to see its claim next to its real nutrition label and ingredient list.")
    full = q(f"""select code, product_name, brand, round(metric_value, 1) as value_per_100g, threshold,
                 round(ratio, 2) as ratio, severity from {FROM}
                 where claim_type = ? and {FLAG} {extra} {flt} order by {ORDER} limit 200""", [claim] + flt_par)
    if not full.empty:
        label_of = {r["code"]: f"{(r['brand'] or 'Unknown brand').title()}: {r['product_name'] or 'Unnamed product'}  ({r['code']})"
                    for _, r in full.iterrows()}
        codes = list(full["code"])
        pick_code = st.selectbox("Choose a pack", codes, format_func=lambda c: label_of[c],
                                 key=f"pack_{claim}_{method}_{private}_{clean}_{ct_tag}")
        p = full[full["code"] == pick_code].iloc[0]
        with st.spinner("Loading this pack's label..."):
            nut, dd = pack_details(pick_code)
        vals = dict(zip(nut["nutrient"], nut["value_100g"]))
        left, right = st.columns([1, 1.3])
        left.markdown(f'<div class="front"><div class="tagline">FRONT OF PACK</div><div class="badge">{AISLE[claim].upper()}</div>'
                      f'<div class="pname">{escape(str(p["product_name"] or "Unnamed product"))}</div>'
                      f'<div class="pbrand">{escape(str(p["brand"] or "Unknown brand"))}</div></div>', unsafe_allow_html=True)
        key = CLAIM_NUTRIENT[claim]
        rows_html = ""
        for nid, label, sub in NF_ROWS:
            v = vals.get(nid)
            vtxt = f"{v:g}" if v is not None and v == v else "n/a"
            cls = "r sub" if sub else "r"
            if nid == key:
                cls += " key"
            rows_html += f'<div class="{cls}"><span>{label}</span><span>{vtxt}</span></div>'
        text = dd["ingredients_text"][0] if len(dd) and dd["ingredients_text"][0] else ""
        found = sorted({m.group(0).lower() for m in HL.finditer(text)})
        ing_html = (HL.sub(lambda m: f"<mark>{m.group(0)}</mark>", escape(text)) if text
                    else "No ingredient list recorded for this pack.")
        right.markdown(f'<div class="nf"><div class="t">Nutrition Facts</div><div class="s">per 100 g (BACK OF PACK)</div>{rows_html}</div>'
                       f'<div class="ing"><b>Ingredients:</b> {ing_html}</div>', unsafe_allow_html=True)
        v = p["value_per_100g"]
        if ingmode:
            verdict = (f"<b>Review flag:</b> the pack says 'no added sugar', but its ingredient list includes "
                       f"<b>{', '.join(found) if found else 'an added sugar'}</b>."
                       + (f" It has {v:g} g sugar per 100 g." if v == v else ""))
        else:
            lim = f"needs at least {p['threshold']:g}" if claim == "high_protein" else f"limit {p['threshold']:g}"
            verdict = f"<b>Review flag:</b> the pack shows {v:g} {UNIT[claim]} per 100 g ({lim})."
            if claim == "no_added_sugar" and text:
                verdict += (f" Added-sugar ingredients found in the list: <b>{', '.join(found)}</b>." if found
                            else " No added-sugar ingredient appears in the list, so this flag is likely natural sugar (a false alarm).")
        st.markdown(f'<div class="verdict">{verdict}</div>', unsafe_allow_html=True)
        with st.expander("See the full list (top 200 flagged products)"):
            st.dataframe(full.drop(columns=["code"]), use_container_width=True, hide_index=True)

# ---------- brands ----------
with t2:
    st.subheader("Which brands have the most flagged packs?")
    st.caption("Share of a brand's packs, with this claim and enough data, that are flagged under the selected review list. "
               "Responds to the country and private-label filters. Hover for counts, or click a bar to see that brand's worst packs.")
    df = q(f"""select brand, count(*) as n_products, count(*) filter (where {FLAG}) as n_flagged,
               round(100.0*count(*) filter (where {FLAG})/count(*), 1) as pct_flagged
               from {FROM} where claim_type = ? and {NOTNULL} and brand is not null {flt}
               group by brand having count(*) >= ?
               order by pct_flagged desc, n_products desc, brand limit 15""", [claim] + flt_par + [min_n])
    if df.empty:
        st.info("No brands meet the minimum product count with these filters. Lower the slider in the sidebar.")
    else:
        df["Brand"] = df["brand"].str.title()
        fig = px.bar(df.sort_values("pct_flagged"), x="pct_flagged", y="Brand", orientation="h",
                     custom_data=["brand", "n_products", "n_flagged"])
        fig.update_traces(hovertemplate="<b>%{y}</b><br>%{x:.1f}% of packs flagged<br>%{customdata[2]:,} of %{customdata[1]:,} packs<extra></extra>")
        ev = st.plotly_chart(style_bar(fig, "Share of packs flagged (%)", "Brand"), use_container_width=True,
                             on_select="rerun", selection_mode="points", key="brand_chart")
        pts = ev.selection.points if ev and ev.selection else []
        if pts:
            b = pts[0]["customdata"][0]
            st.markdown(f"**Worst packs from {b.title()}**")
            st.dataframe(q(f"""select product_name as product, round(metric_value, 1) as sugar_or_value_per_100g, severity
                               from {FROM} where claim_type = ? and brand = ? and {FLAG} {extra} {ct_sql}
                               order by {ORDER} limit 10""", [claim, b] + ct_par), use_container_width=True, hide_index=True)
        else:
            st.caption("Tip: click a bar to drill down.")

# ---------- countries ----------
with t3:
    st.subheader("Do some countries have more flagged packs?")
    st.caption("Share of flagged packs by country where the pack is sold, under the selected review list. This tab always compares all countries, "
               "so the country filter does not apply here. Hover for counts, or click a bar to see that country's worst packs.")
    df = q(f"""select country, count(*) as n, count(*) filter (where f) as flagged,
               round(100.0*count(*) filter (where f)/count(*), 1) as pct_flagged
               from (select unnest(countries_tags) as country, {FLAG} as f from {FROM}
                     where claim_type = ? and {NOTNULL} {pl_sql})
               group by 1 having count(*) >= ? order by pct_flagged desc, n desc, country limit 15""", [claim] + pl_par + [min_n * 5])
    if df.empty:
        st.info("No countries meet the minimum product count. Lower the slider in the sidebar.")
    else:
        df["Country"] = df["country"].map(pretty_country)
        fig = px.bar(df.sort_values("pct_flagged"), x="pct_flagged", y="Country", orientation="h",
                     custom_data=["country", "n", "flagged"])
        fig.update_traces(hovertemplate="<b>%{y}</b><br>%{x:.1f}% of packs flagged<br>%{customdata[2]:,} of %{customdata[1]:,} packs<extra></extra>")
        ev = st.plotly_chart(style_bar(fig, "Share of packs flagged (%)", "Country"), use_container_width=True,
                             on_select="rerun", selection_mode="points", key="country_chart")
        pts = ev.selection.points if ev and ev.selection else []
        if pts:
            ctag = pts[0]["customdata"][0]
            st.markdown(f"**Worst packs sold in {pretty_country(ctag)}**")
            st.dataframe(q(f"""select product_name as product, brand, round(metric_value, 1) as sugar_or_value_per_100g, severity
                               from {FROM} where claim_type = ? and list_contains(countries_tags, ?) and {FLAG} {extra}
                               order by {ORDER} limit 10""", [claim, ctag]), use_container_width=True, hide_index=True)
        else:
            st.caption("Tip: click a bar to drill down.")

# ---------- main finding ----------
with t4:
    st.subheader("Two ways to test 'no added sugar'")
    st.caption("This is the project's main finding, so this tab always shows the 'no added sugar' result, whichever aisle you picked above. "
               "The same products, checked two different ways, across all countries.")
    @st.cache_data
    def two_methods():
        thr = q(f"""select 100.0*count(*) filter (where gap_flag)/count(*) filter (where gap_flag is not null) p
                    from {GAP} where claim_type = 'no_added_sugar'""")["p"][0]
        ing = q(f"select count(*) n, count(*) filter (where ing_flag) h from {ING}")
        return float(thr), int(ing["n"][0]), int(ing["h"][0])
    thr, n, h = two_methods()
    a, b = st.columns(2)
    a.markdown(f'<div class="big"><div class="num" style="color:{RED}">{thr:.1f}%</div>'
               f'<div class="lbl">flagged by a sugar limit<br>(over 5 g of sugar per 100 g)</div></div>', unsafe_allow_html=True)
    b.markdown(f'<div class="big"><div class="num" style="color:{GREEN}">{100*h/n:.1f}%</div>'
               f'<div class="lbl">list an added-sugar ingredient<br>({n:,} packs with an ingredient list)</div></div>', unsafe_allow_html=True)
    st.write("")
    st.markdown('<div class="aisle"><b>What this means for your team.</b> Both checks look at the same packs, but they flag very different numbers. '
                'The sugar-number check flags any pack with a lot of sugar, even when the sugar comes from fruit, so most of its flags are false alarms. '
                'The ingredient check flags only packs that say "no added sugar" but actually list sugar, glucose syrup or honey. '
                'That is a much shorter list, and it is the one the review queue uses by default.</div>',
                unsafe_allow_html=True)