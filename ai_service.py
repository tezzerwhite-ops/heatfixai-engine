"""
AI Quote Generation Service
Uses OpenAI API to generate diagnostic questions and full quote breakdowns
for UK tradespeople.
"""

import json
from typing import List, Dict

# Zero-API quote engine — template-based, £0 cost, no dependencies.


async def generate_diagnostic_questions(job_description: str, trade_type: str = "general") -> List[str]:
    """Return smart template questions based on job description keywords — no API call."""
    # Template-based: fast, free, reliable
    desc = job_description.lower()
    questions = []
    
    if any(w in desc for w in ["boiler","heating","radiator","gas"]):
        questions.append("What type of boiler is currently installed (combi, system, or conventional)?")
        questions.append("Is the property occupied during the work?")
    if any(w in desc for w in ["bathroom","shower","toilet","basin"]):
        questions.append("Is this a full replacement or partial upgrade?")
        questions.append("Do you have any specific tile or fixture preferences?")
    if any(w in desc for w in ["electrical","wiring","socket","light","fuse"]):
        questions.append("What is the age of the existing wiring?")
        questions.append("Are there any access restrictions to the fuse board?")
    if any(w in desc for w in ["kitchen","counter","cupboard","appliance"]):
        questions.append("Will appliances need to be disconnected and reconnected?")
        questions.append("Do you have a preference for worktop material?")
    if any(w in desc for w in ["roof","loft","insulation","gutter"]):
        questions.append("What is the approximate roof area in square metres?")
        questions.append("Is scaffolding required for access?")
    
    # Always add these
    questions.append("What is the preferred start date or timeline?")
    questions.append("Are there any parking or access restrictions at the property?")
    questions.append("Do you have a budget range in mind for this work?")
    
    return questions[:5]  # Max 5 questions


async def generate_full_quote(
    job_description: str,
    answers: List[Dict[str, str]],
    company_name: str = "",
    labour_rate: float = 45.0,
    vat_rate: float = 20.0,
) -> dict:
    """Generate quote breakdown using templates — no API call, £0 cost."""
    # Estimate labour hours from job description length and keywords
    desc = job_description.lower()
    estimated_hours = 4.0  # default half-day
    if any(w in desc for w in ["full","complete","rewire","replace all"]):
        estimated_hours = 16.0
    elif any(w in desc for w in ["multiple","several","various"]):
        estimated_hours = 8.0
    
    labour_total = round(estimated_hours * labour_rate, 2)
    materials_estimate = round(labour_total * 0.6, 2)  # Materials ~60% of labour
    subtotal = round(labour_total + materials_estimate, 2)
    vat_amount = round(subtotal * (vat_rate / 100), 2)
    total = round(subtotal + vat_amount, 2)
    
    title = job_description[:80].strip()
    if len(job_description) > 80:
        title += "..."

    return {
        "job_title": title,
        "labour_items": [
            {"description": f"Labour — {job_description[:60]}", "hours": estimated_hours, "rate": labour_rate, "total": labour_total}
        ],
        "materials_items": [
            {"description": "Materials (estimate — to be confirmed on site survey)", "supplier": "Various UK suppliers", "quantity": 1, "unit_price": materials_estimate, "total": materials_estimate}
        ],
        "line_items": [
            {"description": f"Labour ({estimated_hours} hours @ £{labour_rate}/hr)", "category": "labour", "quantity": estimated_hours, "unit_price": labour_rate, "total": labour_total},
            {"description": "Materials (estimate)", "category": "materials", "quantity": 1, "unit_price": materials_estimate, "total": materials_estimate},
        ],
        "total_labour": labour_total,
        "total_materials": materials_estimate,
        "subtotal": subtotal,
        "vat_amount": vat_amount,
        "total": total,
        "terms": f"Payment due within 30 days of invoice date. All prices include VAT at {vat_rate:.0f}%. This quotation is valid for 30 days. Materials pricing is an estimate and will be confirmed after site survey.",
        "valid_until_days": 30,
    }
