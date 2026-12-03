# -*- coding: utf-8 -*-
"""
SummitRewards Mock Loyalty Dataset Generator - version 2 (Canada)
================================================================
Builds a fully synthetic (mock) multi-file dataset for the course project
"Personalization at Scale: AI-Driven Customer Engagement for a Multi-Partner
Banking Loyalty Program".

All people, merchants, partners and the bank ("Summit Ridge Bank", a fictional
Canadian bank) are invented. No real customer data was used. Re-running with
the same SEED reproduces the exact same files. Amounts are in Canadian dollars.

Version 2 changes (instructor feedback): 50,000 members; 24 months of
transactions; gender, marital status and redundant/derivable columns removed;
province, customer tier, account status, balances and home ownership added; a
time-stamped points ledger (for 7-day ... 12-month features) and a customer
survey (self-reported household size, income, home ownership and shopping
interests, to validate against the profile) were added.

Files produced (in the output folder):
    01_customers.csv           one row per loyalty member - the profile table (+ injected duplicates)
    02_bank_accounts.csv       one row per banking product / account held
    03_transactions.csv        24 months of loyalty-eligible card/payment transactions
    04_offers.csv              partner & bank offer catalog (150 offers - a small lookup table)
    05_offer_responses.csv     ~1M offer sends (~20 per member) and the view/click/redeem funnel
    06_points_ledger.csv       every points earn / bonus / redeem / expiry event with running balance
    07_customer_survey.csv     two survey waves of self-reported member information
    00_Preview_First_1000_Rows.xlsx   first 1,000 rows of every table for browsing in Excel
    answer_key/Instructor_Answer_Key.xlsx   (hidden personas + injected issues)

Usage:  python generate_loyalty_dataset.py [output_folder]
"""
import json
import os
import sys

import numpy as np
import pandas as pd

SEED = 2026
rng = np.random.default_rng(SEED)

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(OUT, "answer_key"), exist_ok=True)

N_CUST = 50000
N_OFFERS = 150
N_RESP = 1030000                            # ~1M sends remain after removing pre-join / post-closure sends
SNAP = pd.Timestamp("2026-09-30")           # data snapshot / "today" for the data
TX_START = pd.Timestamp("2024-10-01")       # 24-month transaction window start
TX_DAYS = (SNAP - TX_START).days + 1        # 730
SEND_START = pd.Timestamp("2025-10-01")     # offers are sent during the last 12 months
BANK = "Summit Ridge Bank"
PROGRAM = "SummitRewards"

ISSUES = []  # (file, column, issue_type, description, rows_affected)


def log_issue(file, column, issue, desc, n):
    ISSUES.append((file, column, issue, desc, int(n)))


def pick(n, frac):
    """Random boolean mask selecting ~frac of n rows."""
    return rng.random(n) < frac


def pick_k(n, k, eligible=None):
    """Boolean mask selecting exactly k of n rows (from eligible rows only) - used for small tables."""
    pool = np.arange(n) if eligible is None else np.where(np.asarray(eligible))[0]
    m = np.zeros(n, dtype=bool)
    m[rng.choice(pool, min(k, len(pool)), replace=False)] = True
    return m


def ids(prefix, start, n, width):
    return (prefix + pd.Series(np.arange(start, start + n)).astype(str).str.zfill(width)).values.astype(object)


def mixed_dates(series, frac_us=0.10, frac_txt=0.04, with_time=False):
    """Render datetimes as text in mostly ISO format with a mix of other formats."""
    s = pd.to_datetime(pd.Series(series)).reset_index(drop=True)
    iso = s.dt.strftime("%Y-%m-%d %H:%M:%S" if with_time else "%Y-%m-%d")
    out = iso.values.astype(object)
    u = rng.random(len(s))
    m_us, m_txt = u < frac_us, (u >= frac_us) & (u < frac_us + frac_txt)
    if m_us.any():
        out[m_us] = s[m_us].dt.strftime("%m/%d/%Y %H:%M" if with_time else "%m/%d/%Y").values
    if m_txt.any():
        out[m_txt] = s[m_txt].dt.strftime("%d-%b-%Y %H:%M" if with_time else "%d-%b-%Y").values
    out[s.isna().values] = np.nan
    return out, int(m_us.sum() + m_txt.sum())


# ----------------------------------------------------------------------------
# Hidden customer personas (ground truth for segmentation - NOT in the data)
# ----------------------------------------------------------------------------
PERSONAS = [
    "Everyday Commuter",          # 0 gas + grocery, frequent small tickets, weekday rush hours
    "Premium Jet-Setter",         # 1 affluent, travel & dining, premium card, big tickets
    "Family Grocery Maximizer",   # 2 grocery-heavy, homeowners with mortgage, weekend shopping, high redemption
    "Digital Deal Hunter",        # 3 young, retail/online, mobile-first, clicks lots of offers
    "Wealth-Focused Banker",      # 4 older, many banking products, low partner spend
    "Dormant At-Risk",            # 5 low activity / engagement, high churn
]
P_SHARE = [0.22, 0.10, 0.20, 0.16, 0.14, 0.18]
persona = rng.choice(len(PERSONAS), N_CUST, p=P_SHARE)


def by(values, idx=None):
    """Map a per-persona list of values onto rows."""
    return np.asarray(values)[persona if idx is None else idx]


def sample_by_persona(options, probs_per_persona, idx=None):
    idx = persona if idx is None else idx
    out = np.empty(len(idx), dtype=object)
    for p in range(len(PERSONAS)):
        m = idx == p
        out[m] = rng.choice(options, m.sum(), p=probs_per_persona[p])
    return out


# ----------------------------------------------------------------------------
# Canadian geography
# ----------------------------------------------------------------------------
PROVINCES = {  # code: (name, region, population share, cities)
    "ON": ("Ontario", "Ontario", .385, ["Toronto", "Ottawa", "Mississauga", "Hamilton", "London"]),
    "QC": ("Quebec", "Quebec", .220, ["Montréal", "Québec City", "Laval", "Gatineau"]),
    "BC": ("British Columbia", "British Columbia", .136, ["Vancouver", "Surrey", "Victoria", "Kelowna"]),
    "AB": ("Alberta", "Prairies", .118, ["Calgary", "Edmonton", "Red Deer"]),
    "MB": ("Manitoba", "Prairies", .036, ["Winnipeg", "Brandon"]),
    "SK": ("Saskatchewan", "Prairies", .030, ["Saskatoon", "Regina"]),
    "NS": ("Nova Scotia", "Atlantic", .026, ["Halifax", "Sydney"]),
    "NB": ("New Brunswick", "Atlantic", .021, ["Moncton", "Saint John", "Fredericton"]),
    "NL": ("Newfoundland and Labrador", "Atlantic", .013, ["St. John's", "Corner Brook"]),
    "PE": ("Prince Edward Island", "Atlantic", .004, ["Charlottetown", "Summerside"]),
    "YT": ("Yukon", "Territories", .0012, ["Whitehorse"]),
    "NT": ("Northwest Territories", "Territories", .0011, ["Yellowknife"]),
    "NU": ("Nunavut", "Territories", .0010, ["Iqaluit"]),
}
PROV = list(PROVINCES)
REGIONS = ["Atlantic", "Quebec", "Ontario", "Prairies", "British Columbia", "Territories"]
PROV_REGION = {p: v[1] for p, v in PROVINCES.items()}
POP = np.array([PROVINCES[p][2] for p in PROV])
REGION_MULT = {  # persona -> region multiplier on population share
    0: {}, 1: {"Ontario": 1.3, "British Columbia": 1.3, "Quebec": .8, "Atlantic": .5, "Territories": .5},
    2: {"Prairies": 1.2, "Atlantic": 1.1}, 3: {"Ontario": 1.15, "Quebec": 1.1, "British Columbia": 1.1, "Territories": .5},
    4: {"British Columbia": 1.2, "Atlantic": 1.15}, 5: {"Atlantic": 1.4, "Prairies": 1.2, "Territories": 1.6}}
province = np.empty(N_CUST, dtype=object)
for p_i in range(6):
    w = POP * np.array([REGION_MULT[p_i].get(PROV_REGION[p], 1.0) for p in PROV])
    m = persona == p_i
    province[m] = rng.choice(PROV, m.sum(), p=w / w.sum())
region = np.array([PROV_REGION[p] for p in province], dtype=object)
city = np.empty(N_CUST, dtype=object)
for p in PROV:
    m = province == p
    city[m] = rng.choice(PROVINCES[p][3], m.sum())


# ============================================================================
# 1. CUSTOMERS (profile)
# ============================================================================
print("Building customers ...")
cust_ids = ids("CUST", 1, N_CUST, 6)

age = np.clip(rng.normal(by([34, 45, 41, 27, 61, 47]), by([7, 8, 6, 4, 8, 14])), 18, 88).round().astype(int)
income = (by([62e3, 175e3, 98e3, 42e3, 125e3, 50e3]) * np.exp(rng.normal(0, 0.38, N_CUST))
          * (1 + 0.004 * (age - 40)))
income = np.round(np.clip(income, 15000, None), -2)
credit = 690 + 45 * np.log(income / 65000) + by([10, 45, 28, -20, 50, -38]) + rng.normal(0, 40, N_CUST)
credit = np.clip(credit, 300, 900).round().astype(int)

tenure = rng.gamma(3, by([5, 9, 8, 1.8, 17, 6]) / 3)
tenure = np.clip(np.minimum(tenure, np.maximum(age - 18, 0.3)), 0.1, 25)
join_date = (SNAP - pd.to_timedelta((tenure * 365.25).round(), unit="D")).values

urbanicity = sample_by_persona(["Urban", "Suburban", "Rural"], [
    [.35, .45, .20], [.70, .27, .03], [.20, .65, .15], [.65, .30, .05], [.35, .50, .15], [.30, .40, .30]])
urbanicity[np.isin(province, ["YT", "NT", "NU"])] = "Rural"
# marital status is used internally to shape household size but is NOT published (PII / bias)
_married = rng.random(N_CUST) < by([.42, .62, .85, .13, .65, .38])
household = np.where(persona == 2, 3 + rng.poisson(1.0, N_CUST),
                     1 + _married + rng.poisson(by([0.6, 0.5, 1, 0.2, 0.2, 0.6])))
household = np.clip(household, 1, 8)
dependents = np.clip(household - 1 - _married, 0, None)
employment = sample_by_persona(
    ["Employed Full-Time", "Employed Part-Time", "Self-Employed", "Retired", "Student", "Unemployed"], [
        [.78, .10, .07, .01, .02, .02], [.70, .03, .25, .02, .00, .00], [.75, .12, .09, .02, .01, .01],
        [.45, .20, .05, .00, .28, .02], [.30, .06, .12, .52, .00, .00], [.50, .15, .08, .12, .03, .12]])
employment = np.where((age >= 67) & (rng.random(N_CUST) < .8), "Retired", employment)
employment = np.where((age < 23) & (employment == "Retired"), "Student", employment)

home = sample_by_persona(["Own - With Mortgage", "Own - Outright", "Rent", "Living with Family"], [
    [.32, .05, .55, .08], [.55, .15, .30, .00], [.82, .06, .12, .00],
    [.05, .00, .58, .37], [.40, .45, .15, .00], [.25, .10, .50, .15]])
home = np.where((age < 25) & (home == "Own - Outright"), "Living with Family", home)

# --- banking products owned ---
has_chq = rng.random(N_CUST) < by([.95, .97, .97, .92, .99, .85])
has_sav = rng.random(N_CUST) < by([.40, .80, .70, .30, .97, .25])
has_cc = rng.random(N_CUST) < by([.90, .99, .92, .85, .80, .60])
card_tier = sample_by_persona(["Basic", "Cash Back", "Travel Rewards", "Premium Elite"], [
    [.30, .55, .10, .05], [.02, .08, .40, .50], [.15, .65, .15, .05],
    [.55, .38, .05, .02], [.15, .40, .20, .25], [.60, .30, .07, .03]])
card_tier = np.where(has_cc, card_tier, "No Card")
has_mtg = (home == "Own - With Mortgage") & (rng.random(N_CUST) < 0.72)   # others mortgage elsewhere
has_auto = rng.random(N_CUST) < by([.40, .20, .45, .15, .10, .15])
has_loc = rng.random(N_CUST) < by([.15, .10, .18, .25, .08, .20])
has_inv = rng.random(N_CUST) < by([.08, .70, .30, .06, .90, .03])
n_products = (has_chq.astype(int) + has_sav + has_cc + has_mtg + has_auto + has_loc + has_inv)

# --- loyalty engagement ---
app_logins = rng.poisson(by([35, 28, 40, 75, 8, 2]) * rng.lognormal(0, 0.35, N_CUST))
email_open = np.clip(rng.beta(4, 4, N_CUST) * by([.5, .6, .8, .7, .6, .12]), 0, 1).round(3)
push_opt = rng.random(N_CUST) < by([.60, .55, .70, .90, .20, .20])
email_opt = rng.random(N_CUST) < by([.70, .70, .85, .60, .80, .40])
sms_opt = rng.random(N_CUST) < by([.35, .25, .40, .45, .15, .10])
pref_channel = sample_by_persona(["Mobile App", "Email", "SMS", "Web", "Branch"], [
    [.50, .25, .12, .10, .03], [.45, .30, .05, .18, .02], [.40, .38, .10, .10, .02],
    [.80, .07, .08, .05, .00], [.12, .40, .05, .18, .25], [.20, .35, .10, .15, .20]])

# --- status: closures and future churn (label) ---
closed = rng.random(N_CUST) < by([.01, .005, .008, .02, .01, .07])
close_date = np.full(N_CUST, np.datetime64("NaT"), dtype="datetime64[ns]")
lo = np.maximum(join_date + np.timedelta64(120, "D"), np.datetime64("2025-04-01"))
ok_close = closed & (lo < np.datetime64("2026-09-15"))
closed = ok_close
span = (np.datetime64("2026-09-15") - lo[closed]).astype("timedelta64[D]").astype(int)
close_date[closed] = lo[closed] + (rng.random(closed.sum()) * span).astype("timedelta64[D]")
logit = (np.log(by([.04, .02, .025, .07, .02, .25]) / (1 - by([.04, .02, .025, .07, .02, .25])))
         - 0.015 * (app_logins - 20) + 0.6 * (n_products <= 1))
