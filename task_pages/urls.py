from django.urls import path

from . import views

app_name = 'tasks'

urlpatterns = [
    path('', views.TaskListView.as_view(), name='list'),
    path('related-data/', views.tasks_related_data, name='related_data'),
    path('create/', views.TaskCreateView.as_view(), name='create'),
    path('<int:task_id>/edit/', views.TaskUpdateView.as_view(), name='edit'),
    path('<int:task_id>/cancel/', views.task_cancel, name='cancel'),
    path('<int:task_id>/delete/', views.task_delete, name='delete'),
    path('<int:task_id>/', views.TaskDetailView.as_view(), name='detail'),
    path('by-slug/<slug:slug>/', views.TaskDetailView.as_view(), name='detail_slug'),
    path('active/', views.active_tasks, name='active'),
    path('due/', views.tasks_due, name='due'),
    path('statistics/', views.statistics, name='statistics'),
]
