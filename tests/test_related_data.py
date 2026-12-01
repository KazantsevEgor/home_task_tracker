from datetime import date

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from task_pages.models import Category, Task


class RelatedDataTests(TestCase):
    def test_categories_are_selected_once_regardless_of_task_count(self):
        url = reverse("tasks:related_data")
        category = Category.objects.create(name="Категория для демонстрации")
        Task.objects.create(
            name="Первая задача", category=category, deadline=date(2030, 1, 1),
        )
        with CaptureQueriesContext(connection) as before:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, category.name)
        self.assertContains(response, "Первая задача")

        for i in range(25):
            Task.objects.create(
                name=f"Дополнительная задача {i}", category=category,
                deadline=date(2030, 1, 1),
            )
        with CaptureQueriesContext(connection) as after:
            response = self.client.get(url)
        self.assertEqual(len(before), len(after))
        self.assertContains(response, "Дополнительная задача 24")
        category_table = connection.ops.quote_name(Category._meta.db_table)
        list_queries = [
            query["sql"] for query in after
            if f"JOIN {category_table}" in query["sql"]
        ]
        self.assertEqual(len(list_queries), 1)
        self.assertIn('AS "category_name"', list_queries[0])

    def test_empty_list(self):
        Task.objects.all().delete()
        response = self.client.get(reverse("tasks:related_data"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Задачи не найдены.")
