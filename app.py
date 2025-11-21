from flask import Flask, render_template, request, redirect, url_for, jsonify
import json
import re
from datetime import datetime

app = Flask(__name__)

# ADD THIS BLOCK RIGHT HERE ⬇⬇⬇
@app.context_processor
def inject_now():
    return {'now': datetime.utcnow()}
# ⬆⬆⬆ END OF INSERT

def load_json(filename):
    try:
        with open(filename, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return [] if filename == 'claims_db.json' else {}

def save_json(filename, data):
    with open(filename, 'w') as f:
        json.dump(data, f, indent=2)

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
    
    description_lower = description.lower()
    found_parts = []
    
    for part, pattern in keywords.items():
        if re.search(pattern, description_lower):
            found_parts.append(part)
    
    return found_parts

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

def calculate_vendor_metrics(vendor, parts_needed, parts_catalog):
    parts_cost = 0
    parts_delay = 0
    parts_availability = 0
    
    if parts_needed:
        available_parts = 0
        for part in parts_needed:
            part_info = parts_catalog.get(part, {})
            parts_cost += part_info.get('cost', 0)
            parts_delay = max(parts_delay, part_info.get('delivery_days', 0))
            
            if part in vendor.get('parts_stock', []):
                available_parts += 1
        
        parts_availability = available_parts / len(parts_needed) if parts_needed else 0
    else:
        parts_availability = 1.0
    
    logistics_cost = vendor.get('avg_cost', 0) * 0.1
    
    vendor_estimated_cost = vendor.get('avg_cost', 0) + parts_cost + logistics_cost
    vendor_estimated_days = vendor.get('avg_days', 0) + vendor.get('queue_delay', 0) + parts_delay
    
    return vendor_estimated_cost, vendor_estimated_days, parts_availability

def normalize_scores(values):
    if not values or len(values) == 0:
        return [0] * len(values)
    
    min_val = min(values)
    max_val = max(values)
    
    if max_val == min_val:
        return [0] * len(values)
    
    return [(val - min_val) / (max_val - min_val) for val in values]

def calculate_cash_settlement(estimated_loss, requested_cash_amount):
    settlement_factor = 0.80
    cash_payout_allowed = estimated_loss * settlement_factor
    cash_risk_flag = None
    insurer_cash_pay = cash_payout_allowed
    
    if requested_cash_amount is not None and requested_cash_amount > 0:
        if requested_cash_amount > cash_payout_allowed:
            insurer_cash_pay = cash_payout_allowed
            cash_risk_flag = "Inflated Cash Claim Detected"
        else:
            insurer_cash_pay = requested_cash_amount
    
    return {
        'cash_payout_allowed': round(cash_payout_allowed, 2),
        'insurer_cash_pay': round(insurer_cash_pay, 2),
        'cash_risk_flag': cash_risk_flag,
        'requested_cash_amount': requested_cash_amount
    }

def optimize_vendor_selection(claim_type, description, location, urgency, estimated_loss=None, requested_cash_amount=None):
    vendors = load_json('vendors.json')
    parts_catalog = load_json('partscatalog.json')
    weights = load_json('weights.json')
    
    parts_needed = extract_keywords(description)
    specialty_needed = map_claim_type_to_specialty(claim_type)
    
    vendor_scores = []
    
    for vendor in vendors:
        has_specialty = any(spec in vendor.get('specialty', []) for spec in specialty_needed)
        
        if not has_specialty and len(vendors) > 3:
            continue
        
        cost, days, parts_avail = calculate_vendor_metrics(vendor, parts_needed, parts_catalog)
        
        vendor_scores.append({
            'vendor_id': vendor['vendor_id'],
            'vendor_name': vendor['name'],
            'estimated_cost': cost,
            'estimated_days': days,
            'rating': vendor.get('rating', 0),
            'parts_availability': parts_avail,
            'location': vendor.get('location', ''),
            'specialty': vendor.get('specialty', [])
        })
    
    if not vendor_scores:
        vendor_scores = []
        for vendor in vendors:
            cost, days, parts_avail = calculate_vendor_metrics(vendor, parts_needed, parts_catalog)
            vendor_scores.append({
                'vendor_id': vendor['vendor_id'],
                'vendor_name': vendor['name'],
                'estimated_cost': cost,
                'estimated_days': days,
                'rating': vendor.get('rating', 0),
                'parts_availability': parts_avail,
                'location': vendor.get('location', ''),
                'specialty': vendor.get('specialty', [])
            })
    
    costs = [v['estimated_cost'] for v in vendor_scores]
    times = [v['estimated_days'] for v in vendor_scores]
    
    norm_costs = normalize_scores(costs)
    norm_times = normalize_scores(times)
    
    for i, vendor in enumerate(vendor_scores):
        cost_score = (1 - norm_costs[i]) * weights.get('cost_weight', 0.4)
        time_score = (1 - norm_times[i]) * weights.get('time_weight', 0.3)
        rating_score = (vendor['rating'] / 5) * weights.get('rating_weight', 0.2)
        parts_score = vendor['parts_availability'] * weights.get('parts_weight', 0.1)
        
        total_score = cost_score + time_score + rating_score + parts_score
        vendor['score'] = round(total_score, 4)
    
    vendor_scores.sort(key=lambda x: x['score'], reverse=True)
    
    recommended_vendor = vendor_scores[0] if vendor_scores else None
    cheapest_vendor = min(vendor_scores, key=lambda x: x['estimated_cost']) if vendor_scores else None
    fastest_vendor = min(vendor_scores, key=lambda x: x['estimated_days']) if vendor_scores else None
    
    delay_risk = recommended_vendor['estimated_days'] > 7 if recommended_vendor else False
    cost_risk = recommended_vendor['estimated_cost'] > 2500 if recommended_vendor else False
    
    repair_cost = recommended_vendor['estimated_cost'] if recommended_vendor else 0
    predicted_repair_days = recommended_vendor['estimated_days'] if recommended_vendor else 0
    
    if estimated_loss is None:
        estimated_loss = repair_cost * 1.2
    
    cash_settlement = calculate_cash_settlement(estimated_loss, requested_cash_amount)
    cash_cost = cash_settlement['insurer_cash_pay']
    
    if repair_cost < cash_cost:
        final_recommendation = "Vendor Repair Path"
    else:
        final_recommendation = "Cash Settlement Recommended"
    
    optimization = {
        'vendors_evaluated': vendor_scores,
        'all_vendors': vendor_scores,
        'recommended_vendor': recommended_vendor,
        'cheapest_vendor': cheapest_vendor,
        'fastest_vendor': fastest_vendor,
        'predicted_payout': repair_cost,
        'predicted_repair_days': predicted_repair_days,
        'parts_needed': parts_needed,
        'requested_cash_amount': cash_settlement['requested_cash_amount'],
        'cash_payout_allowed': cash_settlement['cash_payout_allowed'],
        'insurer_cash_pay': cash_settlement['insurer_cash_pay'],
        'cash_risk_flag': cash_settlement['cash_risk_flag'],
        'final_recommendation': final_recommendation,
        'repair_cost': repair_cost,
        'cash_cost': cash_cost,
        'delay_risk': delay_risk,
        'cost_risk': cost_risk
    }
    
    return optimization

@app.route('/')
def dashboard():
    claims = load_json('claims_db.json')
    return render_template('dashboard.html', claims=claims)

@app.route('/new-claim', methods=['GET', 'POST'])
def new_claim():
    if request.method == 'POST':
        claim_type = request.form.get('claim_type')
        description = request.form.get('description')
        location = request.form.get('location')
        urgency = request.form.get('urgency')
        
        estimated_loss_str = request.form.get('estimated_loss')
        estimated_loss = float(estimated_loss_str) if estimated_loss_str else None
        
        requested_cash_str = request.form.get('requested_cash_amount')
        requested_cash_amount = float(requested_cash_str) if requested_cash_str else None
        
        optimization = optimize_vendor_selection(
            claim_type, description, location, urgency, 
            estimated_loss, requested_cash_amount
        )
        
        claims = load_json('claims_db.json')
        claim_id = len(claims) + 1
        
        new_claim = {
            'claim_id': claim_id,
            'claim_type': claim_type,
            'description': description,
            'location': location,
            'urgency': urgency,
            'estimated_loss': estimated_loss,
            'status': 'pending',
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'optimization': optimization
        }
        
        claims.append(new_claim)
        save_json('claims_db.json', claims)
        
        return redirect(url_for('claim_details', claim_id=claim_id))
    
    return render_template('new_claim.html')

@app.route('/claim/<int:claim_id>')
def claim_details(claim_id):
    claims = load_json('claims_db.json')
    claim = next((c for c in claims if c['claim_id'] == claim_id), None)
    
    if not claim:
        return "Claim not found", 404
    
    return render_template('claim_details.html', claim=claim)

@app.route('/vendors')
def vendors():
    vendors_data = load_json('vendors.json')
    return render_template('vendors.html', vendors=vendors_data)

@app.route('/api/recompute/<int:claim_id>', methods=['POST'])
def recompute_claim(claim_id):
    claims = load_json('claims_db.json')
    claim = next((c for c in claims if c['claim_id'] == claim_id), None)
    
    if not claim:
        return jsonify({'error': 'Claim not found'}), 404
    
    optimization = optimize_vendor_selection(
        claim['claim_type'],
        claim['description'],
        claim['location'],
        claim['urgency'],
        claim.get('estimated_loss'),
        claim.get('optimization', {}).get('requested_cash_amount')
    )
    
    claim['optimization'] = optimization
    claim['recommended_vendor'] = optimization.get('recommended_vendor')
    claim['all_vendors'] = optimization.get('all_vendors')
    claim['parts_needed'] = optimization.get('parts_needed')
    claim['delay_risk'] = optimization.get('delay_risk')
    claim['cost_risk'] = optimization.get('cost_risk')
    
    save_json('claims_db.json', claims)
    
    return jsonify({'success': True, 'message': 'Claim recomputed successfully'})

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if request.method == 'POST':
        cost_weight = float(request.form.get('cost_weight', 0.4))
        time_weight = float(request.form.get('time_weight', 0.3))
        rating_weight = float(request.form.get('rating_weight', 0.2))
        parts_weight = float(request.form.get('parts_weight', 0.1))
        
        total = cost_weight + time_weight + rating_weight + parts_weight
        if abs(total - 1.0) > 0.01:
            error = f"Weights must sum to 1.0 (current sum: {total})"
            weights = load_json('weights.json')
            return render_template('admin.html', weights=weights, error=error)
        
        weights = {
            'cost_weight': cost_weight,
            'time_weight': time_weight,
            'rating_weight': rating_weight,
            'parts_weight': parts_weight
        }
        
        save_json('weights.json', weights)
        success = "Weights updated successfully!"
        return render_template('admin.html', weights=weights, success=success)
    
    weights = load_json('weights.json')
    return render_template('admin.html', weights=weights)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
