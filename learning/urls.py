from django.urls import path

from . import views

urlpatterns = [
    path("learn/", views.home, name="learn"),
    path("learn/book/<int:pk>/", views.book, name="learn_book"),
    path("learn/lesson/<int:pk>/", views.lesson, name="learn_lesson"),
    path("learn/quiz/<int:pk>/", views.quiz, name="learn_quiz"),
    path("learn/results/", views.results, name="learn_results"),
    path("learn/results/<int:pk>/", views.result, name="learn_result"),
]
