from django.contrib import admin
from django.urls import path
from planner import views

urlpatterns = [
    path("assignments/", views.assignments, name="assignments"),
    path("admin/", admin.site.urls),
    path("", views.dashboard, name="dashboard"),
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    path("tasks/", views.tasks, name="tasks"),
    path("tasks/add/", views.task_add, name="task_add"),
    path("tasks/<int:pk>/edit/", views.task_edit, name="task_edit"),
    path("tasks/<int:pk>/toggle/", views.task_toggle, name="task_toggle"),
    path("tasks/<int:pk>/delete/", views.task_delete, name="task_delete"),

    path("notes/", views.notes, name="notes"),
    path("notes/<int:pk>/", views.note_detail, name="note_detail"),
    path("notes/add/", views.note_add, name="note_add"),
    path("notes/<int:pk>/edit/", views.note_edit, name="note_edit"),
    path("notes/<int:pk>/delete/", views.note_delete, name="note_delete"),

    path("premium/", views.premium_home, name="premium_home"),
    path("premium/subjects/add/", views.subject_add, name="subject_add"),
    path("premium/assignments/add/", views.assignment_add, name="assignment_add"),
    path("premium/assignments/<int:pk>/complete/", views.assignment_complete, name="assignment_complete"),
    path("premium/habits/add/", views.habit_add, name="habit_add"),
    path("premium/habits/<int:pk>/toggle/", views.habit_toggle, name="habit_toggle"),
    path("premium/focus/save/", views.focus_save, name="focus_save"),
    path("premium/timetable/add/", views.timetable_add, name="timetable_add"),
    path("premium/analytics/", views.analytics, name="analytics"),
    path("premium/exams/add/", views.exam_add, name="exam_add"),
    path("premium/exams/<int:pk>/delete/", views.exam_delete, name="exam_delete"),

    path("student-hub/", views.student_hub, name="student_hub"),

    path("premium/tasks/add/", views.command_task_add, name="command_task_add"),

    path("premium/reminders/add/", views.command_reminder_add, name="command_reminder_add"),

    path("premium/edit/<str:kind>/<int:pk>/", views.command_item_edit, name="command_item_edit"),

    path("premium/delete/<str:kind>/<int:pk>/", views.command_item_delete, name="command_item_delete"),
]

# STUDYNEST PASSWORD RESET ROUTES
from planner import views as password_reset_views

urlpatterns += [
    path("forgot-password/", password_reset_views.forgot_password, name="forgot_password"),
    path("verify-reset-otp/", password_reset_views.verify_reset_otp, name="verify_reset_otp"),
    path("reset-password/", password_reset_views.reset_password, name="reset_password"),
]