churn = (rng.random(N_CUST) < 1 / (1 + np.exp(-logit))).astype(float)
churn[closed] = np.nan                      # already closed -> no future churn label
churner = churn == 1
app_logins = np.where(churner, np.round(app_logins * 0.35), app_logins).astype(int)
app_logins[closed] = 0

active_start = np.maximum(join_date, np.datetime64(TX_START))
active_end = np.where(closed, close_date, np.datetime64(SNAP + pd.Timedelta(hours=23, minutes=59)))
active_days = np.maximum((active_end - active_start).astype("timedelta64[s]").astype(float) / 86400, 1.0)

# ============================================================================
# 2. BANK ACCOUNTS (banking relationships)
# ============================================================================
print("Building bank accounts ...")
inc_f = (income / 65000) ** 0.6
INV_NAMES = {0: ["TFSA Investment", "RRSP"], 1: ["Self-Directed Brokerage", "Managed Portfolio", "RRSP"],
             2: ["RESP", "TFSA Investment", "RRSP"], 3: ["TFSA Investment"],
             4: ["RRSP", "RRIF", "Managed Portfolio", "TFSA Investment"], 5: ["TFSA Investment", "RRSP"]}
PRODUCT_DEF = [(has_chq, "Chequing", "Deposit"), (has_sav, "Savings", "Deposit"), (has_cc, "Credit Card", "Credit"),
               (has_mtg, "Mortgage", "Lending"), (has_auto, "Auto Loan", "Lending"),
               (has_loc, "Line of Credit", "Lending"), (has_inv, "Investment", "Wealth")]
MED = {"Chequing": 3800, "Savings": 16000, "Credit Card": 1900, "Mortgage": 420000,
       "Auto Loan": 24000, "Line of Credit": 9000, "Investment": 95000}
RATE = {"Chequing": (0.0, 0.05), "Savings": (0.5, 4.0), "Credit Card": (19.99, 22.99), "Mortgage": (3.8, 6.2),
        "Auto Loan": (5.9, 9.9), "Line of Credit": (7.5, 12.9), "Investment": (np.nan, np.nan)}
acc_parts = []
for flag, ptype, pcat in PRODUCT_DEF:
    idx = np.where(flag)[0]
    if ptype in ("Chequing", "Credit Card", "Investment"):  # some members hold two
        extra_p = {"Chequing": 0.12, "Credit Card": 0.18, "Investment": 0.0}[ptype]
        if ptype == "Investment":
            extra = idx[np.isin(persona[idx], [1, 4]) & (rng.random(len(idx)) < 0.35)]
        else:
            extra = idx[rng.random(len(idx)) < extra_p]
        idx = np.concatenate([idx, extra])
    k = len(idx)
    pp = persona[idx]
    if ptype == "Credit Card":
        pname = np.array([f"{PROGRAM} {t} Card" for t in card_tier[idx]], dtype=object)
    elif ptype == "Chequing":
        pname = np.where(pp == 3, "Student Chequing", np.where(np.isin(pp, [1, 4]), "Premier Chequing", "Everyday Chequing")).astype(object)
    elif ptype == "Savings":
        pname = rng.choice(["High-Interest Savings", "Basic Savings", "TFSA Savings"], k, p=[.5, .3, .2]).astype(object)
    elif ptype == "Mortgage":
        pname = rng.choice(["5-Yr Fixed Mortgage", "5-Yr Variable Mortgage", "3-Yr Fixed Mortgage"], k, p=[.6, .25, .15]).astype(object)
    elif ptype == "Auto Loan":
        pname = rng.choice(["Auto Loan 60M", "Auto Loan 84M"], k).astype(object)
    elif ptype == "Line of Credit":
        pname = np.where(np.isin(home[idx], ["Own - With Mortgage", "Own - Outright"]), "Home Equity Line of Credit",
                         np.where(employment[idx] == "Student", "Student Line of Credit", "Personal Line of Credit")).astype(object)
    else:
        pname = np.array([rng.choice(INV_NAMES[p]) for p in pp], dtype=object)
    bal = MED[ptype] * inc_f[idx] * rng.lognormal(0, 0.8 if ptype in ("Investment", "Savings") else 0.55, k)
    limit = np.full(k, np.nan)
    if ptype == "Credit Card":
        limit = np.round(np.clip(2000 + (credit[idx] - 580) * 45 * inc_f[idx] * rng.lognormal(0, .3, k), 500, 75000), -2)
        bal = np.minimum(bal, limit * rng.uniform(0.05, 0.95, k))
    if ptype == "Line of Credit":
        limit = np.round(np.clip(bal * rng.uniform(1.3, 3, k), 5000, 250000), -3)
        bal = np.minimum(bal, limit)
    lo_r, hi_r = RATE[ptype]
    r = np.round(rng.uniform(lo_r, hi_r, k), 2) if not np.isnan(lo_r) else np.full(k, np.nan)
    jd = join_date[idx]
    span_d = np.maximum(((np.datetime64(SNAP) - jd).astype("timedelta64[D]")).astype(int), 1)
    offset = (rng.random(k) * span_d).astype(int)
    offset = np.where(rng.random(k) < 0.25, -rng.integers(30, 3000, k), offset)  # banked before joining loyalty
    opened = jd + offset.astype("timedelta64[D]")
    cl = closed[idx]  # members who closed: every account opened at least 60 days before closure
    opened[cl] = np.minimum(opened[cl], close_date[idx][cl] - np.timedelta64(60, "D"))
    status = rng.choice(["Active", "Dormant", "Closed"], k, p=[.92, .04, .04]).astype(object)
    status = np.where((pp == 5) & (rng.random(k) < .25), rng.choice(["Dormant", "Closed"], k), status).astype(object)
    acc_parts.append(pd.DataFrame({
        "customer_idx": idx, "product_category": pcat, "product_type": ptype, "product_name": pname,
        "open_date": opened, "account_status": status, "current_balance": np.round(bal, 2),
        "credit_limit": limit, "interest_rate_pct": r,
        "autopay_enrolled": np.where(rng.random(k) < by([.6, .8, .75, .5, .85, .25], pp), "Y", "N"),
        "relationship_manager": np.where(np.isin(pp, [1, 4]) & (rng.random(k) < .6), "Assigned", "Not Assigned"),
    }))
acc = pd.concat(acc_parts, ignore_index=True)
ci_acc = acc.customer_idx.values
# customer closure closes every account
acc.loc[closed[ci_acc], "account_status"] = "Closed"
opened = acc.open_date.values
cd = np.full(len(acc), np.datetime64("NaT"), dtype="datetime64[ns]")
m = (acc.account_status == "Closed").values
own_close = m & ~closed[ci_acc]
span_c = np.maximum((np.datetime64(SNAP) - opened[own_close]).astype("timedelta64[D]").astype(int), 1)
cd[own_close] = opened[own_close] + (rng.random(own_close.sum()) * span_c).astype("timedelta64[D]")
cd[m & closed[ci_acc]] = close_date[ci_acc[m & closed[ci_acc]]]
cd = np.where(m & (cd < opened), opened + np.timedelta64(30, "D"), cd)
acc["closed_date"] = cd
acc.loc[m, "current_balance"] = 0.0
last_act_days = np.ceil(rng.exponential(by([5, 6, 4, 8, 10, 90], persona[ci_acc]))).astype(int)
last_act = np.datetime64(SNAP) - last_act_days.astype("timedelta64[D]")
last_act = np.maximum(last_act, opened)
last_act = np.where(m, cd, last_act)
acc["last_activity_date"] = pd.to_datetime(last_act)
acc["avg_monthly_deposits"] = np.where((acc.product_type == "Chequing") & ~m,
                                       np.round(income[ci_acc] / 12 * 0.75 * rng.uniform(.5, 1.05, len(acc)), 2), np.nan)
# customer-level balances and bank relationship tier (computed from open accounts)
open_acc = acc[~m]
dep = open_acc[open_acc.product_category.isin(["Deposit", "Wealth"])].groupby("customer_idx").current_balance.sum()
loan = open_acc[open_acc.product_category.isin(["Credit", "Lending"])].groupby("customer_idx").current_balance.sum()
total_dep = dep.reindex(range(N_CUST), fill_value=0).round(2).values
total_loan = loan.reindex(range(N_CUST), fill_value=0).round(2).values
cust_tier = np.select([total_dep < 25000, total_dep < 100000, total_dep < 500000],
                      ["Standard", "Preferred", "Premier"], "Private Banking").astype(object)

acc = acc.sample(frac=1, random_state=SEED).reset_index(drop=True)
acc.insert(0, "account_id", np.array([f"ACC{i:07d}" for i in rng.choice(np.arange(1000000, 9999999), len(acc), replace=False)], dtype=object))
acc.insert(1, "customer_id", cust_ids[acc.customer_idx.values])
acc = acc.drop(columns="customer_idx")


# ============================================================================
# 3. TRANSACTIONS (24 months)
# ============================================================================
print("Building transactions ...")
CATS = ["Grocery", "Gas", "Retail", "Travel", "Dining", "Entertainment", "Health & Pharmacy",
        "Online Shopping", "Utilities & Bills"]
BASE_PREF = np.array([
    # Groc  Gas  Ret  Trav Din  Ent  Hlth Onl  Util
    [.22, .50, .05, .01, .09, .03, .04, .03, .03],   # Everyday Commuter
    [.07, .04, .07, .40, .24, .09, .02, .04, .03],   # Premium Jet-Setter
    [.60, .06, .08, .02, .05, .05, .08, .03, .03],   # Family Grocery Maximizer
    [.06, .05, .31, .02, .12, .10, .02, .30, .02],   # Digital Deal Hunter
    [.17, .06, .06, .07, .09, .03, .17, .03, .32],   # Wealth-Focused Banker
    [.25, .20, .12, .03, .10, .05, .08, .10, .07],   # Dormant At-Risk
])
cust_pref = rng.gamma(BASE_PREF[persona] * 60)
cust_pref = cust_pref / cust_pref.sum(1, keepdims=True)

MERCHANTS = {  # merchant -> (category, is_partner, {item: median ticket CAD})
    "FreshCart Grocers": ("Grocery", True, None), "GreenBasket Market": ("Grocery", True, None),
    "ValuMart Foods": ("Grocery", False, None), "Harvest Lane Organics": ("Grocery", False, None),
    "Corner Pantry": ("Grocery", False, None),
    "FuelMax": ("Gas", True, None), "QuickPump Stations": ("Gas", True, None),
    "Route 9 Fuel": ("Gas", False, None), "EverGas": ("Gas", False, None),
    "UrbanThread Apparel": ("Retail", True, {"Clothing": 75, "Footwear": 90}),
    "HomeNest Goods": ("Retail", True, {"Home Decor": 100, "Kitchenware": 65}),
    "TechHub Electronics": ("Retail", False, {"Electronics": 300, "Accessories": 50}),
    "StyleBay Outlet": ("Retail", False, {"Clothing": 60, "Footwear": 70, "Beauty & Personal Care": 38}),
    "PageTurner Books": ("Retail", False, {"Books": 30, "Toys & Games": 45}),
    "SkyWay Airlines": ("Travel", True, {"Domestic Flight": 420, "International Flight": 1250}),
    "StayWell Hotels": ("Travel", True, {"Hotel Stay": 540}),
    "RoamFree Car Rental": ("Travel", False, {"Car Rental": 280}),
    "Horizon Cruises": ("Travel", False, {"Cruise Package": 2600}),
    "TripNest Travel": ("Travel", False, {"Vacation Package": 1900, "Hotel Stay": 470, "Domestic Flight": 380}),
    "Bistro Lane": ("Dining", True, {"Fine Dining": 130, "Fast Casual Meal": 34}),
    "Daily Grind Coffee": ("Dining", True, {"Coffee & Bakery": 9}),
    "Slice & Dice Pizza": ("Dining", False, {"Fast Casual Meal": 30, "Food Delivery": 38}),
    "Golden Wok": ("Dining", False, {"Fast Casual Meal": 32, "Food Delivery": 40}),
    "CineMax Theaters": ("Entertainment", True, {"Movie Tickets": 36}),
    "StreamPlus": ("Entertainment", True, {"Streaming Subscription": 17}),
    "Arena Tix": ("Entertainment", False, {"Concert Tickets": 170, "Sporting Event": 150}),
    "FunZone Parks": ("Entertainment", False, {"Theme Park": 220}),
    "CareWell Pharmacy": ("Health & Pharmacy", True, {"Prescription": 35, "OTC Medicine": 22, "Vitamins & Supplements": 30}),
    "VitaLife Health": ("Health & Pharmacy", False, {"Vitamins & Supplements": 42, "Wellness Products": 48}),
    "FitCore Gym": ("Health & Pharmacy", False, {"Gym Membership": 58}),
    "ShopSphere": ("Online Shopping", True, {"Electronics": 200, "Apparel": 65, "Home Goods": 75, "Digital Goods": 22}),
    "QuickCart Online": ("Online Shopping", False, {"Home Goods": 58, "Apparel": 55, "Subscription Box": 38}),
    "BargainBin.com": ("Online Shopping", False, {"Apparel": 32, "Electronics": 95, "Home Goods": 38}),
    "PowerGrid Energy": ("Utilities & Bills", False, {"Electricity Bill": 150}),
    "AquaFlow Water": ("Utilities & Bills", False, {"Water Bill": 70}),
    "ConnectNet Telecom": ("Utilities & Bills", False, {"Internet & Mobile": 130}),
    "SecureLife Insurance": ("Utilities & Bills", False, {"Insurance Premium": 220}),
}
GROCERY_ITEMS = {"Fresh Produce": 48, "Dairy & Eggs": 32, "Meat & Seafood": 70, "Bakery": 19, "Frozen Foods": 37,
                 "Household Supplies": 42, "Baby & Kids": 58, "Snacks & Beverages": 26, "Weekly Grocery Basket": 150}
