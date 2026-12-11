import logging

from django.test import TestCase

from coldfront.core.project.forms import ProjectAddUsersToAllocationForm, ProjectUserUpdateForm
from coldfront.core.test_helpers.factories import (
    setup_models,
    AllocationFactory,
    ProjectFactory,
    ProjectUserFactory,
    ProjectUserRoleChoiceFactory,
    ResourceFactory,
    UserFactory,
)

logging.disable(logging.CRITICAL)

SELECT_ALL = ('__select_all__', 'Select All')


class ProjectAddUsersToAllocationFormTest(TestCase):
    """Tests for ProjectAddUsersToAllocationForm"""

    @classmethod
    def setUpTestData(cls):
        setup_models(cls)

    def add_cluster_allocation(self, name):
        resource = ResourceFactory(name=name, resource_type__name='Cluster')
        allocation = AllocationFactory(project=self.project, justification=f'{name} test')
        allocation.resources.add(resource)
        return allocation

    def get_choices(self):
        form = ProjectAddUsersToAllocationForm(self.pi_user, self.project.pk)
        return list(form.fields['allocation'].choices)

    def test_allocation_choices_single_allocation_omits_select_all(self):
        """With only one allocation, "Select All" is not offered."""
        choices = self.get_choices()
        self.assertEqual(len(choices), 1)
        self.assertNotIn(SELECT_ALL, choices)

    def test_allocation_choices_multiple_allocations_first_choice_is_select_all(self):
        """The template's JS treats allocation_0 as "Select All"; if a real
        allocation lands there, clicking it toggles every other checkbox."""
        self.add_cluster_allocation('another cluster')
        choices = self.get_choices()
        self.assertEqual(len(choices), 3)
        self.assertEqual(choices[0], SELECT_ALL)

    def test_allocation_choices_multiple_allocations_sorted_by_full_label(self):
        """Allocation choices after "Select All" are sorted case-insensitively by full label."""
        self.add_cluster_allocation('another cluster')
        self.add_cluster_allocation('Test Cluster B')
        labels = [label for _, label in self.get_choices()][1:]
        self.assertEqual(len(labels), 3)
        self.assertEqual(labels, sorted(labels, key=str.lower))


class ProjectUserUpdateFormRoleChoicesTest(TestCase):
    """Who is offered the General Manager role in ProjectUserUpdateForm"""

    @classmethod
    def setUpTestData(cls):
        cls.project = ProjectFactory()
        for name in ['User', 'Access Manager', 'Storage Manager', 'General Manager']:
            ProjectUserRoleChoiceFactory(name=name)
        cls.second_pi = UserFactory(username='second_pi')
        ProjectUserFactory(
            project=cls.project, user=cls.second_pi,
            role=ProjectUserRoleChoiceFactory(name='PI'),
        )
        cls.gm = UserFactory(username='gm_user')
        ProjectUserFactory(
            project=cls.project, user=cls.gm,
            role=ProjectUserRoleChoiceFactory(name='General Manager'),
        )
        cls.superuser = UserFactory(username='admin_user', is_superuser=True)

    def role_names(self, request_user):
        form = ProjectUserUpdateForm(request_user, self.project.pk)
        return set(form.fields['role'].queryset.values_list('name', flat=True))

    def test_role_choices_project_pi_includes_general_manager(self):
        self.assertIn('General Manager', self.role_names(self.project.pi))

    def test_role_choices_second_pi_includes_general_manager(self):
        self.assertIn('General Manager', self.role_names(self.second_pi))

    def test_role_choices_superuser_includes_general_manager(self):
        self.assertIn('General Manager', self.role_names(self.superuser))

    def test_role_choices_general_manager_excludes_general_manager(self):
        self.assertNotIn('General Manager', self.role_names(self.gm))

    def test_role_choices_never_include_pi(self):
        self.assertNotIn('PI', self.role_names(self.second_pi))
