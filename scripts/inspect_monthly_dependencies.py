#!/usr/bin/env python3
"""Print read-only table and FK metadata for month-scoped MPFM data."""
import argparse
import json
import sqlite3


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    args = parser.parse_args()
    conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    rows = []
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        if any(token in name.lower() for token in ("sep", "recon", "card", "campaign", "measurement", "file_import", "validation")):
            columns = [r[1] for r in conn.execute(f'PRAGMA table_info("{name}")')]
            fks = [dict(zip(("id", "seq", "table", "from", "to", "on_update", "on_delete", "match"), r)) for r in conn.execute(f'PRAGMA foreign_key_list("{name}")')]
            rows.append({"table": name, "columns": columns, "foreign_keys": fks})
    conn.close()
    print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
