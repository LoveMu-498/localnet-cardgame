import sqlite3

class Database:
    def __init__(self, db_name='database.db'):
        """
        初始化数据库连接
        :param db_name: 数据库文件名（默认 database.db）
        """
        self.db_name = db_name
        self.connection = None
        self.cursor = None
        self.connect()

    def connect(self):
        """建立数据库连接，并设置 row_factory 为字典模式"""
        try:
            self.connection = sqlite3.connect(self.db_name)
            self.connection.row_factory = sqlite3.Row   # 允许按列名访问
            self.cursor = self.connection.cursor()
            print(f"✅ 已连接到数据库：{self.db_name}")
        except sqlite3.Error as e:
            print(f"❌ 数据库连接失败：{e}")
            self.connection = None
            self.cursor = None

    def close(self):
        """关闭数据库连接"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()
            print("🔒 数据库连接已关闭")

    def execute(self, sql, params=None):
        """
        执行 SQL 语句（适用于 INSERT、UPDATE、DELETE）
        :param sql: SQL 语句（可使用 ? 占位符）
        :param params: 参数元组或列表（可选）
        :return: 受影响的行数，失败返回 None
        """
        if not self.connection or not self.cursor:
            print("❌ 数据库未连接")
            return None
        try:
            if params:
                self.cursor.execute(sql, params)
            else:
                self.cursor.execute(sql)
            self.connection.commit()
            return self.cursor.rowcount
        except sqlite3.Error as e:
            print(f"❌ SQL 执行失败：{e}")
            self.connection.rollback()
            return None

    def fetch_one(self, sql, params=None):
        """
        查询单条记录
        :param sql: SELECT 语句
        :param params: 参数（可选）
        :return: 字典形式的记录，无结果返回 None
        """
        if not self.connection or not self.cursor:
            print("❌ 数据库未连接")
            return None
        try:
            if params:
                self.cursor.execute(sql, params)
            else:
                self.cursor.execute(sql)
            row = self.cursor.fetchone()
            return dict(row) if row else None
        except sqlite3.Error as e:
            print(f"❌ 查询失败：{e}")
            return None

    def fetch_all(self, sql, params=None):
        """
        查询多条记录
        :param sql: SELECT 语句
        :param params: 参数（可选）
        :return: 字典列表，无结果返回空列表
        """
        if not self.connection or not self.cursor:
            print("❌ 数据库未连接")
            return None
        try:
            if params:
                self.cursor.execute(sql, params)
            else:
                self.cursor.execute(sql)
            rows = self.cursor.fetchall()
            return [dict(row) for row in rows]
        except sqlite3.Error as e:
            print(f"❌ 查询失败：{e}")
            return None

    def create_table(self, table_name, columns):
        """
        创建表（如果不存在）
        :param table_name: 表名
        :param columns: 列定义字符串，例如 "id INTEGER PRIMARY KEY, name TEXT NOT NULL"
        :return: 受影响的行数
        """
        sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({columns})"
        return self.execute(sql)

    def insert(self, table_name, data):
        """
        插入单条数据
        :param table_name: 表名
        :param data: 字典，键为列名，值为插入值
        :return: 受影响的行数
        """
        columns = ', '.join(data.keys())
        placeholders = ', '.join(['?'] * len(data))
        sql = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
        return self.execute(sql, tuple(data.values()))

    def update(self, table_name, data, condition, condition_params=None):
        """
        更新数据
        :param table_name: 表名
        :param data: 字典，要更新的列和值
        :param condition: WHERE 子句，如 "id = ?"
        :param condition_params: 条件参数元组（可选）
        :return: 受影响的行数
        """
        set_clause = ', '.join([f"{col} = ?" for col in data.keys()])
        sql = f"UPDATE {table_name} SET {set_clause}"
        if condition:
            sql += f" WHERE {condition}"
        params = tuple(data.values())
        if condition_params:
            params += tuple(condition_params)
        return self.execute(sql, params)

    def delete(self, table_name, condition, condition_params=None):
        """
        删除数据
        :param table_name: 表名
        :param condition: WHERE 子句，如 "id = ?"
        :param condition_params: 条件参数元组（可选）
        :return: 受影响的行数
        """
        sql = f"DELETE FROM {table_name}"
        if condition:
            sql += f" WHERE {condition}"
        return self.execute(sql, condition_params)

    # 上下文管理器支持
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

