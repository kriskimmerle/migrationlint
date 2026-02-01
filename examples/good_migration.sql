-- Good migration - safe operations

-- Add column with DEFAULT to avoid locking
ALTER TABLE users ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- Add nullable column (safe)
ALTER TABLE posts ADD COLUMN excerpt TEXT NULL;

-- Create index for foreign key
CREATE INDEX idx_posts_user_id ON posts(user_id);

-- Add foreign key with existing index
ALTER TABLE posts ADD CONSTRAINT fk_posts_user 
    FOREIGN KEY (user_id) REFERENCES users(id);

-- Safe index creation
CREATE INDEX CONCURRENTLY idx_orders_created_at ON orders(created_at);

-- Add constraint that doesn't lock
ALTER TABLE products ADD CONSTRAINT chk_price CHECK (price > 0);
