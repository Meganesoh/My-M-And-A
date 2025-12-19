import sqlite3
import csv
import io
from typing import Union, TextIO, Iterable, List, Any


def _quote_ident(name: str) -> str:
    """
    Safely quote SQLite identifiers (table/column names) with double quotes.
    Handles embedded quotes by doubling them, as per SQL standard.
    """
    return '"' + str(name).replace('"', '""') + '"'


def sql_to_csv(database: str, table_name: str) -> str:
    """
    Read an SQLite table and return CSV text with a header row.
    
    Args:
        database: Path to the SQLite database file.
        table_name: Name of the table to export.

    Returns:
        CSV string with '\n' line endings.
        Example: "ColA,ColB,ColC\n1,2,3\n4,5,6"
    """
    conn = sqlite3.connect(database)
    try:
        cur = conn.cursor()
        cur.execute(f"SELECT * FROM {_quote_ident(table_name)}")
        rows = cur.fetchall()
        colnames = [desc[0] for desc in cur.description]

        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(colnames)

        for row in rows:
          
            writer.writerow(["" if v is None else v for v in row])

       
        return out.getvalue().rstrip("\n")
    finally:
        conn.close()


def _ensure_filelike(csv_content: Union[str, TextIO]) -> TextIO:
    """
    Accept either a path string or a file-like object.
    Returns a text-mode file-like object positioned at start.
    """
    if hasattr(csv_content, "read"):
        f = csv_content  
        try:
            f.seek(0)
        except Exception:
            pass
        return f  
    
    return open(str(csv_content), "r", newline="", encoding="utf-8")


def csv_to_sql(csv_content: Union[str, TextIO], database: str, table_name: str) -> None:
    """
    Create (or replace) a table and bulk-insert rows from CSV.

    Args:
        csv_content: File-like object *or* path string for a CSV file.
                     Must include a header row. Commas as separators.
        database: Path to the SQLite database file (will be created if missing).
        table_name: Name of the table to create/insert into.

    Behavior:
        - Drops any existing table with the same name.
        - Creates columns from the CSV header, all as TEXT for maximum compatibility.
        - Inserts each row using parameterized queries.
        - Empty strings are stored as NULL.
    """
    conn = sqlite3.connect(database)
    try:
        with _ensure_filelike(csv_content) as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                raise ValueError("CSV must include a header row.")

            columns: List[str] = [str(c) for c in reader.fieldnames]

            # Build and run DDL
            q_table = _quote_ident(table_name)
            q_cols = ", ".join(f"{_quote_ident(col)} TEXT" for col in columns)

            cur = conn.cursor()
            cur.execute(f"DROP TABLE IF EXISTS {q_table}")
            cur.execute(f"CREATE TABLE {q_table} ({q_cols})")

            # Prepare insert
            placeholders = ", ".join(["?"] * len(columns))
            insert_sql = f"INSERT INTO {q_table} ({', '.join(_quote_ident(c) for c in columns)}) VALUES ({placeholders})"

            # Transaction for SPEED
            cur.execute("BEGIN")
            batch: List[Iterable[Any]] = []
            for row in reader:
                # Preserve column order; convert '' -> none for NULL
                vals = [(None if (v is None or v == "") else v) for v in (row.get(col, "") for col in columns)]
                batch.append(vals)
                
                if len(batch) >= 1000:
                    cur.executemany(insert_sql, batch)
                    batch.clear()
            if batch:
                cur.executemany(insert_sql, batch)
            conn.commit()
    finally:
        conn.close()