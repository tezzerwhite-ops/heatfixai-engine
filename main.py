"""
AI Quoting Engine — FastAPI Application
Complete quote management for UK tradespeople.
"""

import os
import json
import uuid
from datetime import datetime, timedelta
from typing import Optional

from fastapi import FastAPI, Depends, HTTPException, Request, status, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
import stripe

from database import init_db, get_db, SessionLocal
from models import User, Customer, Quote
from schemas import (
    UserSignup, UserLogin, TokenResponse, UserResponse, UserSettingsUpdate,
    CustomerCreate, CustomerUpdate, CustomerResponse,
    QuoteCreateRequest, AIClarifyRequest, QuoteUpdateRequest, QuoteResponse, QuoteListResponse,
)
from auth import (
    hash_password, verify_password, create_access_token, get_current_user,
)
from ai_service import generate_diagnostic_questions, generate_full_quote
from pdf_service import generate_quote_pdf

# --- App Setup ---
app = FastAPI(title="AI Quoting Engine", version="1.0.0")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Ensure required directories exist
os.makedirs(os.path.join(BASE_DIR, "uploads"), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "data"), exist_ok=True)

app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
app.mount("/uploads", StaticFiles(directory=os.path.join(BASE_DIR, "uploads")), name="uploads")

templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# Stripe
stripe.api_key = os.getenv("STRIPE_SECRET_KEY", "")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY", "")
STRIPE_PRICE_ID_BASIC = os.getenv("STRIPE_PRICE_ID_BASIC", "")
STRIPE_PRICE_ID_PRO = os.getenv("STRIPE_PRICE_ID_PRO", "")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")


# --- Startup ---
@app.on_event("startup")
def startup():
    init_db()


# --- Helper Functions ---
def generate_quote_reference(db: Session) -> str:
    """Generate unique quote reference: QT-YYYY-XXXX"""
    year = datetime.utcnow().year
    count = db.query(Quote).filter(Quote.reference.like(f"QT-{year}-%")).count()
    return f"QT-{year}-{count + 1:04d}"


def get_user_context(user: User) -> dict:
    """Helper to get user context for templates."""
    return {
        "user": user,
        "stripe_publishable_key": STRIPE_PUBLISHABLE_KEY,
        "price_id_basic": STRIPE_PRICE_ID_BASIC,
        "price_id_pro": STRIPE_PRICE_ID_PRO,
    }


# ============================================================================
# PUBLIC PAGES (no auth)
# ============================================================================

@app.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    return templates.TemplateResponse("landing.html", {
        "request": request,
    })


@app.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request):
    return templates.TemplateResponse("signup.html", {"request": request})


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


# ============================================================================
# AUTH API
# ============================================================================

