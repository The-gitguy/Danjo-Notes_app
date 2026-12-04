
from django.test import SimpleTestCase
from django.urls import reverse


class NotesAppTests(SimpleTestCase):

    def test_api_routes_are_accessible(self):
        response = self.client.get('/api/')
        self.assertEqual(response.status_code, 200)
