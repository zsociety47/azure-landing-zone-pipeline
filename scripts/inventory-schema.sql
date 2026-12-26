-- Schema for the inventory tracker. Safe to run twice.
-- Sale id is unique. Stock cannot go below zero.

IF OBJECT_ID(N'dbo.products', N'U') IS NULL
BEGIN
  CREATE TABLE dbo.products (
    product_id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    name NVARCHAR(100) NOT NULL,
    stock INT NOT NULL,
    minimum INT NOT NULL,
    CONSTRAINT ck_products_stock CHECK (stock >= 0),
    CONSTRAINT ck_products_minimum CHECK (minimum >= 0)
  );
END;

IF OBJECT_ID(N'dbo.sales', N'U') IS NULL
BEGIN
  CREATE TABLE dbo.sales (
    sale_id NVARCHAR(64) NOT NULL PRIMARY KEY,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_sales_created DEFAULT SYSUTCDATETIME(),
    CONSTRAINT fk_sales_product FOREIGN KEY (product_id) REFERENCES dbo.products(product_id),
    CONSTRAINT ck_sales_quantity CHECK (quantity > 0)
  );
END;

IF OBJECT_ID(N'dbo.shipments', N'U') IS NULL
BEGIN
  CREATE TABLE dbo.shipments (
    shipment_id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    created_at DATETIME2 NOT NULL CONSTRAINT df_shipments_created DEFAULT SYSUTCDATETIME(),
    CONSTRAINT fk_shipments_product FOREIGN KEY (product_id) REFERENCES dbo.products(product_id),
    CONSTRAINT ck_shipments_quantity CHECK (quantity > 0)
  );
END;
