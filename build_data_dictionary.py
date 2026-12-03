# -*- coding: utf-8 -*-
"""Builds 00_Data_Dictionary_and_Glossary.xlsx for the SummitRewards mock dataset (version 2)."""
import json
import os
import sys

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
counts = json.load(open(os.path.join(OUT, "answer_key", "_row_counts.json")))

about = [
    ("Dataset name", "SummitRewards Multi-Partner Loyalty Program - Mock Dataset (version 2, Canada)"),
    ("IMPORTANT - MOCK DATA", "Every record in this dataset is SYNTHETIC. It was generated from scratch with a seeded Python "
     "simulation (generate_loyalty_dataset.py, seed = 2026). No real customer, bank, merchant or partner data was used. "
     "'Summit Ridge Bank' (a fictional Canadian bank), the 'SummitRewards' program and every merchant/partner name "
     "(FreshCart Grocers, FuelMax, SkyWay Airlines, etc.) are fictional. Any resemblance to real people or companies is coincidental."),
    ("Purpose", "Course project: 'Personalization at Scale: AI-Driven Customer Engagement for a Multi-Partner Banking Loyalty "
     "Program'. Supports sampling, EDA, data preprocessing, time-window feature engineering, customer segmentation "
     "(clustering), persona development, supervised learning (churn / redemption propensity), recommender systems and "
     "reinforcement learning for offer optimization."),
    ("Business story", "Summit Ridge Bank runs the SummitRewards loyalty program across Canada. Members earn points when they bank "
     "with Summit Ridge (credit card, chequing, mortgage, loans, RRSP/TFSA investments) and when they spend at partner merchants in "
     "Grocery, Gas, Retail, Travel, Dining, Entertainment, Health & Pharmacy and Online Shopping. Points are redeemed for statement "
     "credits, travel, gift cards and more, and expire after 12 months of inactivity. The bank sends partner and banking offers "
     "through Email, Push, In-App, SMS and Web banners and tracks views, clicks and redemptions. Members are surveyed twice a year."),
    ("Currency", "All amounts are in Canadian dollars (CAD). Foreign transactions are recorded in their CAD equivalent."),
    ("Snapshot date", "2026-09-30 (all 'as of' values such as balances, tiers, status and offer status use this date)"),
    ("Transaction window", "2024-10-01 to 2026-09-30 (24 months) - supports trailing-window features (7, 30, 90, 180, 365 days) "
     "and a time-based train / test split"),
    ("Offer window", "150 offers launch on a staggered schedule between 2025-06-01 and 2026-10-31 and run 30-365 days (about 30-40 "
     "are live on any day). Offer sends cover 2025-10-01 to 2026-09-30."),
    ("Population", "50,000 unique loyalty members across Canada's 10 provinces and 3 territories (6 regions)"),
    ("Offer exposure", "About 1 million offer sends: about 20 per member on average and several thousand per offer. A member normally "
     "receives each offer at most once, giving a dense customer x offer interaction matrix for recommenders and contextual bandits."),
    ("Files", "CSV (UTF-8): 01_customers, 02_bank_accounts, 03_transactions, 04_offers, 05_offer_responses, 06_points_ledger, "
     "07_customer_survey. Every file has more than 16,000 rows except 04_offers, a 150-offer catalog (lookup table) by design. "
     "00_Preview_First_1000_Rows.xlsx shows the first 1,000 rows of each table for browsing in Excel."),
    ("Row counts", ", ".join(f"{k}: {v:,}" for k, v in counts.items())),
    ("Privacy by design", "No names, contact details, addresses, gender or marital status are included. Age is kept for analysis; "
     "consider using age bands and checking models for age-related bias."),
    ("Data quality - read me", "The files are intentionally RAW. They contain realistic data-quality problems to find and fix: missing "
     "values (random, MAR and MNAR), duplicate and near-duplicate records, inconsistent labels, boolean encodings and province codes, "
     "accent variants, mixed date formats stored as text, unit/scale errors, impossible values and outliers, skew, class imbalance, "
     "cross-field and cross-file inconsistencies, orphan keys, funnel/temporal violations, ledger sign errors and survey answers that "
     "disagree with the profile. Do not assume any column is clean."),
    ("Hidden structure", "Member behaviour was simulated from a small number of latent customer types, so well-engineered features "
     "should produce interpretable clusters. The true types are NOT included in the student files."),
    ("Instructor answer key", "answer_key/Instructor_Answer_Key.xlsx holds the hidden persona of each customer (for validating clusters, "
     "e.g. Adjusted Rand Index) and a catalog of every injected data-quality issue. Keep it separate from student-facing files."),
    ("Reproducibility", "Run: python generate_loyalty_dataset.py  then  python build_data_dictionary.py  (requires pandas, numpy, "
     "openpyxl). Same seed => identical files."),
    ("Reading the data in Python", "pd.read_csv(path, low_memory=False). Dates are stored as text on purpose - parse with "
     "pd.to_datetime(col, format='mixed', errors='coerce'). pandas reads 'N/A' and 'None' as missing by default."),
]

