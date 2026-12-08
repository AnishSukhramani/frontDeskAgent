from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "FrontDesk"
admin.site.site_title = "FrontDesk"
admin.site.index_title = "Clinic records"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("clinic.api.urls")),
]
