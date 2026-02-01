"""Good Alembic migration - safe operations"""

from alembic import op
import sqlalchemy as sa

# Revision identifiers
revision = 'good001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Safe: Add nullable column
    op.add_column('users',
        sa.Column('last_login', sa.DateTime(), nullable=True)
    )
    
    # Safe: Add column with server default
    op.add_column('posts',
        sa.Column('view_count', sa.Integer(), nullable=False, server_default='0')
    )
    
    # Safe: Create index
    op.create_index('idx_users_email', 'users', ['email'])
    
    # Safe: Add constraint
    op.create_check_constraint(
        'chk_users_age',
        'users',
        'age >= 0'
    )


def downgrade():
    # Proper downgrade implementation
    op.drop_constraint('chk_users_age', 'users')
    op.drop_index('idx_users_email', 'users')
    op.drop_column('posts', 'view_count')
    op.drop_column('users', 'last_login')
