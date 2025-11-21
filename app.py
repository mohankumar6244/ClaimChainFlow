from flask import Flask, render_template, request, redirect, url_for, jsonify
import json
import re
from datetime import datetime

app = Flask(__name__)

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

def optimize_vendor_selection(claim_type, description, location, urgency):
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
    
    delay_risk = recommended_vendor['estimated_days'] > 7 if recommended_vendor else False
    cost_risk = recommended_vendor['estimated_cost'] > 2500 if recommended_vendor else False
    
    return {
        'recommended_vendor': recommended_vendor,
        'all_vendors': vendor_scores,
        'parts_needed': parts_needed,
        'delay_risk': delay_risk,
        'cost_risk': cost_risk
    }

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
        
        optimization_result = optimize_vendor_selection(claim_type, description, location, urgency)
        
        claims = load_json('claims_db.json')
        claim_id = len(claims) + 1
        
        new_claim = {
            'claim_id': claim_id,
            'claim_type': claim_type,
            'description': description,
            'location': location,
            'urgency': urgency,
            'status': 'pending',
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'recommended_vendor': optimization_result['recommended_vendor'],
            'all_vendors': optimization_result['all_vendors'],
            'parts_needed': optimization_result['parts_needed'],
            'delay_risk': optimization_result['delay_risk'],
            'cost_risk': optimization_result['cost_risk']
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
    app.run(host='0.0.0.0', port=5000, debug=True)
