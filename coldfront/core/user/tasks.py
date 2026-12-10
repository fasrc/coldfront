import logging

from django.db.models import Q
from django_q.models import Schedule

from coldfront.core.project.models import Project, ProjectUser
from coldfront.core.user.models import UserProfile

logger = logging.getLogger(__name__)

SCHEDULED_TASKS = [
    {'name': 'sync_userprofile_is_pi', 'schedule_type': Schedule.DAILY},
]

# A user is a PI if they are a PI of at least one project in one of these statuses.
PI_PROJECT_STATUSES = ('New', 'Active')


def sync_userprofile_is_pi():
    """Set UserProfile.is_pi to whether the user is a PI of any New or Active project.

    A user counts as a PI of a project if they are its PI of record (Project.pi) or an
    Active ProjectUser with the PI role.

    Returns:
        tuple[int, int]: the number of profiles set to is_pi=True and to is_pi=False.
    """
    pi_of_record_ids = Project.objects.filter(
        status__name__in=PI_PROJECT_STATUSES
    ).values('pi_id')
    pi_role_ids = ProjectUser.objects.filter(
        role__name='PI',
        status__name='Active',
        project__status__name__in=PI_PROJECT_STATUSES,
    ).values('user_id')
    is_pi_condition = Q(user_id__in=pi_of_record_ids) | Q(user_id__in=pi_role_ids)

    promoted = UserProfile.objects.filter(is_pi_condition, is_pi=False).update(is_pi=True)
    demoted = UserProfile.objects.filter(is_pi=True).exclude(is_pi_condition).update(is_pi=False)
    logger.info(
        'Synced UserProfile.is_pi: %s set True, %s set False.',
        promoted,
        demoted,
        extra={'category': 'task', 'status': 'success'},
    )
    return promoted, demoted
