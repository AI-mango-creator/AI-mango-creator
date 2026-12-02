CREATE TABLE IF NOT EXISTS experience_offers (
    product_id TEXT PRIMARY KEY REFERENCES experience_products(id),
    offer TEXT NOT NULL CHECK(json_valid(offer)),
    sources TEXT NOT NULL CHECK(json_valid(sources))
);