GAS_ITEMS = {"Regular Gasoline": 62, "Premium Gasoline": 78, "Diesel": 95, "Car Wash": 16,
             "Convenience Store Items": 13, "EV Charging": 20}
for mname, (c, p, items) in list(MERCHANTS.items()):
    if items is None:
        MERCHANTS[mname] = (c, p, GROCERY_ITEMS if c == "Grocery" else GAS_ITEMS)

active_frac = active_days / TX_DAYS
n_tx = rng.poisson(by([24, 14, 22, 14, 6, 2]) * 2 * active_frac * rng.lognormal(0, 0.25, N_CUST))
ci = np.repeat(np.arange(N_CUST), n_tx)
M = len(ci)
tp = persona[ci]
cat = np.empty(M, dtype=np.int64)
for s in range(0, M, 400000):  # chunked to limit memory
    sl = slice(s, s + 400000)
    cdf = np.cumsum(cust_pref[ci[sl]], axis=1)
    cat[sl] = (rng.random(cdf.shape[0])[:, None] > cdf).sum(1).clip(0, len(CATS) - 1)

merchant = np.empty(M, dtype=object)
item = np.empty(M, dtype=object)
median = np.zeros(M)
partner = np.zeros(M, dtype=bool)
for c_i, c in enumerate(CATS):
    ms = [k for k, v in MERCHANTS.items() if v[0] == c]
    sel = np.where(cat == c_i)[0]
    loyal = np.isin(tp[sel], [0, 2])  # loyal personas favour partner merchants more
    w_partner = np.array([MERCHANTS[k][1] for k in ms], dtype=float)
    for grp, boost in ((sel[loyal], 2.4), (sel[~loyal], 1.5)):
        w = np.where(w_partner > 0, boost, 1.0)
        merchant[grp] = np.array(ms, dtype=object)[rng.choice(len(ms), len(grp), p=w / w.sum())]
for mname, (c, p, items) in MERCHANTS.items():
    sel = np.where(merchant == mname)[0]
    names = list(items)
    wts = np.array([.75, .25]) if (c == "Travel" and "International Flight" in names) else np.ones(len(names))
    ch = rng.choice(len(names), len(sel), p=wts / wts.sum())
    item[sel] = np.array(names, dtype=object)[ch]
    median[sel] = np.array([items[x] for x in names])[ch]
    partner[sel] = p

pmult = by([1.0, 1.6, 1.15, 0.8, 1.2, 0.85], tp)
amount = median * pmult * rng.lognormal(0, 0.45, M) * (income[ci] / 65000) ** 0.15
amount = np.round(np.clip(amount, 1.0, None), 2)
cat_name = np.array(CATS, dtype=object)[cat]
qty = np.ones(M)
g = cat_name == "Grocery"
qty[g] = np.clip(np.round(amount[g] / rng.uniform(3.5, 6.5, g.sum())), 1, 80)
g = np.isin(item, ["Regular Gasoline", "Premium Gasoline", "Diesel"])  # litres
qty[g] = np.round(amount[g] / np.where(item[g] == "Regular Gasoline", 1.55, np.where(item[g] == "Diesel", 1.70, 1.85)), 2)
g = np.isin(item, ["Movie Tickets", "Concert Tickets", "Sporting Event", "Theme Park"])
qty[g] = rng.choice([1, 2, 3, 4], g.sum(), p=[.3, .45, .12, .13])
g = np.isin(cat_name, ["Retail", "Online Shopping"])
qty[g] = rng.choice([1, 2, 3, 4], g.sum(), p=[.55, .28, .12, .05])

# timestamps: seasonality by category, weekday pattern & hour-of-day by persona
days = pd.date_range(TX_START, periods=TX_DAYS, freq="D")
mon, dow = days.month.values, days.dayofweek.values
MONTH_W = {c: np.ones(13) for c in CATS}
for mth, w in {11: 1.5, 12: 1.9}.items():
    MONTH_W["Retail"][mth] = w
    MONTH_W["Online Shopping"][mth] = w * 1.05
for mth, w in {1: 1.2, 2: 1.35, 3: 1.4, 7: 1.5, 8: 1.4, 12: 1.35}.items():   # Canadian winter-sun + summer travel
    MONTH_W["Travel"][mth] = w
for mth, w in {6: 1.12, 7: 1.18, 8: 1.12}.items():
    MONTH_W["Gas"][mth] = w
for mth, w in {10: 1.1, 11: 1.15, 12: 1.3}.items():
    MONTH_W["Grocery"][mth] = w
for mth, w in {12: 1.3, 1: 1.45, 2: 1.4, 3: 1.2}.items():                    # winter heating bills
    MONTH_W["Utilities & Bills"][mth] = w
DOW_W = np.array([
    [1.25, 1.25, 1.25, 1.25, 1.15, .55, .50], [1.0, .95, 1.0, 1.05, 1.25, 1.15, .9],
    [.75, .75, .8, .85, 1.0, 1.65, 1.4], [.9, .9, .95, 1.0, 1.2, 1.15, .9],
    [1.1, 1.1, 1.1, 1.1, 1.05, .8, .75], [1, 1, 1, 1, 1, 1, 1]])
HOUR_W = np.ones((6, 24)) * 0.15
HOUR_W[:, 9:21] = 1.0
HOUR_W[0, [6, 7, 8]] = [1.6, 2.6, 2.2]; HOUR_W[0, [16, 17, 18]] = [1.8, 2.6, 2.0]
HOUR_W[1, 18:23] = 1.4
HOUR_W[2, 9:13] = 1.6; HOUR_W[2, 16:19] = 1.4
HOUR_W[3, 19:24] = 2.0; HOUR_W[3, 0:2] = 1.0
HOUR_W[4, 8:15] = 1.7; HOUR_W[4, 19:24] = 0.3
day_idx = np.zeros(M, dtype=int)
for p_i in range(6):
    for c_i, c in enumerate(CATS):
        sel = np.where((tp == p_i) & (cat == c_i))[0]
        if len(sel):
            w = MONTH_W[c][mon] * DOW_W[p_i][dow]
            day_idx[sel] = rng.choice(TX_DAYS, len(sel), p=w / w.sum())
hour = np.zeros(M, dtype=int)
for p_i in range(6):
    sel = tp == p_i
    hour[sel] = rng.choice(24, sel.sum(), p=HOUR_W[p_i] / HOUR_W[p_i].sum())
ts = (days.values[day_idx] + (hour * 3600 + rng.integers(0, 3600, M)).astype("timedelta64[s]")).astype("datetime64[ns]")
# keep every transaction inside the member's active period (after joining, before closure)
a0, a1 = active_start[ci], active_end[ci]
bad = (ts < a0) | (ts > a1)
ts[bad] = a0[bad] + ((a1[bad] - a0[bad]).astype("timedelta64[s]").astype(float) * rng.random(bad.sum())).astype("timedelta64[s]")
# future churners slow down in the last 6 months (signal for time-window features)
keep = ~(churner[ci] & (ts > np.datetime64(SNAP - pd.Timedelta(days=180))) & (rng.random(M) < 0.65))
ci, tp, ts, cat, cat_name, merchant, item, partner, amount, qty = (
    v[keep] for v in (ci, tp, ts, cat, cat_name, merchant, item, partner, amount, qty))
M = len(ci)

# location
home_prov = province[ci]
travel = cat_name == "Travel"
away = rng.random(M) < np.where(travel, 0.55, np.where(tp == 1, 0.15, 0.04))
tx_prov = np.where(away, rng.choice(PROV, M, p=POP / POP.sum()), home_prov).astype(object)
intl = (travel & (tp == 1) & (rng.random(M) < 0.40)) | (travel & (rng.random(M) < 0.15))
FOREIGN = {"USA": ["New York", "Orlando", "Las Vegas", "Seattle"], "MEX": ["Cancún"], "CUB": ["Varadero"],
           "DOM": ["Punta Cana"], "GBR": ["London"], "FRA": ["Paris"], "ITA": ["Rome"], "JPN": ["Tokyo"]}
tx_country = np.where(intl, rng.choice(list(FOREIGN), M, p=[.45, .14, .1, .1, .07, .06, .04, .04]), "CAN").astype(object)
tx_city = np.empty(M, dtype=object)
for p in PROV:
    m = (tx_prov == p) & ~intl
    tx_city[m] = rng.choice(PROVINCES[p][3], m.sum())
for cc, cities in FOREIGN.items():
    m = intl & (tx_country == cc)
    tx_city[m] = rng.choice(cities, m.sum())
tx_prov[intl] = np.nan

# channel and payment method
chan = np.empty(M, dtype=object)
CH = ["In-Store", "Online", "Mobile App"]
for c in CATS:
    sel = cat_name == c
    if c == "Online Shopping":
        pr_norm, pr_dig = [0, .7, .3], [0, .45, .55]
    elif c in ("Utilities & Bills", "Travel"):
        pr_norm, pr_dig = [.1, .65, .25], [.03, .5, .47]
    elif c == "Entertainment":
        pr_norm, pr_dig = [.5, .3, .2], [.25, .35, .4]
    else:
        pr_norm, pr_dig = [.78, .08, .14], [.48, .17, .35]
    for grp, pr in ((sel & (tp == 3), pr_dig), (sel & (tp != 3), pr_norm)):
        chan[grp] = np.array(CH, dtype=object)[rng.choice(3, grp.sum(), p=pr)]
cc_holder = has_cc[ci]
pay = np.where(cc_holder,
               rng.choice(["Credit Card", "Debit Card", "Mobile Wallet"], M, p=[.70, .18, .12]),
               rng.choice(["Debit Card", "Mobile Wallet", "Bank Transfer"], M, p=[.80, .15, .05])).astype(object)
pay[(tp == 3) & cc_holder & (rng.random(M) < .3)] = "Mobile Wallet"
pay[(cat_name == "Utilities & Bills") & (rng.random(M) < .3)] = "Bank Transfer"

ct = card_tier[ci]
mult = np.select([pay == "Credit Card", pay == "Mobile Wallet", pay == "Debit Card"],
                 [1.0, np.where(cc_holder, 1.0, 0.5), 0.5], 0.25)
mult = mult + partner * 1.0
mult = mult + ((ct == "Travel Rewards") & travel & np.isin(pay, ["Credit Card", "Mobile Wallet"])) * 2
mult = mult + ((ct == "Premium Elite") & np.isin(cat_name, ["Travel", "Dining"]) & (pay == "Credit Card")) * 2
mult = mult + ((ct == "Cash Back") & np.isin(cat_name, ["Grocery", "Gas"]) & (pay == "Credit Card")) * 1

status = rng.choice(["Approved", "Declined", "Refunded"], M, p=[.955, .015, .03]).astype(object)
amt_signed = np.where(status == "Refunded", -amount, amount)
points = np.where(status == "Declined", 0, np.floor(amt_signed * mult))

order = np.argsort(ts, kind="stable")
tx = pd.DataFrame({
    "transaction_id": ids("TXN", 10000001, M, 8),
    "customer_id": cust_ids[ci[order]],
    "transaction_timestamp": ts[order],
    "merchant_name": merchant[order],
    "merchant_category": cat_name[order],
    "is_partner_merchant": np.where(partner[order], "Y", "N").astype(object),
    "item_purchased": item[order],
    "quantity": qty[order],
    "spend_amount": amt_signed[order].astype(object),
    "transaction_status": status[order],
    "payment_method": pay[order],
    "channel": chan[order],
    "transaction_city": tx_city[order],
    "transaction_province": tx_prov[order],
    "transaction_country": tx_country[order],
    "points_multiplier": mult[order],
    "loyalty_points_earned": points[order].astype(float),
})
tx_ci = ci[order]
tx_points = points[order]
tx_status = status[order]
last_tx = pd.Series(tx.transaction_timestamp.values)[tx_status == "Approved"].groupby(tx_ci[tx_status == "Approved"]).max()
last_tx = last_tx.reindex(range(N_CUST)).values
acct_status = np.where(closed, "Closed",
                       np.where(pd.isna(last_tx) | (last_tx < np.datetime64(SNAP - pd.Timedelta(days=90))), "Dormant", "Active")).astype(object)


# ============================================================================
# 4. OFFERS (150-offer catalog)
# ============================================================================
print("Building offers ...")
OFFER_CATS = ["Grocery", "Gas", "Retail", "Travel", "Dining", "Entertainment", "Health & Pharmacy",
              "Online Shopping", "Banking Products"]
OFFERS_PER_CAT = [30, 22, 20, 14, 15, 10, 8, 14, 17]
PARTNERS = {c: [k for k, v in MERCHANTS.items() if v[0] == c and v[1]] for c in OFFER_CATS[:-1]}
PARTNERS["Banking Products"] = [BANK]
o_cat = np.repeat(OFFER_CATS, OFFERS_PER_CAT)
o_partner = np.concatenate([np.resize(PARTNERS[c], k) for c, k in zip(OFFER_CATS, OFFERS_PER_CAT)]).astype(object)
order = rng.permutation(N_OFFERS)
o_cat, o_partner = o_cat[order], o_partner[order]
OTYPES = ["Percent Discount", "Cashback", "Points Multiplier", "Bonus Points", "Fixed Discount", "Free Item"]
o_type = np.where(o_cat == "Banking Products",
                  rng.choice(["Bonus Points", "Points Multiplier", "Cashback"], N_OFFERS, p=[.6, .2, .2]),
                  rng.choice(OTYPES, N_OFFERS, p=[.28, .20, .22, .18, .09, .03])).astype(object)
VAL = {"Percent Discount": ([5, 10, 15, 20, 25, 30], [.15, .3, .25, .15, .1, .05], "%"),
       "Cashback": ([5, 10, 15, 20, 25, 50], [.25, .3, .2, .12, .08, .05], "CAD"),
       "Points Multiplier": ([2, 3, 4, 5], [.5, .3, .12, .08], "x"),
       "Bonus Points": ([250, 500, 1000, 2500, 5000, 10000], [.2, .3, .25, .13, .08, .04], "points"),
       "Fixed Discount": ([5, 10, 20, 25, 50], [.3, .3, .2, .12, .08], "CAD"),
       "Free Item": ([1], [1.0], "item")}
