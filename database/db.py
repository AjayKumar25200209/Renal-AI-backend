
import os
import uuid
from datetime import date, datetime, time
import psycopg
from dotenv import load_dotenv
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    Time,
    UniqueConstraint,
    create_engine,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.engine import URL


# --------------------------------------------------
# 1. LOAD DATABASE CONFIGURATION
# --------------------------------------------------

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME", "renal_ai")

if not DB_PASSWORD:
    raise ValueError("DB_PASSWORD is missing from the .env file")


# --------------------------------------------------
# 2. DATABASE CONNECTION URL
# --------------------------------------------------

DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME,
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)


# --------------------------------------------------
# 3. CREATE DATABASE IF IT DOES NOT EXIST
# --------------------------------------------------

def create_database():
    try:
        with psycopg.connect(
            dbname="postgres",
            user=DB_USER,
            password=DB_PASSWORD,
            host=DB_HOST,
            port=DB_PORT,
            autocommit=True,
        ) as connection:

            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM pg_database WHERE datname = %s",
                    (DB_NAME,),
                )

                database_exists = cursor.fetchone()

                if database_exists:
                    print(f"Database '{DB_NAME}' already exists.")
                else:
                    # Database names are quoted safely as SQL identifiers.
                    from psycopg import sql

                    cursor.execute(
                        sql.SQL("CREATE DATABASE {}").format(
                            sql.Identifier(DB_NAME)
                        )
                    )

                    print(f"Database '{DB_NAME}' created successfully.")

    except Exception as error:
        raise RuntimeError(
            f"Could not create or access database '{DB_NAME}': {error}"
        ) from error


# --------------------------------------------------
# 4. SQLALCHEMY BASE
# --------------------------------------------------

class Base(DeclarativeBase):
    pass


def generate_public_id(prefix: str) -> str:
    """Generate a unique, readable public ID."""
    return f"{prefix}-{uuid.uuid4().hex[:12].upper()}"


# --------------------------------------------------
# 5. ORGANIZATIONS TABLE
# --------------------------------------------------

class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    public_id: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False,
        default=lambda: generate_public_id("ORG")
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    organization_type: Mapped[str] = mapped_column(
        String(30), nullable=False
    )
    email: Mapped[str | None] = mapped_column(
        String(255), unique=True
    )
    phone: Mapped[str | None] = mapped_column(
        String(30), unique=True
    )
    address: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "organization_type IN ('HOSPITAL', 'DIALYSIS_CENTER')",
            name="ck_organizations_type",
        ),
    )


# --------------------------------------------------
# 6. USERS TABLE
# --------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    public_id: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False,
        default=lambda: generate_public_id("USR")
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(
        String(255), unique=True
    )
    phone: Mapped[str | None] = mapped_column(
        String(30), unique=True
    )
    password_hash: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


# --------------------------------------------------
# 7. ROLES TABLE
# --------------------------------------------------

class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    public_id: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False,
        default=lambda: generate_public_id("ROL")
    )
    name: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text)


# --------------------------------------------------
# 8. USER ROLES TABLE
# --------------------------------------------------

class UserRole(Base):
    __tablename__ = "user_roles"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    public_id: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False,
        default=lambda: generate_public_id("URO")
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=False
    )
    role_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("roles.id"), nullable=False
    )
    organization_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("organizations.id")
    )
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "role_id",
            "organization_id",
            name="uq_user_role_organization",
        ),
    )


# --------------------------------------------------
# 9. PATIENTS TABLE
# --------------------------------------------------

class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    public_id: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False,
        default=lambda: generate_public_id("PAT")
    )
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    date_of_birth: Mapped[Date | None] = mapped_column(Date)
    gender: Mapped[str | None] = mapped_column(String(30))
    phone: Mapped[str | None] = mapped_column(String(30))
    emergency_contact: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


# --------------------------------------------------
# 10. ORGANIZATION PATIENTS TABLE
# --------------------------------------------------

class OrganizationPatient(Base):
    __tablename__ = "organization_patients"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    public_id: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False,
        default=lambda: generate_public_id("OPR")
    )
    patient_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("patients.id"), nullable=False
    )
    organization_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("organizations.id"), nullable=False
    )
    registration_date: Mapped[Date] = mapped_column(
        Date, nullable=False, server_default=func.current_date()
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="ACTIVE"
    )
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "patient_id",
            "organization_id",
            name="uq_patient_organization",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE')",
            name="ck_organization_patients_status",
        ),
    )


# --------------------------------------------------
# 11. BOOKINGS TABLE
# --------------------------------------------------

class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True
    )
    public_id: Mapped[str] = mapped_column(
        String(30), unique=True, nullable=False,
        default=lambda: generate_public_id("BKG")
    )
    patient_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("patients.id"), nullable=False
    )
    organization_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("organizations.id"), nullable=False
    )
    appointment_date: Mapped[Date] = mapped_column(
        Date, nullable=False
    )
    start_time: Mapped[Time] = mapped_column(
        Time, nullable=False
    )
    end_time: Mapped[Time] = mapped_column(
        Time, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING"
    )
    created_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id")
    )
    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'CONFIRMED', 'CANCELLED', "
            "'COMPLETED', 'RESCHEDULED')",
            name="ck_bookings_status",
        ),
        CheckConstraint(
            "end_time > start_time",
            name="ck_bookings_time_range",
        ),
    )


# --------------------------------------------------
# 12. CREATE ALL TABLES
# --------------------------------------------------

def create_tables():
    try:
        Base.metadata.create_all(bind=engine)
        print("All RENAL AI tables created successfully.")

    except Exception as error:
        raise RuntimeError(
            f"Could not create database tables: {error}"
        ) from error


# --------------------------------------------------
# 13. INITIALIZE DATABASE
# --------------------------------------------------

def initialize_database():
    print("Starting RENAL AI database setup...")

    create_database()
    create_tables()

    print("RENAL AI database setup completed.")


if __name__ == "__main__":
    initialize_database()
