"""add stock to products

Revision ID: d248866bbe7f
Revises: 598c67bf4ed6
Create Date: 2026-12-03 15:10:49.635262

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd248866bbe7f'
down_revision: Union[str, Sequence[str], None] = '598c67bf4ed6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Добавляем поле stock в products."""
    op.add_column(
        'products',
        sa.Column('stock', sa.Integer(), nullable=False, server_default='0')
    )
    op.create_check_constraint(
        'ck_products_stock_non_negative',
        'products',
        'stock >= 0'
    )


def downgrade() -> None:
    """Удаляем поле stock."""
    op.drop_constraint('ck_products_stock_non_negative', 'products', type_='check')
    op.drop_column('products', 'stock')
