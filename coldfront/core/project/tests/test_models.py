import logging

from django.core.exceptions import ValidationError
from django.test import TestCase

from coldfront.core.test_helpers.factories import (
    FieldOfScienceFactory,
    ProjectFactory,
    ProjectStatusChoiceFactory,
    ProjectUserFactory,
    ProjectUserRoleChoiceFactory,
    ProjectUserStatusChoiceFactory,
    UserFactory,
)
from coldfront.core.project.models import Project, ProjectPermission

logging.disable(logging.CRITICAL)


class TestProject(TestCase):
    class Data:
        """Collection of test data, separated for readability"""

        def __init__(self):
            user = UserFactory(username='cgray')
            user.userprofile.is_pi = True
            user.save()

            fos = FieldOfScienceFactory(description='Chemistry')
            status = ProjectStatusChoiceFactory(name='Active')


            self.initial_fields = {
                'pi': user,
                'title': 'Angular momentum in QGP holography',
                'description': 'We want to estimate the quark chemical potential of a rotating sample of plasma.',
                'field_of_science': fos,
                'status': status,
                'force_review': True
            }

            self.unsaved_object = Project(**self.initial_fields)

    def setUp(self):
        self.data = self.Data()

    def test_fields_generic(self):
        self.assertEqual(0, len(Project.objects.all()))

        project_obj = self.data.unsaved_object
        project_obj.save()

        self.assertEqual(1, len(Project.objects.all()))

        retrieved_project = Project.objects.get(pk=project_obj.pk)

        for item in self.data.initial_fields.items():
            (field, initial_value) = item
            with self.subTest(item=item):
                saved_value = getattr(retrieved_project, field)
                self.assertEqual(initial_value, saved_value)
        self.assertEqual(project_obj, retrieved_project)

    def test_title_maxlength(self):
        expected_maximum_length = 255
        maximum_title = 'x' * expected_maximum_length

        project_obj = self.data.unsaved_object

        project_obj.title = maximum_title + 'x'
        with self.assertRaises(ValidationError):
            project_obj.clean_fields()

        project_obj.title = maximum_title
        project_obj.clean_fields()
        project_obj.save()

        retrieved_obj = Project.objects.get(pk=project_obj.pk)
        self.assertEqual(maximum_title, retrieved_obj.title)

    def test_auto_import_project_title(self):
        project_obj = self.data.unsaved_object
        assert project_obj.pk is None

        project_obj.title = 'Auto-Import Project'
        with self.assertRaises(ValidationError):
            project_obj.clean()

    def test_description_minlength(self):
        expected_minimum_length = 10
        minimum_description = 'x' * expected_minimum_length

        project_obj = self.data.unsaved_object

        project_obj.description = minimum_description[:-1]
        with self.assertRaises(ValidationError):
            project_obj.clean_fields()

        project_obj.description = minimum_description
        project_obj.clean_fields()
        project_obj.save()

        retrieved_obj = Project.objects.get(pk=project_obj.pk)
        self.assertEqual(minimum_description, retrieved_obj.description)

    def test_description_update_required_initially(self):
        project_obj = self.data.unsaved_object
        assert project_obj.pk is None

        project_obj.description = project_obj.DEFAULT_DESCRIPTION
        with self.assertRaises(ValidationError):
            project_obj.clean()

    def test_pi_foreignkey_on_delete(self):
        project_obj = self.data.unsaved_object
        project_obj.save()

        self.assertEqual(1, len(Project.objects.all()))

        project_obj.pi.delete()

        # expecting CASCADE
        with self.assertRaises(Project.DoesNotExist):
            Project.objects.get(pk=project_obj.pk)
        self.assertEqual(0, len(Project.objects.all()))

    def test_fos_foreignkey_on_delete(self):
        project_obj = self.data.unsaved_object
        project_obj.save()

        self.assertEqual(1, len(Project.objects.all()))

        project_obj.field_of_science.delete()

        # expecting CASCADE
        with self.assertRaises(Project.DoesNotExist):
            Project.objects.get(pk=project_obj.pk)
        self.assertEqual(0, len(Project.objects.all()))

    def test_status_foreignkey_on_delete(self):
        project_obj = self.data.unsaved_object
        project_obj.save()

        self.assertEqual(1, len(Project.objects.all()))

        project_obj.status.delete()

        # expecting CASCADE
        with self.assertRaises(Project.DoesNotExist):
            Project.objects.get(pk=project_obj.pk)
        self.assertEqual(0, len(Project.objects.all()))


class TestProjectUserPermissionsSecondPI(TestCase):
    """A ProjectUser with the PI role who is not project.pi gets the same project permissions."""

    @classmethod
    def setUpTestData(cls):
        cls.project = ProjectFactory()
        cls.pi_role = ProjectUserRoleChoiceFactory(name='PI')
        cls.second_pi = UserFactory(username='second_pi')
        cls.second_pi_projuser = ProjectUserFactory(
            project=cls.project, user=cls.second_pi, role=cls.pi_role
        )
        cls.plain_user = UserFactory(username='plain_user')
        ProjectUserFactory(project=cls.project, user=cls.plain_user)

    def test_user_permissions_second_pi_active_has_all_permissions(self):
        self.assertCountEqual(
            self.project.user_permissions(self.second_pi), list(ProjectPermission)
        )

    def test_user_permissions_project_pi_has_all_permissions(self):
        self.assertCountEqual(
            self.project.user_permissions(self.project.pi), list(ProjectPermission)
        )

    def test_user_permissions_general_manager_lacks_pi_permission(self):
        gm = UserFactory(username='gm_user')
        ProjectUserFactory(
            project=self.project, user=gm,
            role=ProjectUserRoleChoiceFactory(name='General Manager'),
        )
        perms = self.project.user_permissions(gm)
        self.assertIn(ProjectPermission.GENERAL_MANAGER, perms)
        self.assertNotIn(ProjectPermission.PI, perms)

    def test_user_permissions_plain_user_only_user_permission(self):
        self.assertEqual(
            self.project.user_permissions(self.plain_user), [ProjectPermission.USER]
        )

    def test_user_permissions_second_pi_deactivated_has_no_permissions(self):
        self.second_pi_projuser.status = ProjectUserStatusChoiceFactory(name='Deactivated')
        self.second_pi_projuser.save()
        self.assertEqual(self.project.user_permissions(self.second_pi), [])

    def test_is_pi_true_for_project_pi_and_second_pi_only(self):
        pi_projuser = ProjectUserFactory(
            project=self.project, user=self.project.pi,
            role=ProjectUserRoleChoiceFactory(name='User'),
        )
        plain_projuser = self.project.projectuser_set.get(user=self.plain_user)
        self.assertTrue(pi_projuser.is_pi)
        self.assertTrue(self.second_pi_projuser.is_pi)
        self.assertFalse(plain_projuser.is_pi)
