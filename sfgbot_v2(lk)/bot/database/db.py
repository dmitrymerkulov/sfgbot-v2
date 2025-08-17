import mysql.connector
from mysql.connector import Error
from config import DB_CONFIG

class Database:
    def __init__(self):
        try:
            self.connection = mysql.connector.connect(**DB_CONFIG)
            self.cursor = self.connection.cursor(dictionary=True)
        except Error as e:
            print(f"Ошибка подключения к базе данных: {e}")
            raise

    def register_user(self, user_id, telegram_id, phone):
        try:
            query = """
            INSERT INTO users (user_id, telegram_id, phone)
            VALUES (%s, %s, %s)
            """
            self.cursor.execute(query, (user_id, telegram_id, phone))
            self.connection.commit()
        except Error as e:
            print(f"Ошибка при регистрации пользователя: {e}")
            raise

    def update_user(self, user_id, fields):
        """
        Обновляет данные пользователя в таблице users.
        :param user_id: ID пользователя (telegram_id).
        :param fields: Словарь с полями и их значениями для обновления.
        """
        try:
            allowed_fields = {'full_name', 'email', 'phone', 'delivery_address', 'consent_given', 'house_type', 'entrance', 'floor', 'apartment'}
            filtered_fields = {k: v for k, v in fields.items() if k in allowed_fields}
            if not filtered_fields:
                return
            query = "UPDATE users SET " + ", ".join(f"{key} = %s" for key in filtered_fields.keys()) + " WHERE telegram_id = %s"
            values = list(filtered_fields.values()) + [user_id]
            self.cursor.execute(query, values)
            self.connection.commit()
        except Error as e:
            print(f"Ошибка при обновлении пользователя: {e}")
            raise

    def get_user(self, user_id):
        """
        Получает данные пользователя по telegram_id.
        """
        try:
            query = "SELECT * FROM users WHERE telegram_id = %s"
            self.cursor.execute(query, (user_id,))
            result = self.cursor.fetchall()
            return result[0] if result else None
        except Error as e:
            print(f"Ошибка при получении пользователя: {e}")
            raise

    def is_user_fully_registered(self, user_id):
        try:
            query = "SELECT * FROM users WHERE user_id = %s AND full_name IS NOT NULL AND email IS NOT NULL"
            self.cursor.execute(query, (user_id,))
            return bool(self.cursor.fetchone())
        except Error as e:
            print(f"Ошибка при проверке регистрации: {e}")
            raise

    def get_categories(self):
        try:
            query = "SELECT * FROM categories"
            self.cursor.execute(query)
            return self.cursor.fetchall()
        except Error as e:
            print(f"Ошибка при получении категорий: {e}")
            raise

    def get_products_by_category(self, category_id):
        try:
            query = "SELECT * FROM products WHERE category_id = %s"
            self.cursor.execute(query, (category_id,))
            return self.cursor.fetchall()
        except Error as e:
            print(f"Ошибка при получении продуктов: {e}")
            raise

    def get_product(self, product_id):
        try:
            query = "SELECT * FROM products WHERE id = %s"
            self.cursor.execute(query, (product_id,))
            return self.cursor.fetchone()
        except Error as e:
            print(f"Ошибка при получении продукта: {e}")
            raise

    def add_to_cart(self, user_id, product_id, quantity):
        try:
            query = """
            INSERT INTO cart_items (user_id, product_id, quantity)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE quantity = %s
            """
            self.cursor.execute(query, (user_id, product_id, quantity, quantity))
            self.connection.commit()
        except Error as e:
            print(f"Ошибка при добавлении в корзину: {e}")
            raise

    def get_cart(self, user_id):
        try:
            query = """
            SELECT ci.*, p.name, p.price, p.stock_quantity
            FROM cart_items ci
            JOIN products p ON ci.product_id = p.id
            WHERE ci.user_id = %s
            """
            self.cursor.execute(query, (user_id,))
            return self.cursor.fetchall()
        except Error as e:
            print(f"Ошибка при получении корзины: {e}")
            raise

    def update_cart_quantity(self, cart_item_id, quantity):
        try:
            query = "UPDATE cart_items SET quantity = %s WHERE id = %s"
            self.cursor.execute(query, (quantity, cart_item_id))
            self.connection.commit()
        except Error as e:
            print(f"Ошибка при обновлении количества в корзине: {e}")
            raise

    def remove_from_cart(self, cart_item_id):
        try:
            query = "DELETE FROM cart_items WHERE id = %s"
            self.cursor.execute(query, (cart_item_id,))
            self.connection.commit()
        except Error as e:
            print(f"Ошибка при удалении из корзины: {e}")
            raise

    def clear_cart(self, user_id):
        try:
            query = "DELETE FROM cart_items WHERE user_id = %s"
            self.cursor.execute(query, (user_id,))
            self.connection.commit()
        except Error as e:
            print(f"Ошибка при очистке корзины: {e}")
            raise

    def reserve_stock(self, product_id, quantity):
        try:
            query = """
            UPDATE products SET stock_quantity = stock_quantity - %s
            WHERE id = %s AND stock_quantity >= %s
            """
            self.cursor.execute(query, (quantity, product_id, quantity))
            rows_affected = self.cursor.rowcount
            self.connection.commit()
            return rows_affected > 0
        except Error as e:
            print(f"Ошибка при резервировании товара: {e}")
            raise

    def create_order(self, user_id, delivery_method, delivery_address, delivery_date=None):
        try:
            query = """
            INSERT INTO orders (user_id, delivery_method, delivery_address, delivery_date)
            VALUES (%s, %s, %s, %s)
            """
            self.cursor.execute(query, (user_id, delivery_method, delivery_address, delivery_date))
            order_id = self.cursor.lastrowid
            self.connection.commit()
            return order_id
        except Error as e:
            print(f"Ошибка при создании заказа: {e}")
            raise

    def add_order_items(self, order_id, cart_items):
        try:
            query = """
            INSERT INTO order_items (order_id, product_id, quantity, price_at_time)
            VALUES (%s, %s, %s, %s)
            """
            for item in cart_items:
                self.cursor.execute(query, (order_id, item['product_id'], item['quantity'], item['price']))
            self.connection.commit()
        except Error as e:
            print(f"Ошибка при добавлении элементов заказа: {e}")
            raise

    def get_orders(self, user_id):
        try:
            query = """
            SELECT o.*, oi.product_id, oi.quantity, p.name, p.price
            FROM orders o
            JOIN order_items oi ON o.id = oi.order_id
            JOIN products p ON oi.product_id = p.id
            WHERE o.user_id = %s
            """
            self.cursor.execute(query, (user_id,))
            return self.cursor.fetchall()
        except Error as e:
            print(f"Ошибка при получении заказов: {e}")
            raise

    def __del__(self):
        try:
            self.cursor.close()
            self.connection.close()
        except Error as e:
            print(f"Ошибка при закрытии соединения: {e}")