changes = [
    ("Add more customers so you can apply different sampling approaches", "Members increased from 16,000 to 50,000."),
    ("Add more transactions", "Transactions now cover 24 months (was 12) at a higher frequency: about 1.4 million rows (was 122k)."),
    ("Do not use gender or marital status (PII, bias, privacy)", "Both columns removed. No names or contact details exist in the data."),
    ("Monthly income is redundant", "monthly_income removed. Other derivable columns were also removed (loyalty_tenure_years, "
     "num_banking_products, days_since_last_redemption, bank_segment_legacy, country) - students engineer them instead."),
    ("Add balance, province, customer tier and account status", "Customers now have total_deposit_balance, total_loan_balance, province "
     "(Canada), customer_tier (bank relationship tier from balances) and account_status (Active / Dormant / Closed). Accounts gained closed_date."),
    ("What is the time column? Create features at 7 days, 1, 3, 6 and 12 months", "Each table's time column is listed on the 'Files & "
     "Relationships' sheet. New 06_points_ledger has a timestamped entry for every earn, bonus, redemption and expiry with the running "
     "balance, so points balance / earned / redeemed over any trailing window can be computed. Churners visibly slow down in the last 6 months."),
    ("Add household size and income as a survey to validate with the profile table", "New 07_customer_survey (two waves) with "
     "self-reported household size, income band and home ownership that mostly - but not always - agree with 01_customers."),
    ("Add shopping categories a customer is mostly interested in", "Survey column interested_categories (up to 3 stated interests), which "
     "can be compared with the categories members actually spend in (stated vs revealed preference)."),
    ("Do they have a house or not?", "home_ownership added to the profile (Own - With Mortgage, Own - Outright, Rent, Living with Family) and "
     "to the survey; it is consistent with has_mortgage."),
]

files = [
    ("01_customers.csv", "One row per loyalty member - the profile table (plus injected duplicates)", "customer_id", "-",
     "loyalty_join_date, last_app_login_date, record_updated_at", "Demographics, income, home ownership, credit, province, tiers, status, products, balances, points totals, engagement, churn label"),
    ("02_bank_accounts.csv", "One row per banking product / account", "account_id", "customer_id -> 01_customers",
     "open_date, closed_date, last_activity_date", "Banking relationships: product, balance, limit, rate, status"),
    ("03_transactions.csv", "One row per loyalty-eligible purchase / payment (24 months)", "transaction_id",
     "customer_id -> 01_customers; merchant_name ~ 04_offers.partner_name", "transaction_timestamp",
     "Spend patterns and merchant preferences: what, where, when, how much, points"),
    ("04_offers.csv", "One row per offer in the catalog (150 offers; small by design)", "offer_id",
     "partner_name ~ 03_transactions.merchant_name", "start_date, expiration_date", "Offer category, partner, reward, dates, eligibility"),
    ("05_offer_responses.csv", "One row per offer sent to a member and its outcome", "response_id",
     "customer_id -> 01_customers; offer_id -> 04_offers", "send_timestamp (also view_, click_, redemption_timestamp)",
     "Offer funnel: viewed -> clicked -> redeemed, revenue; training data for recommenders / RL"),
    ("06_points_ledger.csv", "One row per points event (earn, bonus, redeem, expire, adjustment)", "ledger_entry_id",
     "customer_id -> 01_customers; source_id -> 03_transactions.transaction_id or 05_offer_responses.response_id",
     "posted_timestamp (activity_date = when the purchase happened)", "Points balance and activity over time; trailing-window features"),
    ("07_customer_survey.csv", "One row per completed survey (two waves; not every member responds)", "survey_response_id",
     "customer_id -> 01_customers", "survey_date", "Self-reported household size, income, home ownership, interests, satisfaction - validate against the profile"),
]

