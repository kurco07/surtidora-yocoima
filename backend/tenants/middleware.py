from .contexto import usar_tenant


class TenantMiddleware:
    """Activa la empresa del usuario durante toda la petición.

    - Usuario de una empresa: solo ve los datos de su empresa.
    - Superusuario de plataforma (sin empresa): ve todo.
    - Anónimo: no ve datos con tenant. (El catálogo público del e-commerce
      resolverá la empresa por dominio más adelante.)

    Debe ir después de AuthenticationMiddleware.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = request.user
        if not usuario.is_authenticated:
            contexto = usar_tenant(None)
        elif usuario.tenant_id is None:
            contexto = usar_tenant(None, plataforma=True)
        else:
            contexto = usar_tenant(usuario.tenant_id)
        with contexto:
            return self.get_response(request)
