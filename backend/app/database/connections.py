import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError


# ==========================================================
# LOAD ENVIRONMENT VARIABLES
# ==========================================================

env_path = Path(__file__).resolve().parents[2] / ".env"
if os.path.exists(env_path):
    load_dotenv(env_path, override=True)
else:
    load_dotenv(override=True)


# ==========================================================
# DATABASE CONFIGURATION
# ==========================================================

DB_SERVER = os.getenv("DB_SERVER")
DB_PORT = os.getenv("DB_PORT", "1433")
DB_DATABASE = os.getenv("DB_DATABASE")

DB_DRIVER = os.getenv(
    "DB_DRIVER",
    "ODBC Driver 17 for SQL Server",
)

DB_TRUSTED_CONNECTION = (
    os.getenv(
        "DB_TRUSTED_CONNECTION",
        "yes",
    )
    .strip()
    .lower()
    == "yes"
)

DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")


# ==========================================================
# VALIDATE CONFIGURATION
# ==========================================================

def validate_database_config() -> None:
    """
    Validate required database configuration.
    """

    if not DB_SERVER:
        raise ValueError(
            "DB_SERVER is missing in .env"
        )

    if not DB_PORT:
        raise ValueError(
            "DB_PORT is missing in .env"
        )

    if not DB_DATABASE:
        raise ValueError(
            "DB_DATABASE is missing in .env"
        )

    if not DB_DRIVER:
        raise ValueError(
            "DB_DRIVER is missing in .env"
        )

    # SQL Server Authentication
    if not DB_TRUSTED_CONNECTION:

        if not DB_USER:
            raise ValueError(
                "DB_USER is missing in .env"
            )

        if not DB_PASSWORD:
            raise ValueError(
                "DB_PASSWORD is missing in .env"
            )


# ==========================================================
# CREATE SQLALCHEMY ENGINE
# ==========================================================

def create_db_engine():
    """
    Create a SQLAlchemy engine for Microsoft SQL Server.

    Uses:
        SQLAlchemy
            ↓
        pyodbc
            ↓
        ODBC Driver 17
            ↓
        SQL Server
    """

    validate_database_config()

    # ------------------------------------------------------
    # Windows Authentication
    # ------------------------------------------------------

    if DB_TRUSTED_CONNECTION:

        connection_url = URL.create(
            drivername="mssql+pyodbc",
            host=DB_SERVER,
            port=int(DB_PORT),
            database=DB_DATABASE,
            query={
                "driver": DB_DRIVER,
                "Trusted_Connection": "yes",
                "TrustServerCertificate": "yes",
            },
        )

    # ------------------------------------------------------
    # SQL Server Authentication
    # ------------------------------------------------------

    else:

        connection_url = URL.create(
            drivername="mssql+pyodbc",
            username=DB_USER,
            password=DB_PASSWORD,
            host=DB_SERVER,
            port=int(DB_PORT),
            database=DB_DATABASE,
            query={
                "driver": DB_DRIVER,
                "TrustServerCertificate": "yes",
            },
        )

    engine = create_engine(
        connection_url,
        pool_pre_ping=True,
        pool_recycle=1800,
        connect_args={"timeout": 60},
    )

    return engine


# ==========================================================
# TEST DATABASE CONNECTION
# ==========================================================

def test_database_connection() -> bool:
    """
    Test the SQL Server connection.

    Returns:
        True  -> connection successful
        False -> connection failed
    """

    try:

        print("\n==========================================")
        print("SQL SERVER CONNECTION TEST")
        print("==========================================")

        print(f"Server   : {DB_SERVER}")
        print(f"Port     : {DB_PORT}")
        print(f"Database : {DB_DATABASE}")
        print(f"Driver   : {DB_DRIVER}")
        print(
            f"Authentication : "
            f"{'Windows' if DB_TRUSTED_CONNECTION else 'SQL Server'}"
        )
        print(
            f"User     : "
            f"{DB_USER if DB_USER else '(Windows Account)'}"
        )

        engine = create_db_engine()

        # --------------------------------------------------
        # Test connection
        # --------------------------------------------------

        with engine.connect() as connection:

            result = connection.execute(
                text(
                    """
                    SELECT
                        @@SERVERNAME AS server_name,
                        DB_NAME() AS database_name,
                        SUSER_SNAME() AS login_name,
                        GETDATE() AS server_time
                    """
                )
            )

            row = result.fetchone()

        print("\n[SUCCESS] SQL Server connection successful!")
        print("------------------------------------------")
        print(f"Server     : {row.server_name}")
        print(f"Database   : {row.database_name}")
        print(f"Login      : {row.login_name}")
        print(f"Server Time: {row.server_time}")
        print("------------------------------------------")

        return True

    except SQLAlchemyError as exc:

        print("\n[FAILED] SQL Server connection failed.")
        print("------------------------------------------")
        print(exc)
        print("------------------------------------------")

        return False

    except Exception as exc:

        print("\n[ERROR] Database configuration error.")
        print("------------------------------------------")
        print(exc)
        print("------------------------------------------")

        return False


# ==========================================================
# POSTGRESQL DATABASE CONFIGURATION (CHAT HISTORY)
# ==========================================================

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_DB = os.getenv("POSTGRES_DB", "ssl_mis_ai")
POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")


def create_postgres_engine():
    """
    Create a SQLAlchemy engine for PostgreSQL (Chat History).
    """
    connection_url = URL.create(
        drivername="postgresql+psycopg2",
        username=POSTGRES_USER,
        password=POSTGRES_PASSWORD,
        host=POSTGRES_HOST,
        port=int(POSTGRES_PORT),
        database=POSTGRES_DB,
    )

    engine = create_engine(
        connection_url,
        pool_pre_ping=True,
        pool_recycle=1800,
    )

    return engine


def test_postgres_connection() -> bool:
    """
    Test the PostgreSQL connection.
    """
    try:
        engine = create_postgres_engine()
        with engine.connect() as connection:
            result = connection.execute(text("SELECT version(), current_database()"))
            row = result.fetchone()
            print("PostgreSQL connection successful!")
            print(f"Database: {row[1]}")
            return True
    except Exception as exc:
        print("PostgreSQL connection failed:", exc)
        return False


# ==========================================================
# MAIN
# ==========================================================

if __name__ == "__main__":
    test_database_connection()
    test_postgres_connection()