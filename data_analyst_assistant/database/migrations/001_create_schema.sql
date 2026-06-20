-- ============================================
-- 自然语言数据分析助手 - 数据库Schema
-- ============================================

-- 扩展
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 尝试创建vector扩展（pgvector），如果不可用则后续使用text类型存储嵌入向量
DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS vector;
    RAISE NOTICE 'vector扩展已创建，嵌入向量将使用vector类型存储';
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'vector扩展不可用，嵌入向量将使用text类型存储';
END $$;

-- ============================================
-- 一、业务数据表（维度建模 - 星型模型）
-- ============================================

-- 1. 时间维度表
CREATE TABLE IF NOT EXISTS dim_date (
    date_id INTEGER PRIMARY KEY,
    date DATE NOT NULL,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    week INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    is_weekend BOOLEAN DEFAULT false,
    is_holiday BOOLEAN DEFAULT false
);

-- 2. 地区维度表
CREATE TABLE IF NOT EXISTS dim_region (
    region_id SERIAL PRIMARY KEY,
    region_code VARCHAR(20) UNIQUE NOT NULL,
    region_name VARCHAR(50) NOT NULL,
    province VARCHAR(50) NOT NULL,
    city VARCHAR(50) NOT NULL,
    district VARCHAR(50),
    level VARCHAR(20) NOT NULL,
    parent_id INTEGER REFERENCES dim_region(region_id)
);

-- 3. 产品维度表
CREATE TABLE IF NOT EXISTS dim_product (
    product_id SERIAL PRIMARY KEY,
    product_code VARCHAR(50) UNIQUE NOT NULL,
    product_name VARCHAR(100) NOT NULL,
    category VARCHAR(50) NOT NULL,
    sub_category VARCHAR(50),
    brand VARCHAR(50),
    unit VARCHAR(20) DEFAULT '件',
    price NUMERIC(12, 2) NOT NULL,
    cost NUMERIC(12, 2),
    status VARCHAR(20) DEFAULT 'active'
);

-- 4. 客户维度表
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id SERIAL PRIMARY KEY,
    customer_code VARCHAR(50) UNIQUE NOT NULL,
    customer_name VARCHAR(100) NOT NULL,
    customer_type VARCHAR(30) NOT NULL,
    level VARCHAR(20),
    gender VARCHAR(10),
    age_group VARCHAR(20),
    phone VARCHAR(20),
    email VARCHAR(100),
    city VARCHAR(50),
    register_date DATE
);