D = []


def add(file, col, dtype, desc, values=""):
    D.append((file, col, dtype, desc, values))


f = "01_customers"
add(f, "customer_id", "Text (key)", "Unique loyalty member identifier.", "CUST000001 - CUST050000")
add(f, "age", "Integer", "Member age in years at snapshot.", "18-88 (valid)")
add(f, "household_size", "Integer", "Number of people in the household according to the bank profile.", "1-8")
add(f, "num_dependents", "Integer", "Dependents (children/others) in household.", "0+")
add(f, "employment_status", "Category", "Employment status.", "Employed Full-Time, Employed Part-Time, Self-Employed, Retired, Student, Unemployed")
add(f, "annual_income", "Number (CAD)", "Gross annual income recorded on the bank profile.", "Right-skewed, ~$15k-$700k")
add(f, "home_ownership", "Category", "Whether the member owns their home.", "Own - With Mortgage, Own - Outright, Rent, Living with Family")
add(f, "credit_score", "Integer", "Credit score at snapshot (Canadian bureau scale).", "300-900 (valid)")
add(f, "region", "Category", "Canadian region of the home province.", "Atlantic, Quebec, Ontario, Prairies, British Columbia, Territories")
add(f, "province", "Category", "Home province or territory (2-letter code).", "ON, QC, BC, AB, MB, SK, NS, NB, NL, PE, YT, NT, NU")
add(f, "city", "Text", "Home city.", "e.g. Toronto, Montréal, Vancouver, Calgary")
add(f, "urbanicity", "Category", "Type of area the member lives in.", "Urban, Suburban, Rural")
add(f, "loyalty_join_date", "Date (stored as text)", "Date the member enrolled in SummitRewards. Tenure = snapshot - join date.", "")
add(f, "loyalty_tier", "Ordinal category", "Loyalty program status tier, based on points-earning activity.", "Bronze < Silver < Gold < Platinum")
add(f, "customer_tier", "Ordinal category", "Bank relationship tier based on total_deposit_balance.", "Standard (<$25k), Preferred ($25k-$100k), Premier ($100k-$500k), Private Banking ($500k+)")
add(f, "account_status", "Category", "Customer-level status at snapshot. Dormant = no approved transaction in the last 90 days.", "Active, Dormant, Closed")
add(f, "has_chequing", "Boolean (Y/N)", "Holds a chequing account.", "Y / N")
add(f, "has_savings", "Boolean (Y/N)", "Holds a savings account (incl. TFSA savings).", "Y / N")
add(f, "has_credit_card", "Boolean (Y/N)", "Holds a SummitRewards credit card.", "Y / N")
add(f, "credit_card_tier", "Category", "Highest credit card product held.", "Basic, Cash Back, Travel Rewards, Premium Elite, No Card")
add(f, "has_mortgage", "Boolean (Y/N)", "Has a mortgage with Summit Ridge Bank (some owners mortgage elsewhere).", "Y / N")
add(f, "has_auto_loan", "Boolean (Y/N)", "Has an auto loan.", "Y / N")
add(f, "has_line_of_credit", "Boolean (Y/N)", "Has a personal, student or home-equity line of credit.", "Y / N")
add(f, "has_investment_account", "Boolean (Y/N)", "Holds an RRSP, RRIF, TFSA, RESP, brokerage or managed account.", "Y / N")
add(f, "total_deposit_balance", "Number (CAD)", "Sum of balances in open chequing, savings and investment accounts.", "Right-skewed")
add(f, "total_loan_balance", "Number (CAD)", "Sum of amounts owed on open credit cards, mortgages, auto loans and lines of credit.", "Right-skewed")
add(f, "points_balance", "Integer (points)", "Points available at snapshot (= last balance_after in the ledger).", ">= 0 (valid)")
add(f, "lifetime_points_earned", "Integer (points)", "All points earned since enrollment, net of refund reversals and adjustments.", "")
add(f, "lifetime_points_redeemed", "Integer (points)", "All points redeemed since enrollment.", "")
add(f, "lifetime_points_expired", "Integer (points)", "Points lost to inactivity expiry. Identity: balance = earned - redeemed - expired.", "")
add(f, "num_redemptions_lifetime", "Integer", "Number of separate redemption events since enrollment.", "")
add(f, "app_logins_last_90d", "Integer", "Mobile/online banking app logins in the last 90 days.", "Right-skewed")
add(f, "last_app_login_date", "Date (stored as text)", "Most recent app login; blank if no recent login.", "")
add(f, "email_open_rate", "Rate (0-1)", "Share of marketing emails opened in the last 12 months.", "0-1")
add(f, "email_opt_in", "Boolean (Y/N)", "Consented to marketing email (CASL consent).", "Y / N")
add(f, "push_opt_in", "Boolean (Y/N)", "Consented to app push notifications.", "Y / N")
add(f, "sms_opt_in", "Boolean (Y/N)", "Consented to SMS marketing.", "Y / N")
add(f, "preferred_channel", "Category", "Member's preferred contact channel.", "Mobile App, Email, SMS, Web, Branch")
add(f, "churned_next_6m", "Binary target", "1 = member closed accounts / went inactive within 6 months after snapshot; blank for members already Closed. Label for supervised learning - do NOT use as a clustering input.", "0 / 1 / blank (imbalanced)")
add(f, "data_source_system", "Category", "Source system the record was loaded from.", "CORE_BANKING_V2, LEGACY_V1")
add(f, "record_updated_at", "Datetime (text)", "When this record was last updated; use to resolve duplicate customer_ids.", "")

