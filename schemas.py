from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


# --- Auth ---
class UserSignup(BaseModel):
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- User / Settings ---
class UserSettingsUpdate(BaseModel):
    company_name: Optional[str] = None
    default_labour_rate: Optional[float] = None
    vat_rate: Optional[float] = None
    company_address: Optional[str] = None
    company_phone: Optional[str] = None
    company_email: Optional[str] = None
    company_registration: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    email: str
    company_name: str
    default_labour_rate: float
    vat_rate: float
    company_address: str
    company_phone: str
    company_email: str
    company_registration: str
    subscription_status: str
    subscription_plan: str
    trial_end: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Customer ---
class CustomerCreate(BaseModel):
    name: str
    email: str = ""
    phone: str = ""
    address: str = ""
    notes: str = ""


class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None


class CustomerResponse(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    address: str
    notes: str
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Quote ---
class QuoteCreateRequest(BaseModel):
    job_description: str
    customer_id: Optional[int] = None


class AIQuestion(BaseModel):
    question: str
    answer: str = ""


class AIClarifyRequest(BaseModel):
    quote_id: int
    job_description: str
    answers: List[AIQuestion] = []


class LineItem(BaseModel):
    description: str
    category: str = "labour"  # labour, materials
    quantity: float = 1.0
    unit_price: float = 0.0
    total: float = 0.0


class QuoteUpdateRequest(BaseModel):
    job_title: Optional[str] = None
    customer_id: Optional[int] = None
    line_items: Optional[List[LineItem]] = None
    labour_items: Optional[List[dict]] = None
    materials_items: Optional[List[dict]] = None
    total_labour: Optional[float] = None
    total_materials: Optional[float] = None
    subtotal: Optional[float] = None
    vat_rate: Optional[float] = None
    vat_amount: Optional[float] = None
    total: Optional[float] = None
    terms: Optional[str] = None
    valid_until_days: Optional[int] = None
    status: Optional[str] = None


class QuoteResponse(BaseModel):
    id: int
    reference: str
    job_title: str
    job_description: str
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    status: str
    line_items: Optional[list] = None
    labour_items: Optional[list] = None
    materials_items: Optional[list] = None
    total_labour: float
    total_materials: float
    subtotal: float
    vat_rate: float
    vat_amount: float
    total: float
    terms: str
    valid_until_days: int
    ai_questions: Optional[list] = None
    created_at: datetime
    updated_at: datetime
    sent_at: Optional[datetime] = None
    viewed_at: Optional[datetime] = None
    accepted_at: Optional[datetime] = None
    declined_at: Optional[datetime] = None
    reminder_count: int
    follow_up_notes: str

    model_config = {"from_attributes": True}


class QuoteListResponse(BaseModel):
    id: int
    reference: str
    job_title: str
    customer_name: Optional[str] = None
    status: str
    total: float
    created_at: datetime
    sent_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
