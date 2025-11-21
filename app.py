from flask import Flask, render_template, request, redirect, url_for, jsonify
import json
import re
from datetime import datetime

app = Flask(__name__)

# ------------------------------------------------------
#  GLOBAL: makes {{ now.year }} work in all templates
# ------------------------------------------------------
@app.context_processor
def inject_now():
    return {'now': datetime.utcnow()}

# ------------------------------------------------------
#  SAFE LOAD/SAVE HELPERS
# ------------------------------------------------------
def load_json(filename):
    try:
        with open(filename, 'r') as f:
            return json.load(f)
    except:
        # claims_db needs to be a list, others dict
        return [] if filename == "claims_db.json" else {}

def save_json(filename, data):
    with open(filename, 'w') as f:
        json.dump(data, f, indent=2)

# ------------------------------------------------------
#  CLAIM NORMALIZATION (fixes missing city/loss/vendor)
# ------------------------------------------------------
def normalize_claim(claim):
    if not isinstance(claim, dict):
        return claim

    # ---- Location normalization ----
    loc = claim.get("location") or claim.get("location_city") or ""
    claim["location"] = loc
    claim["location_city"] = loc

    # ---- Estimated loss ----
    est = claim.get("estimated_loss")
    try:
        claim["estimated_loss"] = float(est) if est not in (None, "") else 0.0
    except:
        claim["estimated_loss"] = 0.0

    # ---- Optimization block ----
    opt = claim.get("optimization", {})
    if isinstance(opt, dict):
        # Recommended vendor
        claim["recommended_vendor"] = opt.get("recommended_vendor", {})

        # Parts needed
        claim["parts_needed"] = opt.get("parts_needed", [])

        # Risks + settlement
        claim["final_recommendation"] = opt.get("final_recommendation")
        claim["cash_risk_flag"] = opt.get("cash_risk_flag")

    return claim

def normalize_claims_list(claims):
    for c in claims:
        normalize_claim(c)
    return claims

# ------------------------------------------------------
#  NLP / PARTS EXTRACTOR
# ------------------------------------------------------
def extract_keywords(description):
    keywords = {
        'pipe': r'\b(pipe|piping|burst pipe|broken pipe)\b',
        'sealant': r'\b(seal|sealant|leak|leaking)\b',
        'drying_service': r'\b(dry|drying|wet|moisture|water damage|flood)\b',
        'cable': r'\b(cable|wiring|wire)\b',
        'breaker': r'\b(breaker|circuit breaker|electrical panel|fuse)\b',
        'sprinkler_valve': r'\b(sprinkler|valve|fire suppression)\b',
        'roof_tiles': r'\b(roof|tile|shingle|roofing)\b'
    }

    desc = description.lower()
    found = []

    for part, pattern in keywords.items():
        if re.search(pattern, desc):
            found.append(part)

    return found

# ------------------------------------------------------
#  SPECIALTY MAPPER
# ------------------------------------------------------
def map_claim_type_to_specialty(claim_type):
    mapping = {
        'water_damage': ['water_damage', 'plumbing'],
        'fire_damage': ['fire_damage'],
        'electrical': ['electrical'],
        'plumbing': ['plumbing'],
        'roof_damage': ['roof_damage', 'storm_damage'],
        'storm_damage': ['storm_damage', 'roof_damage']
    }
    return mapping.get(claim_type, [claim_type])

# ------------------------------------------------------
#  VENDOR SCORING SYSTEM
# ------------------------------------------------------
def calculate_vendor_metrics(vendor, parts_needed, parts_catalog):
    parts_cost = 0
    parts_delay = 0
    available_parts = 0

    # PARTS CHECK
    if parts_needed:
        for part in parts_needed:
            p = parts_catalog.get(part, {})
            parts_cost += p.get("cost", 0)
            parts_delay = max(parts_delay, p.get("delivery_days", 0))

            if part in vendor.get("parts_stock", []):
                available_parts += 1

        parts_availability = available_parts / len(parts_needed)
    else:
        parts_availability = 1.0

    logistics_cost = vendor.get("avg_cost", 0) * 0.1

    return (
        vendor.get("avg_cost", 0) + parts_cost + logistics_cost,
        vendor.get("avg_days", 0) + vendor.get("queue_delay", 0) + parts_delay,
        parts_availability
    )

def normalize_scores(values):
    if not values: return []
    mn, mx = min(values), max(values)
    return [0 if mx == mn else (v - mn) / (mx - mn) for v in values]

# ------------------------------------------------------
#  CASH SETTLEMENT
# ------------------------------------------------------
def calculate_cash_settlement(estimated_loss, requested_cash_amount):
    allowed = estimated_loss * 0.8
    flag = None
    pay = allowed

    if requested_cash_amount:
        if requested_cash_amount > allowed:
            flag = "Inflated Cash Claim Detected"
        else:
            pay = requested_cash_amount

    return {
        "cash_payout_allowed": round(allowed, 2),
        "insurer_cash_pay": round(pay, 2),
        "cash_risk_flag": flag,
        "requested_cash_amount": requested_cash_amount
    }

