from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = 'beta'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('entrar/', auth_views.LoginView.as_view(template_name='beta/entrar.html'), name='entrar'),
    path('salir/', auth_views.LogoutView.as_view(next_page='beta:entrar'), name='salir'),
    path('empresa/', views.empresa, name='empresa'),
    path('categorias/', views.categorias, name='categorias'),
    path('marcas/', views.marcas, name='marcas'),
    path('productos/', views.productos, name='productos'),
    path('productos/<uuid:pk>/', views.producto, name='producto'),
    path('inventario/', views.inventario, name='inventario'),
    path('movimientos/', views.movimientos, name='movimientos'),
    path('proveedores/', views.proveedores, name='proveedores'),
    path('usuarios/', views.usuarios, name='usuarios'),
    path('clientes/', views.clientes, name='clientes'),
    path('caja/', views.caja, name='caja'),
    path('ventas/', views.ventas, name='ventas'),
    path('ventas/<uuid:pk>/', views.venta, name='venta'),
    path('globales/', views.catalogos_globales, name='globales'),
]