o_val = np.zeros(N_OFFERS)
o_unit = np.empty(N_OFFERS, dtype=object)
o_attr = np.zeros(N_OFFERS)  # 0-1 attractiveness within type
for t, (vals, pr, unit) in VAL.items():
    sel = o_type == t
    v = rng.choice(vals, sel.sum(), p=pr)
    o_val[sel] = v
    o_unit[sel] = unit
    o_attr[sel] = (np.searchsorted(vals, v) + 0.5) / len(vals)
TYPICAL = {"Grocery": 95, "Gas": 60, "Retail": 85, "Travel": 650, "Dining": 48, "Entertainment": 65,
           "Health & Pharmacy": 38, "Online Shopping": 75, "Banking Products": 0}
o_min = np.array([rng.choice([0, 0, 25, 50, 75, 100]) if c != "Travel" else rng.choice([0, 150, 300, 500])
                  for c in o_cat], dtype=float)
o_min[o_cat == "Banking Products"] = 0


def offer_name(c, t, v, p):
    if c == "Banking Products":
        prod = rng.choice(["Open a High-Interest Savings account", "Activate Autopay", "Enroll in Paperless Statements",
                           "Contribute to your TFSA", "Top up your RRSP", "Refinance your Auto Loan",
                           "Add an Authorized User", "Set up Payroll Direct Deposit"])
        return f"{prod}: {int(v):,} bonus points" if t == "Bonus Points" else (
            f"{prod}: ${int(v)} cashback" if t == "Cashback" else f"{prod}: {int(v)}x points for 90 days")
    return {"Percent Discount": f"{int(v)}% off at {p}", "Cashback": f"${int(v)} cashback at {p}",
            "Points Multiplier": f"{int(v)}x points at {p}", "Bonus Points": f"{int(v):,} bonus points at {p}",
            "Fixed Discount": f"${int(v)} off at {p}", "Free Item": f"Free item with purchase at {p}"}[t]


o_name = [offer_name(c, t, v, p) for c, t, v, p in zip(o_cat, o_type, o_val, o_partner)]
# evenly staggered launches + longer windows so ~30-40 offers are live on any day;
# a few start after the snapshot (Scheduled, never sent)
launch = (np.linspace(0, 518, N_OFFERS) + rng.integers(-7, 8, N_OFFERS)).clip(0, 518).astype(int)
o_start = pd.Timestamp("2025-06-01") + pd.to_timedelta(rng.permutation(launch), unit="D")
o_dur = rng.choice([30, 45, 60, 90, 120, 180, 365], N_OFFERS, p=[.10, .12, .18, .22, .15, .13, .10])
o_exp = o_start + pd.to_timedelta(o_dur, unit="D")
o_tier = rng.choice(["All Members", "Silver & above", "Gold & above", "Platinum only"], N_OFFERS, p=[.55, .23, .15, .07])
o_aud = rng.choice(["All", "New Members (<1 yr)", "Lapsed (no activity 90d)", "High Spenders", "Card Holders"],
                   N_OFFERS, p=[.45, .12, .13, .15, .15])
o_fund = np.where(o_cat == "Banking Products", "Bank-Funded",
                  rng.choice(["Partner-Funded", "Co-Funded", "Bank-Funded"], N_OFFERS, p=[.5, .35, .15]))
typ = np.array([TYPICAL[c] for c in o_cat]) + o_min * 0.5
cost = np.select([o_type == "Percent Discount", np.isin(o_type, ["Cashback", "Fixed Discount"]),
                  o_type == "Points Multiplier", o_type == "Bonus Points", o_type == "Free Item"],
                 [o_val / 100 * typ, o_val, (o_val - 1) * typ * 0.01, o_val * 0.01, 8.0], 0)
o_status = np.select([o_start > SNAP, o_exp < SNAP], ["Scheduled", "Expired"], "Active")

offers = pd.DataFrame({
    "offer_id": ids("OFR", 100001, N_OFFERS, 6),
    "offer_name": o_name,
    "partner_name": o_partner,
    "offer_category": o_cat.astype(object),
    "offer_type": o_type,
    "reward_value": o_val,
    "reward_unit": o_unit,
    "min_spend": o_min,
    "start_date": o_start,
    "expiration_date": o_exp,
    "offer_duration_days": o_dur,
    "eligible_tier": o_tier,
    "target_audience": o_aud,
    "funding_source": o_fund,
    "est_cost_per_redemption": np.round(cost, 2),
    "max_redemptions_per_customer": rng.choice([1, 1, 1, 2, 3, 5], N_OFFERS),
    "is_stackable": rng.choice(["Y", "N"], N_OFFERS, p=[.25, .75]),
    "offer_status": o_status.astype(object),
})
offers_clean = offers.copy()
offers_clean["_attr"] = o_attr


# ============================================================================
# 5. OFFER RESPONSES (view -> click -> redeem funnel)
# ============================================================================
print("Building offer responses ...")
oc = offers_clean
oc_start = pd.to_datetime(oc.start_date)
oc_exp = pd.to_datetime(oc.expiration_date)
live = np.where((oc_start <= SNAP) & (oc_exp >= SEND_START))[0]

# loyalty tier (imbalanced) is needed for offer eligibility: based on an engagement/spend score
tier_score = (np.log1p(pd.Series(np.maximum(tx_points, 0)).groupby(tx_ci).sum().reindex(range(N_CUST), fill_value=0).values / (active_days / 365))
              + 0.15 * np.log1p(tenure) + rng.normal(0, 0.35, N_CUST))
q = np.quantile(tier_score, [0.55, 0.83, 0.96])
tier = np.select([tier_score < q[0], tier_score < q[1], tier_score < q[2]], ["Bronze", "Silver", "Gold"], "Platinum")
TIER_RANK = {"Bronze": 0, "Silver": 1, "Gold": 2, "Platinum": 3}
ELIG_RANK = {"All Members": 0, "Silver & above": 1, "Gold & above": 2, "Platinum only": 3}
c_tier_rank = np.array([TIER_RANK[t] for t in tier])
o_elig_rank = np.array([ELIG_RANK[t] for t in oc.eligible_tier])

w_c = (1.0 + email_opt + push_opt) * (1 + np.log1p(app_logins) / 5)  # opted-in, active members get more sends
w_c = np.where(closed, w_c * 0.5, w_c)
r_cust = rng.choice(N_CUST, N_RESP, p=w_c / w_c.sum())
rp = persona[r_cust]
top_cat = np.array(CATS, dtype=object)[cust_pref.argmax(1)]
live_by_cat = {c: live[oc.offer_category.values[live] == c] for c in OFFER_CATS}
rule = (rng.random(N_RESP) < 0.30) & np.isin(top_cat[r_cust], list(live_by_cat))  # Utilities has no offers
r_top = top_cat[r_cust]
allow_violation = rng.random(N_RESP) < 0.04  # a few tier-ineligible sends slip through (business-rule error)
r_offer = np.zeros(N_RESP, dtype=int)
need = np.ones(N_RESP, dtype=bool)
for _ in range(25):  # (re)draw offers until eligible and each member gets each offer at most once
    idx = np.where(need & ~rule)[0]
    r_offer[idx] = rng.choice(live, len(idx))
    for c, pool in live_by_cat.items():
        idx = np.where(need & rule & (r_top == c))[0]
        if len(idx):
            r_offer[idx] = rng.choice(pool, len(idx))
    inelig = (o_elig_rank[r_offer] > c_tier_rank[r_cust]) & ~allow_violation
    repeat = pd.DataFrame({"c": r_cust, "o": r_offer}).duplicated().values
    need = inelig | repeat
    if not need.any():
        break
all_pool = live[o_elig_rank[live] == 0]
inelig = (o_elig_rank[r_offer] > c_tier_rank[r_cust]) & ~allow_violation
r_offer[inelig] = rng.choice(all_pool, inelig.sum())

CHANNELS = ["Email", "Push Notification", "In-App", "SMS", "Web Banner"]
CH_BASE = {"Email": .35, "Push Notification": .55, "In-App": .70, "SMS": .45, "Web Banner": .25}
PREF_TO_CH = {"Mobile App": "Push Notification", "Email": "Email", "SMS": "SMS", "Web": "Web Banner", "Branch": "Email"}
pref_ch = np.array([PREF_TO_CH[p] for p in pref_channel], dtype=object)
r_ch = np.where(rng.random(N_RESP) < 0.6, pref_ch[r_cust], np.array(CHANNELS, dtype=object)[rng.integers(0, 5, N_RESP)]).astype(object)
s_lo = np.maximum(oc_start.values[r_offer], np.datetime64(SEND_START))
s_hi = np.minimum(oc_exp.values[r_offer], np.datetime64(SNAP))
send = s_lo + ((s_hi - s_lo).astype("timedelta64[s]").astype(float) * rng.random(N_RESP)).astype("timedelta64[s]")
send = pd.to_datetime(send).floor("min").values
# members only receive offers while enrolled and before closure
valid = (send >= join_date[r_cust]) & (~closed[r_cust] | (send < close_date[r_cust]))
r_cust, r_offer, r_ch, rule, send, rp = r_cust[valid], r_offer[valid], r_ch[valid], rule[valid], send[valid], rp[valid]
NR = len(r_cust)
keep_violation = o_elig_rank[r_offer] > c_tier_rank[r_cust]

ro_cat = oc.offer_category.values[r_offer]
CAT_IDX = {c: i for i, c in enumerate(CATS)}
ro_cat_idx = np.array([CAT_IDX.get(c, 0) for c in ro_cat])
pref_c = cust_pref[r_cust]
aff = pref_c[np.arange(NR), ro_cat_idx] / pref_c.max(1)
aff = np.where(ro_cat == "Banking Products", by([.30, .55, .40, .20, .95, .10], rp), aff)

ch_base = np.array([CH_BASE[c] for c in r_ch])
p_view = np.clip(ch_base * by([1.0, .9, 1.1, 1.3, .7, .25], rp) * (0.7 + 0.6 * email_open[r_cust] / 0.5), 0, .97)
viewed = rng.random(NR) < p_view
attr = oc["_attr"].values[r_offer]
p_click = np.clip(0.03 + 0.42 * aff * by([1.0, .8, 1.1, 1.6, .6, .5], rp) + 0.08 * attr, 0, .9)
clicked = viewed & (rng.random(NR) < p_click)
min_sp = oc.min_spend.values[r_offer]
p_red = np.clip(0.08 + 0.42 * aff * by([1.0, 1.0, 1.25, 1.0, .8, .4], rp) + 0.12 * attr - 0.12 * (min_sp / 300), .02, .9)
p_red = np.where(churner[r_cust], p_red * 0.5, p_red)
redeemed = clicked & (rng.random(NR) < p_red)
_r = pd.DataFrame({"c": r_cust, "o": r_offer, "t": send, "r": redeemed.astype(int)}).sort_values("t")
_r["cum"] = _r.groupby(["c", "o"]).r.cumsum()
over = _r.index[(_r.r == 1) & (_r.cum > oc.max_redemptions_per_customer.values[_r.o])]
redeemed[over] = False

view_ts = send + (rng.exponential(10, NR) * 3600).astype("timedelta64[s]")
click_ts = view_ts + (rng.exponential(20, NR) * 60).astype("timedelta64[s]")
red_ts = click_ts + (rng.exponential(2.5, NR) * 86400).astype("timedelta64[s]")
red_ts = np.minimum(red_ts, oc_exp.values[r_offer] + np.timedelta64(23, "h"))
red_ts = np.minimum(red_ts, np.datetime64(SNAP + pd.Timedelta(hours=23)))

typ_r = np.array([TYPICAL.get(c, 0) for c in ro_cat], dtype=float)
rev = np.where(ro_cat == "Banking Products", rng.lognormal(np.log(190), 0.7, NR),
               np.maximum(typ_r * by([1.0, 1.7, 1.2, .85, 1.2, .8], rp) * rng.lognormal(0.15, 0.5, NR), min_sp * 1.05))
rev = np.where(redeemed, np.round(rev, 2), 0.0)
otype_r = oc.offer_type.values[r_offer]
val_r = oc.reward_value.values[r_offer]
pts_aw = np.select([otype_r == "Bonus Points", otype_r == "Points Multiplier"], [val_r, np.floor(rev * (val_r - 1))], 0)
pts_aw = np.where(redeemed, pts_aw, 0)

camp = np.array([f"CMP{m:02d}{c}" for m, c in zip(
    (pd.DatetimeIndex(send).year - 2025) * 12 + pd.DatetimeIndex(send).month,
    np.array([CHANNELS.index(c) + 1 for c in r_ch]))], dtype=object)
order = np.argsort(send, kind="stable")
resp = pd.DataFrame({
    "response_id": ids("RSP", 1, NR, 7),
    "customer_id": cust_ids[r_cust[order]],
    "offer_id": oc.offer_id.values[r_offer[order]].astype(object),
    "campaign_id": camp[order],
    "targeting_method": np.where(rule[order], "Rule-Based", "Random Test").astype(object),
    "delivery_channel": r_ch[order],
    "device_type": np.where(r_ch[order] == "Web Banner", "Desktop",
                            rng.choice(["iOS", "Android", "Desktop", "Unknown"], NR, p=[.48, .37, .1, .05])).astype(object),
    "send_timestamp": send[order],
    "offer_viewed": viewed[order].astype(int).astype(object),
    "view_timestamp": np.where(viewed[order], view_ts[order], np.datetime64("NaT")),
    "offer_clicked": clicked[order].astype(int),
    "click_timestamp": np.where(clicked[order], click_ts[order], np.datetime64("NaT")),
    "offer_redeemed": redeemed[order].astype(int),
    "redemption_timestamp": np.where(redeemed[order], red_ts[order], np.datetime64("NaT")),
    "revenue_generated": rev[order],
    "points_awarded": pts_aw[order],
    "unsubscribed": (rng.random(NR) < np.where(viewed[order] & ~clicked[order], .012, .002)).astype(int),
})
resp_ci = r_cust[order]


