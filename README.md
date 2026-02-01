# migrationlint

**Database migration safety checker** - Catch dangerous patterns in SQL and Python migrations before they cause downtime.

Zero dependencies. Pure Python stdlib. Single file.

## Why?

Database migrations can be risky. A single `ALTER TABLE` on a large table can lock it for hours. Adding a `NOT NULL` column without a default will fail on existing rows. Dropping a column loses data permanently.

`migrationlint` scans your migration files (SQL, Alembic, Django) and flags dangerous patterns **before** they hit production.

## Installation

```bash
# Clone and use directly
git clone https://github.com/kriskimmerle/migrationlint.git
cd migrationlint
chmod +x migrationlint.py
./migrationlint.py --help

# Or copy the single file anywhere
curl -O https://raw.githubusercontent.com/kriskimmerle/migrationlint/main/migrationlint.py
chmod +x migrationlint.py
```

## Usage

```bash
# Check a single migration file
./migrationlint.py migrations/0001_add_users.sql

# Check all migrations in a directory
./migrationlint.py migrations/

# Recursive scan
./migrationlint.py -r alembic/versions/

# CI mode: exit 1 if issues found
./migrationlint.py --check migrations/

# JSON output for tooling
./migrationlint.py --format json migrations/

# Only show errors
./migrationlint.py --quiet migrations/

# Ignore specific rules
./migrationlint.py --ignore ML007 --ignore ML003 migrations/

# List all rules
./migrationlint.py --list-rules
```

## Supported Formats

- **SQL** files (`.sql`) - Direct SQL migrations
- **Alembic** migrations (`.py`) - SQLAlchemy schema migrations
- **Django** migrations (`.py`) - Django ORM migrations

Auto-detects framework based on file content.

## Rules

### ML001: DROP COLUMN / DROP TABLE
**Severity:** ERROR  
Destructive operations that cause permanent data loss.

```sql
-- ❌ Bad
DROP TABLE old_users;
ALTER TABLE accounts DROP COLUMN legacy_id;
```

### ML002: NOT NULL without DEFAULT
**Severity:** ERROR  
Adding a NOT NULL column without a default locks the table and fails on existing rows.

```sql
-- ❌ Bad
ALTER TABLE users ADD COLUMN email VARCHAR(255) NOT NULL;

-- ✓ Good
ALTER TABLE users ADD COLUMN email VARCHAR(255) DEFAULT 'unknown@example.com' NOT NULL;
```

### ML003: ALTER on large tables
**Severity:** WARNING  
Operations like `ADD COLUMN`, `CHANGE TYPE` on large tables can lock for extended periods.

```python
# ❌ Risky on large tables
op.add_column('orders', sa.Column('tracking_id', sa.String(100)))
```

### ML004: Missing FK index
**Severity:** WARNING  
Foreign keys without indexes cause slow joins and deletes.

```sql
-- ❌ Bad
ALTER TABLE posts ADD CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id);

-- ✓ Good
CREATE INDEX idx_posts_user_id ON posts(user_id);
ALTER TABLE posts ADD CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id);
```

### ML005: Rename column/table
**Severity:** WARNING  
Renaming breaks application code if not deployed in lockstep.

```sql
-- ❌ Risky
ALTER TABLE customers RENAME TO clients;
```

### ML006: Data type change
**Severity:** ERROR  
Changing column types can lose data (e.g., `VARCHAR` to `INT`).

```python
# ❌ Bad
op.alter_column('orders', 'quantity', type_=sa.String(50))
```

### ML007: Multiple schema changes in one migration
**Severity:** INFO  
Too many operations in one migration makes rollback risky.

### ML008: Missing downgrade/reverse
**Severity:** WARNING  
Alembic migrations should have a working `downgrade()` function.

```python
# ❌ Bad
def downgrade():
    pass

# ✓ Good
def downgrade():
    op.drop_column('users', 'email')
```

### ML009: Raw SQL without transaction
**Severity:** WARNING  
Executing raw SQL (especially `UPDATE`/`DELETE`) should be in a transaction.

```python
# ⚠️ Risky
op.execute("DELETE FROM temp_data WHERE created_at < NOW() - INTERVAL '30 days'")
```

### ML010: Enum modification
**Severity:** WARNING  
Adding/removing enum values can be tricky across databases (especially PostgreSQL).

## Examples

See the `examples/` directory for sample migrations:

- `good_migration.sql` / `bad_migration.sql` - SQL examples
- `good_alembic.py` / `bad_alembic.py` - Alembic examples  
- `good_django.py` / `bad_django.py` - Django examples

## CI Integration

```yaml
# GitHub Actions
- name: Lint migrations
  run: |
    python migrationlint.py --check migrations/
```

```bash
# Pre-commit hook
#!/bin/bash
python migrationlint.py --check --quiet migrations/ || exit 1
```

## Limitations

- **Heuristic-based**: Uses regex and AST parsing, not a full SQL parser
- **Database-agnostic**: Some rules may not apply to all databases
- **Large table detection**: Can't determine table size, flags all ALTERs as potential risks
- **False positives**: May flag safe operations in some contexts

When in doubt, review the findings manually. This tool helps catch common mistakes, not replace human judgment.

## License

MIT License - see LICENSE file

## Contributing

Issues and PRs welcome at https://github.com/kriskimmerle/migrationlint

## Author

Built by [@kriskimmerle](https://github.com/kriskimmerle)
