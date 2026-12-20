from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from planner.models import Assignment, AssignmentEmailReminder
from planner.email_service import send_studynest_email


class Command(BaseCommand):
    help = "Send automatic assignment deadline email reminders."

    def handle(self, *args, **options):
        now = timezone.now()

        reminder_windows = [
            ("24_hours", timedelta(hours=24)),
            ("1_hour", timedelta(hours=1)),
        ]

        sent_count = 0
        failed_count = 0

        for reminder_type, window in reminder_windows:
            start = now + window
            end = start + timedelta(minutes=10)

            assignments = Assignment.objects.filter(
                deadline__gt=now,
                deadline__gte=start,
                deadline__lt=end,
            ).exclude(status="Submitted").select_related("user")

            for assignment in assignments:
                if not assignment.user.email:
                    continue

                reminder = None
                created = False

                try:
                    reminder, created = (
                        AssignmentEmailReminder.objects.get_or_create(
                            assignment=assignment,
                            reminder_type=reminder_type,
                        )
                    )

                    if not created:
                        continue

                    subject = (
                        f"StudyNest Deadline Reminder: {assignment.title}"
                    )

                    body = (
                        f"Hello {assignment.user.username},\n\n"
                        "This is your StudyNest reminder.\n\n"
                        f"Assignment: {assignment.title}\n"
                        f"Deadline: "
                        f"{timezone.localtime(assignment.deadline).strftime('%Y-%m-%d %I:%M %p')}\n\n"
                        "Please remember to submit your assignment on time.\n\n"
                        "StudyNest"
                    )

                    send_studynest_email(
                        assignment.user.email,
                        subject,
                        body,
                    )

                    sent_count += 1
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Sent {reminder_type} reminder: "
                            f"{assignment.title}"
                        )
                    )

                except Exception as error:
                    if reminder is not None and created:
                        reminder.delete()

                    failed_count += 1
                    self.stderr.write(
                        self.style.ERROR(
                            f"Failed: {assignment.title}: {error}"
                        )
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f"Finished. Sent: {sent_count}, Failed: {failed_count}"
            )
        )
