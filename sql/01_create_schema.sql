-- =====================================================================
-- Olist Data Warehouse : star schema (olist_dw)
-- Run in pgAdmin Query Tool connected to database: olist_analytics
-- =====================================================================
DROP SCHEMA IF EXISTS olist_dw CASCADE;
CREATE SCHEMA olist_dw;
SET search_path TO olist_dw;

-- ---------------------------- DIMENSIONS -----------------------------
CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY,          -- YYYYMMDD
    date            DATE NOT NULL UNIQUE,
    year            SMALLINT,
    quarter         SMALLINT,
    month           SMALLINT,
    month_name      VARCHAR(10),
    year_month      CHAR(7),
    week_of_year    SMALLINT,
    day_of_week     SMALLINT,                     -- 1 = Monday
    day_name        VARCHAR(10),
    is_weekend      SMALLINT
);

CREATE TABLE dim_customer (
    customer_unique_id       VARCHAR(32) PRIMARY KEY,
    customer_zip_code_prefix INTEGER,
    customer_city            TEXT,
    customer_state           CHAR(2),
    first_order_date         TIMESTAMP,
    last_order_date          TIMESTAMP,
    n_orders                 SMALLINT,
    lat                      DOUBLE PRECISION,
    lng                      DOUBLE PRECISION,
    is_repeat                SMALLINT
);

CREATE TABLE dim_product (
    product_id                 VARCHAR(32) PRIMARY KEY,
    product_category_name      TEXT,
    product_name_length        SMALLINT,
    product_description_length INTEGER,
    product_photos_qty         SMALLINT,
    product_weight_g           NUMERIC(10,2),
    product_length_cm          NUMERIC(8,2),
    product_height_cm          NUMERIC(8,2),
    product_width_cm           NUMERIC(8,2),
    category                   TEXT NOT NULL,
    product_volume_cm3         NUMERIC(14,2)
);

CREATE TABLE dim_seller (
    seller_id              VARCHAR(32) PRIMARY KEY,
    seller_zip_code_prefix INTEGER,
    seller_city            TEXT,
    seller_state           CHAR(2),
    lat                    DOUBLE PRECISION,
    lng                    DOUBLE PRECISION
);

-- ------------------------------ FACTS --------------------------------
CREATE TABLE fact_orders (
    order_id                      VARCHAR(32) PRIMARY KEY,
    customer_id                   VARCHAR(32) NOT NULL,
    order_status                  VARCHAR(20),
    order_purchase_timestamp      TIMESTAMP NOT NULL,
    order_approved_at             TIMESTAMP,
    order_delivered_carrier_date  TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP,
    customer_unique_id            VARCHAR(32) NOT NULL REFERENCES dim_customer(customer_unique_id),
    delivery_days                 DOUBLE PRECISION,
    estimated_days                DOUBLE PRECISION,
    delay_days                    DOUBLE PRECISION,
    approval_hours                DOUBLE PRECISION,
    is_delivered                  SMALLINT,
    is_late                       SMALLINT,
    date_key                      INTEGER NOT NULL REFERENCES dim_date(date_key),
    in_analysis_window            SMALLINT,
    dq_timestamp_issue            SMALLINT,
    n_items                       SMALLINT,
    n_sellers                     SMALLINT,
    items_value                   NUMERIC(12,2),
    freight_value                 NUMERIC(12,2),
    payment_value                 NUMERIC(12,2),
    n_payments                    SMALLINT,
    max_installments              SMALLINT,
    main_payment_type             VARCHAR(20),
    review_score                  SMALLINT,
    has_items                     SMALLINT
);

CREATE TABLE fact_order_items (
    order_id                 VARCHAR(32) NOT NULL REFERENCES fact_orders(order_id),
    order_item_id            SMALLINT    NOT NULL,
    product_id               VARCHAR(32) NOT NULL REFERENCES dim_product(product_id),
    seller_id                VARCHAR(32) NOT NULL REFERENCES dim_seller(seller_id),
    shipping_limit_date      TIMESTAMP,
    price                    NUMERIC(12,2),
    freight_value            NUMERIC(12,2),
    customer_unique_id       VARCHAR(32) REFERENCES dim_customer(customer_unique_id),
    order_status             VARCHAR(20),
    order_purchase_timestamp TIMESTAMP,
    date_key                 INTEGER REFERENCES dim_date(date_key),
    in_analysis_window       SMALLINT,
    item_total               NUMERIC(12,2),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE fact_payments (
    order_id             VARCHAR(32) NOT NULL REFERENCES fact_orders(order_id),
    payment_sequential   SMALLINT    NOT NULL,
    payment_type         VARCHAR(20),
    payment_installments SMALLINT,
    payment_value        NUMERIC(12,2),
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE TABLE fact_reviews (
    review_id               VARCHAR(32) NOT NULL,
    order_id                VARCHAR(32) NOT NULL REFERENCES fact_orders(order_id),
    review_score            SMALLINT,
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TIMESTAMP,
    review_answer_timestamp TIMESTAMP,
    has_comment             SMALLINT,
    comment_length          INTEGER,
    response_hours          DOUBLE PRECISION,
    PRIMARY KEY (review_id, order_id)
);

-- ----------------------------- INDEXES -------------------------------
-- (PKs are indexed automatically; index the FK / filter columns)
CREATE INDEX ix_orders_customer   ON fact_orders (customer_unique_id);
CREATE INDEX ix_orders_date       ON fact_orders (date_key);
CREATE INDEX ix_orders_status     ON fact_orders (order_status);
CREATE INDEX ix_items_product     ON fact_order_items (product_id);
CREATE INDEX ix_items_seller      ON fact_order_items (seller_id);
CREATE INDEX ix_items_customer    ON fact_order_items (customer_unique_id);
CREATE INDEX ix_items_date        ON fact_order_items (date_key);
CREATE INDEX ix_reviews_order     ON fact_reviews (order_id);
CREATE INDEX ix_customer_state    ON dim_customer (customer_state);
CREATE INDEX ix_product_category  ON dim_product (category);