# ============================================================================
# 6. POINTS LEDGER (every points event with a timestamp and running balance)
# ============================================================================
print("Building points ledger ...")
ET_ORDER = {"Opening Balance": 0, "Earn": 1, "Reversal": 1, "Bonus": 2, "Adjustment": 3, "Redeem": 4, "Expire": 5}
# observed earning rate in the window -> used to back-fill points earned before the window
win_earn = pd.Series(np.maximum(tx_points, 0)).groupby(tx_ci).sum().reindex(range(N_CUST), fill_value=0).values
rate_yr = np.maximum(win_earn / (active_days / 365), by([400, 900, 600, 300, 300, 80]))
pre_years = np.maximum((np.datetime64(TX_START) - join_date).astype("timedelta64[D]").astype(float) / 365, 0)
pre_earned = np.round(rate_yr * pre_years * rng.lognormal(0, 0.3, N_CUST) + np.where(pre_years > 0, 500, 0)).astype(int)
pre_rr = np.clip(rng.beta(5, 5, N_CUST) * by([1.1, 1.4, 1.6, 1.5, 0.7, 0.16]), 0, 0.98)
pre_redeemed = (np.floor(pre_earned * pre_rr / 500) * 500).astype(int)
pre_n_red = np.where(pre_redeemed > 0, np.maximum(1, rng.poisson(pre_redeemed / by([2500, 6000, 2000, 1500, 5000, 3000]))), 0)
opening = pre_earned - pre_redeemed

parts = []
# opening balances
m = pre_years > 0
parts.append(pd.DataFrame({"ci": np.where(m)[0], "t": np.datetime64(TX_START), "act": np.datetime64(TX_START),
                           "type": "Opening Balance", "detail": "Balance carried forward", "pts": opening[m].astype(float),
                           "src": None, "f": 0.0}))
# welcome bonus for members who joined during the window
m = join_date >= np.datetime64(TX_START)
parts.append(pd.DataFrame({"ci": np.where(m)[0], "t": join_date[m] + np.timedelta64(1, "D"), "act": join_date[m],
                           "type": "Bonus", "detail": "Welcome Bonus", "pts": 500.0, "src": None, "f": 0.0}))
# purchase earnings / refund reversals, posted 1-3 days after the transaction (recent ones still pending)
m = tx_points != 0
post = tx.transaction_timestamp.values[m] + (rng.uniform(1, 3, m.sum()) * 86400).astype("timedelta64[s]")
parts.append(pd.DataFrame({"ci": tx_ci[m], "t": post, "act": tx.transaction_timestamp.values[m],
                           "type": np.where(tx_points[m] > 0, "Earn", "Reversal"),
                           "detail": np.where(tx_points[m] > 0, "Purchase", "Refund Reversal"),
                           "pts": tx_points[m].astype(float), "src": tx.transaction_id.values[m], "f": 0.0}))
# offer bonus points
m = resp.points_awarded.values > 0
parts.append(pd.DataFrame({"ci": resp_ci[m], "t": resp.redemption_timestamp.values[m] + np.timedelta64(1, "D"),
                           "act": resp.redemption_timestamp.values[m], "type": "Bonus", "detail": "Offer Bonus",
                           "pts": resp.points_awarded.values[m].astype(float), "src": resp.response_id.values[m], "f": 0.0}))
