from django.urls import path

from . import views

urlpatterns = [
    path('me/', views.MeView.as_view()),
    path('topics/', views.TopicListView.as_view()),
    path('topics/<int:pk>/', views.TopicDetailView.as_view()),
    path('topics/<int:pk>/posts/', views.TopicPostsView.as_view()),
    path('posts/<int:pk>/', views.PostDetailView.as_view()),
    path('analytics/active-topics/', views.ActiveTopicsView.as_view()),
]