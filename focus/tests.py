from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import User

from .models import Category, FocusSession

PW = "Str0ng-Pass!234"


# MD5 is only used in tests to make creating users faster.
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class FocusBase(TestCase):
    """Creates two students (mia, leo) and one admin (boss) before every test."""

    def setUp(self):
        self.mia = User.objects.create_user("mia", "mia@example.com", PW)
        self.leo = User.objects.create_user("leo", "leo@example.com", PW)
        self.boss = User.objects.create_user("boss", "boss@example.com", PW, role=User.Role.ADMIN)

        self.math = Category.objects.create(user=self.mia, name="Math")
        self.leo_cat = Category.objects.create(user=self.leo, name="Science")

        self.mia_session = FocusSession.objects.create(user=self.mia, title="Mia homework", planned_minutes=25)
        self.leo_session = FocusSession.objects.create(user=self.leo, title="Leo reading", planned_minutes=30)

    def login(self, username):
        self.assertTrue(self.client.login(username=username, password=PW))

    def data(self, **changes):
        """A valid form submission. Pass changes to make it invalid."""
        data = {"title": "Study algebra", "category": self.math.pk, "planned_minutes": 25, "notes": "chapter 3"}
        data.update(changes)
        return data


# ---------------------------------------------------------------- valid input
class ValidInputTests(FocusBase):
    def test_create_session(self):
        self.login("mia")
        response = self.client.post(reverse("focus:create"), self.data())
        session = FocusSession.objects.get(title="Study algebra")
        self.assertRedirects(response, reverse("focus:detail", args=[session.pk]))
        self.assertEqual(session.user, self.mia)
        self.assertEqual(session.status, FocusSession.PLANNED)

    def test_update_session(self):
        self.login("mia")
        url = reverse("focus:update", args=[self.mia_session.pk])
        response = self.client.post(url, self.data(title="Renamed task", planned_minutes=45))
        self.assertRedirects(response, reverse("focus:detail", args=[self.mia_session.pk]))
        self.mia_session.refresh_from_db()
        self.assertEqual(self.mia_session.title, "Renamed task")
        self.assertEqual(self.mia_session.planned_minutes, 45)

    def test_start_then_complete(self):
        self.login("mia")
        pk = self.mia_session.pk

        self.client.post(reverse("focus:start", args=[pk]))
        self.mia_session.refresh_from_db()
        self.assertEqual(self.mia_session.status, FocusSession.ACTIVE)
        self.assertIsNotNone(self.mia_session.started_at)

        self.client.post(reverse("focus:complete", args=[pk]))
        self.mia_session.refresh_from_db()
        self.assertEqual(self.mia_session.status, FocusSession.COMPLETED)
        self.assertIsNotNone(self.mia_session.ended_at)

    def test_start_then_abandon(self):
        self.login("mia")
        pk = self.mia_session.pk
        self.client.post(reverse("focus:start", args=[pk]))
        self.client.post(reverse("focus:abandon", args=[pk]))
        self.mia_session.refresh_from_db()
        self.assertEqual(self.mia_session.status, FocusSession.ABANDONED)

    def test_delete_session(self):
        self.login("mia")
        self.client.post(reverse("focus:delete", args=[self.mia_session.pk]))
        self.assertFalse(FocusSession.objects.filter(pk=self.mia_session.pk).exists())

    def test_create_category(self):
        self.login("mia")
        response = self.client.post(reverse("focus:category_create"), {"name": "  Reading  "})
        self.assertRedirects(response, reverse("focus:create"))
        self.assertTrue(Category.objects.filter(user=self.mia, name="Reading").exists())

    def test_two_students_can_use_the_same_category_name(self):
        self.login("leo")
        self.client.post(reverse("focus:category_create"), {"name": "Math"})
        self.assertTrue(Category.objects.filter(user=self.leo, name="Math").exists())

    def test_status_filter(self):
        self.login("mia")
        FocusSession.objects.create(user=self.mia, title="Done already", planned_minutes=10,
                                    status=FocusSession.COMPLETED)
        response = self.client.get(reverse("focus:list"), {"status": "completed"})
        self.assertContains(response, "Done already")
        self.assertNotContains(response, "Mia homework")