f = "02_bank_accounts"
add(f, "account_id", "Text (key)", "Unique account identifier.", "ACC + 7 digits")
add(f, "customer_id", "Text (foreign key)", "Owner of the account -> 01_customers.customer_id.", "")
add(f, "product_category", "Category", "Business line of the product.", "Deposit, Credit, Lending, Wealth")
add(f, "product_type", "Category", "Product type.", "Chequing, Savings, Credit Card, Mortgage, Auto Loan, Line of Credit, Investment")
add(f, "product_name", "Category", "Marketed product name.", "e.g. Premier Chequing, TFSA Savings, 5-Yr Fixed Mortgage, RRSP, RESP, Home Equity Line of Credit")
add(f, "open_date", "Date (text)", "Date the account was opened (can pre-date loyalty enrollment).", "")
add(f, "account_status", "Category", "Current status of the account.", "Active, Dormant, Closed")
add(f, "current_balance", "Number (CAD)", "Balance at snapshot. Deposits/investments = money held; cards/loans = amount owed. Closed = 0.", "")
add(f, "credit_limit", "Number (CAD)", "Credit limit for credit cards and lines of credit (blank for other products).", "")
add(f, "interest_rate_pct", "Number (%)", "APR (cards/loans) or interest rate (deposits) in percent; blank for investments.", "e.g. 4.89 = 4.89%")
add(f, "autopay_enrolled", "Boolean (Y/N)", "Pre-authorized payments / transfers set up.", "Y / N")
add(f, "relationship_manager", "Category", "Whether a personal banker is assigned.", "Assigned, Not Assigned")
add(f, "closed_date", "Date (text)", "Date the account was closed; blank if not closed.", "")
add(f, "last_activity_date", "Date (text)", "Most recent customer-initiated activity on the account.", "")
add(f, "avg_monthly_deposits", "Number (CAD)", "Average monthly deposits into an open chequing account (salary proxy); blank otherwise.", "")

