-- FoodRun OLTP database: what the app writes. Debezium reads its WAL (CDC).
CREATE TABLE restaurants (
  restaurant_id INT PRIMARY KEY,
  name          TEXT NOT NULL,
  city          TEXT NOT NULL,
  cuisine       TEXT NOT NULL,
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE customers (
  customer_id INT PRIMARY KEY,
  name        TEXT NOT NULL,
  email       TEXT NOT NULL,
  city        TEXT NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL,
  updated_at  TIMESTAMPTZ NOT NULL
);

CREATE TABLE orders (
  order_id      BIGINT PRIMARY KEY,
  customer_id   INT NOT NULL REFERENCES customers,
  restaurant_id INT NOT NULL REFERENCES restaurants,
  amount        NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
  status        TEXT NOT NULL CHECK (status IN ('placed', 'delivered', 'cancelled', 'refunded')),
  placed_at     TIMESTAMPTZ NOT NULL,
  updated_at    TIMESTAMPTZ NOT NULL
);
CREATE INDEX orders_placed_at ON orders (placed_at);

-- Full before-images on update/delete, so CDC consumers see old values too.
ALTER TABLE customers REPLICA IDENTITY FULL;
ALTER TABLE orders REPLICA IDENTITY FULL;

-- Debezium uses this publication (pgoutput plugin, built into Postgres 10+).
CREATE PUBLICATION foodrun_pub FOR TABLE restaurants, customers, orders;