# ---------------------------------------------------------------- invalid input
class InvalidInputTests(FocusBase):
    def assert_rejected(self, **changes):
        """Post bad data and check: form shown again with an error, nothing saved."""
        self.login("mia")
        before = FocusSession.objects.count()
        response = self.client.post(reverse("focus:create"), self.data(**changes))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please fix the errors below.")
        self.assertEqual(FocusSession.objects.count(), before)
        return response

    def test_title_too_short_or_empty(self):
        self.assert_rejected(title="ab")
        self.assert_rejected(title="   ")
        response = self.assert_rejected(title="")
        self.assertContains(response, "This field is required.")

    def test_minutes_out_of_range_or_not_a_number(self):
        for bad in ["4", "241", "0", "-10", "abc", ""]:
            self.assert_rejected(planned_minutes=bad)

    def test_notes_too_long(self):
        self.assert_rejected(notes="x" * 1001)

    def test_cannot_use_another_students_category(self):
        response = self.assert_rejected(category=self.leo_cat.pk)
        self.assertContains(response, "Select a valid choice")

    def test_owner_and_status_cannot_be_forged(self):
        self.login("mia")
        self.client.post(reverse("focus:create"),
                         self.data(title="Forged one", user=self.leo.pk, status="completed"))
        session = FocusSession.objects.get(title="Forged one")
        self.assertEqual(session.user, self.mia)
        self.assertEqual(session.status, FocusSession.PLANNED)

    def test_duplicate_category_name_is_rejected(self):
        self.login("mia")
        response = self.client.post(reverse("focus:category_create"), {"name": "math"})
        self.assertContains(response, "You already have a category with that name.")
        self.assertEqual(Category.objects.filter(user=self.mia).count(), 1)

    def test_only_one_active_session_at_a_time(self):
        self.login("mia")
        second = FocusSession.objects.create(user=self.mia, title="Second one", planned_minutes=10)
        self.client.post(reverse("focus:start", args=[self.mia_session.pk]))
        response = self.client.post(reverse("focus:start", args=[second.pk]), follow=True)
        self.assertContains(response, "You already have an active session.")
        second.refresh_from_db()
        self.assertEqual(second.status, FocusSession.PLANNED)

    def test_finished_session_cannot_be_edited(self):
        self.login("mia")
        self.client.post(reverse("focus:start", args=[self.mia_session.pk]))
        self.client.post(reverse("focus:complete", args=[self.mia_session.pk]))
        response = self.client.post(reverse("focus:update", args=[self.mia_session.pk]),
                                    self.data(title="Changed title"), follow=True)
        self.assertContains(response, "Finished sessions can")
        self.mia_session.refresh_from_db()
        self.assertEqual(self.mia_session.title, "Mia homework")

    def test_planned_session_cannot_be_completed(self):
        self.login("mia")
        response = self.client.post(reverse("focus:complete", args=[self.mia_session.pk]), follow=True)
        self.assertContains(response, "Only an active session can be finished.")
        self.mia_session.refresh_from_db()
        self.assertEqual(self.mia_session.status, FocusSession.PLANNED)

    def test_unknown_status_filter_does_not_crash(self):
        self.login("mia")
        response = self.client.get(reverse("focus:list"), {"status": "'; DROP TABLE x;--"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mia homework")


# ---------------------------------------------------------------- login required
class LoginRequiredTests(FocusBase):
    def test_anonymous_user_is_sent_to_login(self):
        pk = self.mia_session.pk
        urls = [
            reverse("focus:list"),
            reverse("focus:create"),
            reverse("focus:category_create"),
            reverse("focus:detail", args=[pk]),
            reverse("focus:update", args=[pk]),
            reverse("focus:delete", args=[pk]),
            reverse("focus:start", args=[pk]),
            reverse("focus:complete", args=[pk]),
            reverse("focus:abandon", args=[pk]),
        ]
        for url in urls:
            for method in (self.client.get, self.client.post):
                response = method(url)
                self.assertEqual(response.status_code, 302, url)
                self.assertIn(reverse("accounts:login"), response.url, url)

    def test_anonymous_post_changes_nothing(self):
        self.client.post(reverse("focus:delete", args=[self.mia_session.pk]))
        self.client.post(reverse("focus:start", args=[self.mia_session.pk]))
        self.mia_session.refresh_from_db()
        self.assertEqual(self.mia_session.status, FocusSession.PLANNED)


# ---------------------------------------------------------------- access control
class AccessControlTests(FocusBase):
    def test_student_cannot_touch_another_students_session(self):
        self.login("mia")
        pk = self.leo_session.pk

        for name in ("detail", "update", "delete"):
            self.assertEqual(self.client.get(reverse(f"focus:{name}", args=[pk])).status_code, 404, name)
        for name in ("update", "delete", "start"):
            self.assertEqual(self.client.post(reverse(f"focus:{name}", args=[pk]), self.data()).status_code, 404, name)

        self.leo_session.refresh_from_db()
        self.assertEqual(self.leo_session.title, "Leo reading")
        self.assertEqual(self.leo_session.status, FocusSession.PLANNED)

    def test_list_shows_only_own_sessions(self):
        self.login("mia")
        response = self.client.get(reverse("focus:list"))
        self.assertContains(response, "Mia homework")
        self.assertNotContains(response, "Leo reading")

    def test_admin_sees_all_sessions(self):
        self.login("boss")
        response = self.client.get(reverse("focus:list"))
        self.assertContains(response, "Mia homework")
        self.assertContains(response, "Leo reading")
        self.assertEqual(self.client.get(reverse("focus:detail", args=[self.leo_session.pk])).status_code, 200)

    def test_admin_can_edit_and_delete_but_not_start(self):
        self.login("boss")
        pk = self.leo_session.pk

        self.client.post(reverse("focus:update", args=[pk]), self.data(title="Admin edit", category=""))
        self.leo_session.refresh_from_db()
        self.assertEqual(self.leo_session.title, "Admin edit")

        self.client.post(reverse("focus:start", args=[pk]))
        self.leo_session.refresh_from_db()
        self.assertEqual(self.leo_session.status, FocusSession.PLANNED)  # only the owner can start

        self.client.post(reverse("focus:delete", args=[pk]))
        self.assertFalse(FocusSession.objects.filter(pk=pk).exists())


# ---------------------------------------------------------------- POST only / CSRF
class RequestSafetyTests(FocusBase):
    def test_delete_page_only_asks_for_confirmation(self):
        self.login("mia")
        response = self.client.get(reverse("focus:delete", args=[self.mia_session.pk]))
        self.assertContains(response, "Yes, delete")
        self.assertTrue(FocusSession.objects.filter(pk=self.mia_session.pk).exists())

    def test_start_complete_abandon_reject_get(self):
        self.login("mia")
        pk = self.mia_session.pk
        for name in ("start", "complete", "abandon"):
            self.assertEqual(self.client.get(reverse(f"focus:{name}", args=[pk])).status_code, 405, name)

    def test_post_without_csrf_token_is_rejected(self):
        strict_client = Client(enforce_csrf_checks=True)
        strict_client.login(username="mia", password=PW)
        response = strict_client.post(reverse("focus:delete", args=[self.mia_session.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(FocusSession.objects.filter(pk=self.mia_session.pk).exists())

    def test_forms_have_csrf_token(self):
        self.login("mia")
        pk = self.mia_session.pk
        urls = [reverse("focus:create"), reverse("focus:update", args=[pk]),
                reverse("focus:delete", args=[pk]), reverse("focus:detail", args=[pk]),
                reverse("focus:category_create")]
        for url in urls:
            self.assertContains(self.client.get(url), "csrfmiddlewaretoken", msg_prefix=url)


# ---------------------------------------------------------------- error pages
class ErrorPageTests(FocusBase):
    def test_missing_session_shows_custom_404(self):
        self.login("mia")
        response = self.client.get(reverse("focus:detail", args=[999999]))
        self.assertContains(response, "Page not found", status_code=404)

    def test_unknown_url_shows_custom_404(self):
        response = self.client.get("/this/page/does/not/exist/")
        self.assertContains(response, "Page not found", status_code=404)

    def test_server_error_shows_custom_500(self):
        client = Client(raise_request_exception=False)
        client.login(username="mia", password=PW)
        with patch("focus.views.render", side_effect=RuntimeError("secret-detail")):
            response = client.get(reverse("focus:list"))
        self.assertContains(response, "Something went wrong", status_code=500)
        self.assertNotContains(response, "secret-detail", status_code=500)


# ---------------------------------------------------------------- data integrity
class ModelIntegrityTests(FocusBase):
    def test_model_validators(self):
        session = FocusSession(user=self.mia, title="ab", planned_minutes=3, notes="x" * 1001)
        with self.assertRaises(ValidationError) as error:
            session.full_clean()
        self.assertEqual(set(error.exception.message_dict), {"title", "planned_minutes", "notes"})

    def test_database_allows_one_active_session_per_user(self):
        FocusSession.objects.create(user=self.mia, title="Active one", planned_minutes=10,
                                    status=FocusSession.ACTIVE)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FocusSession.objects.create(user=self.mia, title="Active two", planned_minutes=10,
                                        status=FocusSession.ACTIVE)

    def test_database_rejects_minutes_out_of_range(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            FocusSession.objects.create(user=self.mia, title="Too long", planned_minutes=500)

    def test_deleting_category_keeps_the_sessions(self):
        session = FocusSession.objects.create(user=self.mia, title="Has category", planned_minutes=10,
                                              category=self.math)
        self.math.delete()
        session.refresh_from_db()
        self.assertIsNone(session.category)

    def test_deleting_student_deletes_their_sessions(self):
        self.leo.delete()
        self.assertFalse(FocusSession.objects.filter(title="Leo reading").exists())