f = "03_transactions"
add(f, "transaction_id", "Text (key)", "Unique transaction identifier (chronological).", "TXN + 8 digits")
add(f, "customer_id", "Text (foreign key)", "Member who made the purchase -> 01_customers.", "")
add(f, "transaction_timestamp", "Datetime (text) - TIME COLUMN", "Date and time of the transaction.", "2024-10-01 to 2026-09-30")
add(f, "merchant_name", "Category", "Merchant where the purchase occurred.", "37 fictional merchants (14 are partners)")
add(f, "merchant_category", "Category", "Merchant category / business line.", "Grocery, Gas, Retail, Travel, Dining, Entertainment, Health & Pharmacy, Online Shopping, Utilities & Bills")
add(f, "is_partner_merchant", "Boolean (Y/N)", "Merchant is a SummitRewards partner (bonus points; offers available).", "Y / N")
add(f, "item_purchased", "Category", "Main item / service bought.", "e.g. Regular Gasoline, Weekly Grocery Basket, Hotel Stay")
add(f, "quantity", "Number", "Units bought: litres for fuel, item count for grocery baskets, tickets for events, else 1-4.", "")
add(f, "spend_amount", "Number (CAD)", "Transaction amount (negative for refunds).", "Right-skewed")
add(f, "transaction_status", "Category", "Outcome of the transaction.", "Approved, Declined, Refunded")
add(f, "payment_method", "Category", "How the member paid.", "Credit Card, Debit Card, Mobile Wallet, Bank Transfer")
add(f, "channel", "Category", "Where the purchase was made.", "In-Store, Online, Mobile App")
add(f, "transaction_city", "Text", "City where the transaction took place.", "")
add(f, "transaction_province", "Category", "Province of the transaction; blank for foreign transactions.", "2-letter province code")
add(f, "transaction_country", "Category", "Country of the transaction (ISO-3).", "CAN, USA, MEX, CUB, DOM, GBR, FRA, ITA, JPN")
add(f, "points_multiplier", "Number", "Points per $1: debit 0.5x, credit 1x, bank transfer 0.25x; +1x at partners; card-tier category bonuses.", "0.25 - 4")
add(f, "loyalty_points_earned", "Integer (points)", "floor(spend_amount x points_multiplier); 0 if declined; negative for refunds.", "")

f = "04_offers"
add(f, "offer_id", "Text (key)", "Unique offer identifier.", "OFR + 6 digits")
add(f, "offer_name", "Text", "Customer-facing offer headline.", "e.g. '15% off at FreshCart Grocers'")
add(f, "partner_name", "Category", "Partner merchant (or Summit Ridge Bank for banking offers).", "")
add(f, "offer_category", "Category", "Business line of the offer.", "8 merchant categories (no Utilities) + Banking Products")
add(f, "offer_type", "Category", "Mechanic of the reward.", "Percent Discount, Cashback, Points Multiplier, Bonus Points, Fixed Discount, Free Item")
add(f, "reward_value", "Number", "Size of the reward, interpreted with reward_unit.", "e.g. 15 (%), 10 (CAD), 3 (x), 1000 (points)")
add(f, "reward_unit", "Category", "Unit of reward_value.", "%, CAD, x, points, item")
add(f, "min_spend", "Number (CAD)", "Minimum purchase required to qualify (0 = none).", ">= 0 (valid)")
add(f, "start_date", "Date (text) - TIME COLUMN", "First day the offer can be redeemed.", "")
add(f, "expiration_date", "Date (text)", "Last day the offer can be redeemed (must be after start_date).", "")
add(f, "offer_duration_days", "Integer", "Planned length of the offer in days.", "30, 45, 60, 90, 120, 180, 365")
add(f, "eligible_tier", "Ordinal category", "Minimum loyalty tier allowed to receive the offer.", "All Members, Silver & above, Gold & above, Platinum only")
add(f, "target_audience", "Category", "Intended audience of the campaign.", "All, New Members (<1 yr), Lapsed (no activity 90d), High Spenders, Card Holders")
add(f, "funding_source", "Category", "Who pays for the reward.", "Partner-Funded, Co-Funded, Bank-Funded")
add(f, "est_cost_per_redemption", "Number (CAD)", "Estimated cost of one redemption (points valued at $0.01).", "")
add(f, "max_redemptions_per_customer", "Integer", "Maximum times one member can redeem the offer.", "1-5")
add(f, "is_stackable", "Boolean (Y/N)", "Can be combined with other offers.", "Y / N")
add(f, "offer_status", "Category", "Status relative to the snapshot date.", "Active, Expired, Scheduled")

