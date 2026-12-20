from alembic import context
from backend.db import engine, Base, SCHEMA

with engine.begin() as c:
    c.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS " + SCHEMA)
    context.configure(connection=c, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
