import logging
from .models import Exam
import calendar
from datetime import date, datetime

from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone

from .models import Task, Note

logger = logging.getLogger(__name__)


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm_password", "")

        if not username or not email or not password:
            messages.error(request, "Please complete all fields.")
        elif password != confirm:
            messages.error(request, "Passwords do not match.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
        elif User.objects.filter(email=email).exists():
            messages.error(request, "Email already registered.")
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )
            login(request, user)
            return redirect("dashboard")

    return render(request, "planner/register.html")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)

        if user:
            login(request, user)
            return redirect("dashboard")

        messages.error(request, "Invalid username or password.")

    return render(request, "planner/login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


def build_calendar(user, year, month):
    cal = calendar.Calendar(firstweekday=6)
    weeks = []

    for week in cal.monthdatescalendar(year, month):
        row = []
        for day in week:
            count = Task.objects.filter(
                user=user,
                due_date__date=day
            ).count()

            row.append({
                "day": day.day,
                "date": day.isoformat(),
                "in_month": day.month == month,
                "today": day == timezone.localdate(),
                "count": count,
            })
        weeks.append(row)

    previous_month = month - 1
    previous_year = year
    if previous_month == 0:
        previous_month = 12
        previous_year -= 1

    next_month = month + 1
    next_year = year
    if next_month == 13:
        next_month = 1
        next_year += 1

    return {
        "calendar_weeks": weeks,
        "calendar_month": date(year, month, 1).strftime("%B %Y"),
        "previous_month": previous_month,
        "previous_year": previous_year,
        "next_month": next_month,
        "next_year": next_year,
    }


def dashboard(request):
    if not request.user.is_authenticated:
        return redirect("login")

    today = timezone.localdate()
    try:
        year = int(request.GET.get("year", today.year))
        month = int(request.GET.get("month", today.month))
        if month not in range(1, 13):
            raise ValueError
        date(year, month, 1)
    except (ValueError, TypeError):
        year, month = today.year, today.month

    task_list = Task.objects.filter(user=request.user)
    total = task_list.count()
    completed = task_list.filter(completed=True).count()

    context = {
        "tasks": task_list[:5],
        "total": total,
        "completed": completed,
        "pending": total - completed,
        "high_priority_tasks": task_list.filter(priority="High", completed=False)[:5],
        "medium_priority_tasks": task_list.filter(priority="Medium", completed=False)[:5],
        "low_priority_tasks": task_list.filter(priority="Low", completed=False)[:5],
        "progress": round(completed / total * 100) if total else 0,
        "notes_count": Note.objects.filter(user=request.user).count(),
        "today": today,
    }
    context.update(build_calendar(request.user, year, month))

    return render(request, "planner/dashboard.html", context)


@login_required
def tasks(request):
    task_list = Task.objects.filter(user=request.user)
    search = request.GET.get("q", "").strip()
    selected_date = request.GET.get("date", "").strip()

    if search:
        task_list = task_list.filter(title__icontains=search)

    if selected_date:
        try:
            date.fromisoformat(selected_date)
            task_list = task_list.filter(due_date__date=selected_date)
        except ValueError:
            selected_date = ""

    return render(request, "planner/tasks.html", {
        "tasks": task_list,
        "search": search,
        "selected_date": selected_date,
    })


def save_task_from_post(request, task):
    title = request.POST.get("title", "").strip()
    description = request.POST.get("description", "").strip()
    due_value = request.POST.get("due_date", "").strip()
    priority = request.POST.get("priority", "Medium")

    if not title:
        messages.error(request, "Task title is required.")
        return False

    if priority not in ["High", "Medium", "Low"]:
        priority = "Medium"

    due_date = None
    if due_value:
        try:
            due_date = datetime.fromisoformat(due_value)
            if timezone.is_naive(due_date):
                due_date = timezone.make_aware(
                    due_date,
                    timezone.get_current_timezone()
                )
        except ValueError:
            messages.error(request, "Please enter a valid date and time.")
            return False

    task.title = title
    task.description = description
    task.due_date = due_date
    task.priority = priority
    task.save()
    return True


@login_required
def task_add(request):
    if request.method == "POST":
        task = Task(user=request.user)
        if save_task_from_post(request, task):
            messages.success(request, "Task created successfully.")
            return redirect("tasks")

    return render(request, "planner/task_form.html", {
        "page_title": "Create a Task",
        "button_text": "Save Task",
    })


@login_required
def task_edit(request, pk):
    task = get_object_or_404(Task, pk=pk, user=request.user)

    if request.method == "POST":
        if save_task_from_post(request, task):
            messages.success(request, "Task updated successfully.")
            return redirect("tasks")

    return render(request, "planner/task_form.html", {
        "task": task,
        "page_title": "Edit Task",
        "button_text": "Update Task",
    })


@login_required
def task_toggle(request, pk):
    if request.method == "POST":
        task = get_object_or_404(Task, pk=pk, user=request.user)
        task.completed = not task.completed
        task.save()
    return redirect("tasks")


@login_required
def task_delete(request, pk):
    if request.method == "POST":
        get_object_or_404(Task, pk=pk, user=request.user).delete()
        messages.success(request, "Task deleted.")
    return redirect("tasks")


@login_required
def notes(request):
    search = request.GET.get("q", "").strip()
    note_list = Note.objects.filter(user=request.user)

    if search:
        note_list = note_list.filter(
            Q(title__icontains=search) |
            Q(content__icontains=search)
        )

    return render(request, "planner/notes.html", {
        "notes": note_list,
        "edit_note": None,
        "search": search,
    })


@login_required
def note_detail(request, pk):
    note = get_object_or_404(Note, pk=pk, user=request.user)
    return render(request, "planner/note_detail.html", {
        "note": note,
    })


@login_required
def note_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        content = request.POST.get("content", "").strip()

        if title and content:
            Note.objects.create(
                user=request.user,
                title=title,
                content=content
            )
            messages.success(request, "Note saved successfully.")
            return redirect("notes")

        messages.error(request, "Please complete both fields.")

    return redirect("notes")


@login_required
def note_edit(request, pk):
    note = get_object_or_404(Note, pk=pk, user=request.user)

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        content = request.POST.get("content", "").strip()

        if title and content:
            note.title = title
            note.content = content
            note.save()
            messages.success(request, "Note updated successfully.")
            return redirect("notes")

        messages.error(request, "Please complete both fields.")

    return render(request, "planner/notes.html", {
        "notes": Note.objects.filter(user=request.user),
        "edit_note": note,
    })


@login_required
def note_delete(request, pk):
    if request.method == "POST":
        get_object_or_404(Note, pk=pk, user=request.user).delete()
        messages.success(request, "Note deleted.")
    return redirect("notes")


# =========================================
# STUDYNEST PREMIUM FEATURES
# =========================================

from .models import (
    Subject, Assignment, Habit, HabitLog,
    StudySession, TimetableEntry, Reminder
)
from django.utils import timezone
from django.contrib import messages
from django.shortcuts import get_object_or_404
from datetime import timedelta


@login_required
def premium_home(request):
    today = timezone.localdate()
    return render(request, "planner/premium_home.html", {
        "subjects": Subject.objects.filter(user=request.user),
        "assignments": Assignment.objects.filter(user=request.user).exclude(status="Submitted")[:5],
        "habits": Habit.objects.filter(user=request.user, active=True),
        "sessions": StudySession.objects.filter(
            user=request.user,
            completed_at__date=today
        ),
        "today": today,
        "total_assignments": Assignment.objects.filter(user=request.user).count(),
        "completed_assignments": Assignment.objects.filter(
            user=request.user, status="Submitted"
        ).count(),
    })


@login_required
def subject_add(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if name:
            Subject.objects.get_or_create(user=request.user, name=name)
            messages.success(request, "Subject added.")
    return redirect("premium_home")


@login_required
def assignment_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        if title:
            Assignment.objects.create(
                user=request.user,
                title=title,
                deadline=request.POST.get("deadline") or None,
                priority=request.POST.get("priority", "Medium"),
                description=request.POST.get("description", "")
            )
            messages.success(request, "Assignment added.")
    return redirect(
        "assignments" if request.POST.get("return_to") == "assignments"
        else "premium_home"
    )


@login_required
def assignment_complete(request, pk):
    if request.method == "POST":
        item = get_object_or_404(Assignment, pk=pk, user=request.user)
        item.status = "Submitted"
        item.save()
    return redirect(
        "assignments" if request.POST.get("return_to") == "assignments"
        else "premium_home"
    )


@login_required
def habit_add(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if name:
            Habit.objects.create(user=request.user, name=name)
            messages.success(request, "Habit added.")
    return redirect("premium_home")


@login_required
def habit_toggle(request, pk):
    if request.method == "POST":
        habit = get_object_or_404(Habit, pk=pk, user=request.user)
        today = timezone.localdate()
        log, created = HabitLog.objects.get_or_create(
            user=request.user,
            habit=habit,
            completed_date=today
        )
        if not created:
            log.delete()
    return redirect("premium_home")


@login_required
def focus_save(request):
    if request.method == "POST":
        try:
            minutes = int(request.POST.get("minutes", 25))
            if 1 <= minutes <= 180:
                StudySession.objects.create(
                    user=request.user,
                    duration_minutes=minutes
                )
                messages.success(request, "Focus session saved.")
        except (ValueError, TypeError):
            messages.error(request, "Invalid session duration.")
    return redirect("premium_home")


@login_required
def timetable_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        start = request.POST.get("start_time")
        end = request.POST.get("end_time")

        try:
            day = int(request.POST.get("day", 0))

            if not title or not start or not end:
                messages.error(request, "Please fill in all timetable fields.")
            elif day < 0 or day > 6:
                messages.error(request, "Please select a valid day.")
            elif start >= end:
                messages.error(request, "End time must be after start time.")
            else:
                TimetableEntry.objects.create(
                    user=request.user,
                    title=title,
                    day=day,
                    start_time=start,
                    end_time=end
                )
                messages.success(request, "Timetable session added successfully.")

        except (ValueError, TypeError):
            messages.error(request, "Invalid timetable information.")

    return redirect("premium_home")


@login_required
def analytics(request):
    from datetime import timedelta

    today = timezone.localdate()
    week_start = today - timedelta(days=6)
    month_start = today.replace(day=1)

    sessions = StudySession.objects.filter(
        user=request.user,
        completed_at__date__gte=week_start,
        completed_at__date__lte=today
    ).order_by("-completed_at")

    monthly_sessions = StudySession.objects.filter(
        user=request.user,
        completed_at__date__gte=month_start,
        completed_at__date__lte=today
    )

    total_minutes = sum(x.duration_minutes for x in sessions)
    monthly_minutes = sum(x.duration_minutes for x in monthly_sessions)

    daily_data = []
    for offset in range(7):
        day = week_start + timedelta(days=offset)
        minutes = sum(
            x.duration_minutes for x in sessions
            if timezone.localtime(x.completed_at).date() == day
        )
        daily_data.append({
            "label": day.strftime("%a"),
            "minutes": minutes,
            "bar_height": max(5, round(minutes / max(
                [sum(
                    x.duration_minutes for x in sessions
                    if timezone.localtime(x.completed_at).date() == week_start + timedelta(days=i)
                ) for i in range(7)] + [1]
            ) * 100))
        })

    all_tasks = Task.objects.filter(user=request.user)
    total_tasks = all_tasks.count()
    completed_tasks = all_tasks.filter(completed=True).count()

    all_assignments = Assignment.objects.filter(user=request.user)
    total_assignments = all_assignments.count()
    completed_assignments = all_assignments.filter(status="Submitted").count()

    return render(request, "planner/analytics.html", {
        "sessions": sessions[:10],
        "total_minutes": total_minutes,
        "total_sessions": sessions.count(),
        "monthly_minutes": monthly_minutes,
        "daily_data": daily_data,
        "completed_tasks": completed_tasks,
        "total_tasks": total_tasks,
        "remaining_tasks": total_tasks - completed_tasks,
        "task_rate": round(completed_tasks / total_tasks * 100) if total_tasks else 0,
        "completed_assignments": completed_assignments,
        "total_assignments": total_assignments,
        "assignment_rate": round(completed_assignments / total_assignments * 100) if total_assignments else 0,
        "habits": Habit.objects.filter(user=request.user, active=True).count(),
    })
from .models import Exam, Grade, AttendanceRecord
from datetime import date
from decimal import Decimal, InvalidOperation


@login_required
def student_hub(request):
    today = timezone.localdate()

    if request.method == "POST":
        action = request.POST.get("action", "")

        if action == "add_exam":
            title = request.POST.get("title", "").strip()
            subject = request.POST.get("subject_name", "").strip()
            exam_date = request.POST.get("exam_date", "")

            if title and exam_date:
                try:
                    parsed_date = date.fromisoformat(exam_date)
                    if parsed_date < today:
                        messages.error(request, "Please choose today or a future exam date.")
                    else:
                        Exam.objects.create(
                            user=request.user,
                            title=title,
                            subject_name=subject,
                            exam_date=parsed_date
                        )
                        messages.success(request, "Exam added successfully.")
                except ValueError:
                    messages.error(request, "Please enter a valid exam date.")
            else:
                messages.error(request, "Enter an exam title and date.")

        elif action == "add_grade":
            subject = request.POST.get("subject_name", "").strip()
            assessment = request.POST.get("assessment", "").strip()

            try:
                score = Decimal(request.POST.get("score", ""))
                maximum = Decimal(request.POST.get("max_score", ""))

                if not subject or not assessment:
                    messages.error(request, "Enter the subject and assessment name.")
                elif maximum <= 0 or score < 0 or score > maximum:
                    messages.error(request, "Check the marks and maximum marks.")
                else:
                    Grade.objects.create(
                        user=request.user,
                        subject_name=subject,
                        assessment=assessment,
                        score=score,
                        max_score=maximum
                    )
                    messages.success(request, "Grade saved.")
            except (InvalidOperation, TypeError):
                messages.error(request, "Enter valid marks.")

        elif action == "add_attendance":
            subject = request.POST.get("subject_name", "").strip()
            attendance_date = request.POST.get("attendance_date", "")
            status = request.POST.get("status", "")

            if subject and attendance_date and status in ["Present", "Absent", "Late"]:
                try:
                    parsed_date = date.fromisoformat(attendance_date)
                    if parsed_date > today:
                        messages.error(request, "Attendance cannot be recorded for a future date.")
                    else:
                        AttendanceRecord.objects.create(
                            user=request.user,
                            subject_name=subject,
                            attendance_date=parsed_date,
                            status=status
                        )
                        messages.success(request, "Attendance recorded.")
                except ValueError:
                    messages.error(request, "Enter a valid date.")
            else:
                messages.error(request, "Complete all attendance fields.")

        elif action == "delete_exam":
            Exam.objects.filter(
                pk=request.POST.get("item_id"),
                user=request.user
            ).delete()
            messages.success(request, "Exam deleted.")

        elif action == "delete_grade":
            Grade.objects.filter(
                pk=request.POST.get("item_id"),
                user=request.user
            ).delete()
            messages.success(request, "Grade deleted.")

        elif action == "delete_attendance":
            AttendanceRecord.objects.filter(
                pk=request.POST.get("item_id"),
                user=request.user
            ).delete()
            messages.success(request, "Attendance record deleted.")

        return redirect("student_hub")

    exams = Exam.objects.filter(user=request.user)
    exam_data = []

    for exam in exams:
        exam_data.append({
            "exam": exam,
            "days_left": (exam.exam_date - today).days
        })

    grades = Grade.objects.filter(user=request.user)
    grade_total = sum(float(g.percentage()) for g in grades)
    grade_average = round(grade_total / grades.count(), 1) if grades.exists() else 0

    attendance = AttendanceRecord.objects.filter(user=request.user)
    attendance_total = attendance.count()
    attendance_present = attendance.filter(status="Present").count()
    attendance_rate = round(attendance_present / attendance_total * 100, 1) if attendance_total else 0

    return render(request, "planner/student_hub.html", {
        "exams": exam_data,
        "grades": grades,
        "grade_average": grade_average,
        "attendance": attendance[:30],
        "attendance_rate": attendance_rate,
        "attendance_total": attendance_total,
        "today": today,
    })


# ==========================================
# COMMAND CENTER UPGRADE
# ==========================================

from datetime import date, datetime, time
from calendar import Calendar
from django.utils.dateparse import parse_datetime, parse_date
from .models import Task


@login_required
def premium_home(request):
    today = timezone.localdate()

    month_value = request.GET.get("month", "")
    try:
        selected_month = date.fromisoformat(month_value + "-01") if month_value else today.replace(day=1)
    except ValueError:
        selected_month = today.replace(day=1)

    subjects = Subject.objects.filter(user=request.user)
    assignments = Assignment.objects.filter(user=request.user).order_by("deadline")
    habits = Habit.objects.filter(user=request.user, active=True)
    tasks = Task.objects.filter(user=request.user).order_by("due_date")
    reminders = Reminder.objects.filter(user=request.user, completed=False).order_by("remind_at")
    timetable = TimetableEntry.objects.filter(user=request.user).order_by("day", "start_time")
    sessions = StudySession.objects.filter(user=request.user, completed_at__date=today)

    habit_logs = set(
        HabitLog.objects.filter(
            user=request.user, completed_date=today
        ).values_list("habit_id", flat=True)
    )

    events = {}

    def add_event(event_date, label, kind):
        if not event_date:
            return
        events.setdefault(event_date, []).append({
            "label": label,
            "kind": kind
        })

    for task in tasks:
        if task.due_date:
            add_event(timezone.localtime(task.due_date).date(), task.title, "Task")

    for assignment in assignments:
        if assignment.deadline:
            add_event(timezone.localtime(assignment.deadline).date(), assignment.title, "Assignment")

    for reminder in reminders:
        add_event(timezone.localtime(reminder.remind_at).date(), reminder.title, "Reminder")

    weeks = []
    for week in Calendar(firstweekday=0).monthdatescalendar(
        selected_month.year, selected_month.month
    ):
        week_data = []
        for day in week:
            week_data.append({
                "date": day,
                "number": day.day,
                "current_month": day.month == selected_month.month,
                "is_today": day == today,
                "events": events.get(day, [])
            })
        weeks.append(week_data)

    previous_month = (
        selected_month.replace(day=1) - timedelta(days=1)
    ).replace(day=1)
    next_month = (
        (selected_month.replace(day=28) + timedelta(days=4))
    ).replace(day=1)

    day_names = [
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
    ]

    timetable_days = []
    for index, name in enumerate(day_names):
        timetable_days.append({
            "name": name,
            "entries": timetable.filter(day=index)
        })

    return render(request, "planner/premium_home.html", {
        "today": today,
        "subjects": subjects,
        "assignments": assignments,
        "habits": habits,
        "habit_logs": habit_logs,
        "tasks": tasks,
        "reminders": reminders,
        "timetable_days": timetable_days,
        "sessions": sessions,
        "total_assignments": assignments.count(),
        "completed_assignments": assignments.filter(status="Submitted").count(),
        "pending_assignments": assignments.exclude(status="Submitted").count(),
        "weeks": weeks,
        "selected_month": selected_month,
        "previous_month": previous_month,
        "next_month": next_month,
    })


@login_required
def command_task_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        due = request.POST.get("due_date", "")
        if title:
            parsed = parse_datetime(due) if due else None
            if parsed and timezone.is_naive(parsed):
                parsed = timezone.make_aware(parsed)
            Task.objects.create(
                user=request.user,
                title=title,
                due_date=parsed,
                priority=request.POST.get("priority", "Medium"),
                description=request.POST.get("description", "")
            )
            messages.success(request, "Task added.")
    return redirect("premium_home")


@login_required
def command_reminder_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        remind_at = parse_datetime(request.POST.get("remind_at", ""))
        if title and remind_at:
            if timezone.is_naive(remind_at):
                remind_at = timezone.make_aware(remind_at)
            Reminder.objects.create(
                user=request.user,
                title=title,
                remind_at=remind_at,
                repeat_daily=request.POST.get("repeat_daily") == "on"
            )
            messages.success(request, "Reminder added.")
        else:
            messages.error(request, "Enter a reminder title and date/time.")
    return redirect("premium_home")



# ==========================================
# COMMAND CENTER UPGRADE
# ==========================================

from datetime import date, datetime, time
from calendar import Calendar
from django.utils.dateparse import parse_datetime, parse_date
from .models import Task


@login_required
def premium_home(request):
    today = timezone.localdate()

    exams = Exam.objects.filter(user=request.user).order_by("exam_date")
    exam_items = [
        {
            "exam": exam,
            "days_remaining": (exam.exam_date - today).days
        }
        for exam in exams
    ]


    month_value = request.GET.get("month", "")
    try:
        selected_month = date.fromisoformat(month_value + "-01") if month_value else today.replace(day=1)
    except ValueError:
        selected_month = today.replace(day=1)

    subjects = Subject.objects.filter(user=request.user)
    assignments = Assignment.objects.filter(user=request.user).order_by("deadline")
    habits = Habit.objects.filter(user=request.user, active=True)
    tasks = Task.objects.filter(user=request.user).order_by("due_date")
    reminders = Reminder.objects.filter(user=request.user, completed=False).order_by("remind_at")
    timetable = TimetableEntry.objects.filter(user=request.user).order_by("day", "start_time")
    sessions = StudySession.objects.filter(user=request.user, completed_at__date=today)

    habit_logs = set(
        HabitLog.objects.filter(
            user=request.user, completed_date=today
        ).values_list("habit_id", flat=True)
    )

    events = {}

    def add_event(event_date, label, kind):
        if not event_date:
            return
        events.setdefault(event_date, []).append({
            "label": label,
            "kind": kind
        })

    for task in tasks:
        if task.due_date:
            add_event(timezone.localtime(task.due_date).date(), task.title, "Task")

    for assignment in assignments:
        if assignment.deadline:
            add_event(timezone.localtime(assignment.deadline).date(), assignment.title, "Assignment")

    for reminder in reminders:
        add_event(timezone.localtime(reminder.remind_at).date(), reminder.title, "Reminder")

    weeks = []
    for week in Calendar(firstweekday=0).monthdatescalendar(
        selected_month.year, selected_month.month
    ):
        week_data = []
        for day in week:
            week_data.append({
                "date": day,
                "number": day.day,
                "current_month": day.month == selected_month.month,
                "is_today": day == today,
                "events": events.get(day, [])
            })
        weeks.append(week_data)

    previous_month = (
        selected_month.replace(day=1) - timedelta(days=1)
    ).replace(day=1)
    next_month = (
        (selected_month.replace(day=28) + timedelta(days=4))
    ).replace(day=1)

    day_names = [
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
    ]

    timetable_days = []
    for index, name in enumerate(day_names):
        timetable_days.append({
            "name": name,
            "entries": timetable.filter(day=index)
        })

    return render(request, "planner/premium_home.html", {
        "today": today,
        "exam_items": exam_items,
        "subjects": subjects,
        "assignments": assignments,
        "habits": habits,
        "habit_logs": habit_logs,
        "tasks": tasks,
        "reminders": reminders,
        "timetable_days": timetable_days,
        "sessions": sessions,
        "total_assignments": assignments.count(),
        "completed_assignments": assignments.filter(status="Submitted").count(),
        "weeks": weeks,
        "selected_month": selected_month,
        "previous_month": previous_month,
        "next_month": next_month,
    })


@login_required
def command_task_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        due = request.POST.get("due_date", "")
        if title:
            parsed = parse_datetime(due) if due else None
            if parsed and timezone.is_naive(parsed):
                parsed = timezone.make_aware(parsed)
            Task.objects.create(
                user=request.user,
                title=title,
                due_date=parsed,
                priority=request.POST.get("priority", "Medium"),
                description=request.POST.get("description", "")
            )
            messages.success(request, "Task added.")
    return redirect("premium_home")


@login_required
def command_reminder_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        remind_at = parse_datetime(request.POST.get("remind_at", ""))
        if title and remind_at:
            if timezone.is_naive(remind_at):
                remind_at = timezone.make_aware(remind_at)
            Reminder.objects.create(
                user=request.user,
                title=title,
                remind_at=remind_at,
                repeat_daily=request.POST.get("repeat_daily") == "on"
            )
            messages.success(request, "Reminder added.")
        else:
            messages.error(request, "Enter a reminder title and date/time.")
    return redirect("premium_home")


@login_required
def command_item_edit(request, kind, pk):
    models_map = {
        "subject": Subject,
        "assignment": Assignment,
        "habit": Habit,
        "timetable": TimetableEntry,
        "reminder": Reminder,
        "task": Task,
    }

    model = models_map.get(kind)
    if model is None:
        return redirect("premium_home")

    item = get_object_or_404(model, pk=pk, user=request.user)

    if request.method == "POST":
        try:
            if kind == "subject":
                item.name = request.POST.get("name", "").strip()
                item.color = request.POST.get("color", "#D6B36A")

            elif kind == "assignment":
                item.title = request.POST.get("title", "").strip()
                item.description = request.POST.get("description", "")
                item.priority = request.POST.get("priority", "Medium")
                item.status = request.POST.get("status", "Pending")
                raw = request.POST.get("deadline", "")
                parsed = parse_datetime(raw) if raw else None
                if parsed and timezone.is_naive(parsed):
                    parsed = timezone.make_aware(parsed)
                item.deadline = parsed

            elif kind == "habit":
                item.name = request.POST.get("name", "").strip()
                item.active = request.POST.get("active") == "on"

            elif kind == "timetable":
                item.title = request.POST.get("title", "").strip()
                item.day = int(request.POST.get("day", 0))
                item.start_time = request.POST.get("start_time")
                item.end_time = request.POST.get("end_time")
                if not (0 <= item.day <= 6 and item.start_time < item.end_time):
                    raise ValueError("Check the timetable day and times.")

            elif kind == "reminder":
                item.title = request.POST.get("title", "").strip()
                raw = request.POST.get("remind_at", "")
                parsed = parse_datetime(raw) if raw else None
                if not parsed:
                    raise ValueError("Enter a valid reminder date and time.")
                if timezone.is_naive(parsed):
                    parsed = timezone.make_aware(parsed)
                item.remind_at = parsed
                item.repeat_daily = request.POST.get("repeat_daily") == "on"
                item.completed = request.POST.get("completed") == "on"

            elif kind == "task":
                item.title = request.POST.get("title", "").strip()
                item.description = request.POST.get("description", "")
                item.priority = request.POST.get("priority", "Medium")
                raw = request.POST.get("due_date", "")
                parsed = parse_datetime(raw) if raw else None
                if parsed and timezone.is_naive(parsed):
                    parsed = timezone.make_aware(parsed)
                item.due_date = parsed

            if not any([
                getattr(item, "name", None) == "",
                getattr(item, "title", None) == ""
            ]):
                item.save()
                messages.success(request, "Changes saved successfully.")
                return redirect("assignments" if kind == "assignment" else "premium_home")

            raise ValueError("The name or title cannot be empty.")

        except (ValueError, TypeError):
            messages.error(request, "Please check the information and try again.")

    return render(request, "planner/command_edit.html", {
        "item": item,
        "kind": kind,
    })


@login_required
def command_item_delete(request, kind, pk):
    models_map = {
        "subject": Subject,
        "assignment": Assignment,
        "habit": Habit,
        "timetable": TimetableEntry,
        "reminder": Reminder,
        "task": Task,
    }

    model = models_map.get(kind)
    if model and request.method == "POST":
        item = get_object_or_404(model, pk=pk, user=request.user)
        item.delete()
        messages.success(request, "Item deleted.")
    return redirect("assignments" if kind == "assignment" else "premium_home")


@login_required
def exam_add(request):
    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        subject_name = request.POST.get("subject_name", "").strip()
        exam_date = request.POST.get("exam_date", "").strip()

        if title and exam_date:
            try:
                from datetime import date
                parsed_date = date.fromisoformat(exam_date)

                Exam.objects.create(
                    user=request.user,
                    title=title,
                    subject_name=subject_name,
                    exam_date=parsed_date
                )
                messages.success(request, "Exam added successfully.")
            except ValueError:
                messages.error(request, "Please enter a valid exam date.")
        else:
            messages.error(request, "Exam name and date are required.")

    return redirect("premium_home")


@login_required
def exam_delete(request, pk):
    if request.method == "POST":
        exam = get_object_or_404(
            Exam,
            pk=pk,
            user=request.user
        )
        exam.delete()
        messages.success(request, "Exam deleted.")

    return redirect("premium_home")


# STUDYNEST EMAIL OTP PASSWORD RESET
def forgot_password(request):
    import secrets
    from datetime import timedelta
    from django.contrib.auth.hashers import make_password
    from .email_service import send_studynest_email
    from django.utils import timezone
    from .models import OTPChallenge

    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        user = User.objects.filter(email__iexact=email).first()

        if user:
            OTPChallenge.objects.filter(user=user, verified=False).delete()

            code = f"{secrets.randbelow(1000000):06d}"
            challenge = OTPChallenge.objects.create(
                user=user,
                code_hash=make_password(code),
                expires_at=timezone.now() + timedelta(minutes=5),
            )

            try:
                send_studynest_email(
                    user.email,
                    "StudyNest Password Reset Code",
                    f"Your StudyNest password reset code is {code}. "
                    "It expires in 5 minutes. Do not share this code.",
                )
                request.session["password_reset_challenge"] = challenge.pk
                messages.success(request, "If the account exists, a verification code has been sent to its email.")
                return redirect("verify_reset_otp")
            except Exception:
                logger.exception("StudyNest password-reset email delivery failed.")
                challenge.delete()
                messages.error(request, "Email delivery is not configured yet. Please try again later.")
        else:
            messages.success(request, "If the account exists, a verification code has been sent to its email.")

    return render(request, "planner/forgot_password.html")


def verify_reset_otp(request):
    from django.contrib.auth.hashers import check_password
    from django.utils import timezone
    from .models import OTPChallenge

    challenge_id = request.session.get("password_reset_challenge")
    challenge = OTPChallenge.objects.filter(pk=challenge_id).first()

    if not challenge or challenge.expires_at <= timezone.now():
        request.session.pop("password_reset_challenge", None)
        messages.error(request, "Your code has expired. Please request a new one.")
        return redirect("forgot_password")

    if request.method == "POST":
        code = request.POST.get("code", "").strip()

        if challenge.verified:
            return redirect("reset_password")

        if challenge.attempts >= 5:
            challenge.delete()
            request.session.pop("password_reset_challenge", None)
            messages.error(request, "Too many attempts. Please request a new code.")
            return redirect("forgot_password")

        challenge.attempts += 1
        challenge.save(update_fields=["attempts"])

        if check_password(code, challenge.code_hash):
            challenge.verified = True
            challenge.save(update_fields=["verified"])
            return redirect("reset_password")

        messages.error(request, "Incorrect code. Please try again.")

    return render(request, "planner/verify_reset_otp.html")


def reset_password(request):
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError
    from .models import OTPChallenge

    challenge_id = request.session.get("password_reset_challenge")
    challenge = OTPChallenge.objects.filter(
        pk=challenge_id,
        verified=True,
    ).first()

    if not challenge:
        messages.error(request, "Please verify your email code first.")
        return redirect("forgot_password")

    if request.method == "POST":
        password = request.POST.get("password", "")
        confirm = request.POST.get("confirm_password", "")

        if password != confirm:
            messages.error(request, "Passwords do not match.")
        else:
            try:
                validate_password(password, challenge.user)
                challenge.user.set_password(password)
                challenge.user.save(update_fields=["password"])
                challenge.delete()
                request.session.pop("password_reset_challenge", None)
                messages.success(request, "Password changed successfully. Please sign in.")
                return redirect("login")
            except ValidationError as error:
                for message in error.messages:
                    messages.error(request, message)

    return render(request, "planner/reset_password.html")

@login_required
def assignments(request):
    assignments = Assignment.objects.filter(
        user=request.user
    ).order_by("deadline")

    pending_assignments = assignments.exclude(status="Submitted")
    completed_assignments = assignments.filter(status="Submitted").count()

    return render(request, "planner/assignments.html", {
        "assignments": assignments,
        "pending_assignments": pending_assignments,
        "total_assignments": assignments.count(),
        "completed_assignments": completed_assignments,
    })