@app.post("/api/auth/signup")
async def api_signup(data: UserSignup, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == data.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    if len(data.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")

    trial_end = datetime.utcnow() + timedelta(days=14)

    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        trial_end=trial_end,
        subscription_status="trialing",
        subscription_plan="basic",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(data={"sub": user.id})
    return {"access_token": token, "token_type": "bearer"}


@app.post("/api/auth/login")
async def api_login(data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(data={"sub": user.id})
    return {"access_token": token, "token_type": "bearer"}


# ============================================================================
# APP PAGES (auth required — rendered with JWT cookie approach)
# ============================================================================

@app.get("/app", response_class=HTMLResponse)
async def dashboard_page(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})


@app.get("/app/quote/new", response_class=HTMLResponse)
async def quote_create_page(request: Request):
    return templates.TemplateResponse("quote_create.html", {"request": request})


@app.get("/app/quote/{quote_id}", response_class=HTMLResponse)
async def quote_view_page(request: Request, quote_id: int):
    return templates.TemplateResponse("quote_view.html", {"request": request, "quote_id": quote_id})


@app.get("/app/customers", response_class=HTMLResponse)
async def customers_page(request: Request):
    return templates.TemplateResponse("customers.html", {"request": request})


@app.get("/app/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    return templates.TemplateResponse("settings.html", {"request": request})


@app.get("/app/subscribe", response_class=HTMLResponse)
async def subscribe_page(request: Request):
    return templates.TemplateResponse("subscribe.html", {"request": request})


# ============================================================================
# USER API (auth required)
# ============================================================================

@app.get("/api/user/me", response_model=UserResponse)
async def api_get_me(user: User = Depends(get_current_user)):
    return user


@app.put("/api/user/settings")
async def api_update_settings(
    data: UserSettingsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if data.company_name is not None:
        user.company_name = data.company_name
    if data.default_labour_rate is not None:
        user.default_labour_rate = data.default_labour_rate
    if data.vat_rate is not None:
        user.vat_rate = data.vat_rate
    if data.company_address is not None:
        user.company_address = data.company_address
    if data.company_phone is not None:
        user.company_phone = data.company_phone
    if data.company_email is not None:
        user.company_email = data.company_email
    if data.company_registration is not None:
        user.company_registration = data.company_registration

    db.commit()
    db.refresh(user)
    return {"message": "Settings updated", "user": UserResponse.model_validate(user).model_dump()}


@app.post("/api/user/upload-logo")
async def upload_logo(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")

    ext = os.path.splitext(file.filename)[1] if file.filename else ".png"
    filename = f"logo_{user.id}_{uuid.uuid4().hex[:8]}{ext}"
    filepath = os.path.join(BASE_DIR, "uploads", filename)

    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)

    user.company_logo = f"/uploads/{filename}"
    db.commit()

    return {"message": "Logo uploaded", "logo_url": user.company_logo}


# ============================================================================
# CUSTOMER API
# ============================================================================

@app.get("/api/customers")
async def api_list_customers(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customers = db.query(Customer).filter(Customer.user_id == user.id).order_by(Customer.created_at.desc()).all()
    return [CustomerResponse.model_validate(c).model_dump() for c in customers]


@app.post("/api/customers")
async def api_create_customer(
    data: CustomerCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = Customer(user_id=user.id, **data.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return CustomerResponse.model_validate(customer).model_dump()


@app.put("/api/customers/{customer_id}")
async def api_update_customer(
    customer_id: int,
    data: CustomerUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.user_id == user.id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(customer, key, value)

    db.commit()
    db.refresh(customer)
    return CustomerResponse.model_validate(customer).model_dump()


@app.delete("/api/customers/{customer_id}")
async def api_delete_customer(
    customer_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == customer_id, Customer.user_id == user.id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    db.delete(customer)
    db.commit()
    return {"message": "Customer deleted"}


# ============================================================================
# QUOTE API
# ============================================================================

@app.get("/api/quotes")
async def api_list_quotes(
    status: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Quote).filter(Quote.user_id == user.id)
    if status:
        query = query.filter(Quote.status == status)
    quotes = query.order_by(Quote.created_at.desc()).all()

    results = []
    for q in quotes:
        customer_name = q.customer.name if q.customer else None
        results.append({
            "id": q.id,
            "reference": q.reference,
            "job_title": q.job_title or q.job_description[:60],
            "customer_name": customer_name,
            "status": q.status,
            "total": q.total,
            "created_at": q.created_at.isoformat(),
            "sent_at": q.sent_at.isoformat() if q.sent_at else None,
        })
    return results


@app.post("/api/quotes/create")
async def api_create_quote(
    data: QuoteCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Step 1: Create a quote and get diagnostic questions."""
    reference = generate_quote_reference(db)

    quote = Quote(
        user_id=user.id,
        customer_id=data.customer_id,
        reference=reference,
        job_description=data.job_description,
        job_title=data.job_description[:80],
        vat_rate=user.vat_rate,
        status="draft",
    )
    db.add(quote)
    db.commit()
    db.refresh(quote)

    # Generate AI diagnostic questions
    questions = await generate_diagnostic_questions(data.job_description)

    return {
        "quote_id": quote.id,
        "reference": quote.reference,
        "job_description": quote.job_description,
        "questions": questions,
    }


@app.post("/api/quotes/{quote_id}/clarify")
async def api_clarify_quote(
    quote_id: int,
    data: AIClarifyRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Step 2: Submit answers and get the full quote breakdown."""
    quote = db.query(Quote).filter(Quote.id == quote_id, Quote.user_id == user.id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")

    # Save Q&A
    qa_pairs = []
    for a in data.answers:
        qa_pairs.append({"question": a.question, "answer": a.answer})
    quote.ai_questions = qa_pairs

    # Generate full quote
    result = await generate_full_quote(
        job_description=quote.job_description,
        answers=qa_pairs,
        company_name=user.company_name,
        labour_rate=user.default_labour_rate,
        vat_rate=user.vat_rate,
    )

    # Update quote
    quote.job_title = result["job_title"]
    quote.line_items = result["line_items"]
    quote.labour_items = result["labour_items"]
    quote.materials_items = result["materials_items"]
    quote.total_labour = result["total_labour"]
    quote.total_materials = result["total_materials"]
    quote.subtotal = result["subtotal"]
    quote.vat_rate = user.vat_rate
    quote.vat_amount = result["vat_amount"]
    quote.total = result["total"]
    quote.terms = result["terms"]
    quote.valid_until_days = result["valid_until_days"]
    quote.ai_raw_response = json.dumps(result)

    db.commit()
    db.refresh(quote)

    return QuoteResponse.model_validate(quote).model_dump()


@app.get("/api/quotes/{quote_id}")
async def api_get_quote(
    quote_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quote = db.query(Quote).filter(Quote.id == quote_id, Quote.user_id == user.id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")

    resp = QuoteResponse.model_validate(quote).model_dump()
    resp["customer_name"] = quote.customer.name if quote.customer else None
    return resp


@app.put("/api/quotes/{quote_id}")
async def api_update_quote(
    quote_id: int,
    data: QuoteUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quote = db.query(Quote).filter(Quote.id == quote_id, Quote.user_id == user.id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")

    update_data = data.model_dump(exclude_unset=True)

    if "line_items" in update_data and update_data["line_items"] is not None:
        # Recalculate totals from line items
        line_items = update_data["line_items"]
        total_labour = sum(item.get("total", 0) for item in line_items if item.get("category") == "labour")
        total_materials = sum(item.get("total", 0) for item in line_items if item.get("category") == "materials")
        subtotal = total_labour + total_materials
        vat_amount = round(subtotal * (quote.vat_rate / 100), 2)

        update_data["total_labour"] = total_labour
        update_data["total_materials"] = total_materials
        update_data["subtotal"] = subtotal
        update_data["vat_amount"] = vat_amount
        update_data["total"] = subtotal + vat_amount

    for key, value in update_data.items():
        if value is not None:
            setattr(quote, key, value)

    db.commit()
    db.refresh(quote)
    return QuoteResponse.model_validate(quote).model_dump()


@app.delete("/api/quotes/{quote_id}")
async def api_delete_quote(
    quote_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quote = db.query(Quote).filter(Quote.id == quote_id, Quote.user_id == user.id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")
    db.delete(quote)
    db.commit()
    return {"message": "Quote deleted"}


@app.put("/api/quotes/{quote_id}/status")
async def api_update_quote_status(
    quote_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update quote status based on body."""
    from fastapi import Body
    # We need to read the raw body, let's use a simpler approach
    pass


@app.post("/api/quotes/{quote_id}/send")
async def api_send_quote(
    quote_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mark quote as sent."""
    quote = db.query(Quote).filter(Quote.id == quote_id, Quote.user_id == user.id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")

    quote.status = "sent"
    quote.sent_at = datetime.utcnow()
    db.commit()
    db.refresh(quote)
    return {"message": "Quote marked as sent", "status": quote.status}


@app.put("/api/quotes/{quote_id}/status-update")
async def api_status_update(
    quote_id: int,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update quote status (sent, viewed, accepted, declined)."""
    quote = db.query(Quote).filter(Quote.id == quote_id, Quote.user_id == user.id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")

    body = await request.json()
    new_status = body.get("status", "")
    if new_status not in ["draft", "sent", "viewed", "accepted", "declined"]:
        raise HTTPException(status_code=400, detail="Invalid status")

    quote.status = new_status
    now = datetime.utcnow()
    if new_status == "sent":
        quote.sent_at = now
    elif new_status == "viewed":
        quote.viewed_at = now
    elif new_status == "accepted":
        quote.accepted_at = now
    elif new_status == "declined":
        quote.declined_at = now

    db.commit()
    return {"message": f"Quote status updated to {new_status}", "status": new_status}


@app.post("/api/quotes/{quote_id}/reminder")
async def api_send_reminder(
    quote_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Send a follow-up reminder for a quote."""
    quote = db.query(Quote).filter(Quote.id == quote_id, Quote.user_id == user.id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")

    if quote.status != "sent":
        raise HTTPException(status_code=400, detail="Can only remind for sent quotes")

    quote.reminder_count += 1
    quote.last_reminder_at = datetime.utcnow()
    db.commit()

    return {
        "message": f"Reminder #{quote.reminder_count} logged",
        "reminder_count": quote.reminder_count,
    }


@app.get("/api/quotes/{quote_id}/pdf")
async def api_download_quote_pdf(
    quote_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download quote as PDF."""
    quote = db.query(Quote).filter(Quote.id == quote_id, Quote.user_id == user.id).first()
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")

    quote_data = {
        "reference": quote.reference,
        "job_title": quote.job_title,
        "job_description": quote.job_description,
        "line_items": quote.line_items,
        "labour_items": quote.labour_items,
        "materials_items": quote.materials_items,
        "total_labour": quote.total_labour,
        "total_materials": quote.total_materials,
        "subtotal": quote.subtotal,
        "vat_rate": quote.vat_rate,
        "vat_amount": quote.vat_amount,
        "total": quote.total,
        "terms": quote.terms,
        "valid_until_days": quote.valid_until_days,
        "created_at": quote.created_at,
        "customer_name": quote.customer.name if quote.customer else None,
    }

    logo_path = None
    if user.company_logo:
        logo_path = os.path.join(BASE_DIR, user.company_logo.lstrip("/"))

    pdf_bytes = generate_quote_pdf(
        quote=quote_data,
        company_name=user.company_name or "Trade Professional",
        company_address=user.company_address or "",
        company_phone=user.company_phone or "",
        company_email=user.company_email or "",
        company_registration=user.company_registration or "",
        logo_path=logo_path,
    )

    filename = f"Quote_{quote.reference}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ============================================================================
# STRIPE API
# ============================================================================

@app.post("/api/stripe/create-checkout-session")
async def create_checkout_session(
    request: Request,
    user: User = Depends(get_current_user),
):
    """Create Stripe Checkout Session for subscription."""
    body = await request.json()
    plan = body.get("plan", "basic")
    price_id = STRIPE_PRICE_ID_BASIC if plan == "basic" else STRIPE_PRICE_ID_PRO

    if not price_id:
        raise HTTPException(status_code=500, detail="Stripe price ID not configured")

    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            line_items=[{"price": price_id, "quantity": 1}],
            mode="subscription",
            success_url=f"{BASE_URL}/app?subscribed=true",
            cancel_url=f"{BASE_URL}/app/subscribe?canceled=true",
            customer_email=user.email,
            metadata={"user_id": str(user.id)},
        )
        return {"url": checkout_session.url}
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/stripe/webhook")
async def stripe_webhook(request: Request):
    """Handle Stripe webhook events."""
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, STRIPE_WEBHOOK_SECRET)
    except (ValueError, stripe.error.SignatureVerificationError):
        raise HTTPException(status_code=400, detail="Invalid signature")

    db = SessionLocal()
    try:
        if event["type"] == "checkout.session.completed":
            session = event["data"]["object"]
            user_id = int(session.get("metadata", {}).get("user_id", 0))
            if user_id:
                user = db.query(User).filter(User.id == user_id).first()
                if user:
                    user.subscription_status = "active"
                    user.stripe_customer_id = session.get("customer", "")
                    subscription = stripe.Subscription.retrieve(session["subscription"])
                    price_id = subscription["items"]["data"][0]["price"]["id"]
                    if price_id == STRIPE_PRICE_ID_PRO:
                        user.subscription_plan = "pro"
                    else:
                        user.subscription_plan = "basic"
                    db.commit()

        elif event["type"] == "customer.subscription.updated":
            subscription = event["data"]["object"]
            customer_id = subscription["customer"]
            user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
            if user:
                status = subscription["status"]
                user.subscription_status = status
                if status == "past_due":
                    user.subscription_status = "past_due"
                db.commit()

        elif event["type"] == "customer.subscription.deleted":
            subscription = event["data"]["object"]
            customer_id = subscription["customer"]
            user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
            if user:
                user.subscription_status = "canceled"
                db.commit()

    finally:
        db.close()

    return {"status": "ok"}


@app.get("/api/stripe/portal")
async def create_portal_session(
    user: User = Depends(get_current_user),
):
    """Create Stripe Customer Portal session."""
    if not user.stripe_customer_id:
        raise HTTPException(status_code=400, detail="No Stripe customer found")

    try:
        portal_session = stripe.billing_portal.Session.create(
            customer=user.stripe_customer_id,
            return_url=f"{BASE_URL}/app/settings",
        )
        return {"url": portal_session.url}
    except stripe.error.StripeError as e:
        raise HTTPException(status_code=400, detail=str(e))


# Need the io import for PDF
import io


# Run with: uvicorn main:app --reload
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
