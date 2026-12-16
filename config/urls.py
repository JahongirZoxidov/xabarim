from django.contrib import admin
from django.urls import path
from chat import views

urlpatterns = [
    path("", views.home),
    path("health", views.health),
    path("admin/", admin.site.urls),
    path("api/<str:action>", views.api),
    path("media/<int:pk>", views.media),
]
