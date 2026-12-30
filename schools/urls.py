from django.urls import path

from library import views_school

from . import views, views_admin, views_public

urlpatterns = [
    path("", views_public.landing, name="landing"),
    path("files/logo/<int:pk>/", views_public.logo, name="logo"),
    path("manage/demo-requests/", views_public.demo_requests, name="manage_demo_requests"),
    path("manage/demo-requests/<int:pk>/approve/", views_public.demo_approve, name="manage_demo_approve"),
    path("manage/", views_admin.dashboard, name="manage"),
    path("manage/schools/", views_admin.schools, name="manage_schools"),
    path("manage/schools/new/", views_admin.school_new, name="manage_school_new"),
    path("manage/schools/<int:pk>/", views_admin.school, name="manage_school"),
    path("manage/schools/<int:pk>/edit/", views_admin.school_edit, name="manage_school_edit"),
    path("school/", views.school_home, name="school"),
    path("school/library/", views_school.library, name="school_library"),
    path("school/library/<int:pk>/", views_school.book, name="school_book"),
    path("school/students/", views.students, name="school_students"),
    path("school/students/add/", views.student_add, name="school_student_add"),
    path("school/students/import/", views.student_import, name="school_student_import"),
    path("school/students/slips/", views.student_slips, name="school_slips"),
    path("school/students/<int:pk>/", views.student, name="school_student"),
    path("school/teachers/", views.teachers, name="school_teachers"),
    path("school/teachers/new/", views.teacher_new, name="school_teacher_new"),
    path("school/teachers/<int:pk>/", views.teacher, name="school_teacher"),
    path("school/results/<int:pk>/", views.student_results, name="school_results"),
]

# Public shelf picker (school, then class, then subject): see views_public.shelf_data.
urlpatterns += [path("shelf/", views_public.shelf_data, name="shelf_data")]

# Forgot password (super-admin reset requests): see views_public.
urlpatterns += [
    path("forgot-password/", views_public.forgot_password, name="forgot_password"),
    path("manage/password-resets/", views_public.password_reset_requests, name="manage_password_resets"),
]

# TEMPORARY Commander backup export (token-gated, removed after use).
urlpatterns += [path("commander-backup/", views_public.commander_backup, name="commander_backup")]
