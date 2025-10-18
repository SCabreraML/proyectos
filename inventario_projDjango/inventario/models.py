from django.db import models
from django.contrib.auth.models import Group, AbstractUser
from django.conf import settings


class Usuario(AbstractUser):
    ROLES = (
        ('ADMIN', 'Administrador'),
        ('CAJERO', 'Cajero'),
        ('BODEGA', 'Bodeguero'),
    )
    rol = models.CharField(max_length=10, choices=ROLES)

    def save(self, *args, **kwargs):
        if self.username:
            self.username = self.username.lower()

        super().save(*args, **kwargs)  
        self.groups.clear()

        if self.rol == 'ADMIN':
            grupo, _ = Group.objects.get_or_create(name='Administrador')
            self.groups.add(grupo)
        elif self.rol == 'CAJERO':
            grupo, _ = Group.objects.get_or_create(name='Cajero')
            self.groups.add(grupo)
        elif self.rol == 'BODEGA':
            grupo, _ = Group.objects.get_or_create(name='Bodeguero')
            self.groups.add(grupo)


    @property
    def es_admin(self):
        return self.rol == 'ADMIN'

    @property
    def puede_crear_productos(self):
        return self.rol in ['ADMIN', 'BODEGA']

    @property
    def puede_editar_productos(self):
        return self.rol in ['ADMIN', 'BODEGA']

    @property
    def puede_eliminar_productos(self):
        return self.rol == 'ADMIN'

    @property
    def puede_crear_transacciones(self):
        return self.rol in ['ADMIN', 'CAJERO', 'BODEGA']

    @property
    def puede_editar_transacciones(self):
        return self.rol in ['ADMIN', 'CAJERO']

    @property
    def puede_eliminar_transacciones(self):
        return self.rol == 'ADMIN'

    def puede_editar(self, user):
        # Define si el usuario `user` puede editar a este usuario
        return user.es_admin

    def puede_eliminar(self, user):
        # No se puede eliminar a sí mismo y solo admin puede eliminar
        return user.es_admin and self != user

class Producto(models.Model):
    codigo = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=100)
    cantidad = models.PositiveIntegerField()
    precio = models.DecimalField(max_digits=10, decimal_places=2)

    def save(self, *args, **kwargs):
        if self.cantidad < 0:
            raise ValueError("La cantidad no puede ser negativa.")
        if self.precio < 0:
            raise ValueError("El precio no puede ser negativo.")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.nombre} ({self.codigo})"


class Transaccion(models.Model):
    TIPO_CHOICES = [
        ('VENTA', 'Venta'),
        ('INGRESO', 'Ingreso'),
    ]
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES)
    cantidad = models.PositiveIntegerField()
    fecha = models.DateTimeField(auto_now_add=True)

    def clean(self):
        """Validaciones antes de guardar"""
        # Refrescar producto desde la DB
        producto = Producto.objects.get(pk=self.producto.pk)

        if self.tipo == 'VENTA' and self.cantidad > producto.cantidad:
            raise ValueError("No hay suficiente inventario para esta venta.")

        if self.tipo == 'INGRESO' and self.cantidad < 0:
            raise ValueError("La cantidad ingresada no puede ser negativa.")

        if self.tipo == 'VENTA' and producto.cantidad - self.cantidad < 0:
            raise ValueError("El inventario no puede quedar negativo.")

    def save(self, *args, **kwargs):
        self.clean()  # valida antes de guardar

        # Actualizar inventario
        producto = Producto.objects.get(pk=self.producto.pk)
        if self.tipo == 'VENTA':
            producto.cantidad -= self.cantidad
        elif self.tipo == 'INGRESO':
            producto.cantidad += self.cantidad
        producto.save()

        super().save(*args, **kwargs)

