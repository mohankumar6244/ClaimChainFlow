# Claims Supply-Chain Flow Optimizer

## Overview
A Flask web application that optimizes insurance claims vendor selection using multi-factor scoring algorithms. The system analyzes claims, extracts keywords to identify required parts, calculates cost and time estimates, and recommends the best vendor based on configurable weights.

## Project Architecture

### Backend (Flask)
- **app.py**: Main Flask application with routes and optimization logic
  - Dashboard route (/) - displays all claims
  - New Claim route (/new-claim) - form submission and optimization
  - Claim Details route (/claim/<id>) - detailed optimization results
  - Vendors route (/vendors) - vendor directory
  - Admin route (/admin) - scoring weight configuration

### Frontend (HTML/CSS/Bootstrap)
- **templates/**: Jinja2 templates with Bootstrap 5
  - base.html - base template with navigation
  - dashboard.html - claims list view
  - new_claim.html - claim submission form
  - claim_details.html - optimization results and vendor rankings
  - vendors.html - vendor directory
  - admin.html - weight configuration interface

### Data Storage (JSON)
- **vendors.json**: Vendor data (specialties, costs, ratings, parts stock)
- **partscatalog.json**: Parts information (costs, delivery times)
- **claims_db.json**: Claims storage with optimization results
- **weights.json**: Scoring algorithm weights (cost, time, rating, parts)

## Core Optimization Logic

### 1. Keyword Extraction
Uses regex patterns to identify parts from claim descriptions:
- pipe, sealant, drying_service, cable, breaker, sprinkler_valve, roof_tiles

### 2. Vendor Matching
Maps claim types to vendor specialties:
- water_damage → water_damage, plumbing
- electrical → electrical
- roof_damage → roof_damage, storm_damage
- etc.

### 3. Cost & Time Calculation
For each vendor:
- `vendor_estimated_cost = avg_cost + parts_cost + logistics_cost (10%)`
- `vendor_estimated_days = avg_days + queue_delay + parts_delay`

### 4. Parts Availability
- Calculates percentage of required parts in vendor's stock
- Affects vendor scoring and estimated delivery time

### 5. Normalization & Scoring
- Normalizes cost and time across all vendors
- Calculates score using weighted formula:
  ```
  Score = (1 - norm_cost) × cost_weight +
          (1 - norm_time) × time_weight +
          (rating/5) × rating_weight +
          parts_availability × parts_weight
  ```
- Default weights: cost=0.4, time=0.3, rating=0.2, parts=0.1

### 6. Risk Flagging
- **delay_risk**: True if estimated_days > 7
- **cost_risk**: True if estimated_cost > $2,500

## Features
- ✅ Real-time vendor optimization
- ✅ Multi-factor scoring algorithm
- ✅ Configurable scoring weights
- ✅ Risk assessment (cost & delay)
- ✅ Parts keyword extraction
- ✅ Vendor ranking comparison
- ✅ Responsive Bootstrap UI
- ✅ JSON-based persistence

## Technology Stack
- **Backend**: Python 3.11, Flask 3.0.0
- **Frontend**: HTML5, CSS3, Bootstrap 5.3.0, Bootstrap Icons
- **Storage**: JSON files
- **Server**: Flask development server (0.0.0.0:5000)

## Recent Changes
- 2025-11-21: Initial project setup
  - Created Flask application with 5 routes
  - Implemented optimization algorithm
  - Built 6 HTML templates with Bootstrap
  - Set up JSON data files
  - Configured Flask workflow

## How to Use
1. **Submit a Claim**: Navigate to "New Claim" and fill out the form
2. **View Optimization**: System automatically recommends best vendor
3. **Review Details**: Check vendor rankings, costs, and risk flags
4. **Adjust Weights**: Use Admin page to tune scoring algorithm
5. **Browse Vendors**: View all vendors and their capabilities

## File Structure
```
.
├── app.py                  # Flask application
├── requirements.txt        # Python dependencies
├── vendors.json           # Vendor data
├── partscatalog.json      # Parts catalog
├── claims_db.json         # Claims database
├── weights.json           # Scoring weights
└── templates/
    ├── base.html          # Base template
    ├── dashboard.html     # Dashboard page
    ├── new_claim.html     # Claim submission
    ├── claim_details.html # Optimization results
    ├── vendors.html       # Vendor directory
    └── admin.html         # Admin settings
```
