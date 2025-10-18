from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from .models import Producto, Transaccion, Usuario
from django.db import connection
from django.utils import timezone
from inventario import algoritmos

def inicio(request):
    return render(request, 'inventario/inicio.html')

def login_view(request):
    error = None
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('inicio')
        else:
            error = "Usuario o contraseña incorrectos."
    return render(request, 'inventario/login.html', {'error': error})

@login_required
def producto_list(request):
    productos = Producto.objects.all()
    error = None

    if request.method == 'POST':
        codigo = request.POST.get('codigo')
        nombre = request.POST.get('nombre')
        cantidad = int(request.POST.get('cantidad'))
        precio = float(request.POST.get('precio'))

        # Validaciones
        if Producto.objects.filter(codigo=codigo).exists():
            error = f"El código '{codigo}' ya está en uso."
        elif cantidad < 0:
            error = "La cantidad no puede ser negativa."
        elif precio < 0:
            error = "El precio no puede ser negativo."
        else:
            Producto.objects.create(
                codigo=codigo,
                nombre=nombre,
                cantidad=cantidad,
                precio=precio
            )
            return redirect('producto_list')

    # --- Búsqueda y ordenamiento ---
    buscar = request.GET.get('buscar')
    orden = request.GET.get('orden')
    modo = request.GET.get('algoritmo')  # "orm" o "algoritmo"

    if modo == "algoritmo":
        productos_lista = list(productos.values())

        # Ordenar
        if orden in ['nombre', 'precio', 'codigo', 'cantidad']:
            sorter = algoritmos.QuickSort()
            productos_lista = sorter.ordenar(productos_lista, orden)

        # Buscar
        if buscar:
            searcher = algoritmos.BinarySearch()
            # Primero buscamos por código
            resultado_codigo = searcher.buscar(productos_lista, 'codigo', buscar)
            # Luego por nombre si no hay resultado por código
            resultado_nombre = searcher.buscar(productos_lista, 'nombre', buscar) if not resultado_codigo else None

            if resultado_codigo:
                productos_lista = [resultado_codigo]
            elif resultado_nombre:
                productos_lista = [resultado_nombre]
            else:
                productos_lista = []

        productos = [Producto(**p) for p in productos_lista]

    else:
        if buscar:
            productos = productos.filter(
                Q(nombre__icontains=buscar) | Q(codigo__icontains=buscar)
            )
        if orden in ['nombre', 'precio', 'codigo', 'cantidad']:
            productos = productos.order_by(orden)

    contexto = {
        'productos': productos,
        'user': request.user,
        'modo': modo,
        'error': error
    }
    return render(request, 'inventario/productos.html', contexto)

@login_required
def editar_producto(request, pk):
    producto = get_object_or_404(Producto, id=pk)

    if request.method == 'POST':
        codigo = request.POST.get('codigo')
        nombre = request.POST.get('nombre')
        cantidad = request.POST.get('cantidad')
        precio = request.POST.get('precio')

        # Validar duplicado
        if Producto.objects.filter(codigo=codigo).exclude(pk=producto.pk).exists():
            error = f"El código '{codigo}' ya está en uso."
            return render(request, 'inventario/editar_producto.html', {'producto': producto, 'error': error})

        # Validar negativos
        if int(cantidad) < 0:
            error = "La cantidad no puede ser negativa."
            return render(request, 'inventario/editar_producto.html', {'producto': producto, 'error': error})

        if float(precio) < 0:
            error = "El precio no puede ser negativo."
            return render(request, 'inventario/editar_producto.html', {'producto': producto, 'error': error})

        # Guardar cambios
        producto.codigo = codigo
        producto.nombre = nombre
        producto.cantidad = int(cantidad)
        producto.precio = float(precio)
        producto.save()
        return redirect('producto_list')

    return render(request, 'inventario/editar_producto.html', {'producto': producto})