-- 5. 销售事实表
CREATE TABLE IF NOT EXISTS fact_sales (
    sales_id BIGSERIAL PRIMARY KEY,
    order_no VARCHAR(50) NOT NULL,
    date_id INTEGER NOT NULL REFERENCES dim_date(date_id),
    region_id INTEGER NOT NULL REFERENCES dim_region(region_id),
    product_id INTEGER NOT NULL REFERENCES dim_product(product_id),
    customer_id INTEGER REFERENCES dim_customer(customer_id),
    quantity INTEGER NOT NULL DEFAULT 0,
    unit_price NUMERIC(12, 2) NOT NULL,
    amount NUMERIC(14, 2) NOT NULL,
    discount NUMERIC(14, 2) DEFAULT 0,
    profit NUMERIC(14, 2),
    sales_channel VARCHAR(30),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_fact_sales_date ON fact_sales(date_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_region ON fact_sales(region_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_product ON fact_sales(product_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_customer ON fact_sales(customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_sales_order ON fact_sales(order_no);

-- ============================================
-- 二、元数据管理表（供系统使用）
-- ============================================

-- 表元数据
CREATE TABLE IF NOT EXISTS meta_tables (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(100) UNIQUE NOT NULL,
    table_type VARCHAR(20) NOT NULL,
    description TEXT NOT NULL,
    business_meaning TEXT,
    is_fact_table BOOLEAN DEFAULT false,
    primary_key VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 字段元数据
CREATE TABLE IF NOT EXISTS meta_columns (
    id SERIAL PRIMARY KEY,
    table_name VARCHAR(100) NOT NULL,
    column_name VARCHAR(100) NOT NULL,
    data_type VARCHAR(50) NOT NULL,
    description TEXT NOT NULL,
    business_meaning TEXT,
    is_dimension BOOLEAN DEFAULT false,
    is_metric BOOLEAN DEFAULT false,
    is_primary_key BOOLEAN DEFAULT false,
    is_foreign_key BOOLEAN DEFAULT false,
    ref_table VARCHAR(100),
    ref_column VARCHAR(100),
    aggregation_type VARCHAR(20),
    unit VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(table_name, column_name)
);

-- 业务指标定义
CREATE TABLE IF NOT EXISTS meta_metrics (
    id SERIAL PRIMARY KEY,
    metric_code VARCHAR(100) UNIQUE NOT NULL,
    metric_name VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    formula TEXT NOT NULL,
    metric_type VARCHAR(20) NOT NULL,
    unit VARCHAR(20),
    data_source TEXT,
    aggregation VARCHAR(20),
    related_tables TEXT[],
    related_columns TEXT[],
    synonyms TEXT[],
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 业务维度定义
CREATE TABLE IF NOT EXISTS meta_dimensions (
    id SERIAL PRIMARY KEY,
    dimension_code VARCHAR(100) UNIQUE NOT NULL,
    dimension_name VARCHAR(100) NOT NULL,
    description TEXT NOT NULL,
    dimension_type VARCHAR(20) NOT NULL,
    data_source TEXT,
    related_tables TEXT[],
    related_columns TEXT[],
    synonyms TEXT[],
    hierarchy_level INTEGER DEFAULT 1,
    parent_dimension VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 表关系定义
CREATE TABLE IF NOT EXISTS meta_table_relations (
    id SERIAL PRIMARY KEY,
    source_table VARCHAR(100) NOT NULL,
    source_column VARCHAR(100) NOT NULL,
    target_table VARCHAR(100) NOT NULL,
    target_column VARCHAR(100) NOT NULL,
    relation_type VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 示例问句库
-- 根据是否安装vector扩展，动态决定embedding_vector列的类型
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector') THEN
        EXECUTE 'CREATE TABLE IF NOT EXISTS meta_example_queries (
            id SERIAL PRIMARY KEY,
            question TEXT NOT NULL,
            intent VARCHAR(50),
            metrics TEXT[],
            dimensions TEXT[],
            filters TEXT[],
            target_sql TEXT,
            chart_type VARCHAR(30),
            embedding_vector vector(1536),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )';
    ELSE
        EXECUTE 'CREATE TABLE IF NOT EXISTS meta_example_queries (
            id SERIAL PRIMARY KEY,
            question TEXT NOT NULL,
            intent VARCHAR(50),
            metrics TEXT[],
            dimensions TEXT[],
            filters TEXT[],
            target_sql TEXT,
            chart_type VARCHAR(30),
            embedding_vector TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )';
    END IF;
END $$;

-- ============================================
-- 三、系统运行时表
-- ============================================

-- 会话记录表
CREATE TABLE IF NOT EXISTS sys_sessions (
    session_id VARCHAR(100) PRIMARY KEY,
    user_id VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    context_data JSONB,
    status VARCHAR(20) DEFAULT 'active'
);

-- 对话历史表
CREATE TABLE IF NOT EXISTS sys_chat_history (
    id BIGSERIAL PRIMARY KEY,
    session_id VARCHAR(100) NOT NULL REFERENCES sys_sessions(session_id),
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    intent VARCHAR(50),
    sql_query TEXT,
    result_data JSONB,
    chart_config JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 查询缓存表
CREATE TABLE IF NOT EXISTS sys_query_cache (
    cache_key VARCHAR(255) PRIMARY KEY,
    sql_query TEXT NOT NULL,
    result_data JSONB,
    result_count INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP NOT NULL
);