f = "05_offer_responses"
add(f, "response_id", "Text (key)", "Unique identifier of one offer sent to one member.", "RSP + 7 digits")
add(f, "customer_id", "Text (foreign key)", "Member who received the offer -> 01_customers.", "")
add(f, "offer_id", "Text (foreign key)", "Offer that was sent -> 04_offers.", "")
add(f, "campaign_id", "Text", "Campaign batch (month of send + channel).", "CMP + digits")
add(f, "targeting_method", "Category", "'Random Test' (randomized control) or 'Rule-Based' (matched to top spend category). For lift and off-policy RL evaluation.", "Random Test, Rule-Based")
add(f, "delivery_channel", "Category", "Channel the offer was delivered through.", "Email, Push Notification, In-App, SMS, Web Banner")
add(f, "device_type", "Category", "Device the member used.", "iOS, Android, Desktop, Unknown")
add(f, "send_timestamp", "Datetime (text) - TIME COLUMN", "When the offer was sent.", "2025-10-01 to 2026-09-30")
add(f, "offer_viewed", "Binary", "1 = member opened / viewed the offer.", "1 / 0")
add(f, "view_timestamp", "Datetime (text)", "When the offer was viewed; blank if not viewed.", "")
add(f, "offer_clicked", "Binary", "1 = member clicked / activated the offer.", "1 / 0")
add(f, "click_timestamp", "Datetime (text)", "When the offer was clicked; blank if not clicked.", "")
add(f, "offer_redeemed", "Binary target", "1 = member completed a qualifying purchase and redeemed the offer.", "1 / 0 (highly imbalanced)")
add(f, "redemption_timestamp", "Datetime (text)", "When the offer was redeemed; between send time and expiration.", "")
add(f, "revenue_generated", "Number (CAD)", "Qualifying purchase revenue attributed to the redemption; 0 if not redeemed.", "")
add(f, "points_awarded", "Integer (points)", "Points awarded by the offer on redemption (posted to the ledger as an Offer Bonus).", "")
add(f, "unsubscribed", "Binary", "1 = member unsubscribed from the channel after this message.", "1 / 0")

f = "06_points_ledger"
add(f, "ledger_entry_id", "Text (key)", "Unique points-ledger entry (chronological).", "LED + 8 digits")
add(f, "customer_id", "Text (foreign key)", "Member whose points changed -> 01_customers.", "")
add(f, "posted_timestamp", "Datetime (text) - TIME COLUMN", "When the points were posted to the member's balance. Use it for balance-as-of-date and trailing-window features.", "2024-10-01 to 2026-09-30")
add(f, "activity_date", "Date (text)", "When the underlying activity happened (purchase date, redemption date). Purchases post 1-3 days later.", "")
add(f, "event_type", "Category", "Kind of points event.", "Opening Balance, Earn, Reversal, Bonus, Redeem, Expire, Adjustment")
add(f, "event_detail", "Category", "Sub-type of the event.", "Purchase, Refund Reversal, Welcome Bonus, Offer Bonus, Relationship Bonus, Statement Credit, Travel, Gift Card, Merchandise, Charity Donation, Partner Transfer, Inactivity Expiry, Goodwill Credit, Correction, Balance carried forward")
add(f, "points", "Integer (points)", "Signed change in points: positive = earned, negative = redeemed / expired / reversed.", "")
add(f, "balance_after", "Integer (points)", "Running points balance after this entry (cumulative sum of points per member).", ">= 0")
add(f, "source_id", "Text", "transaction_id for purchase earnings/reversals, response_id for offer bonuses; blank otherwise.", "TXN... / RSP...")
add(f, "redemption_channel", "Category", "Where a redemption was made (Redeem rows only).", "Mobile App, Web, Phone, Branch")

f = "07_customer_survey"
add(f, "survey_response_id", "Text (key)", "Unique survey submission.", "SRV + 6 digits")
add(f, "customer_id", "Text (foreign key)", "Member who answered -> 01_customers.", "")
add(f, "survey_wave", "Category", "Survey wave.", "2025-Q4 (November 2025), 2026-Q2 (May 2026)")
add(f, "survey_date", "Date (text) - TIME COLUMN", "Date the survey was completed.", "")
add(f, "survey_channel", "Category", "How the survey was completed.", "Email, Mobile App, Web, Phone")
add(f, "reported_household_size", "Text", "Self-reported household size - compare with 01_customers.household_size.", "1, 2, 3, 4, 5+")
add(f, "reported_income_band", "Ordinal category", "Self-reported income range - compare with 01_customers.annual_income.", "Under $40k, $40k-$60k, $60k-$80k, $80k-$100k, $100k-$150k, $150k-$250k, $250k+, Prefer not to say")
add(f, "reported_home_ownership", "Category", "Self-reported home ownership - compare with home_ownership / has_mortgage.", "Own - With Mortgage, Own - Outright, Rent, Living with Family")
add(f, "interested_categories", "Multi-select text", "Up to 3 shopping categories the member says they are most interested in (separated by '; ').", "Groceries, Gas & Fuel, Fashion & Retail, Travel, Restaurants & Dining, Entertainment & Events, Health & Wellness, Online Shopping, Banking & Investing")
add(f, "preferred_reward_type", "Category", "Reward the member values most.", "Cashback / Statement Credit, Travel Rewards, Gift Cards, Merchandise, Partner Discounts")
add(f, "satisfaction_score", "Integer", "Satisfaction with the program (0-10).", "0-10")
add(f, "likelihood_to_recommend", "Integer", "Likelihood to recommend SummitRewards (0-10, NPS question).", "0-10")

