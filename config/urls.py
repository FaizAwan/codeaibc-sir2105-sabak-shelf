from django.urls import include, path

urlpatterns = [
    path("", include("accounts.urls")),
    path("", include("schools.urls")),
    path("", include("library.urls")),
    path("", include("learning.urls")),
    path("", include("billing.urls")),
]
