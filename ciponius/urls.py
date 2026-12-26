from django.urls import path

from ciponius import views

urlpatterns = [
    path("", views.home, name="home"),
    path("ip/", views.ip, name="ip"),
    path("domain/", views.domain, name="domain"),
    path("download/", views.download, name="download"),
    path("api/ip/", views.client_ip_api, name="client_ip_api"),
    path("api/ip/<str:value>", views.ip_api, name="ip_api"),
    path("robots.txt", views.robots),
]

handler400 = views.bad_request
handler403 = views.permission_denied
handler404 = views.page_not_found
handler500 = views.server_error
