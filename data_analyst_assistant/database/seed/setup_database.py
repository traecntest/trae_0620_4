"""
数据库一键初始化脚本
自动完成：创建数据库 -> 执行建表SQL -> 插入测试数据 -> 初始化元数据
使用方式：python database/seed/setup_database.py
"""
import os
import sys
import psycopg2
from psycopg2 import sql

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from config.settings import config


BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def print_step(step_num, message):
    print(f"\n{'='*60}")
    print(f" 步骤 {step_num}: {message}")
    print(f"{'='*60}\n")


def get_admin_connection():
    """连接到postgres默认数据库，用于创建目标数据库"""
    db_config = config.DATABASE_CONFIG.copy()
    db_config['database'] = 'postgres'
    try:
        conn = psycopg2.connect(**db_config)
        conn.autocommit = True
        return conn
    except Exception as e:
        print(f"无法连接到PostgreSQL服务器: {e}")
        print("\n请检查:")
        print("  1. PostgreSQL服务是否已启动")
        print("  2. .env文件中的数据库连接配置是否正确")
        print("  3. 用户名和密码是否正确")
        sys.exit(1)


def database_exists(conn, db_name):
    """检查数据库是否存在"""
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
    exists = cur.fetchone() is not None
    cur.close()
    return exists


def create_database(conn, db_name):
    """创建数据库"""
    cur = conn.cursor()
    try:
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
        print(f"数据库 '{db_name}' 创建成功")
    except psycopg2.errors.DuplicateDatabase:
        print(f"数据库 '{db_name}' 已存在，跳过创建")
    except Exception as e:
        print(f"创建数据库失败: {e}")
        raise
    finally:
        cur.close()


def split_sql_statements(sql_content):
    """
    将SQL文件内容分割成独立的语句
    正确处理单引号字符串、双引号标识符、行注释、块注释
    """
    statements = []
    current_statement = []
    i = 0
    length = len(sql_content)

    while i < length:
        char = sql_content[i]

        if char == "'":
            current_statement.append(char)
            i += 1
            while i < length:
                current_statement.append(sql_content[i])
                if sql_content[i] == "'" and (i + 1 >= length or sql_content[i + 1] != "'"):
                    i += 1
                    break
                if sql_content[i] == "'" and i + 1 < length and sql_content[i + 1] == "'":
                    current_statement.append(sql_content[i + 1])
                    i += 2
                    continue
                i += 1
            continue

        if char == '"':
            current_statement.append(char)
            i += 1
            while i < length:
                current_statement.append(sql_content[i])
                if sql_content[i] == '"':
                    i += 1
                    break
                i += 1
            continue

        if char == '-' and i + 1 < length and sql_content[i + 1] == '-':
            while i < length and sql_content[i] != '\n':
                i += 1
            continue

        if char == '/' and i + 1 < length and sql_content[i + 1] == '*':
            i += 2
            while i < length - 1:
                if sql_content[i] == '*' and sql_content[i + 1] == '/':
                    i += 2
                    break
                i += 1
            continue

        if char == ';':
            statement = ''.join(current_statement).strip()
            if statement:
                statements.append(statement)
            current_statement = []
            i += 1
            continue

        current_statement.append(char)
        i += 1

    statement = ''.join(current_statement).strip()
    if statement:
        statements.append(statement)

    return statements


def execute_sql_file(conn, filepath):
    """逐条执行SQL文件中的语句，确保每条独立执行"""
    with open(filepath, 'r', encoding='utf-8') as f:
        sql_content = f.read()

    statements = split_sql_statements(sql_content)

    conn.autocommit = True
    cur = conn.cursor()

    success_count = 0
    fail_count = 0

    for stmt in statements:
        first_line = stmt.split('\n')[0].strip()[:60]
        try:
            cur.execute(stmt)
            success_count += 1
        except psycopg2.errors.DuplicateTable:
            success_count += 1
        except psycopg2.errors.DuplicateObject:
            success_count += 1
        except Exception as e:
            fail_count += 1
            print(f"  [警告] 语句执行失败: {first_line}...")
            print(f"          错误: {e}")
            conn.rollback()

    cur.close()
    conn.autocommit = False

    print(f"SQL执行完成: 成功 {success_count} 条, 跳过/失败 {fail_count} 条")


def run_data_init():
    """运行数据初始化脚本"""
    init_script = os.path.join(BASE_DIR, 'database', 'seed', 'init_data.py')

    print("正在初始化测试数据...")
    print("-" * 40)

    import importlib.util
    spec = importlib.util.spec_from_file_location("init_data", init_script)
    init_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(init_module)

    init_module.main()


def main():
    print("""
╔══════════════════════════════════════════════════════════════╗
║           自然语言数据分析助手 - 数据库初始化                 ║
╚══════════════════════════════════════════════════════════════╝
    """)

    db_config = config.DATABASE_CONFIG
    db_name = db_config['database']
    db_host = db_config['host']
    db_port = db_config['port']
    db_user = db_config['user']

    print(f"目标数据库配置:")
    print(f"  主机: {db_host}:{db_port}")
    print(f"  用户: {db_user}")
    print(f"  数据库: {db_name}")
    print()

    print_step(1, "连接PostgreSQL服务器")
    admin_conn = get_admin_connection()
    print("连接成功")

    print_step(2, f"创建数据库 '{db_name}'")
    if database_exists(admin_conn, db_name):
        print(f"数据库 '{db_name}' 已存在")
    else:
        create_database(admin_conn, db_name)
    admin_conn.close()

    print_step(3, "连接目标数据库")
    try:
        conn = psycopg2.connect(**db_config)
        print(f"已连接到数据库 '{db_name}'")
    except Exception as e:
        print(f"连接数据库失败: {e}")
        sys.exit(1)

    print_step(4, "创建扩展和表结构")
    schema_file = os.path.join(BASE_DIR, 'database', 'migrations', '001_create_schema.sql')
    if not os.path.exists(schema_file):
        print(f"错误: 找不到Schema文件 {schema_file}")
        sys.exit(1)

    execute_sql_file(conn, schema_file)

    print_step(5, "初始化测试数据和元数据")
    conn.close()
    run_data_init()

    print("\n" + "=" * 60)
    print(" 数据库初始化完成！")
    print("=" * 60)
    print(f"\n数据库信息:")
    print(f"  名称: {db_name}")
    print(f"  主机: {db_host}:{db_port}")
    print(f"\n下一步:")
    print(f"  1. 启动服务: python app.py")
    print(f"  2. 访问界面: http://localhost:{config.SERVER_CONFIG['port']}")
    print()


if __name__ == '__main__':
    main()
