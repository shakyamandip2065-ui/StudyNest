
from . import views as premium_views

urlpatterns += [
    path("premium/", premium_views.premium_home, name="premium_home"),
    path("premium/subjects/add/", premium_views.subject_add, name="subject_add"),
    path("premium/assignments/add/", premium_views.assignment_add, name="assignment_add"),
    path("premium/assignments/<int:pk>/complete/", premium_views.assignment_complete, name="assignment_complete"),
    path("premium/habits/add/", premium_views.habit_add, name="habit_add"),
    path("premium/habits/<int:pk>/toggle/", premium_views.habit_toggle, name="habit_toggle"),
    path("premium/focus/save/", premium_views.focus_save, name="focus_save"),
    path("premium/timetable/add/", premium_views.timetable_add, name="timetable_add"),
    path("premium/analytics/", premium_views.analytics, name="analytics"),
]
