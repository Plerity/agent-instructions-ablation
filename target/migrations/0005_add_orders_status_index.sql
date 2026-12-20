-- migrate:up
CREATE INDEX idx_orders_status ON orders (status);

-- migrate:down
DROP INDEX idx_orders_status;
