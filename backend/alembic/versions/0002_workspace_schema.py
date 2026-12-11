"""workspace schema extension

Revision ID: ad7e2f3_0002
Revises: 0001_initial
Create Date: 2026-12-11

"""

import sqlalchemy as sa

from alembic import op

# role enum used by workspace_member and workspaces
role_enum = sa.Enum("owner", "admin", "editor", "viewer", name="workspace_role")
role_enum.create(op.get_bind(), checkfirst=True)

# extend workspaces: add description
op.add_column("workspaces", sa.Column("description", sa.String(500), nullable=True))
