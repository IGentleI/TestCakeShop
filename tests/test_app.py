import tempfile
import unittest

from app import add_dessert, buy_dessert, init_db, list_desserts


class DessertShopTests(unittest.TestCase):
    def setUp(self):
        self.db_file = tempfile.NamedTemporaryFile(delete=False)
        self.db_path = self.db_file.name
        init_db(self.db_path)

    def tearDown(self):
        self.db_file.close()

    def test_can_add_dessert(self):
        status, message = add_dessert(
            {
                "name": ["Наполеон"],
                "description": ["Классический торт"],
                "seller": ["Анна"],
                "price": ["450"],
                "quantity": ["5"],
            },
            self.db_path,
        )

        self.assertEqual(status, "success")
        self.assertIn("добавлен", message.lower())
        self.assertEqual(len(list_desserts(self.db_path)), 1)

    def test_can_buy_dessert(self):
        add_dessert(
            {
                "name": ["Эклер"],
                "description": ["С заварным кремом"],
                "seller": ["Петр"],
                "price": ["120"],
                "quantity": ["4"],
            },
            self.db_path,
        )

        status, _ = buy_dessert(1, {"quantity": ["2"]}, self.db_path)
        desserts = list_desserts(self.db_path)

        self.assertEqual(status, "success")
        self.assertEqual(desserts[0]["quantity"], 2)


if __name__ == "__main__":
    unittest.main()