# ------------------------------------------------------
#  OPTIMIZATION ENGINE
# ------------------------------------------------------
def optimize_vendor_selection(claim_type, desc, location, urgency, estimated_loss, requested_cash_amount):
    vendors = load_json("vendors.json")
    parts_catalog = load_json("partscatalog.json")
    weights = load_json("weights.json")

    parts_needed = extract_keywords(desc)
    specialty_needed = map_claim_type_to_specialty(claim_type)

    vendor_scores = []

    for v in vendors:
        if not any(s in v.get("specialty", []) for s in specialty_needed):
            continue

        cost, days, parts_avail = calculate_vendor_metrics(v, parts_needed, parts_catalog)

        vendor_scores.append({
            "vendor_id": v["vendor_id"],
            "vendor_name": v["name"],
            "estimated_cost": cost,
            "estimated_days": days,
            "rating": v.get("rating", 0),
            "parts_availability": parts_avail,
            "location": v.get("location", ""),
            "specialty": v.get("specialty", [])
        })

    if not vendor_scores:
        vendor_scores = []

    # NORMALIZATION
    costs = normalize_scores([v["estimated_cost"] for v in vendor_scores])
    times = normalize_scores([v["estimated_days"] for v in vendor_scores])

    for i, v in enumerate(vendor_scores):
        v["score"] = round(
            (1 - costs[i]) * weights.get("cost_weight", 0.4) +
            (1 - times[i]) * weights.get("time_weight", 0.3) +
            (v["rating"] / 5) * weights.get("rating_weight", 0.2) +
            v["parts_availability"] * weights.get("parts_weight", 0.1),
            4
        )

    vendor_scores.sort(key=lambda x: x["score"], reverse=True)

    best = vendor_scores[0] if vendor_scores else None
    repair_cost = best["estimated_cost"] if best else 0

    if estimated_loss is None:
        estimated_loss = repair_cost * 1.2

    settlement = calculate_cash_settlement(estimated_loss, requested_cash_amount)

    final_path = "Vendor Repair Path" if repair_cost < settlement["insurer_cash_pay"] else "Cash Settlement Recommended"

    return {
        "vendors_evaluated": vendor_scores,
        "recommended_vendor": best,
        "parts_needed": parts_needed,
        "repair_cost": repair_cost,
        "predicted_repair_days": best["estimated_days"] if best else 0,
        "cash_payout_allowed": settlement["cash_payout_allowed"],
        "insurer_cash_pay": settlement["insurer_cash_pay"],
        "requested_cash_amount": settlement["requested_cash_amount"],
        "cash_risk_flag": settlement["cash_risk_flag"],
        "final_recommendation": final_path
    }

# ------------------------------------------------------
#  ROUTES
# ------------------------------------------------------
@app.route("/")
def dashboard():
    # Load claims
    claims = load_json("claims_db.json")
    claims = normalize_claims_list(claims)

    # 🔥 Load vendors so the dashboard can show vendor count
    vendors = load_json("vendors.json")

    return render_template(
        "dashboard.html",
        claims=claims,
        vendors=vendors
    )


@app.route("/new-claim", methods=["GET", "POST"])
def new_claim():
    if request.method == "POST":
        claim_type = request.form.get("claim_type")
        desc = request.form.get("description")
        location = request.form.get("location")  # FIXED
        urgency = request.form.get("urgency")

        est_str = request.form.get("estimated_loss")
        est = float(est_str) if est_str else None

        req_str = request.form.get("requested_cash_amount")
        req_cash = float(req_str) if req_str else None

        optimization = optimize_vendor_selection(
            claim_type, desc, location, urgency, est, req_cash
        )

        claims = load_json("claims_db.json")
        cid = len(claims) + 1

        new_claim = {
            "claim_id": cid,
            "claim_type": claim_type,
            "description": desc,
            "location": location,
            "urgency": urgency,
            "estimated_loss": est,
            "status": "pending",
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "optimization": optimization
        }

        claims.append(new_claim)
        claims = normalize_claims_list(claims)
        save_json("claims_db.json", claims)

        return redirect(url_for("claim_details", claim_id=cid))

    return render_template("new_claim.html")

@app.route("/claim/<int:claim_id>")
def claim_details(claim_id):
    claims = load_json("claims_db.json")
    claims = normalize_claims_list(claims)

    claim = next((c for c in claims if c["claim_id"] == claim_id), None)
    if not claim:
        return "Claim not found", 404

    return render_template("claim_details.html", claim=claim)

@app.route("/vendors")
def vendors():
    v = load_json("vendors.json")
    return render_template("vendors.html", vendors=v)

@app.route("/api/recompute/<int:claim_id>", methods=["POST"])
def recompute_claim(claim_id):
    claims = load_json("claims_db.json")
    claim = next((c for c in claims if c["claim_id"] == claim_id), None)

    if not claim:
        return jsonify({"error": "Claim not found"}), 404

    opt = optimize_vendor_selection(
        claim["claim_type"],
        claim["description"],
        claim["location"],
        claim["urgency"],
        claim.get("estimated_loss"),
        claim.get("optimization", {}).get("requested_cash_amount")
    )

    claim["optimization"] = opt
    claims = normalize_claims_list(claims)
    save_json("claims_db.json", claims)

    return jsonify({"success": True})

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        cw = float(request.form.get("cost_weight", 0.4))
        tw = float(request.form.get("time_weight", 0.3))
        rw = float(request.form.get("rating_weight", 0.2))
        pw = float(request.form.get("parts_weight", 0.1))

        if abs((cw + tw + rw + pw) - 1.0) > 0.01:
            return render_template("admin.html",
                                   weights=load_json("weights.json"),
                                   error="Weights must sum to 1.0")

        save_json("weights.json", {
            "cost_weight": cw,
            "time_weight": tw,
            "rating_weight": rw,
            "parts_weight": pw
        })

    return render_template("admin.html", weights=load_json("weights.json"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
