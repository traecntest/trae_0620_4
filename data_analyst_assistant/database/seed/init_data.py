"""
数据初始化脚本
自动完成：创建数据库 -> 执行建表SQL -> 生成测试数据：维度表、事实表、元数据
"""
import os
import sys
import random
import psycopg2
from psycopg2 import sql
from datetime import date, timedelta
from decimal import Decimal

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, BASE_DIR)
from config.settings import config


def get_db_connection(database=None):
    db_config = config.DATABASE_CONFIG.copy()
    if database:
        db_config['database'] = database
    try:
        conn = psycopg2.connect(**db_config)
        return conn
    except psycopg2.OperationalError as e:
        if 'does not exist' in str(e) or '不存在' in str(e):
            print(f"数据库 '{config.DATABASE_CONFIG['database']}' 不存在，正在自动创建...")
            auto_create_database()
            return psycopg2.connect(**config.DATABASE_CONFIG)
        else:
            print(f"\n连接数据库失败: {e}")
            print("\n请检查:")
            print("  1. PostgreSQL服务是否已启动")
            print("  2. .env文件中的数据库连接配置是否正确")
            print("  3. 用户名和密码是否正确")
            sys.exit(1)


def auto_create_database():
    """自动创建数据库"""
    db_config = config.DATABASE_CONFIG.copy()
    db_config['database'] = 'postgres'
    db_name = config.DATABASE_CONFIG['database']

    try:
        conn = psycopg2.connect(**db_config)
        conn.autocommit = True
        cur = conn.cursor()

        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
        if cur.fetchone() is None:
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
            print(f"数据库 '{db_name}' 创建成功")
        else:
            print(f"数据库 '{db_name}' 已存在")

        cur.close()
        conn.close()

        print("正在创建数据表结构...")
        schema_file = os.path.join(BASE_DIR, 'database', 'migrations', '001_create_schema.sql')
        if os.path.exists(schema_file):
            conn = psycopg2.connect(**config.DATABASE_CONFIG)
            conn.autocommit = True
            cur = conn.cursor()
            with open(schema_file, 'r', encoding='utf-8') as f:
                sql_content = f.read()
            cur.execute(sql_content)
            cur.close()
            conn.autocommit = False
            conn.close()
            print("数据表结构创建成功")
        else:
            print(f"警告: 未找到Schema文件 {schema_file}")

    except Exception as e:
        print(f"创建数据库失败: {e}")
        raise


def init_dim_date(conn):
    """初始化时间维度表 - 过去2年的数据"""
    print("正在初始化时间维度表...")
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM dim_date")
    count = cur.fetchone()[0]
    if count > 0:
        print(f"时间维度表已有 {count} 条数据，跳过")
        cur.close()
        return

    start_date = date.today() - timedelta(days=730)
    end_date = date.today()
    current = start_date

    batch_data = []
    while current <= end_date:
        date_id = int(current.strftime('%Y%m%d'))
        year = current.year
        quarter = (current.month - 1) // 3 + 1
        month = current.month
        week = current.isocalendar()[1]
        day_of_week = current.weekday()
        day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        month_names = ['January', 'February', 'March', 'April', 'May', 'June',
                       'July', 'August', 'September', 'October', 'November', 'December']
        is_weekend = day_of_week >= 5

        batch_data.append((
            date_id, current, year, quarter, month, week,
            day_of_week, day_names[day_of_week], month_names[month - 1],
            is_weekend, False
        ))
        current += timedelta(days=1)

    cur.executemany("""
        INSERT INTO dim_date (date_id, date, year, quarter, month, week,
                              day_of_week, day_name, month_name, is_weekend, is_holiday)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """, batch_data)

    conn.commit()
    print(f"时间维度表初始化完成，共 {len(batch_data)} 条数据")
    cur.close()


