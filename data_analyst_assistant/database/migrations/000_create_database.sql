-- ============================================
-- 数据库初始化脚本 - 000
-- 创建数据库和用户（需要用超级用户执行，如postgres）
-- ============================================

-- 创建数据库
SELECT 'CREATE DATABASE data_analyst'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'data_analyst')\gexec

-- 连接到目标数据库
\c data_analyst

-- 创建扩展
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
