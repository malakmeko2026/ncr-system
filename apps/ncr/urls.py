from django.urls import path
from . import views

app_name = 'ncr'

urlpatterns = [
    path('', views.ncr_list, name='list'),
    path('create/', views.ncr_create, name='create'),
    path('<int:pk>/', views.ncr_detail, name='detail'),
    path('<int:pk>/edit/', views.ncr_update, name='update'),

    path('<int:ncr_pk>/stage/<int:stage_pk>/complete/', views.ncr_complete_stage, name='complete_stage'),
    path('export/', views.ncr_export_excel, name='export_excel'),
    path('import/', views.ncr_import_excel, name='import_excel'),
    path('check-duplicate/', views.ncr_check_duplicate, name='check_duplicate'),
    path('<int:pk>/quality/', views.ncr_quality_details, name='quality_details'),
]