def init_dim_region(conn):
    """初始化地区维度表 - 华东区主要城市"""
    print("正在初始化地区维度表...")
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM dim_region")
    count = cur.fetchone()[0]
    if count > 0:
        print(f"地区维度表已有 {count} 条数据，跳过")
        cur.close()
        return

    regions = [
        # 华东大区
        ('E001', '华东区', '', '', '', 'region', None),
        # 省份
        ('E001001', '上海市', '上海市', '', '', 'province', None),
        ('E001002', '江苏省', '江苏省', '', '', 'province', None),
        ('E001003', '浙江省', '浙江省', '', '', 'province', None),
        ('E001004', '安徽省', '安徽省', '', '', 'province', None),
        # 城市 - 上海
        ('E001001001', '上海市', '上海市', '上海市', '', 'city', 2),
        # 城市 - 江苏
        ('E001002001', '南京市', '江苏省', '南京市', '', 'city', 3),
        ('E001002002', '苏州市', '江苏省', '苏州市', '', 'city', 3),
        ('E001002003', '无锡市', '江苏省', '无锡市', '', 'city', 3),
        ('E001002004', '常州市', '江苏省', '常州市', '', 'city', 3),
        ('E001002005', '南通市', '江苏省', '南通市', '', 'city', 3),
        # 城市 - 浙江
        ('E001003001', '杭州市', '浙江省', '杭州市', '', 'city', 4),
        ('E001003002', '宁波市', '浙江省', '宁波市', '', 'city', 4),
        ('E001003003', '温州市', '浙江省', '温州市', '', 'city', 4),
        ('E001003004', '嘉兴市', '浙江省', '嘉兴市', '', 'city', 4),
        ('E001003005', '绍兴市', '浙江省', '绍兴市', '', 'city', 4),
        # 城市 - 安徽
        ('E001004001', '合肥市', '安徽省', '合肥市', '', 'city', 5),
        ('E001004002', '芜湖市', '安徽省', '芜湖市', '', 'city', 5),
        ('E001004003', '蚌埠市', '安徽省', '蚌埠市', '', 'city', 5),
    ]

    for code, name, province, city, district, level, parent_idx in regions:
        if parent_idx is not None:
            parent_code = regions[parent_idx][0]
            cur.execute(
                "SELECT region_id FROM dim_region WHERE region_code = %s",
                (parent_code,)
            )
            parent_id = cur.fetchone()[0]
        else:
            parent_id = None

        cur.execute("""
            INSERT INTO dim_region (region_code, region_name, province, city, district, level, parent_id)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (code, name, province or name, city or name, district, level, parent_id))

    conn.commit()
    print(f"地区维度表初始化完成")
    cur.close()


def init_dim_product(conn):
    """初始化产品维度表"""
    print("正在初始化产品维度表...")
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM dim_product")
    count = cur.fetchone()[0]
    if count > 0:
        print(f"产品维度表已有 {count} 条数据，跳过")
        cur.close()
        return

    products = [
        # 电子产品
        ('P001', '智能手机Pro', '电子产品', '手机', 'TechBrand', '台', 4999, 3200),
        ('P002', '智能手机Lite', '电子产品', '手机', 'TechBrand', '台', 2999, 1800),
        ('P003', '平板电脑12寸', '电子产品', '平板', 'TechBrand', '台', 3599, 2200),
        ('P004', '笔记本电脑', '电子产品', '电脑', 'TechBrand', '台', 6999, 4500),
        ('P005', '无线耳机', '电子产品', '配件', 'AudioTech', '副', 599, 200),
        ('P006', '智能手表', '电子产品', '穿戴', 'TechBrand', '只', 1299, 500),
        # 家电
        ('P007', '智能电视55寸', '家电', '电视', 'HomeTV', '台', 2999, 1800),
        ('P008', '智能电视65寸', '家电', '电视', 'HomeTV', '台', 4999, 3000),
        ('P009', '空调1.5匹', '家电', '空调', 'CoolAir', '台', 3299, 1800),
        ('P010', '冰箱双门', '家电', '冰箱', 'CoolAir', '台', 2599, 1500),
        ('P011', '洗衣机滚筒', '家电', '洗衣机', 'CleanTech', '台', 2899, 1600),
        # 服装
        ('P012', '男士T恤', '服装', '上衣', 'Fashion', '件', 199, 60),
        ('P013', '女士连衣裙', '服装', '裙子', 'Fashion', '件', 399, 120),
        ('P014', '运动鞋', '服装', '鞋类', 'SportBrand', '双', 599, 180),
        ('P015', '牛仔裤', '服装', '裤子', 'Fashion', '条', 299, 90),
        # 食品饮料
        ('P016', '纯净水500ml', '食品饮料', '饮料', 'WaterBrand', '瓶', 2, 0.5),
        ('P017', '牛奶纯牛奶1L', '食品饮料', '乳制品', 'MilkBrand', '盒', 12, 5),
        ('P018', '饼干礼盒', '食品饮料', '零食', 'SnackBrand', '盒', 68, 25),
        ('P019', '茶叶礼盒', '食品饮料', '茶叶', 'TeaBrand', '盒', 298, 100),
        ('P020', '咖啡粉', '食品饮料', '咖啡', 'CoffeeBrand', '袋', 88, 30),
    ]

    for code, name, category, sub_cat, brand, unit, price, cost in products:
        cur.execute("""
            INSERT INTO dim_product (product_code, product_name, category, sub_category,
                                     brand, unit, price, cost, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'active')
        """, (code, name, category, sub_cat, brand, unit, price, cost))

    conn.commit()
    print(f"产品维度表初始化完成，共 {len(products)} 条数据")
    cur.close()


def init_dim_customer(conn):
    """初始化客户维度表"""
    print("正在初始化客户维度表...")
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM dim_customer")
    count = cur.fetchone()[0]
    if count > 0:
        print(f"客户维度表已有 {count} 条数据，跳过")
        cur.close()
        return

    customer_types = ['个人客户', '企业客户', '会员客户', 'VIP客户']
    levels = ['普通', '银卡', '金卡', '钻石']
    genders = ['男', '女']
    age_groups = ['18-25', '26-35', '36-45', '46-55', '55+']
    cities = ['上海市', '南京市', '苏州市', '无锡市', '杭州市', '宁波市', '合肥市']

    for i in range(1, 201):
        code = f"C{i:05d}"
        name = f"客户{i:04d}"
        ctype = random.choice(customer_types)
        level = random.choice(levels)
        gender = random.choice(genders)
        age_group = random.choice(age_groups)
        city = random.choice(cities)
        register_date = date.today() - timedelta(days=random.randint(30, 700))

        cur.execute("""
            INSERT INTO dim_customer (customer_code, customer_name, customer_type, level,
                                      gender, age_group, phone, email, city, register_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            code, name, ctype, level, gender, age_group,
            f"138{random.randint(10000000, 99999999)}",
            f"customer{code}@example.com",
            city, register_date
        ))

    conn.commit()
    print("客户维度表初始化完成，共 200 条数据")
    cur.close()


