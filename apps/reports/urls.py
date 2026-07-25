from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.report_list, name='list'),
    path('discovery/', views.report_discovery, name='discovery'),
    path('export/pdf/', views.export_ncr_pdf, name='export_pdf'),
    path('export/excel/', views.export_ncr_excel, name='export_excel'),
]