@login_required
def eliminar_producto(request, pk):
    if request.user.rol != 'ADMIN':
        return redirect('producto_list')

    producto = get_object_or_404(Producto, pk=pk)

    if request.method == 'POST':
        producto.delete()
        return redirect('producto_list')

    contexto = {
        'producto': producto,
        'tipo': 'producto',
    }
    return render(request, 'inventario/confirmar_eliminar.html', contexto)

@login_required
def transaccion_list(request):
    transacciones = Transaccion.objects.all().order_by('-fecha')  # Orden inicial por fecha
    usuarios = Usuario.objects.all()
    productos = Producto.objects.all()
    error = None

    # --- Registrar nueva transacción ---
    if request.method == "POST" and (request.user.rol in ["ADMIN", "CAJERO"]):
        producto_id = request.POST.get("producto")
        tipo = request.POST.get("tipo")
        cantidad = request.POST.get("cantidad")

        if not producto_id or not tipo or not cantidad:
            error = "Todos los campos son obligatorios."
        else:
            try:
                cantidad = int(cantidad)
                if cantidad <= 0:
                    error = "La cantidad debe ser mayor a 0."
                else:
                    producto = get_object_or_404(Producto, pk=producto_id)

                    # Validar stock en caso de venta
                    if tipo == "VENTA" and producto.cantidad < cantidad:
                        error = f"No hay suficiente inventario para vender {cantidad} unidades de {producto.nombre}."
                    else:
                        # Crear transacción (el stock se actualiza en save())
                        Transaccion.objects.create(
                            producto=producto,
                            usuario=request.user,
                            tipo=tipo,
                            cantidad=cantidad
                        )
                        return redirect("transaccion_list")
            except ValueError:
                error = "La cantidad debe ser un número válido."

    # --- Filtros ---
    buscar = request.GET.get("buscar")
    orden = request.GET.get("orden")
    modo = request.GET.get("algoritmo")  # "orm" o "algoritmo"

    if buscar:
        transacciones = transacciones.filter(
            Q(producto__nombre__icontains=buscar) |
            Q(usuario__username__icontains=buscar) |
            Q(tipo__icontains=buscar)
        )

    if orden:
        if orden == "usuario":
            transacciones = transacciones.order_by("usuario__username")
        elif orden == "producto":
            transacciones = transacciones.order_by("producto__nombre")
        elif orden in ["cantidad", "tipo", "fecha"]:
            transacciones = transacciones.order_by(orden)

    contexto = {
        "transacciones": transacciones,
        "usuarios": usuarios,
        "productos": productos,
        "user": request.user,
        "error": error,
    }

    return render(request, "inventario/transacciones.html", contexto)


@login_required
def editar_transaccion(request, pk):
    transaccion = get_object_or_404(Transaccion, pk=pk)
    productos = Producto.objects.all()

    if not request.user.puede_editar_transacciones:
        return redirect('transaccion_list')

    if request.method == 'POST':
        producto_id = request.POST.get('producto')
        tipo = request.POST.get('tipo')
        cantidad = int(request.POST.get('cantidad'))
        producto_nuevo = get_object_or_404(Producto, pk=producto_id)

        # --- Revertir stock del producto anterior ---
        producto_anterior = transaccion.producto
        if transaccion.tipo == 'VENTA':
            producto_anterior.cantidad += transaccion.cantidad
        elif transaccion.tipo == 'INGRESO':
            producto_anterior.cantidad -= transaccion.cantidad
            if producto_anterior.cantidad < 0:
                producto_anterior.cantidad = 0
        producto_anterior.save()

        # --- Validar stock del nuevo producto ---
        if tipo == 'VENTA' and producto_nuevo.cantidad < cantidad:
            error = "No hay suficiente inventario para esta venta."
            return render(request, 'inventario/editar_transaccion.html', {
                'transaccion': transaccion,
                'productos': productos,
                'error': error
            })

        # --- Guardar cambios sin actualizar stock ---
        transaccion.producto = producto_nuevo
        transaccion.tipo = tipo
        transaccion.cantidad = cantidad
        transaccion.usuario = request.user
        transaccion.save(update_stock=True)  # ahora ajusta stock correctamente

        return redirect('transaccion_list')

    return render(request, 'inventario/editar_transaccion.html', {
        'transaccion': transaccion,
        'productos': productos
    })


