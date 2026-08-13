# Real Estate Investment Underwriter

Terminal-based Python tool for underwriting **multi-family** rental investments from a Zillow, Redfin, or Realtor.com listing URL.

Paste a listing link → extract property details → find nearby rental comps → estimate market rent → run cash-flow and return analysis under **3% down** financing assumptions → get a deal score and negotiation price targets.

---

## Requirements

- Python **3.10+** (3.12 recommended)
- macOS / Linux / Windows
- Internet access (listing scrape + rental comps)

---

## Setup

```bash
cd ~/real-estate-underwriter

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install the package
pip install -e ".[dev]"

# Install Playwright's Chromium browser (used for listing scrapes)
playwright install chromium
```

---

## How to Run

```bash
# Activate the environment (if not already active)
source .venv/bin/activate

# Start the interactive underwriter
underwriter

# Or:
python -m underwriter

# List previously saved analyses
underwriter history
```

### Interactive workflow

1. Paste a **Zillow / Redfin / Realtor.com** listing URL  
2. Review extracted property details (units, beds, baths, price, taxes, etc.)  
3. If square footage is missing, enter it or press Enter to continue without it  
4. Edit any field if needed  
5. Review **rental comps** and three rent scenarios  
6. See underwriting under primary financing (**3% down**)  
7. Review deal score, recommendation, and negotiation targets  
8. Optionally: sensitivity analysis → adjust assumptions → save to SQLite  

If scraping fails, the tool falls back to **manual property entry**.

---

## What This Tool Assumes

### Multi-family focus

Analyses treat the property as a **multi-family** asset (2+ units). Gross rent is:

**per-unit market rent × number of units**

Comps are matched primarily on **beds / baths / distance** (and sq ft when available). Missing sq ft is treated as unknown — not a rejection.

### Primary financing assumptions (editable)

| Assumption | Default |
|---|---|
| Down payment | **3%** |
| Interest rate | 6.5% |
| Loan term | 30 years |
| Closing costs | 3% of purchase price |
| Vacancy | 5% of gross rent |
| Maintenance reserve | 5% of gross rent |
| CapEx reserve | 5% of gross rent |
| Management fees | 8% of gross rent |
| Insurance (if not on listing) | 0.35% of purchase price / year |
| Appreciation (5-year projection) | 3% / year |

Vacancy, maintenance, CapEx, and management are all applied to **gross monthly rent**.

### Rent scenarios (from comps)

| Scenario | How it’s calculated |
|---|---|
| **Conservative** | 25th percentile of per-unit comps |
| **Expected** | Median of per-unit comps |
| **Aggressive** | 75th percentile of per-unit comps |

Each per-unit rent is multiplied by your unit count for **total building rent**.

---

## Metric Definitions

All metrics below use **total building rent** (all units) unless noted.

### Cash flow building blocks

| Term | Definition |
|---|---|
| **Gross rental income** | Total monthly rent across all units |
| **Vacancy loss** | Gross rent × vacancy % |
| **Effective rental income** | Gross rent − vacancy loss |
| **Mortgage (P&I)** | Monthly principal & interest payment on the loan |
| **Property taxes** | Annual taxes ÷ 12 |
| **Insurance** | Annual insurance ÷ 12 |
| **Maintenance reserve** | Gross rent × maintenance % |
| **CapEx reserve** | Gross rent × CapEx % (roof, HVAC, major repairs) |
| **Management fees** | Gross rent × management % |
| **HOA** | Monthly HOA fees (if any) |
| **Total expenses** | Mortgage + taxes + insurance + reserves + management + HOA |
| **Monthly cash flow** | Effective rental income − total expenses |

---

### Investment metrics

#### NOI (Net Operating Income)
Annual income after operating expenses, **before** debt service (mortgage).

```
NOI = (Effective monthly rent × 12) − annual operating expenses
```

Operating expenses here include taxes, insurance, maintenance, CapEx, management, and HOA — **not** the mortgage.

#### Cap Rate
Unlevered yield of the property at the purchase price.

```
Cap Rate = NOI ÷ Purchase Price
```

Higher is generally better for cash-flow investors. Rough rule of thumb: **6–8%+** is often considered strong depending on market.

