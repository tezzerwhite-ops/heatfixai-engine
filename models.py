import datetime
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    company_name = Column(String, default="")
    company_logo = Column(String, default="")
    default_labour_rate = Column(Float, default=45.0)  # £/hour
    vat_rate = Column(Float, default=20.0)  # percentage
    company_address = Column(Text, default="")
    company_phone = Column(String, default="")
    company_email = Column(String, default="")
    company_registration = Column(String, default="")  # Company reg number

    # Stripe
    stripe_customer_id = Column(String, default="")
    subscription_status = Column(String, default="trialing")  # trialing, active, past_due, canceled, inactive
    subscription_plan = Column(String, default="")  # basic, pro
    trial_end = Column(DateTime, nullable=True)
    subscription_end = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    # Relationships
    customers = relationship("Customer", back_populates="user", cascade="all, delete-orphan")
    quotes = relationship("Quote", back_populates="user", cascade="all, delete-orphan")


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String, nullable=False)
    email = Column(String, default="")
    phone = Column(String, default="")
    address = Column(Text, default="")
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    user = relationship("User", back_populates="customers")
    quotes = relationship("Quote", back_populates="customer")


class Quote(Base):
    __tablename__ = "quotes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    reference = Column(String, unique=True, index=True)  # e.g., QT-2024-0001

    # Job details
    job_description = Column(Text, default="")
    job_title = Column(String, default="")

    # AI conversation
    ai_questions = Column(JSON, default=list)  # [{question, answer}, ...]
    ai_raw_response = Column(Text, default="")

    # Quote breakdown (JSON for flexibility)
    line_items = Column(JSON, default=list)  # [{description, category, quantity, unit_price, total}, ...]
    labour_items = Column(JSON, default=list)  # [{description, hours, rate, total}, ...]
    materials_items = Column(JSON, default=list)  # [{description, supplier, quantity, unit_price, total}, ...]

    # Financials
    total_labour = Column(Float, default=0.0)
    total_materials = Column(Float, default=0.0)
    subtotal = Column(Float, default=0.0)
    vat_rate = Column(Float, default=20.0)
    vat_amount = Column(Float, default=0.0)
    total = Column(Float, default=0.0)

    # Terms
    terms = Column(Text, default="")
    valid_until_days = Column(Integer, default=30)

    # Status tracking
    status = Column(String, default="draft")  # draft, sent, viewed, accepted, declined
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    sent_at = Column(DateTime, nullable=True)
    viewed_at = Column(DateTime, nullable=True)
    accepted_at = Column(DateTime, nullable=True)
    declined_at = Column(DateTime, nullable=True)

    # Follow-up
    reminder_count = Column(Integer, default=0)
    last_reminder_at = Column(DateTime, nullable=True)
    follow_up_notes = Column(Text, default="")

    user = relationship("User", back_populates="quotes")
    customer = relationship("Customer", back_populates="quotes")
