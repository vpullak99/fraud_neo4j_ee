import duckdb 
from src.config import DUCK_DIR, PROJECT_ROOT, ensure_data_dirs

def get_connection() -> duckdb.DuckDBPyConnection:
    ensure_data_dirs()
    db_path = f"{DUCK_DIR}main.duckdb"
    conn = duckdb.connect(database=db_path, read_only=False)
    return conn

def init_conn(): 
    conn = get_connection()
    return conn

def create_spot(): 
    conn = init_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS spot (
            symbol TEXT,
            date DATE,
            open FLOAT,
            high FLOAT,
            low FLOAT,
            close FLOAT,
            volume BIGINT,
            PRIMARY KEY (symbol, date)
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_spot_symbol_date ON spot(symbol, date);")

    def create_options_chain(): 
        conn = init_conn() 
        conn.execute("""
            CREATE TABLE IF NOT EXISTS options_chain (
                symbol TEXT,
                date DATE,
                expiry DATE,
                strike FLOAT,
                option_type VARCHAR,
                bid FLOAT,
                ask FLOAT,
                last FLOAT,
                implied_volume BIGINT,
                open_interest BIGINT,
                volume BIGINT,
                PRIMARY KEY (symbol, date, expiry, strike, option_type)
            );
        """)