glossary = [
    ("Loyalty program", "A rewards scheme where members earn points for transactions and redeem them for rewards. Here: SummitRewards."),
    ("Partner / partner merchant", "A third-party business that has a commercial agreement with the bank: members earn bonus points there and the partner funds offers."),
    ("Points ledger", "The transaction log of a points account: every earn, bonus, redemption, expiry and adjustment with its timestamp and the running balance."),
    ("Posting lag", "Delay between when an activity happens (activity_date) and when its points are posted (posted_timestamp); recent purchases may still be pending."),
    ("Points balance as of date", "Balance at any point in time = balance_after of the member's last ledger entry posted on or before that date."),
    ("Trailing-window (cadence) features", "Aggregates over a look-back window ending at a reference date, e.g. points earned in the last 7, 30, 90, 180 and 365 days, or spend in the last 3 months."),
    ("Point-in-time correctness", "Only use data that existed before the reference/prediction date when building features, to avoid leakage."),
    ("Points expiry", "SummitRewards points expire after 12 months with no earning or redemption activity."),
    ("Loyalty tier vs customer tier", "Loyalty tier (Bronze-Platinum) reflects points activity; customer tier (Standard-Private Banking) reflects money held at the bank."),
    ("Account status", "Active = transacted in the last 90 days; Dormant = no approved transaction in 90 days; Closed = relationship ended."),
    ("RRSP / RRIF / TFSA / RESP", "Canadian registered accounts: Registered Retirement Savings Plan, Registered Retirement Income Fund, Tax-Free Savings Account, Registered Education Savings Plan."),
    ("HELOC", "Home Equity Line of Credit - a line of credit secured by a home."),
    ("Profile vs survey data", "Profile = what the bank recorded; survey = what members say about themselves. Differences reveal data-quality and self-report bias."),
    ("Stated vs revealed preference", "What members say they like (interested_categories) versus what they actually buy (transactions)."),
    ("Redemption", "Using points or an offer to get a reward. Redemption rate = redeemed / sent."),
    ("Offer funnel", "Sent -> Viewed -> Clicked/Activated -> Redeemed."),
    ("View rate / CTR / Conversion", "View rate = viewed / sent; CTR = clicked / viewed; conversion = redeemed / sent (or / clicked)."),
    ("Offer ROI", "(Revenue generated - cost of rewards) / cost of rewards."),
    ("Random Test vs Rule-Based", "Random Test sends act as a control group; comparing them with Rule-Based sends measures targeting lift."),
    ("Churn", "A member who closes accounts or becomes inactive; churned_next_6m is the label."),
    ("RFM", "Recency, Frequency, Monetary value - classic behavioural features."),
    ("Share of wallet / spend mix", "Fraction of a member's spend in each category - input for merchant-preference clustering."),
    ("Banking relationship depth", "How many and which bank products a member holds, plus balances."),
    ("Sampling approaches", "Simple random, stratified (e.g. by province, tier or churn label), cluster (e.g. by city), systematic, and over/under-sampling for imbalanced targets."),
    ("Customer segment / cluster", "A group of members with similar behaviour discovered by an algorithm (e.g. K-Means)."),
    ("Persona", "A human-readable profile describing a segment."),
    ("PII", "Personally identifiable information. Names, contact details, gender and marital status are excluded from this dataset."),
    ("MCAR / MAR / MNAR", "Missing Completely At Random; Missing At Random (depends on observed columns); Missing Not At Random (depends on unobserved factors)."),
    ("Class imbalance", "One class far outnumbers another (few redemptions, few churners, few Platinum / Private Banking members)."),
    ("Referential integrity", "Every foreign key (e.g. customer_id in transactions) should exist in its parent table."),
    ("Snapshot date", "The 'as of' date of the data (2026-09-30)."),
    ("Credit score (Canada)", "A 300-900 score summarizing creditworthiness, produced by Canadian credit bureaus."),
]

