"""Bad Alembic migration with multiple issues"""

from alembic import op
import sqlalchemy as sa

# Revision identifiers
revision = 'bad001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # ML001: DROP operations
    op.drop_table('old_sessions')
    op.drop_column('users', 'legacy_field')
    
    # ML002: NOT NULL without default
    op.add_column('users', 
        sa.Column('email', sa.String(255), nullable=False)
    )
    
    # ML003: ALTER operations
    op.alter_column('products', 'price',
        existing_type=sa.DECIMAL(),
        type_=sa.FLOAT(),
        existing_nullable=True
    )
    
    # ML005: Rename
    op.rename_table('customers', 'clients')
    
    # ML006: Type change
    op.alter_column('orders', 'quantity',
        type_=sa.String(50),
        existing_type=sa.Integer()
    )
    
    # ML009: Raw SQL execution
    op.execute("UPDATE users SET status = 'active'")
    op.execute("DELETE FROM temp_data WHERE created_at < NOW() - INTERVAL '30 days'")


# ML008: Missing downgrade function (or empty one)
def downgrade():
    pass