def init_fact_sales(conn):
    """初始化销售事实表 - 生成过去2年的销售数据"""
    print("正在初始化销售事实表...")
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM fact_sales")
    count = cur.fetchone()[0]
    if count > 0:
        print(f"销售事实表已有 {count} 条数据，跳过")
        cur.close()
        return

    cur.execute("SELECT date_id, date FROM dim_date ORDER BY date")
    dates = cur.fetchall()

    cur.execute("SELECT region_id, level FROM dim_region WHERE level = 'city'")
    city_regions = cur.fetchall()

    cur.execute("SELECT product_id, price, cost, category FROM dim_product")
    products = cur.fetchall()

    cur.execute("SELECT customer_id FROM dim_customer")
    customer_ids = [row[0] for row in cur.fetchall()]

    channels = ['线上', '线下', '门店', '电商平台']

    batch_size = 1000
    total_records = 0
    order_counter = 1

    for date_id, d in dates:
        if random.random() < 0.1:
            continue

        num_orders = random.randint(5, 30)
        batch_data = []

        for _ in range(num_orders):
            region = random.choice(city_regions)
            region_id = region[0]

            num_items = random.randint(1, 5)
            for _ in range(num_items):
                product = random.choice(products)
                product_id = product[0]
                price = Decimal(str(product[1]))
                cost = Decimal(str(product[2]))

                quantity = random.randint(1, 10)
                discount_rate = random.choice([0, 0, 0, 0.05, 0.1, 0.15, 0.2])

                unit_price = price * Decimal(str(1 - discount_rate))
                amount = unit_price * Decimal(quantity)
                discount = price * Decimal(quantity) - amount
                profit = (unit_price - cost) * Decimal(quantity)

                customer_id = random.choice(customer_ids) if random.random() > 0.3 else None
                channel = random.choice(channels)
                order_no = f"ORD{order_counter:08d}"

                batch_data.append((
                    order_no, date_id, region_id, product_id, customer_id,
                    quantity, unit_price, amount, discount, profit, channel
                ))

                if len(batch_data) >= batch_size:
                    cur.executemany("""
                        INSERT INTO fact_sales (order_no, date_id, region_id, product_id,
                                               customer_id, quantity, unit_price, amount,
                                               discount, profit, sales_channel)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, batch_data)
                    total_records += len(batch_data)
                    batch_data = []

            order_counter += 1

        if batch_data:
            cur.executemany("""
                INSERT INTO fact_sales (order_no, date_id, region_id, product_id,
                                       customer_id, quantity, unit_price, amount,
                                       discount, profit, sales_channel)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, batch_data)
            total_records += len(batch_data)

    conn.commit()
    print(f"销售事实表初始化完成，共 {total_records} 条数据")
    cur.close()