@login_required
def eliminar_transaccion(request, pk):
    transaccion = get_object_or_404(Transaccion, pk=pk)
    if not request.user.puede_eliminar_transacciones:
        return redirect('transaccion_list')

    if request.method == 'POST':
        # Revertir stock según tipo
        producto = transaccion.producto
        if transaccion.tipo == 'VENTA':
            producto.cantidad += transaccion.cantidad
        elif transaccion.tipo == 'INGRESO':
            producto.cantidad -= transaccion.cantidad
            if producto.cantidad < 0:
                producto.cantidad = 0
        producto.save()

        # Eliminar transacción
        transaccion.delete()
        return redirect('transaccion_list')

    return render(request, 'inventario/confirmar_eliminar.html', {
        'tipo': 'transacción',
        'objeto': transaccion
    })

@login_required
def usuario_list(request):
    usuarios = Usuario.objects.all()
    productos = Producto.objects.all()  # para el select de filtro
    error = None

    buscar = request.GET.get('buscar')
    producto_id = request.GET.get('producto')
    orden = request.GET.get('orden')

    if buscar:
        usuarios = usuarios.filter(Q(username__icontains=buscar) | Q(email__icontains=buscar))

    if producto_id:
        usuarios = usuarios.filter(transaccion__producto_id=producto_id).distinct()

    if orden in ['username', 'rol']:
        usuarios = usuarios.order_by(orden)

    if request.method == 'POST' and request.user.rol == 'ADMIN':
        username = request.POST.get('username')
        email = request.POST.get('email')
        rol = request.POST.get('rol')

        if username and email and rol:
            if Usuario.objects.filter(email=email).exists():
                error = "El correo ya está registrado."
            elif Usuario.objects.filter(username=username).exists():
                error = "El usuario ya existe."
            else:
                Usuario.objects.create_user(username=username, email=email, rol=rol, password='1234')
                return redirect('usuario_list')

    contexto = {
        'usuarios': usuarios,
        'productos': productos,
        'user': request.user,
        'error': error,
    }
    return render(request, 'inventario/usuarios.html', contexto)


@login_required
def editar_usuario(request, pk):
    usuario_editar = get_object_or_404(Usuario, pk=pk)
    if not usuario_editar.puede_editar(request.user):
        return redirect('usuario_list')

    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        rol = request.POST.get('rol')

        # Validar duplicado de username
        if Usuario.objects.filter(username__iexact=username).exclude(pk=usuario_editar.pk).exists():
            error = f"El usuario '{username}' ya existe."
            return render(request, 'inventario/editar_usuario.html', {'usuario_editar': usuario_editar, 'error': error})

        # Validar duplicado de email
        if Usuario.objects.filter(email__iexact=email).exclude(pk=usuario_editar.pk).exists():
            error = f"El email '{email}' ya está en uso."
            return render(request, 'inventario/editar_usuario.html', {'usuario_editar': usuario_editar, 'error': error})

        # Guardar cambios
        usuario_editar.username = username.lower()
        usuario_editar.email = email.lower()
        usuario_editar.rol = rol
        usuario_editar.save()
        return redirect('usuario_list')

    return render(request, 'inventario/editar_usuario.html', {'usuario_editar': usuario_editar})



@login_required
def eliminar_usuario(request, pk):
    usuario = get_object_or_404(Usuario, pk=pk)
    if not usuario.puede_eliminar(request.user):
        return redirect('usuario_list')

    if request.method == 'POST':
        usuario.delete()
        #No se reinicia la secuencia en PostgreSQL
        return redirect('usuario_list')

    return render(request, 'inventario/confirmar_eliminar.html', {'tipo': 'usuario', 'objeto': usuario})