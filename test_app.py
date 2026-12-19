import os
import tempfile
import unittest

import app as todo_app


class TodoApiTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original_db_path = todo_app.DB_PATH
        todo_app.DB_PATH = os.path.join(self.tmp.name, "todos.db")
        todo_app.init_db()
        todo_app.app.config.update(TESTING=True)
        self.client = todo_app.app.test_client()

    def tearDown(self):
        todo_app.DB_PATH = self.original_db_path
        self.tmp.cleanup()

    def create_todo(self, title="Buy milk", **fields):
        response = self.client.post("/todos", json={"title": title, **fields})
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))
        return response.get_json()

    def test_list_is_empty_initially(self):
        response = self.client.get("/todos")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), [])

    def test_create_and_get_todo(self):
        created = self.create_todo(description="From the market")
        self.assertEqual(created["title"], "Buy milk")
        self.assertEqual(created["description"], "From the market")
        self.assertFalse(created["done"])
        self.assertIsInstance(created["id"], int)

        response = self.client.get(f"/todos/{created['id']}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), created)

    def test_create_requires_title(self):
        for payload in ({}, {"title": "   "}, {"title": None}):
            with self.subTest(payload=payload):
                response = self.client.post("/todos", json=payload)
                self.assertEqual(response.status_code, 400)
                self.assertIn("title", response.get_json()["error"])

    def test_get_missing_todo_returns_404(self):
        response = self.client.get("/todos/999")
        self.assertEqual(response.status_code, 404)
        self.assertIn("not found", response.get_json()["error"])

    def test_update_todo(self):
        created = self.create_todo()
        response = self.client.put(
            f"/todos/{created['id']}", json={"done": True, "title": "Buy bread"}
        )
        self.assertEqual(response.status_code, 200)
        updated = response.get_json()
        self.assertTrue(updated["done"])
        self.assertEqual(updated["title"], "Buy bread")
        self.assertEqual(updated["description"], created["description"])

    def test_update_missing_todo_returns_404(self):
        response = self.client.put("/todos/999", json={"done": True})
        self.assertEqual(response.status_code, 404)

    def test_delete_todo(self):
        created = self.create_todo()
        response = self.client.delete(f"/todos/{created['id']}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(f"/todos/{created['id']}").status_code, 404)
        self.assertEqual(self.client.delete("/todos/999").status_code, 404)

    def test_filter_by_done_and_search(self):
        first = self.create_todo("Buy milk")
        second = self.create_todo("Write report")
        self.client.put(f"/todos/{first['id']}", json={"done": True})

        done = self.client.get("/todos?done=true").get_json()
        open_items = self.client.get("/todos?done=false").get_json()
        found = self.client.get("/todos?search=report").get_json()

        self.assertEqual([item["id"] for item in done], [first["id"]])
        self.assertEqual([item["id"] for item in open_items], [second["id"]])
        self.assertEqual([item["id"] for item in found], [second["id"]])

    def test_list_is_newest_first(self):
        first = self.create_todo("First")
        second = self.create_todo("Second")
        ids = [item["id"] for item in self.client.get("/todos").get_json()]
        self.assertEqual(ids, [second["id"], first["id"]])

    def test_init_db_is_idempotent(self):
        todo_app.init_db()
        self.assertEqual(self.client.get("/todos").status_code, 200)


if __name__ == "__main__":
    unittest.main()
