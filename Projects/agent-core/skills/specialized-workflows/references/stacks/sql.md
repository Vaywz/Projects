# Stack note: SQL databases

Detected by: migration folders (`database/migrations/`, `migrations/`, `alembic.ini`), an ORM schema
(`prisma/schema.prisma`), `*.sql` schema files at the top level, or a database service in the compose
file (MySQL, MariaDB, PostgreSQL).
A project skill or `.claude/rules/` file for this database comes first.

- Read the schema from migrations or the schema file, never from a live database.
- MySQL/MariaDB: `ALTER TABLE` may lock large tables; mind `utf8mb4` and collations.
- PostgreSQL: `CREATE INDEX CONCURRENTLY` outside a transaction for large tables; transactional DDL.
- SQLite: limited `ALTER TABLE`; tests may run on it while production does not.
- Always: parameterised queries, indexes on foreign keys and named filters, a reversible migration.
- Never connect a task to a production database.
