from django.urls import path

from . import views

app_name = "appointments"

urlpatterns = [
    path("book/", views.book, name="book"),
    path("book/api/slots/", views.slots_api, name="slots_api"),
]
