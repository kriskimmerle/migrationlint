-- Bad migration with multiple issues

-- ML001: Destructive DROP operations
DROP TABLE old_users;
ALTER TABLE accounts DROP COLUMN legacy_id;

-- ML002: NOT NULL without DEFAULT
ALTER TABLE users ADD COLUMN email VARCHAR(255) NOT NULL;

-- ML003: ALTER operations that could lock
ALTER TABLE large_transactions ADD COLUMN processed_at TIMESTAMP;
ALTER TABLE orders MODIFY COLUMN status VARCHAR(50);

-- ML004: Foreign key without index
ALTER TABLE posts ADD CONSTRAINT fk_user 
    FOREIGN KEY (user_id) REFERENCES users(id);

-- ML005: Rename operations
ALTER TABLE products RENAME TO items;
ALTER TABLE customers RENAME COLUMN name TO full_name;

-- ML006: Data type change
ALTER TABLE payments ALTER COLUMN amount TYPE INTEGER;

-- ML010: ENUM modification
CREATE TYPE order_status AS ENUM ('pending', 'shipped', 'delivered');
ALTER TYPE user_role ADD VALUE 'super_admin';