# quarterly relationship bonus for members with 3+ banking products
for qe in pd.to_datetime(["2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]):
    qt = np.datetime64(qe + pd.Timedelta(hours=22))
    m = (n_products >= 3) & (join_date < qt) & (~closed | (close_date > qt))
    parts.append(pd.DataFrame({"ci": np.where(m)[0], "t": qt, "act": qt, "type": "Bonus", "detail": "Relationship Bonus",
                               "pts": 250.0 * (n_products[m] - 2), "src": None, "f": 0.0}))
# redemption requests (amount decided from the running balance)
n_red = rng.poisson(by([2.5, 3, 4, 3.5, 1, 0.15]) * active_days / 365)
rc = np.repeat(np.arange(N_CUST), n_red)
st = active_start[rc] + np.timedelta64(30, "D")
en = active_end[rc]
okr = st < en
rc, st, en = rc[okr], st[okr], en[okr]
rt = st + ((en - st).astype("timedelta64[s]").astype(float) * rng.random(len(rc))).astype("timedelta64[s]")
RED_TYPES = ["Statement Credit", "Travel", "Gift Card", "Merchandise", "Charity Donation", "Partner Transfer"]
red_detail = sample_by_persona(RED_TYPES, [
    [.45, .08, .30, .10, .04, .03], [.10, .62, .08, .05, .05, .10], [.50, .08, .30, .08, .03, .01],
    [.20, .05, .45, .25, .03, .02], [.35, .25, .10, .05, .20, .05], [.50, .05, .30, .10, .05, .00]], persona[rc])
parts.append(pd.DataFrame({"ci": rc, "t": rt, "act": rt, "type": "Redeem", "detail": red_detail, "pts": 0.0, "src": None,
                           "f": rng.uniform(by([.4, .5, .6, .4, .3, .5], persona[rc]), 1.0)}))
# goodwill credits and corrections
k = int(N_CUST * 0.004)
gc = rng.choice(N_CUST, k, replace=False)
gt = active_start[gc] + ((active_end[gc] - active_start[gc]).astype("timedelta64[s]").astype(float) * rng.random(k)).astype("timedelta64[s]")
parts.append(pd.DataFrame({"ci": gc, "t": gt, "act": gt, "type": "Adjustment",
                           "detail": np.where(rng.random(k) < .6, "Goodwill Credit", "Correction"),
                           "pts": np.where(rng.random(k) < .6, rng.integers(250, 2000, k), -rng.integers(100, 1000, k)).astype(float),
                           "src": None, "f": 0.0}))
L = pd.concat(parts, ignore_index=True)
L["t"], L["act"] = pd.to_datetime(L["t"]).astype("datetime64[ns]"), pd.to_datetime(L["act"]).astype("datetime64[ns]")
L = L[L.t <= np.datetime64(SNAP + pd.Timedelta(hours=23, minutes=59))]
# inactivity expiry: points expire after 12 months with no earning or redemption activity
act = L[L.type != "Opening Balance"][["ci", "t"]]
act = pd.concat([act, pd.DataFrame({"ci": np.where(pre_years > 0)[0], "t": np.datetime64(TX_START)})])
act = act.sort_values(["ci", "t"])
nxt = act.groupby("ci").t.shift(-1).fillna(pd.Timestamp(SNAP + pd.Timedelta(hours=23)))
gap = (nxt - act.t).dt.days
e = act[gap.values > 365]
L = pd.concat([L, pd.DataFrame({"ci": e.ci.values, "t": e.t.values + np.timedelta64(365, "D"), "act": e.t.values + np.timedelta64(365, "D"),
                                "type": "Expire", "detail": "Inactivity Expiry", "pts": 0.0, "src": None, "f": 0.0})], ignore_index=True)
L["o"] = L.type.map(ET_ORDER)
L = L.sort_values(["ci", "t", "o"], kind="stable").reset_index(drop=True)

# sequential pass: compute redemption / expiry amounts and running balance
cl, tl, pl, fl = L.ci.tolist(), L.type.tolist(), L.pts.tolist(), L.f.tolist()
bal_after = [0.0] * len(cl)
keep = [True] * len(cl)
prev, bal = -1, 0.0
for i in range(len(cl)):
    if cl[i] != prev:
        prev, bal = cl[i], 0.0
    t = tl[i]
    if t == "Redeem":
        amt = (bal * fl[i]) // 500 * 500
        if amt < 1000:
            keep[i] = False
            continue
        pl[i] = -amt
    elif t == "Expire":
        if bal <= 0:
            keep[i] = False
            continue
        pl[i] = -bal
    elif t in ("Reversal", "Adjustment") and pl[i] < 0:
        pl[i] = -min(-pl[i], max(bal, 0))
        if pl[i] == 0:
            keep[i] = False
            continue
    bal += pl[i]
    bal_after[i] = bal
L["pts"], L["balance_after"] = pl, bal_after
L = L[np.array(keep)].reset_index(drop=True)

final_bal = L.groupby("ci").balance_after.last().reindex(range(N_CUST), fill_value=0).values
win = L[L.type != "Opening Balance"]
earned_w = win[win.type.isin(["Earn", "Reversal", "Bonus", "Adjustment"])].groupby("ci").pts.sum().reindex(range(N_CUST), fill_value=0).values
redeem_w = -win[win.type == "Redeem"].groupby("ci").pts.sum().reindex(range(N_CUST), fill_value=0).values
expire_w = -win[win.type == "Expire"].groupby("ci").pts.sum().reindex(range(N_CUST), fill_value=0).values
n_red_w = win[win.type == "Redeem"].groupby("ci").size().reindex(range(N_CUST), fill_value=0).values
pts_balance = np.round(final_bal).astype(int)
pts_earned = np.round(pre_earned + earned_w).astype(int)
pts_redeemed = np.round(pre_redeemed + redeem_w).astype(int)
pts_expired = np.round(expire_w).astype(int)
assert np.all(pts_balance == pts_earned - pts_redeemed - pts_expired)
n_redemptions = (pre_n_red + n_red_w).astype(int)

L = L.sort_values(["t", "ci", "o"], kind="stable").reset_index(drop=True)
RCH = sample_by_persona(["Mobile App", "Web", "Phone", "Branch"], [
    [.6, .3, .07, .03], [.5, .4, .08, .02], [.55, .35, .07, .03], [.85, .13, .02, 0], [.2, .4, .2, .2], [.3, .4, .15, .15]],
    persona[L.ci.values])
ledger = pd.DataFrame({
    "ledger_entry_id": ids("LED", 10000001, len(L), 8),
    "customer_id": cust_ids[L.ci.values],
    "posted_timestamp": L.t.values,
    "activity_date": pd.to_datetime(L.act.values).normalize(),
    "event_type": L.type.values,
    "event_detail": L.detail.values,
    "points": L.pts.values.astype(float),
    "balance_after": L.balance_after.values.astype(float),
    "source_id": L.src.values,
    "redemption_channel": np.where(L.type.values == "Redeem", RCH, None),
})
ledger_ci = L.ci.values


# ============================================================================
# 7. CUSTOMER SURVEY (self-reported, to validate against the profile table)
# ============================================================================
print("Building customer survey ...")
INTEREST = {"Grocery": "Groceries", "Gas": "Gas & Fuel", "Retail": "Fashion & Retail", "Travel": "Travel",
            "Dining": "Restaurants & Dining", "Entertainment": "Entertainment & Events",
            "Health & Pharmacy": "Health & Wellness", "Online Shopping": "Online Shopping"}
INCOME_BANDS = [(0, 40000, "Under $40k"), (40000, 60000, "$40k-$60k"), (60000, 80000, "$60k-$80k"),
                (80000, 100000, "$80k-$100k"), (100000, 150000, "$100k-$150k"), (150000, 250000, "$150k-$250k"),
                (250000, 1e12, "$250k+")]
BAND_LABELS = [b[2] for b in INCOME_BANDS]
WAVES = [("2025-Q4", pd.Timestamp("2025-11-03"), 28), ("2026-Q2", pd.Timestamp("2026-05-04"), 28)]
sv_parts = []
for wave, wstart, wlen in WAVES:
    sdate = np.datetime64(wstart) + (rng.random(N_CUST) * wlen * 86400).astype("timedelta64[s]")
    p_resp = 0.30 * by([1.0, .9, 1.3, .8, 1.2, .25]) * np.where(email_opt, 1.15, 0.75)
    m = (rng.random(N_CUST) < p_resp) & (join_date < sdate) & (~closed | (close_date > sdate))
    sv_parts.append(pd.DataFrame({"ci": np.where(m)[0], "wave": wave, "date": sdate[m]}))
sv = pd.concat(sv_parts, ignore_index=True).sort_values("date").reset_index(drop=True)
sc = sv.ci.values
NS = len(sv)
# reported household size: mostly matches, sometimes off by one; 5+ reported as a bucket
rep_hh = household[sc] + np.where(rng.random(NS) < 0.10, rng.choice([-1, 1], NS), 0)
rep_hh = np.clip(rep_hh, 1, 8)
rep_hh_txt = np.where(rep_hh >= 5, "5+", rep_hh.astype(str)).astype(object)
# reported income band: high earners tend to under-report; some decline
band = np.searchsorted([b[1] for b in INCOME_BANDS], income[sc], side="right")
shift = np.where(rng.random(NS) < np.where(income[sc] > 150000, 0.25, 0.10), -1, 0) + (rng.random(NS) < 0.03)
band = np.clip(band + shift, 0, len(INCOME_BANDS) - 1)
rep_inc = np.array(BAND_LABELS, dtype=object)[band]
rep_inc[rng.random(NS) < np.where(income[sc] > 150000, 0.15, 0.06)] = "Prefer not to say"
rep_home = home[sc].copy()
mm = rng.random(NS) < 0.04
rep_home[mm] = rng.choice(["Own - With Mortgage", "Own - Outright", "Rent", "Living with Family"], mm.sum())
# stated shopping interests: noisy top-3 of real spend preferences (stated vs revealed preference)
cat8 = list(INTEREST)
pref8 = cust_pref[sc][:, :8]
score = np.log(pref8 + 1e-6) + rng.gumbel(0, 0.8, pref8.shape)
n_int = rng.choice([1, 2, 3], NS, p=[.2, .35, .45])
top = np.argsort(-score, axis=1)
interests = []
bank_int = rng.random(NS) < by([.05, .30, .08, .03, .60, .02], persona[sc])
for i in range(NS):
    labs = [INTEREST[cat8[j]] for j in top[i, :n_int[i]]]
    if bank_int[i]:
        labs = labs[:2] + ["Banking & Investing"]
    interests.append("; ".join(labs))
sat = np.clip(np.round(rng.normal(by([7.2, 8.3, 8.0, 6.8, 7.8, 5.0], persona[sc]) - 1.5 * churner[sc], 1.6)), 0, 10)
nps = np.clip(np.round(sat + rng.normal(0, 1.2, NS)), 0, 10)
reward_pref = sample_by_persona(["Cashback / Statement Credit", "Travel Rewards", "Gift Cards", "Merchandise",
                                 "Partner Discounts"], [
    [.45, .10, .20, .05, .20], [.10, .65, .05, .05, .15], [.40, .10, .25, .05, .20],
    [.20, .05, .25, .15, .35], [.40, .30, .10, .05, .15], [.45, .10, .20, .10, .15]], persona[sc])
survey = pd.DataFrame({
    "survey_response_id": ids("SRV", 1, NS, 6),
    "customer_id": cust_ids[sc],
    "survey_wave": sv.wave.values,
    "survey_date": sv.date.values,
    "survey_channel": rng.choice(["Email", "Mobile App", "Web", "Phone"], NS, p=[.45, .30, .17, .08]).astype(object),
    "reported_household_size": rep_hh_txt,
    "reported_income_band": rep_inc,
    "reported_home_ownership": rep_home.astype(object),
    "interested_categories": np.array(interests, dtype=object),
    "preferred_reward_type": reward_pref,
    "satisfaction_score": sat,
    "likelihood_to_recommend": nps,
})


# ============================================================================
# Assemble the customer profile table
# ============================================================================
last_login_days = np.ceil(rng.exponential(by([3, 5, 2, 1, 20, 120]))).astype(int)
last_login_days = np.where(churner, last_login_days * 3 + 20, last_login_days)
last_login = np.datetime64(SNAP) - last_login_days.astype("timedelta64[D]")
last_login = np.maximum(last_login, join_date)
last_login = np.where(closed, np.minimum(last_login, close_date), last_login)

cust = pd.DataFrame({
    "customer_id": cust_ids,
    "age": age.astype(float),
    "household_size": household,
    "num_dependents": dependents,
    "employment_status": employment,
    "annual_income": income,
    "home_ownership": home.astype(object),
    "credit_score": credit.astype(float),
    "region": region,
    "province": province.astype(object),
    "city": city,
    "urbanicity": urbanicity,
    "loyalty_join_date": pd.to_datetime(join_date).normalize(),
    "loyalty_tier": tier.astype(object),
    "customer_tier": cust_tier,
    "account_status": acct_status,
    "has_chequing": np.where(has_chq, "Y", "N").astype(object),
    "has_savings": np.where(has_sav, "Y", "N").astype(object),
    "has_credit_card": np.where(has_cc, "Y", "N").astype(object),
    "credit_card_tier": card_tier,
    "has_mortgage": np.where(has_mtg, "Y", "N").astype(object),
    "has_auto_loan": np.where(has_auto, "Y", "N").astype(object),
    "has_line_of_credit": np.where(has_loc, "Y", "N").astype(object),
    "has_investment_account": np.where(has_inv, "Y", "N").astype(object),
    "total_deposit_balance": total_dep,
    "total_loan_balance": total_loan,
    "points_balance": pts_balance,
    "lifetime_points_earned": pts_earned,
    "lifetime_points_redeemed": pts_redeemed,
    "lifetime_points_expired": pts_expired,
    "num_redemptions_lifetime": n_redemptions,
    "app_logins_last_90d": app_logins,
    "last_app_login_date": pd.to_datetime(last_login).normalize(),
    "email_open_rate": email_open,
    "email_opt_in": np.where(email_opt, "Y", "N"),
    "push_opt_in": np.where(push_opt, "Y", "N"),
    "sms_opt_in": np.where(sms_opt, "Y", "N"),
    "preferred_channel": pref_channel,
    "churned_next_6m": churn,
    "data_source_system": "CORE_BANKING_V2",
    "record_updated_at": pd.to_datetime(SNAP) - pd.to_timedelta(rng.integers(0, 60 * 24 * 60, N_CUST), unit="m"),
})


# ============================================================================
# INJECT DATA-QUALITY ISSUES
# ============================================================================
print("Injecting data-quality issues ...")
# ---------------- customers ----------------
F = "01_customers"
n = N_CUST
m = rng.random(n) < (0.05 + 0.08 * (age > 60))
cust.loc[m, "annual_income"] = np.nan
log_issue(F, "annual_income", "Missing values (MAR)", "Income blank more often for members aged 60+; the survey's reported_income_band can help impute", m.sum())
m = pick(n, 0.012) & cust.annual_income.notna()
cust.loc[m, "annual_income"] = np.round(cust.loc[m, "annual_income"] / 1000, 1)
log_issue(F, "annual_income", "Unit inconsistency", "Income entered in thousands (e.g. 85.4 instead of 85,400)", m.sum())
m = pick(n, 0.0015)
cust.loc[m, "annual_income"] = 9999999
log_issue(F, "annual_income", "Placeholder / outlier", "Sentinel value 9,999,999 used by legacy system", m.sum())
m = pick(n, 0.015)
cust.loc[m, "age"] = np.nan
log_issue(F, "age", "Missing values", "Random blanks", m.sum())
m = pick(n, 0.004)
cust.loc[m, "age"] = rng.choice([0, -1, 150, 999, 7, 112], m.sum())
log_issue(F, "age", "Invalid values", "Impossible ages (0, -1, 7, 112, 150, 999)", m.sum())
m = rng.random(n) < np.where(age < 25, 0.18, 0.04)
cust.loc[m, "credit_score"] = np.nan
log_issue(F, "credit_score", "Missing values (MNAR)", "Young members with thin credit files are much more likely to have no score", m.sum())
m = pick(n, 0.003)
cust.loc[m, "credit_score"] = rng.choice([0, 999, 1000, 120], m.sum())
log_issue(F, "credit_score", "Out of range", "Valid Canadian credit-score range is 300-900", m.sum())
m = pick(n, 0.03)
cust.loc[m, "household_size"] = np.nan
log_issue(F, "household_size", "Missing values", "Blank household size; compare with reported_household_size in the survey", m.sum())

REGION_VARIANTS = {"Atlantic": ["ATL", "Atlantic Canada", "atlantic", "Maritimes"], "Quebec": ["QC", "Québec", "quebec", "QUEBEC"],
                   "Ontario": ["ON", "ontario", "ONT", "Ontario "], "Prairies": ["Prairie Provinces", "prairies", "PRAIRIES", "West"],
                   "British Columbia": ["BC", "B.C.", "british columbia", "West Coast"], "Territories": ["North", "The North", "NWT"]}
m = pick(n, 0.06)
cust.loc[m, "region"] = [rng.choice(REGION_VARIANTS[r]) for r in cust.loc[m, "region"]]
log_issue(F, "region", "Inconsistent categories", "Spelling / casing / abbreviation variants of the 6 regions", m.sum())
m = pick(n, 0.025)
cust.loc[m, "region"] = np.nan
log_issue(F, "region", "Missing values", "Blank region; can be recovered from province", m.sum())
m = pick(n, 0.01) & cust.region.notna()
cust.loc[m, "region"] = [rng.choice([r for r in REGIONS if r != PROV_REGION[p]]) for p in cust.loc[m, "province"]]
log_issue(F, "region", "Cross-field inconsistency", "Region does not match the province's real region", m.sum())
PROV_VARIANTS = {"ON": ["Ontario", "Ont.", "on"], "QC": ["Quebec", "Québec", "PQ", "qc"], "BC": ["British Columbia", "B.C.", "bc"],
                 "AB": ["Alberta", "Alta.", "ab"], "MB": ["Manitoba", "Man.", "mb"], "SK": ["Saskatchewan", "Sask.", "sk"],
                 "NS": ["Nova Scotia", "N.S.", "ns"], "NB": ["New Brunswick", "N.B.", "nb"], "NL": ["Newfoundland", "NF", "NFLD", "nl"],
                 "PE": ["Prince Edward Island", "PEI", "P.E.I."], "YT": ["Yukon", "YK"], "NT": ["Northwest Territories", "NWT"], "NU": ["Nunavut", "nu"]}
m = pick(n, 0.05)
cust.loc[m, "province"] = [rng.choice(PROV_VARIANTS[p]) for p in cust.loc[m, "province"]]
log_issue(F, "province", "Inconsistent format", "Full names, old codes (PQ, NF), abbreviations (Ont., Alta.) and lowercase instead of 2-letter codes", m.sum())
CITY_VARIANTS = {"Montréal": ["Montreal", "MONTREAL"], "Québec City": ["Quebec City", "Quebec"], "St. John's": ["St Johns", "St. Johns"],
                 "Toronto": ["toronto", "TORONTO", "Toronto, ON"], "Vancouver": ["vancouver", "Vancouver BC"]}
mm = cust.city.isin(list(CITY_VARIANTS)).values & pick(n, 0.08)
cust.loc[mm, "city"] = [rng.choice(CITY_VARIANTS[c]) for c in cust.loc[mm, "city"]]
log_issue(F, "city", "Inconsistent text / accents", "Accent-stripped and case variants (Montreal vs Montréal, St Johns vs St. John's)", mm.sum())
m = pick(n, 0.04)
cust.loc[m, "home_ownership"] = [rng.choice({"Own - With Mortgage": ["Own (Mortgage)", "Owner w/ Mortgage", "own - with mortgage"],
                                             "Own - Outright": ["Own", "Owned Outright", "OWN - OUTRIGHT"],
                                             "Rent": ["Renting", "Tenant", "rent"],
                                             "Living with Family": ["With Parents", "Living w/ Family", "family"]}[h])
                                 for h in cust.loc[m, "home_ownership"]]
log_issue(F, "home_ownership", "Inconsistent categories", "Free-text variants of the 4 ownership statuses", m.sum())
m = pick(n, 0.02)
cust.loc[m, "home_ownership"] = np.nan
log_issue(F, "home_ownership", "Missing values", "Blank; compare with reported_home_ownership in the survey and has_mortgage", m.sum())
m = pick(n, 0.008) & has_mtg
cust.loc[m, "home_ownership"] = "Rent"
log_issue(F, "home_ownership vs has_mortgage", "Cross-field inconsistency", "Member holds a mortgage but home_ownership says Rent", m.sum())

cust["loyalty_join_date"], k = mixed_dates(cust["loyalty_join_date"])
log_issue(F, "loyalty_join_date", "Mixed date formats", "Stored as text: YYYY-MM-DD, MM/DD/YYYY and DD-Mon-YYYY", k)
m = pick(n, 0.006)
cust.loc[m, "loyalty_join_date"] = "1900-01-01"
log_issue(F, "loyalty_join_date", "Placeholder date", "1900-01-01 default date from system migration", m.sum())
cust["last_app_login_date"], k = mixed_dates(cust["last_app_login_date"], 0.05, 0.0)
log_issue(F, "last_app_login_date", "Mixed date formats", "Stored as text: ISO and MM/DD/YYYY", k)
m = (app_logins == 0) & (rng.random(n) < 0.8)
cust.loc[m, "last_app_login_date"] = np.nan
log_issue(F, "last_app_login_date", "Structurally missing", "Blank when member had no logins in 90 days (missing is informative)", m.sum())

YN_VARIANTS = {"Y": ["Yes", "1", "TRUE", "y", "yes"], "N": ["No", "0", "FALSE", "n", "no"]}
k = 0
for col in ["has_chequing", "has_savings", "has_credit_card", "has_mortgage", "has_auto_loan",
            "has_line_of_credit", "has_investment_account"]:
    m = pick(n, 0.04)
    cust.loc[m, col] = [rng.choice(YN_VARIANTS[v]) for v in cust.loc[m, col]]
    k += m.sum()
log_issue(F, "has_* product flags", "Inconsistent boolean encoding", "Y/N mixed with Yes/No/1/0/TRUE/FALSE", k)
m = pick(n, 0.02) & has_sav
cust.loc[m, "has_savings"] = "N"
log_issue(F, "has_savings", "Cross-file inconsistency", "Flag says N but a Savings account exists in 02_bank_accounts", m.sum())
m = pick(n, 0.02)
cust.loc[m, "loyalty_tier"] = [{"Bronze": "bronze", "Silver": "SILVER", "Gold": "gold", "Platinum": "Plat"}[t] for t in cust.loc[m, "loyalty_tier"]]
log_issue(F, "loyalty_tier", "Inconsistent categories", "Lower/upper case and abbreviations (e.g. 'Plat')", m.sum())
m = pick(n, 0.01)
cust.loc[m, "customer_tier"] = rng.choice(["Standard", "Preferred", "Premier", "Private Banking"], m.sum())
log_issue(F, "customer_tier", "Stale / inconsistent", "Tier disagrees with total_deposit_balance thresholds (<25k Standard, <100k Preferred, <500k Premier, else Private Banking)", m.sum())
m = pick(n, 0.01)
cust.loc[m, "account_status"] = [{"Active": "ACTIVE", "Dormant": "Inactive", "Closed": "closed"}[s] for s in cust.loc[m, "account_status"]]
log_issue(F, "account_status", "Inconsistent categories", "ACTIVE / Inactive / closed variants", m.sum())
m = pick(n, 0.003)
cust.loc[m, "points_balance"] = -rng.integers(100, 20000, m.sum())
log_issue(F, "points_balance", "Invalid values", "Negative points balance (ledger balance_after never goes below 0)", m.sum())
m = pick(n, 0.003)
cust.loc[m, "lifetime_points_redeemed"] = cust.loc[m, "lifetime_points_earned"] + rng.integers(500, 30000, m.sum())
log_issue(F, "lifetime_points_redeemed", "Logical inconsistency", "Breaks points_balance = earned - redeemed - expired", m.sum())
m = pick(n, 0.004)
cust.loc[m, "total_deposit_balance"] = cust.loc[m, "total_deposit_balance"] * 100
log_issue(F, "total_deposit_balance", "Outliers / cross-file", "Inflated x100; does not match the sum of open deposit + investment accounts", m.sum())
m = pick(n, 0.015)
cust.loc[m, "email_open_rate"] = (cust.loc[m, "email_open_rate"] * 100).round(1)
log_issue(F, "email_open_rate", "Scale inconsistency", "Stored as a percentage (e.g. 35.2) instead of a 0-1 rate", m.sum())
m = pick(n, 0.002)
cust.loc[m, "app_logins_last_90d"] = rng.integers(1500, 9000, m.sum())
log_issue(F, "app_logins_last_90d", "Outliers", "Bot / scripted-login sessions inflate counts (strong right skew)", m.sum())
log_issue(F, "churned_next_6m", "Structurally missing target", "Blank for members already Closed at the snapshot - exclude them from churn modelling", int(closed.sum()))
log_issue(F, "churned_next_6m", "Class imbalance", "Only ~7% of members churn", int(np.nansum(churn)))
m = pick(n, 0.001)
cust.loc[m, "data_source_system"] = "LEGACY_V1"
log_issue(F, "data_source_system", "Near-zero variance", "99.9% one value - drop candidate", n)
cust["record_updated_at"], _ = mixed_dates(cust["record_updated_at"], 0, 0, with_time=True)
d_exact = rng.choice(n, 400, replace=False)
d_near = rng.choice(np.setdiff1d(np.arange(n), d_exact), 350, replace=False)
near = cust.iloc[d_near].copy()
near["annual_income"] = np.round(near["annual_income"] * rng.uniform(1.0, 1.12, len(near)), -2)
near["points_balance"] = near["points_balance"] + rng.integers(0, 3000, len(near))
near["record_updated_at"] = (SNAP + pd.Timedelta(hours=12)).strftime("%Y-%m-%d %H:%M:%S")
near["region"] = near["region"].str.upper()
cust = pd.concat([cust, cust.iloc[d_exact], near], ignore_index=True)
log_issue(F, "(entire row)", "Exact duplicate rows", "Identical rows repeated", len(d_exact))
log_issue(F, "customer_id", "Near-duplicate records", "Same customer_id twice with slightly different values; keep latest record_updated_at", len(d_near))
cust = cust.sample(frac=1, random_state=SEED).reset_index(drop=True)

# ---------------- bank accounts ----------------
F = "02_bank_accounts"
na = len(acc)
STATUS_VARIANTS = {"Active": ["ACTIVE", "active", "Open", "Active "], "Dormant": ["DORMANT", "Inactive", "dormant"],
                   "Closed": ["CLOSED", "closed", "Terminated"]}
m = pick(na, 0.05)
acc.loc[m, "account_status"] = [rng.choice(STATUS_VARIANTS[s]) for s in acc.loc[m, "account_status"]]
log_issue(F, "account_status", "Inconsistent categories", "ACTIVE/active/Open/Inactive/Terminated etc.", m.sum())
m = (acc.product_type == "Savings").values & pick(na, 0.02) & (acc.current_balance > 0).values
acc.loc[m, "current_balance"] = -acc.loc[m, "current_balance"].abs()
log_issue(F, "current_balance", "Invalid values", "Negative balances on savings accounts", m.sum())
m = (acc.product_type == "Credit Card").values & pick(na, 0.06)
acc.loc[m, "credit_limit"] = np.nan
log_issue(F, "credit_limit", "Missing values", "Missing limits on credit-card rows (blank is expected for non-credit products)", m.sum())
m = acc.interest_rate_pct.notna().values & pick(na, 0.04)
acc.loc[m, "interest_rate_pct"] = (acc.loc[m, "interest_rate_pct"] / 100).round(4)
log_issue(F, "interest_rate_pct", "Scale inconsistency", "Some rates stored as decimals (0.065) instead of percent (6.5)", m.sum())
m = pick(na, 0.002)
acc.loc[m, "current_balance"] = acc.loc[m, "current_balance"] * 100
log_issue(F, "current_balance", "Outliers", "Balances inflated x100 (decimal-shift error)", m.sum())
m = (acc.account_status.isin(["Active", "ACTIVE", "active", "Open", "Active "])).values & pick(na, 0.004)
acc.loc[m, "closed_date"] = acc.loc[m, "last_activity_date"]
log_issue(F, "closed_date vs account_status", "Cross-field inconsistency", "Active account with a closed_date", m.sum())
acc["open_date"], k = mixed_dates(acc["open_date"], 0.08, 0.03)
log_issue(F, "open_date", "Mixed date formats", "Stored as text in 3 formats", k)
m = pick(na, 0.003)
acc.loc[m, "open_date"] = (SNAP + pd.to_timedelta(rng.integers(30, 900, m.sum()), unit="D")).strftime("%Y-%m-%d")
log_issue(F, "open_date", "Future dates", "Account open date after the data snapshot (2026-09-30)", m.sum())
acc["closed_date"], _ = mixed_dates(acc["closed_date"], 0, 0)
acc["last_activity_date"], _ = mixed_dates(acc["last_activity_date"], 0, 0)
m = pick(na, 0.004)
acc.loc[m, "customer_id"] = [f"CUST{i:06d}" for i in rng.integers(50001, 55000, m.sum())]
log_issue(F, "customer_id", "Referential integrity", "customer_id not present in 01_customers (orphan accounts)", m.sum())
dups = acc.sample(int(na * 0.008), random_state=1)
acc = pd.concat([acc, dups], ignore_index=True).sample(frac=1, random_state=2).reset_index(drop=True)
log_issue(F, "(entire row)", "Exact duplicate rows", "Duplicated account rows", len(dups))

# ---------------- transactions ----------------
F = "03_transactions"
nt = len(tx)
CAT_VARIANTS = {"Grocery": ["grocery", "GROCERY", "Groceries", "Grocery "], "Gas": ["gas", "GAS", "Gas Station", "Fuel"],
                "Retail": ["retail", "RETAIL", "Retail "], "Travel": ["travel", "TRAVEL", "Travel & Airlines"],
                "Dining": ["dining", "Restaurants", "DINING"], "Entertainment": ["entertainment", "ENTERTAINMENT"],
                "Health & Pharmacy": ["Health", "Pharmacy", "health & pharmacy"],
                "Online Shopping": ["online shopping", "E-Commerce", "Online"],
                "Utilities & Bills": ["Utilities", "utilities & bills", "Bills"]}


def variants(values, table):
    """Vectorised random variant replacement for large columns."""
    out = np.array(values, dtype=object)
    for k_, opts in table.items():
        mk = out == k_
        if mk.any():
            out[mk] = np.array(opts, dtype=object)[rng.integers(0, len(opts), mk.sum())]
    return out


m = pick(nt, 0.04)
tx.loc[m, "merchant_category"] = variants(tx.loc[m, "merchant_category"].values, CAT_VARIANTS)
log_issue(F, "merchant_category", "Inconsistent categories", "Casing, plural and synonym variants (Groceries, Fuel, Restaurants...)", m.sum())
m = pick(nt, 0.025)
tx.loc[m, "merchant_category"] = np.nan
log_issue(F, "merchant_category", "Missing values", "Blank category; recoverable from merchant_name", m.sum())
m = pick(nt, 0.03) & tx.transaction_province.notna().values
tx.loc[m, ["transaction_province", "transaction_city"]] = np.nan
log_issue(F, "transaction_city / transaction_province", "Missing values", "Location blank; blank province is also legitimate for foreign transactions", m.sum())
m = pick(nt, 0.02) & tx.transaction_province.notna().values
tx.loc[m, "transaction_province"] = variants(tx.loc[m, "transaction_province"].values, PROV_VARIANTS)
log_issue(F, "transaction_province", "Inconsistent format", "Full names / old codes / lowercase", m.sum())
m = pick(nt, 0.004) & (tx.transaction_status == "Approved").values
tx.loc[m, "spend_amount"] = -tx.loc[m, "spend_amount"].astype(float)
log_issue(F, "spend_amount", "Invalid sign", "Negative amounts on Approved (non-refund) transactions", m.sum())
m = pick(nt, 0.002)
tx.loc[m, "spend_amount"] = (tx.loc[m, "spend_amount"].astype(float) * rng.choice([50, 100, 250], m.sum())).round(2)
log_issue(F, "spend_amount", "Extreme outliers", "Amounts inflated 50-250x (data-entry / decimal errors)", m.sum())
m = pick(nt, 0.015)
tx.loc[m, "spend_amount"] = [f"${v:,.2f}" for v in tx.loc[m, "spend_amount"].astype(float)]
log_issue(F, "spend_amount", "Wrong data type", "Some amounts stored as text with $ and commas ('$1,234.56')", m.sum())
m = pick(nt, 0.006)
tx.loc[m, "spend_amount"] = np.nan
log_issue(F, "spend_amount", "Missing values", "Blank amount", m.sum())
m = pick(nt, 0.02)
tx.loc[m, "loyalty_points_earned"] = np.nan
log_issue(F, "loyalty_points_earned", "Missing values", "Blank points (recompute = floor(spend x points_multiplier), or look up in the ledger)", m.sum())
m = pick(nt, 0.012) & tx.loyalty_points_earned.notna().values
tx.loc[m, "loyalty_points_earned"] = tx.loc[m, "loyalty_points_earned"] * rng.choice([10, 0, 3], m.sum())
log_issue(F, "loyalty_points_earned", "Calculation inconsistency", "Points do not equal floor(spend x points_multiplier) or the ledger entry", m.sum())
m = pick(nt, 0.005)
cid = tx.loc[m, "customer_id"].values.astype(str)
form = rng.integers(0, 4, m.sum())
tx.loc[m, "customer_id"] = np.select([form == 0, form == 1, form == 2], [np.char.lower(cid), np.char.add(" ", cid), np.char.add(cid, " ")],
                                     np.char.replace(cid, "CUST", "CUST-"))
log_issue(F, "customer_id", "Key formatting", "Lowercase, padded with spaces or 'CUST-' prefix - breaks joins until cleaned", m.sum())
m = pick(nt, 0.004)
tx.loc[m, "customer_id"] = np.char.add("CUST", np.char.zfill(rng.integers(50001, 55000, m.sum()).astype(str), 6))
log_issue(F, "customer_id", "Referential integrity", "customer_id not in 01_customers (orphan transactions)", m.sum())
tx["transaction_timestamp"], k = mixed_dates(tx["transaction_timestamp"], 0.06, 0.02, with_time=True)
log_issue(F, "transaction_timestamp", "Mixed date formats", "Stored as text: ISO, MM/DD/YYYY HH:MM, DD-Mon-YYYY HH:MM", k)
m = pick(nt, 0.002)
tx.loc[m, "transaction_timestamp"] = (SNAP + pd.to_timedelta(rng.integers(1, 400, m.sum()), unit="D")).strftime("%Y-%m-%d %H:%M:%S")
log_issue(F, "transaction_timestamp", "Future dates", "Timestamps after the 2026-09-30 snapshot", m.sum())
m = pick(nt, 0.001)
tx.loc[m, "transaction_timestamp"] = "1970-01-01 00:00:00"
log_issue(F, "transaction_timestamp", "Placeholder date", "Unix epoch default value", m.sum())
log_issue(F, "spend_amount", "Right skew", "Spend is log-normal with a long tail (travel/cruise); consider log transform", nt)
log_issue(F, "merchant_category", "Class imbalance", "Grocery & Gas dominate; Travel/Utilities rare", nt)
dups = tx.sample(int(nt * 0.01), random_state=3)
tx = pd.concat([tx, dups], ignore_index=True).sort_values("transaction_id", kind="stable").reset_index(drop=True)
log_issue(F, "transaction_id", "Exact duplicate rows", "Same transaction loaded twice", len(dups))

# ---------------- offers (small catalog: exact counts) ----------------
F = "04_offers"
no = N_OFFERS
m = pick_k(no, 3, offers.offer_type == "Percent Discount")
offers.loc[m, "reward_value"] = offers.loc[m, "reward_value"] / 100
log_issue(F, "reward_value", "Scale inconsistency", "Percent discounts stored as fractions (0.15 instead of 15)", m.sum())
m = pick_k(no, 2, ~m)
offers.loc[m, "reward_value"] = rng.choice([500, 100000], m.sum(), replace=False)
log_issue(F, "reward_value", "Outliers", "Implausible reward values (e.g. 500% off, 100,000 points)", m.sum())
m = pick_k(no, 3, offers.reward_value.between(1, 20000))
offers.loc[m, "reward_value"] = np.nan
log_issue(F, "reward_value", "Missing values", "Blank reward value (often recoverable from offer_name)", m.sum())
m = pick_k(no, 4)
offers.loc[m, "partner_name"] = np.nan
log_issue(F, "partner_name", "Missing values", "Blank partner; recoverable from offer_name text", m.sum())
m = pick_k(no, 7, offers.partner_name.notna())
offers.loc[m, "partner_name"] = [rng.choice([p.upper(), p.lower(), f" {p}", p.replace(" ", "")]) for p in offers.loc[m, "partner_name"]]
log_issue(F, "partner_name", "Inconsistent text", "UPPER/lower case, leading spaces, spaces removed", m.sum())
OCAT_VARIANTS = dict(CAT_VARIANTS)
OCAT_VARIANTS["Banking Products"] = ["Banking", "banking products", "Bank Products"]
m = pick_k(no, 6)
offers.loc[m, "offer_category"] = [rng.choice(OCAT_VARIANTS[c]) for c in offers.loc[m, "offer_category"]]
log_issue(F, "offer_category", "Inconsistent categories", "Same variants as transactions + Banking/Bank Products", m.sum())
m = pick_k(no, 3)
offers.loc[m, "expiration_date"] = offers.loc[m, "start_date"] - pd.to_timedelta(rng.integers(1, 60, m.sum()), unit="D")
log_issue(F, "expiration_date", "Logical inconsistency", "Expiration date before start date (sends in 05_offer_responses show the true window)", m.sum())
m = pick_k(no, 2, offers.min_spend > 0)
offers.loc[m, "min_spend"] = -offers.loc[m, "min_spend"]
log_issue(F, "min_spend", "Invalid values", "Negative minimum spend", m.sum())
m = pick_k(no, 4)
offers.loc[m, "offer_status"] = rng.choice(["Active", "Expired", "Scheduled", "active", "EXPIRED"], m.sum())
log_issue(F, "offer_status", "Stale / inconsistent", "Status disagrees with dates or is mis-cased", m.sum())
offers["start_date"], k1 = mixed_dates(offers["start_date"], 0.07, 0.03)
offers["expiration_date"], k2 = mixed_dates(offers["expiration_date"], 0.07, 0.03)
log_issue(F, "start_date / expiration_date", "Mixed date formats", "Stored as text in 3 formats", k1 + k2)
log_issue(F, "offer_category / offer_type", "Class imbalance", "Grocery & Gas offers dominate; Free Item offers are rare", no)
log_issue(F, "offer_status", "Cold-start items", "Scheduled offers (start after the snapshot) have no sends in 05_offer_responses", int((o_start > SNAP).sum()))
dup_src = offers.sample(3, random_state=4).copy()
dup_src["est_cost_per_redemption"] = (dup_src["est_cost_per_redemption"] * rng.uniform(.8, 1.3, len(dup_src))).round(2)
offers = pd.concat([offers, dup_src], ignore_index=True).sort_values("offer_id", kind="stable").reset_index(drop=True)
log_issue(F, "offer_id", "Conflicting duplicates", "Same offer_id appears twice with different est_cost_per_redemption", len(dup_src))

# ---------------- offer responses ----------------
F = "05_offer_responses"
nr = len(resp)
m = pick(nr, 0.02) & (resp.offer_viewed == 0).values
resp.loc[m, "offer_clicked"] = 1
log_issue(F, "offer_clicked vs offer_viewed", "Funnel violation", "Clicked = 1 while viewed = 0 and no click timestamp (tracking gap)", m.sum())
m = pick(nr, 0.05)
v = resp.loc[m, "offer_viewed"].values.astype(int)
resp.loc[m, "offer_viewed"] = np.where(v == 1, np.array(["Yes", "True", "Y"], dtype=object)[rng.integers(0, 3, m.sum())],
                                       np.array(["No", "False", "N"], dtype=object)[rng.integers(0, 3, m.sum())])
log_issue(F, "offer_viewed", "Inconsistent boolean encoding", "1/0 mixed with Yes/No/True/False/Y/N", m.sum())
m = pick(nr, 0.006) & (resp.offer_clicked == 0).values
resp.loc[m, "offer_redeemed"] = 1
resp.loc[m, "redemption_timestamp"] = resp.loc[m, "send_timestamp"] + pd.to_timedelta(rng.exponential(3, m.sum()), unit="D")
resp.loc[m, "revenue_generated"] = np.round(rng.lognormal(np.log(75), .5, m.sum()), 2)
log_issue(F, "offer_redeemed vs offer_clicked", "Funnel violation / ambiguity", "Redeemed without click (could be in-store auto-redemption - discuss!)", m.sum())
m = pick(nr, 0.004) & (resp.offer_redeemed == 0).values
resp.loc[m, "revenue_generated"] = np.round(rng.lognormal(np.log(65), .5, m.sum()), 2)
log_issue(F, "revenue_generated", "Logical inconsistency", "Revenue > 0 although offer not redeemed", m.sum())
red_mask = (resp.offer_redeemed == 1).values
m = red_mask & (rng.random(nr) < 0.06)
resp.loc[m, "revenue_generated"] = np.nan
log_issue(F, "revenue_generated", "Missing values", "Revenue blank for ~6% of redeemed offers", m.sum())
m = red_mask & (rng.random(nr) < 0.005)
resp.loc[m, "revenue_generated"] = -resp.loc[m, "revenue_generated"].abs()
log_issue(F, "revenue_generated", "Invalid sign", "Negative revenue on redeemed offers", m.sum())
m = red_mask & (rng.random(nr) < 0.004)
resp.loc[m, "revenue_generated"] = resp.loc[m, "revenue_generated"] * 75
log_issue(F, "revenue_generated", "Extreme outliers", "Revenue inflated ~75x", m.sum())
m = red_mask & (rng.random(nr) < 0.01)
resp.loc[m, "redemption_timestamp"] = resp.loc[m, "send_timestamp"] - pd.to_timedelta(rng.integers(1, 72, m.sum()), unit="h")
log_issue(F, "redemption_timestamp", "Temporal inconsistency", "Redeemed before the offer was sent", m.sum())
log_issue(F, "offer_redeemed", "Severe class imbalance", "Only a small share of sends are redeemed - use precision/recall, PR-AUC", int(red_mask.sum()))
for col in ["send_timestamp", "view_timestamp", "click_timestamp", "redemption_timestamp"]:
    resp[col], k = mixed_dates(resp[col], 0.04, 0.0, with_time=True)
log_issue(F, "*_timestamp", "Mixed date formats", "ISO and MM/DD/YYYY HH:MM text formats", 0)
m = pick(nr, 0.006)
resp.loc[m, "offer_id"] = np.char.add("OFR", rng.integers(200000, 210000, m.sum()).astype(str))
log_issue(F, "offer_id", "Referential integrity", "offer_id not present in 04_offers", m.sum())
m = pick(nr, 0.003)
resp.loc[m, "customer_id"] = np.char.add("CUST", np.char.zfill(rng.integers(50001, 55000, m.sum()).astype(str), 6))
log_issue(F, "customer_id", "Referential integrity", "customer_id not present in 01_customers", m.sum())
log_issue(F, "offer_id / customer_id", "Business-rule violation", "Some members received offers above their loyalty tier (eligible_tier)", keep_violation.sum())
m = pick(nr, 0.03)
resp.loc[m, "device_type"] = np.nan
log_issue(F, "device_type", "Missing values", "Blank device", m.sum())
dups = resp.sample(int(nr * 0.008), random_state=5)
resp = pd.concat([resp, dups], ignore_index=True).sort_values("response_id", kind="stable").reset_index(drop=True)
log_issue(F, "response_id", "Exact duplicate rows", "Same response row loaded twice", len(dups))

# ---------------- points ledger ----------------
F = "06_points_ledger"
nl = len(ledger)
m = pick(nl, 0.01)
ledger.loc[m, "balance_after"] = np.nan
log_issue(F, "balance_after", "Missing values", "Blank running balance; recompute with a cumulative sum of points per customer", m.sum())
m = (ledger.event_type == "Redeem").values & pick(nl, 0.02)
ledger.loc[m, "points"] = ledger.loc[m, "points"].abs()
log_issue(F, "points", "Invalid sign", "Redemptions recorded as positive points (balance_after is still correct)", m.sum())
m = pick(nl, 0.03)
ledger.loc[m, "event_type"] = variants(ledger.loc[m, "event_type"].values,
                                       {"Earn": ["EARN", "earn", "Earned"], "Redeem": ["REDEEM", "Redemption", "redeem"],
                                        "Bonus": ["BONUS", "bonus"], "Expire": ["Expired", "EXPIRE"]})
log_issue(F, "event_type", "Inconsistent categories", "Case / tense variants (EARN, Earned, Redemption...)", m.sum())
m = (ledger.event_type == "Earn").values & pick(nl, 0.003)
ledger.loc[m, "source_id"] = np.char.add("TXN", rng.integers(30000000, 39999999, m.sum()).astype(str))
log_issue(F, "source_id", "Referential integrity", "Earn entries pointing to transaction_ids that do not exist", m.sum())
ledger["posted_timestamp"], k = mixed_dates(ledger["posted_timestamp"], 0.05, 0.01, with_time=True)
log_issue(F, "posted_timestamp", "Mixed date formats", "Stored as text: ISO, MM/DD/YYYY HH:MM, DD-Mon-YYYY HH:MM", k)
ledger["activity_date"], _ = mixed_dates(ledger["activity_date"], 0, 0)
log_issue(F, "posted_timestamp vs activity_date", "Posting lag (by design)", "Purchases post 1-3 days after the activity; the last days' purchases are still pending (not in the ledger)", 0)
dups = ledger.sample(int(nl * 0.005), random_state=6)
ledger = pd.concat([ledger, dups], ignore_index=True).sort_values("ledger_entry_id", kind="stable").reset_index(drop=True)
log_issue(F, "ledger_entry_id", "Exact duplicate rows", "Entries loaded twice - double counts points unless removed", len(dups))

# ---------------- survey ----------------
F = "07_customer_survey"
ns = len(survey)
for col, frac in [("reported_household_size", .04), ("reported_income_band", .05), ("reported_home_ownership", .03),
                  ("interested_categories", .06), ("satisfaction_score", .05), ("likelihood_to_recommend", .07)]:
    m = pick(ns, frac)
    survey.loc[m, col] = np.nan
log_issue(F, "reported_* / satisfaction / interests", "Missing values (skipped questions)", "Each question skipped by 3-7% of respondents", 0)
log_issue(F, "reported_household_size", "Mixed data types", "Numbers 1-4 mixed with the text bucket '5+'", int((survey.reported_household_size == "5+").sum()))
m = pick(ns, 0.004) & survey.reported_household_size.notna().values
survey.loc[m, "reported_household_size"] = rng.choice(["two", "three", "four", "0"], m.sum())
log_issue(F, "reported_household_size", "Invalid values", "Words or 0 instead of a household size", m.sum())
m = pick(ns, 0.08) & survey.interested_categories.notna().values
sep = rng.choice([", ", " | ", ";", "/"], m.sum())
survey.loc[m, "interested_categories"] = [s.replace("; ", p) for s, p in zip(survey.loc[m, "interested_categories"], sep)]
log_issue(F, "interested_categories", "Inconsistent delimiters", "Multi-select list separated by '; ', ', ', ' | ', ';' or '/'", m.sum())
m = pick(ns, 0.003)
survey.loc[m, "satisfaction_score"] = rng.choice([11, 12, -1, 99], m.sum())
log_issue(F, "satisfaction_score", "Out of range", "Valid range is 0-10", m.sum())
log_issue(F, "reported_* vs 01_customers", "Self-report disagreement (by design)", "~10% household size off by 1; ~10-25% income band one step low (more for high earners); ~4% home ownership differs", ns)
survey["survey_date"], k = mixed_dates(survey["survey_date"], 0.06, 0.03)
log_issue(F, "survey_date", "Mixed date formats", "Stored as text in 3 formats", k)
m = pick(ns, 0.003)
survey.loc[m, "customer_id"] = np.char.add("CUST", np.char.zfill(rng.integers(50001, 55000, m.sum()).astype(str), 6))
log_issue(F, "customer_id", "Referential integrity", "customer_id not present in 01_customers", m.sum())
dups = survey.sample(int(ns * 0.01), random_state=7).copy()
dups["survey_response_id"] = ids("SRV", 900001, len(dups), 6)
survey = pd.concat([survey, dups], ignore_index=True)
log_issue(F, "customer_id + survey_wave", "Double submissions", "Same member answered the same wave twice (different survey_response_id)", len(dups))


# ============================================================================
# WRITE FILES
# ============================================================================
print("Writing files ...")
TABLES = [("01_customers", cust), ("02_bank_accounts", acc), ("03_transactions", tx), ("04_offers", offers),
          ("05_offer_responses", resp), ("06_points_ledger", ledger), ("07_customer_survey", survey)]
for name, df in TABLES:
    print(f"  writing {name}.csv ({len(df):,} rows)")
    df.to_csv(os.path.join(OUT, f"{name}.csv"), index=False, encoding="utf-8-sig")


def style_sheet(ws, df):
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    ws.freeze_panes = "A2"
    for j, col in enumerate(df.columns, 1):
        c = ws.cell(row=1, column=j)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E78")
        width = max([len(str(col))] + [len(s) for s in df[col].dropna().astype(str).head(200)]) + 2
        ws.column_dimensions[get_column_letter(j)].width = min(max(width, 10), 45)
    ws.auto_filter.ref = ws.dimensions


print("  writing 00_Preview_First_1000_Rows.xlsx")
with pd.ExcelWriter(os.path.join(OUT, "00_Preview_First_1000_Rows.xlsx"), engine="openpyxl") as xw:
    for name, df in TABLES:
        sheet = name[3:]
        df.head(1000).to_excel(xw, sheet_name=sheet, index=False)
        style_sheet(xw.sheets[sheet], df.head(1000))

key = pd.DataFrame({"customer_id": cust_ids, "true_persona_id": persona, "true_persona": np.array(PERSONAS)[persona]})
issues = pd.DataFrame(ISSUES, columns=["file", "column", "issue_type", "description", "approx_rows_affected"])
persona_desc = pd.DataFrame({
    "persona_id": range(6), "persona": PERSONAS, "share_of_members": P_SHARE,
    "designed_behaviour": [
        "Ages ~34, middle income, many renters. Frequent small Gas + Grocery purchases on weekdays at 7-9am / 4-7pm; Cash Back card; favours partner gas stations.",
        "Ages ~45, income ~$175k, credit 760+. Travel & Dining heavy, large tickets, out-of-province/international spend, Premium/Travel cards, investments; mostly Ontario & BC.",
        "Ages ~41, household 3-6, homeowners with a mortgage. Grocery-dominant weekend shopping, RESP/auto loan, highest offer redemption rate.",
        "Ages ~27, lower income, students, renters / living with family. Retail + Online Shopping at night via mobile app/wallet; very high app logins & offer clicks.",
        "Ages ~61, often retired, many own outright. Most banking products (savings, RRSP/RRIF, investments), Utilities/Health spend, low partner spend, low app usage.",
        "Any age, low income/credit. Very few transactions, rare logins, low email opens, tiny redemption, points expiring, highest churn.",
    ]})
with pd.ExcelWriter(os.path.join(OUT, "answer_key", "Instructor_Answer_Key.xlsx"), engine="openpyxl") as xw:
    persona_desc.to_excel(xw, sheet_name="persona_definitions", index=False)
    key.to_excel(xw, sheet_name="customer_true_persona", index=False)
    issues.to_excel(xw, sheet_name="injected_data_issues", index=False)

summary = {name[3:]: len(df) for name, df in TABLES}
json.dump(summary, open(os.path.join(OUT, "answer_key", "_row_counts.json"), "w"))
print("Row counts:", summary)
print("Done.")
