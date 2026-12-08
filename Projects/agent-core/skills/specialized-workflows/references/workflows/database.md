---
name: database
title: Database development
summary: schema changes, migrations, queries, indexes and data integrity
triggers: database, db, migration, migrations, schema, table, column, index, foreign key, constraint, sql, query, queries, orm, eloquent, django orm, prisma, seed, seeder, n+1, transaction, postgres, postgresql, mysql, mariadb, sqlite
stacks: sql, php-laravel, django, node, wordpress
min_mode: standard
---

# Database development

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
A schema change, a migration, a new or changed query, an index, or a data fix.

## Preconditions
- The database engine and the migration tool are known (stack note, `sql.md`).
- Work runs against a local or test database only. A production connection is never part of a task.
- A migration that changes or deletes existing data is `risky` (Observer first).

## Tools
Read, Grep, Edit; the project's migration and test commands against a non-production database.

## Steps
1. Read the current schema from the migrations or schema file, not from a live database.
2. Write the migration in the project's tool, with a down/reverse step. Destructive changes (drop a
   column or table, change a type) only when the request asks, after a backup step in the plan.
3. For large tables prefer expand-then-contract (add, backfill, switch, remove later) over one
   locking change.
4. Queries: parameterised; through the ORM where the project uses it; indexes for new foreign keys
   and for the filter the request names.
5. Run the migration up and down locally when the project has a test database.

## Acceptance criteria (template)
- The migration [name] creates/changes [tables, columns] and reverses cleanly (down step present).
- No data loss: existing rows in [table] keep [columns]; destructive steps only as requested, after
  a backup step.
- Integrity: [foreign keys, unique constraints, not-null] enforce [rule].
- Performance: [query] uses an index on [columns]; no N+1 in [code path].
- Queries are parameterised; no string-built SQL with user input.
- Tests touching [models] pass on a non-production database.

## Verification
- Registered checks: the project's test command for the affected tests; `git diff --stat`.
- The Judge reads the migration (up and down), the model and query changes, and greps for raw SQL
  built from variables.

## Stop conditions
- It needs production access or a production dump: BLOCKED.
- Table sizes or downtime limits are unknown for a locking change: ASK_USER.
- The down step cannot restore data: state it, and the task is `risky` with the user's decision.

## Rollback
Down migration; restore from the backup step for destructive changes; expand-contract keeps the old
path until the switch.