#### Cash-on-Cash Return (Year 1)
Return on the cash you actually put in.

```
Cash-on-Cash = (Monthly Cash Flow × 12) ÷ Initial Cash Required
```

Initial cash = down payment + closing costs.

#### DSCR (Debt Service Coverage Ratio)
How many times NOI covers annual mortgage payments.

```
DSCR = NOI ÷ Annual Debt Service
```

- **≥ 1.25** often preferred by lenders  
- **&lt; 1.0** means NOI does not cover the mortgage  

#### GRM (Gross Rent Multiplier)
Purchase price relative to annual gross rent.

```
GRM = Purchase Price ÷ (Gross Monthly Rent × 12)
```

Lower GRM generally means cheaper relative to rent.

#### 1% Rule
Quick screening check: does monthly rent equal ~1% of purchase price?

```
1% Rule = Gross Monthly Rent ÷ Purchase Price
```

- **≥ 1.0%** passes the classic rule of thumb  
- Many markets screen below 1%; still useful as a relative signal  

#### Break-even Occupancy
Occupancy level needed for cash flow to break even (at the assumed expense structure).

```
Break-even Occupancy = Fixed Monthly Costs ÷ Gross Monthly Rent
```

Lower is safer — more room for vacancy.

---

### Financing & capital

| Metric | Definition |
|---|---|
| **Down payment** | Purchase price × down payment % |
| **Closing costs** | Purchase price × closing costs % |
| **Initial cash required** | Down payment + closing costs |
| **Loan amount** | Purchase price − down payment |
| **LTV (Loan-to-Value)** | Loan amount ÷ purchase price |

With default 3% down, LTV is typically **~97%**.

---

### 5-year projection

Assumes the property appreciates at the configured annual rate (default **3%**) and you hold for 5 years.

| Metric | Definition |
|---|---|
| **Projected principal paydown** | Loan principal paid down over 5 years via the mortgage |
| **Projected equity gain (appreciation)** | Increase in property value from appreciation |
| **5-year projected total equity** | Initial cash + paydown + appreciation + cumulative cash flow |
| **5-year IRR** | Annualized return including cash flows and exit equity after 5 years |
| **Equity multiple** | Total cash returned over the hold ÷ initial cash invested |

---

### Deal score (0–100)

A weighted composite of:

| Component | Weight |
|---|---|
| Cap rate | 25% |
| Cash-on-cash | 25% |
| DSCR | 20% |
| Monthly cash flow | 15% |
| 1% rule | 10% |
| Comp confidence (# of comps) | 5% |

| Score | Label |
|---|---|
| 85–100 | Excellent investment |
| 70–84 | Good investment |
| 55–69 | Fair investment |
| 40–54 | Marginal investment |
| &lt; 40 | Pass |

The recommendation also surfaces strengths, weaknesses, and the approximate rent level where cash flow turns negative.

---

### Negotiation / acquisition targets

For your target returns (defaults: **8% cash-on-cash** and **8% cap rate**), the tool estimates:

- Maximum purchase price that still hits each target  
- Dollar and percent reduction needed from asking price  

Holding rent and financing assumptions fixed, it searches for the highest price that still meets the goal.

---

## Example Session

```bash
$ underwriter

Real Estate Investment Underwriter

Paste Zillow/Redfin/Realtor.com URL: https://www.zillow.com/homedetails/...

# → Property details table
# → Rental comps + rent scenarios
# → Scenario summary (3% down)
# → Monthly cash flow + investment metrics
# → Deal score + negotiation targets
```

Saved analyses are stored at:

```text
~/.local/share/re-underwriter/analyses.db
```

Listing scrape cache (optional reuse):

```text
~/.cache/re-underwriter/
```

---

## Development / Tests

```bash
source .venv/bin/activate
pytest -q
```

---

## Notes & Limitations

- Listing sites may block automated scraping; the CLI falls back to manual entry.  
- Rental comps come primarily via HomeHarvest (Realtor.com data). Coverage varies by market.  
- Insurance and appreciation use editable defaults when not on the listing.  
- V1 is multi-family oriented (unit count × per-unit rent). Single-family is not the design focus.  
- This is an analysis aid, not financial, legal, or lending advice. Always verify numbers independently.
