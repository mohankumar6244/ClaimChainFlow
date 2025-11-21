# Claims Supply-Chain Flow Optimizer

## Overview
A comprehensive Flask web application that optimizes insurance claims resolution using dual-path analysis: vendor repair optimization AND cash settlement analysis. The system automatically recommends the most cost-effective path while detecting inflated claims and flagging high-risk scenarios.

## Project Architecture

### Backend (Flask)
- **app.py**: Main Flask application with routes and dual-path optimization logic
  - Dashboard route (/) - displays all claims with decision column and comprehensive risk flags
  - New Claim route (/new-claim) - form submission with cash settlement options
  - Claim Details route (/claim/<id>) - detailed optimization results with comparative analysis
  - Vendors route (/vendors) - vendor directory
  - Admin route (/admin) - scoring weight configuration
  - API Recompute route (/api/recompute/<id>) - re-runs optimization with current weights

### Frontend (HTML/CSS/Bootstrap)
- **templates/**: Jinja2 templates with Bootstrap 5
  - base.html - base template with navigation
  - dashboard.html - claims list with Decision and Risk Flags columns
  - new_claim.html - claim submission form with cash settlement fields
  - claim_details.html - comprehensive analysis showing repair vs cash decision
  - vendors.html - vendor directory
  - admin.html - weight configuration interface

### Data Storage (JSON)
- **vendors.json**: Vendor data (specialties, costs, ratings, parts stock)
- **partscatalog.json**: Parts information (costs, delivery times)
- **claims_db.json**: Claims storage with complete optimization results
- **weights.json**: Scoring algorithm weights (cost, time, rating, parts)

## Core Optimization Logic

### 1. Keyword Extraction
Uses regex patterns to identify parts from claim descriptions:
- pipe, sealant, drying_service, cable, breaker, sprinkler_valve, roof_tiles

### 2. Vendor Matching & Scoring
Maps claim types to vendor specialties and scores based on:
- **Cost** (40%): Normalized repair cost including parts and logistics
- **Time** (30%): Normalized completion time including queue and parts delivery
- **Rating** (20%): Vendor rating out of 5 stars
- **Parts Availability** (10%): Percentage of required parts in stock

### 3. Vendor Cost & Time Calculation
For each vendor:
- `vendor_estimated_cost = avg_cost + parts_cost + logistics_cost (10%)`
- `vendor_estimated_days = avg_days + queue_delay + parts_delay`
- `parts_availability = (available_parts / total_needed_parts)`

### 4. Normalization & Vendor Ranking
- Normalizes cost and time across all vendors
- Calculates weighted score for each vendor
- Identifies: recommended_vendor, cheapest_vendor, fastest_vendor

### 5. Cash Settlement Logic (NEW)
**Settlement Factor**: 80% of estimated loss

**Rules**:
- If no cash amount requested: `insurer_cash_pay = estimated_loss × 0.80`
- If cash requested ≤ allowed: `insurer_cash_pay = requested_amount`
- If cash requested > allowed: `insurer_cash_pay = cash_payout_allowed` + FLAG as "Inflated Cash Claim Detected"

### 6. Comparative Decision Engine (NEW)
**Compares**:
- `repair_cost` = recommended vendor's estimated cost
- `cash_cost` = insurer's cash payout

**Decision**:
- If `repair_cost < cash_cost` → **Recommend Vendor Repair Path**
- If `cash_cost ≤ repair_cost` → **Recommend Cash Settlement**

### 7. Risk Flagging
- **delay_risk**: True if estimated_days > 7
- **cost_risk**: True if estimated_cost > $2,500
- **cash_risk_flag**: "Inflated Cash Claim Detected" if requested > allowed

## Features

### Vendor Repair Path
- ✅ Real-time vendor optimization
- ✅ Multi-factor scoring algorithm
- ✅ Configurable scoring weights
- ✅ Parts availability tracking
- ✅ Vendor ranking comparison

### Cash Settlement Path (NEW)
- ✅ Automatic cash settlement calculation (80% factor)
- ✅ Inflated claim detection and flagging
- ✅ Requested vs. allowed payout comparison
- ✅ Policy limit enforcement

### Comparative Analysis (NEW)
- ✅ Repair vs. Cash cost comparison
- ✅ Automatic path recommendation
- ✅ Savings calculation
- ✅ Dual-path risk assessment

### User Interface
- ✅ Responsive Bootstrap UI
- ✅ Dashboard with Decision and Risk Flags columns
- ✅ Comprehensive claim detail view
- ✅ Cash settlement analysis card
- ✅ Recompute optimization button
- ✅ JSON-based persistence

## Optimization Data Structure

Each claim's `optimization` object contains:
```json
{
  "vendors_evaluated": [...],
  "all_vendors": [...],
  "recommended_vendor": {...},
  "cheapest_vendor": {...},
  "fastest_vendor": {...},
  "predicted_payout": 1310.00,
  "predicted_repair_days": 3,
  "parts_needed": ["pipe", "drying_service"],
  
  "requested_cash_amount": 2000.00,
  "cash_payout_allowed": 1572.00,
  "insurer_cash_pay": 1572.00,
  "cash_risk_flag": "Inflated Cash Claim Detected",
  
  "final_recommendation": "Vendor Repair Path",
  "repair_cost": 1310.00,
  "cash_cost": 1572.00,
  
  "delay_risk": false,
  "cost_risk": false
}
```

## Technology Stack
- **Backend**: Python 3.11, Flask 3.0.0
- **Frontend**: HTML5, CSS3, Bootstrap 5.3.0, Bootstrap Icons
- **Storage**: JSON files
- **Server**: Flask development server (0.0.0.0:5000)

## Recent Changes

### 2025-11-21: Cash Settlement Integration - PRODUCTION READY ✅
- ✅ **Cash Settlement Logic**: 80% settlement factor with policy limit enforcement
- ✅ **Inflated Claim Detection**: Flags requests exceeding allowed payout
- ✅ **Comparative Decision Engine**: Automatically recommends lowest-cost path (repair vs. cash)
- ✅ **Backward Compatibility**: All templates use safe `.get()` accessors for legacy claims
- ✅ **Recompute Endpoint**: Backfills legacy fields (recommended_vendor, all_vendors, parts_needed, delay_risk, cost_risk)
- ✅ **UI Enhancements**: Dashboard Decision column, Cash Settlement Analysis card, comprehensive risk assessment
- ✅ **Data Structure**: New claims use nested `optimization` object; legacy claims use top-level fields with graceful fallbacks
- ✅ **Testing**: Verified with legacy claim #1 (recomputed successfully) and claim #2 (backward compatible)

**Key Features**:
- Form fields: estimated_loss (optional), requested_cash_amount (optional)
- Dashboard columns: Decision (Repair Path/Cash Settlement), Risk Flags
- Claim details: Final Recommendation, cost comparison, savings calculation
- Risk flagging: cost_risk ($2,500+), delay_risk (7+ days), cash_risk_flag (inflated)

### 2025-11-21: Initial Project Setup
- Created Flask application with 5 routes
- Implemented vendor optimization algorithm
- Built 6 HTML templates with Bootstrap
- Set up JSON data files
- Configured Flask workflow

## How to Use

### Submit a Claim with Cash Option
1. Navigate to "New Claim"
2. Fill out basic claim information (type, description, location, urgency)
3. **Optional**: Enter estimated loss amount (or leave blank for auto-calculation)
4. **Optional**: Request specific cash settlement amount
5. Submit to receive instant dual-path analysis

### View Optimization Results
- **Dashboard**: See all claims with Decision (Repair/Cash) and Risk Flags
- **Claim Details**: View comprehensive analysis including:
  - Final recommendation (Repair Path vs. Cash Settlement)
  - Side-by-side cost comparison
  - Vendor repair option details
  - Cash settlement analysis with risk flags
  - Complete vendor rankings
  - Parts needed breakdown

### Recompute Optimization
- Click "Recompute Optimization" button on claim details page
- Re-runs analysis with current scoring weights
- Preserves original claim data and requested cash amount

### Adjust Scoring Weights
- Use Admin page to tune algorithm priorities
- Weights must sum to 1.0 (100%)
- Changes affect all future claims and recomputations

## File Structure
```
.
├── app.py                  # Flask application with dual-path logic
├── requirements.txt        # Python dependencies
├── vendors.json           # Vendor data
├── partscatalog.json      # Parts catalog
├── claims_db.json         # Claims database with optimization results
├── weights.json           # Scoring weights
└── templates/
    ├── base.html          # Base template
    ├── dashboard.html     # Dashboard with Decision column
    ├── new_claim.html     # Claim submission with cash fields
    ├── claim_details.html # Comprehensive dual-path analysis
    ├── vendors.html       # Vendor directory
    └── admin.html         # Admin settings
```

## Business Value

### Cost Optimization
- Automatically selects lowest-cost resolution path (repair vs. cash)
- Identifies inflated cash settlement requests
- Tracks vendor performance and costs

### Risk Management
- Flags high-cost claims (> $2,500)
- Identifies potential delays (> 7 days)
- Detects fraudulent cash requests

### Data-Driven Decisions
- Multi-factor vendor scoring
- Comparative path analysis
- Comprehensive risk assessment
- Historical claim tracking
