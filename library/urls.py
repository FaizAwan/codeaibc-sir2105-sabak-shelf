from django.urls import path

from . import views_admin, views_editor, views_files

urlpatterns = [
    path("manage/books/", views_admin.books, name="manage_books"),
    path("manage/books/new/", views_admin.book_form, name="manage_book_new"),
    path("manage/books/<int:pk>/", views_admin.book, name="manage_book"),
    path("manage/books/<int:pk>/edit/", views_admin.book_form, name="manage_book_edit"),
    path("manage/lists/", views_admin.lists, name="manage_lists"),
    path("edit/lesson/<int:pk>/", views_editor.lesson_editor, name="lesson_editor"),
    path("files/pdf/<int:pk>/", views_files.pdf_view, name="pdf"),
    path("files/pdf/<int:pk>/view/", views_files.pdf_reader, name="pdf_reader"),
    path("pdfjs/<path:name>", views_files.pdfjs_asset, name="pdfjs_asset"),
    path("files/cover/<int:pk>/", views_files.cover_view, name="cover"),
]