def init_metadata(conn):
    """初始化元数据 - 表描述、字段描述、业务指标、维度定义等"""
    print("正在初始化元数据...")
    cur = conn.cursor()

    table_metadata = [
        ('fact_sales', 'fact', '销售事实表', '记录每一笔销售订单的明细数据，包括金额、数量、利润等', True, 'sales_id'),
        ('dim_date', 'dimension', '时间维度表', '日期维度，支持年/季度/月/周/日等时间粒度分析', False, 'date_id'),
        ('dim_region', 'dimension', '地区维度表', '地区维度，支持大区/省份/城市等层级的地域分析', False, 'region_id'),
        ('dim_product', 'dimension', '产品维度表', '产品维度，支持品类/品牌等产品属性分析', False, 'product_id'),
        ('dim_customer', 'dimension', '客户维度表', '客户维度，支持客户类型/等级等客户属性分析', False, 'customer_id'),
    ]

    for table_name, table_type, desc, biz_meaning, is_fact, pk in table_metadata:
        cur.execute("""
            INSERT INTO meta_tables (table_name, table_type, description, business_meaning,
                                     is_fact_table, primary_key)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (table_name) DO UPDATE SET
                description = EXCLUDED.description,
                business_meaning = EXCLUDED.business_meaning,
                updated_at = CURRENT_TIMESTAMP
        """, (table_name, table_type, desc, biz_meaning, is_fact, pk))

    column_metadata = [
        # fact_sales 字段
        ('fact_sales', 'sales_id', 'bigint', '销售记录ID', '唯一标识每条销售记录', False, True, True, False, '', '', ''),
        ('fact_sales', 'order_no', 'varchar', '订单号', '订单唯一编号', True, False, False, False, '', '', ''),
        ('fact_sales', 'date_id', 'integer', '日期ID', '销售日期，关联时间维度', True, False, False, True, 'dim_date', 'date_id', ''),
        ('fact_sales', 'region_id', 'integer', '地区ID', '销售地区，关联地区维度', True, False, False, True, 'dim_region', 'region_id', ''),
        ('fact_sales', 'product_id', 'integer', '产品ID', '销售产品，关联产品维度', True, False, False, True, 'dim_product', 'product_id', ''),
        ('fact_sales', 'customer_id', 'integer', '客户ID', '购买客户，关联客户维度', True, False, False, True, 'dim_customer', 'customer_id', ''),
        ('fact_sales', 'quantity', 'integer', '销售数量', '销售产品数量', False, True, False, False, '', 'sum', '件'),
        ('fact_sales', 'unit_price', 'numeric', '单价', '产品成交单价', False, True, False, False, '', 'avg', '元'),
        ('fact_sales', 'amount', 'numeric', '销售金额', '订单销售总金额', False, True, False, False, '', 'sum', '元'),
        ('fact_sales', 'discount', 'numeric', '折扣金额', '订单优惠金额', False, True, False, False, '', 'sum', '元'),
        ('fact_sales', 'profit', 'numeric', '利润', '订单利润金额', False, True, False, False, '', 'sum', '元'),
        ('fact_sales', 'sales_channel', 'varchar', '销售渠道', '销售渠道类型', True, False, False, False, '', '', ''),
        # dim_date 字段
        ('dim_date', 'date_id', 'integer', '日期ID', '日期主键', False, True, True, False, '', '', ''),
        ('dim_date', 'date', 'date', '日期', '具体日期', True, False, False, False, '', '', ''),
        ('dim_date', 'year', 'integer', '年份', '年份', True, False, False, False, '', '', ''),
        ('dim_date', 'quarter', 'integer', '季度', '季度', True, False, False, False, '', '', ''),
        ('dim_date', 'month', 'integer', '月份', '月份', True, False, False, False, '', '', ''),
        ('dim_date', 'week', 'integer', '周', '一年中的第几周', True, False, False, False, '', '', ''),
        ('dim_date', 'day_of_week', 'integer', '星期几', '一周中的第几天', True, False, False, False, '', '', ''),
        ('dim_date', 'is_weekend', 'boolean', '是否周末', '是否为周末', True, False, False, False, '', '', ''),
        # dim_region 字段
        ('dim_region', 'region_id', 'integer', '地区ID', '地区主键', False, True, True, False, '', '', ''),
        ('dim_region', 'region_code', 'varchar', '地区编码', '地区编码', True, False, False, False, '', '', ''),
        ('dim_region', 'region_name', 'varchar', '地区名称', '地区名称', True, False, False, False, '', '', ''),
        ('dim_region', 'province', 'varchar', '省份', '省份名称', True, False, False, False, '', '', ''),
        ('dim_region', 'city', 'varchar', '城市', '城市名称', True, False, False, False, '', '', ''),
        ('dim_region', 'level', 'varchar', '地区级别', '大区/省份/城市', True, False, False, False, '', '', ''),
        # dim_product 字段
        ('dim_product', 'product_id', 'integer', '产品ID', '产品主键', False, True, True, False, '', '', ''),
        ('dim_product', 'product_code', 'varchar', '产品编码', '产品编码', True, False, False, False, '', '', ''),
        ('dim_product', 'product_name', 'varchar', '产品名称', '产品名称', True, False, False, False, '', '', ''),
        ('dim_product', 'category', 'varchar', '产品大类', '产品大类', True, False, False, False, '', '', ''),
        ('dim_product', 'sub_category', 'varchar', '产品子类', '产品子类', True, False, False, False, '', '', ''),
        ('dim_product', 'brand', 'varchar', '品牌', '产品品牌', True, False, False, False, '', '', ''),
        ('dim_product', 'price', 'numeric', '标价', '产品标准售价', False, True, False, False, '', 'avg', '元'),
        ('dim_product', 'cost', 'numeric', '成本', '产品成本', False, True, False, False, '', 'avg', '元'),
        # dim_customer 字段
        ('dim_customer', 'customer_id', 'integer', '客户ID', '客户主键', False, True, True, False, '', '', ''),
        ('dim_customer', 'customer_code', 'varchar', '客户编码', '客户编码', True, False, False, False, '', '', ''),
        ('dim_customer', 'customer_name', 'varchar', '客户名称', '客户名称', True, False, False, False, '', '', ''),
        ('dim_customer', 'customer_type', 'varchar', '客户类型', '客户类型分类', True, False, False, False, '', '', ''),
        ('dim_customer', 'level', 'varchar', '客户等级', '客户等级', True, False, False, False, '', '', ''),
        ('dim_customer', 'gender', 'varchar', '性别', '客户性别', True, False, False, False, '', '', ''),
        ('dim_customer', 'age_group', 'varchar', '年龄段', '客户年龄段', True, False, False, False, '', '', ''),
        ('dim_customer', 'city', 'varchar', '所在城市', '客户所在城市', True, False, False, False, '', '', ''),
    ]

    for table_name, col_name, data_type, desc, biz_meaning, is_dim, is_metric, is_pk, is_fk, ref_table, ref_col, agg in column_metadata:
        cur.execute("""
            INSERT INTO meta_columns (table_name, column_name, data_type, description,
                                      business_meaning, is_dimension, is_metric, is_primary_key,
                                      is_foreign_key, ref_table, ref_column, aggregation_type)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (table_name, column_name) DO UPDATE SET
                description = EXCLUDED.description,
                business_meaning = EXCLUDED.business_meaning
        """, (table_name, col_name, data_type, desc, biz_meaning, is_dim, is_metric, is_pk, is_fk, ref_table, ref_col, agg))

    metrics = [
        ('sales_amount', '销售额', '销售总金额', 'SUM(fact_sales.amount)', 'amount', '元', 'fact_sales', 'sum',
         ['fact_sales'], ['fact_sales.amount'],
         ['销售额', '销售金额', '营收', '收入', '营业额']),
        ('sales_quantity', '销售数量', '销售产品总数量', 'SUM(fact_sales.quantity)', 'quantity', '件', 'fact_sales', 'sum',
         ['fact_sales'], ['fact_sales.quantity'],
         ['销量', '销售数量', '出货量', '销售件数']),
        ('profit_amount', '利润额', '销售总利润', 'SUM(fact_sales.profit)', 'profit', '元', 'fact_sales', 'sum',
         ['fact_sales'], ['fact_sales.profit'],
         ['利润', '盈利', '毛利', '收益']),
        ('profit_rate', '利润率', '利润占销售额的比例', 'SUM(fact_sales.profit) / SUM(fact_sales.amount)', 'ratio', '%', 'fact_sales', 'ratio',
         ['fact_sales'], ['fact_sales.profit', 'fact_sales.amount'],
         ['利润率', '毛利率', '盈利比例']),
        ('avg_price', '平均单价', '产品平均成交单价', 'AVG(fact_sales.unit_price)', 'amount', '元', 'fact_sales', 'avg',
         ['fact_sales'], ['fact_sales.unit_price'],
         ['平均价格', '均价', '单价']),
        ('order_count', '订单数', '订单总数量', 'COUNT(DISTINCT fact_sales.order_no)', 'count', '单', 'fact_sales', 'count',
         ['fact_sales'], ['fact_sales.order_no'],
         ['订单量', '订单数', '成交单数']),
        ('customer_count', '客户数', '购买客户数量', 'COUNT(DISTINCT fact_sales.customer_id)', 'count', '人', 'fact_sales', 'count',
         ['fact_sales', 'dim_customer'], ['fact_sales.customer_id'],
         ['客户数', '客户量', '购买人数']),
        ('discount_amount', '折扣金额', '总折扣金额', 'SUM(fact_sales.discount)', 'amount', '元', 'fact_sales', 'sum',
         ['fact_sales'], ['fact_sales.discount'],
         ['优惠金额', '折扣', '减免金额']),
    ]

    for code, name, desc, formula, mtype, unit, source, agg, tables, cols, synonyms in metrics:
        cur.execute("""
            INSERT INTO meta_metrics (metric_code, metric_name, description, formula,
                                      metric_type, unit, data_source, aggregation,
                                      related_tables, related_columns, synonyms)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (metric_code) DO UPDATE SET
                description = EXCLUDED.description,
                synonyms = EXCLUDED.synonyms
        """, (code, name, desc, formula, mtype, unit, source, agg, tables, cols, synonyms))

    dimensions = [
        ('date', '时间', '时间维度，支持多粒度', 'time', 'dim_date', ['dim_date'], ['dim_date.date', 'dim_date.year', 'dim_date.month'],
         ['时间', '日期', '年份', '月份', '季度'], 1, None),
        ('region', '地区', '地区维度，支持多层级', 'geography', 'dim_region', ['dim_region'],
         ['dim_region.region_name', 'dim_region.province', 'dim_region.city'],
         ['地区', '区域', '省份', '城市', '地域'], 1, None),
        ('product', '产品', '产品维度', 'category', 'dim_product', ['dim_product'],
         ['dim_product.product_name', 'dim_product.category', 'dim_product.brand'],
         ['产品', '商品', '品类', '品牌'], 1, None),
        ('customer', '客户', '客户维度', 'attribute', 'dim_customer', ['dim_customer'],
         ['dim_customer.customer_name', 'dim_customer.customer_type', 'dim_customer.level'],
         ['客户', '用户', '买家'], 1, None),
        ('channel', '销售渠道', '销售渠道维度', 'attribute', 'fact_sales', ['fact_sales'],
         ['fact_sales.sales_channel'],
         ['渠道', '销售渠道', '购买渠道'], 1, None),
    ]

    for code, name, desc, dtype, source, tables, cols, synonyms, hierarchy, parent in dimensions:
        cur.execute("""
            INSERT INTO meta_dimensions (dimension_code, dimension_name, description,
                                         dimension_type, data_source, related_tables,
                                         related_columns, synonyms, hierarchy_level, parent_dimension)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (dimension_code) DO UPDATE SET
                description = EXCLUDED.description,
                synonyms = EXCLUDED.synonyms
        """, (code, name, desc, dtype, source, tables, cols, synonyms, hierarchy, parent))

    table_relations = [
        ('fact_sales', 'date_id', 'dim_date', 'date_id', 'many_to_one'),
        ('fact_sales', 'region_id', 'dim_region', 'region_id', 'many_to_one'),
        ('fact_sales', 'product_id', 'dim_product', 'product_id', 'many_to_one'),
        ('fact_sales', 'customer_id', 'dim_customer', 'customer_id', 'many_to_one'),
    ]

    for src_table, src_col, tgt_table, tgt_col, rel_type in table_relations:
        cur.execute("""
            INSERT INTO meta_table_relations (source_table, source_column, target_table,
                                              target_column, relation_type)
            VALUES (%s, %s, %s, %s, %s)
        """, (src_table, src_col, tgt_table, tgt_col, rel_type))

    conn.commit()
    print("元数据初始化完成")
    cur.close()


def main():
    try:
        conn = get_db_connection()
        print("数据库连接成功")

        init_dim_date(conn)
        init_dim_region(conn)
        init_dim_product(conn)
        init_dim_customer(conn)
        init_fact_sales(conn)
        init_metadata(conn)

        conn.close()
        print("\n所有数据初始化完成！")
    except Exception as e:
        print(f"初始化失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