tasks = [
    ("0. Sampling", "With 50,000 members and ~1.4M transactions, compare simple random, stratified (province, customer tier, churn label) and "
     "cluster sampling; sample members first, then pull their transactions/ledger to keep histories whole."),
    ("1. Exploratory Data Analysis", "Profile every table; distributions of income, spend, balances and points (skew/outliers); class balance of "
     "tiers, account_status, churned_next_6m and offer_redeemed; seasonality by month/weekday/hour; offer funnel by channel and category."),
    ("2. Data preprocessing", "Deduplicate; standardize labels, booleans, province codes, accents and ID keys; parse mixed dates; fix units/scales "
     "and signs; handle impossible values and outliers; impute missing values (MCAR/MAR/MNAR); reconcile cross-file totals (balances, points)."),
    ("3. Validate profile vs survey", "Compare reported_household_size, reported_income_band and reported_home_ownership with the profile; "
     "measure agreement and discuss self-report bias; use the survey to impute missing profile values."),
    ("4. Feature engineering", "Per member and reference date: RFM; spend and points over 7/30/90/180/365 days; points balance as of date; "
     "trend (last 3 months vs prior 3); category shares; partner share; weekend/rush-hour share; channel mix; redemption ratio; offer "
     "view/click/redeem rates; product mix, balances, customer tier; tenure from join date; stated interests vs actual spend."),
    ("5. Clustering", "Scale features; K-Means (elbow + silhouette), hierarchical, GMM/DBSCAN on spend patterns, merchant preferences, loyalty "
     "engagement and banking relationships; visualize with PCA/t-SNE/UMAP."),
    ("6. Interpretation & personas", "Profile each cluster and name the persona; propose offers, channels and timing."),
    ("Later modules", "Supervised: churn and redemption propensity with a time-based split. Deep learning: recommenders on the response matrix. "
     "RL: contextual bandits using Random Test sends for off-policy evaluation."),
]

path = os.path.join(OUT, "00_Data_Dictionary_and_Glossary.xlsx")
with pd.ExcelWriter(path, engine="openpyxl") as xw:
    pd.DataFrame(about, columns=["Item", "Details"]).to_excel(xw, sheet_name="About this Dataset", index=False)
    pd.DataFrame(changes, columns=["Instructor feedback", "How version 2 addresses it"]).to_excel(xw, sheet_name="Changes in v2", index=False)
    pd.DataFrame(files, columns=["File", "Grain (one row = )", "Primary key", "Joins to", "Time column(s)", "Used for"]).to_excel(xw, sheet_name="Files & Relationships", index=False)
    pd.DataFrame(D, columns=["File", "Column", "Intended data type", "Description", "Valid values / range"]).to_excel(xw, sheet_name="Data Dictionary", index=False)
    pd.DataFrame(glossary, columns=["Term", "Meaning"]).to_excel(xw, sheet_name="Business Glossary", index=False)
    pd.DataFrame(tasks, columns=["Project step", "What this dataset lets you demonstrate"]).to_excel(xw, sheet_name="Suggested Workflow", index=False)

wb = load_workbook(path)
widths = {"About this Dataset": [28, 120], "Changes in v2": [55, 110], "Files & Relationships": [24, 48, 18, 50, 42, 60],
          "Data Dictionary": [20, 28, 26, 80, 60], "Business Glossary": [34, 110], "Suggested Workflow": [30, 120]}
for ws in wb.worksheets:
    for j, w in enumerate(widths[ws.title], 1):
        ws.column_dimensions[chr(64 + j)].width = w
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
ws = wb["About this Dataset"]
ws["A3"].font = Font(bold=True, color="C00000")
ws["B3"].font = Font(bold=True, color="C00000")
wb.save(path)
print("Wrote", path, "-", len(D), "columns documented")
