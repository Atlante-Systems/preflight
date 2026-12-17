[English](local-admin.md)

# Derechos de administrador local

**Qué comprueba Preflight:** si la cuenta que usa a diario es administrador local. Solo
lee la pertenencia a grupos.

Ser administrador es conveniente. También significa que un error o un programa
malicioso puede cambiar archivos del sistema, instalar servicios y desactivar la protección. Una
cuenta estándar limita el daño.

## Windows

1. Abra **Configuración > Cuentas > Otros usuarios**.
2. Compruebe si su cuenta diaria dice **Administrador**.
3. Cree una segunda cuenta con derechos de administrador para instalaciones y reparaciones.
4. Cambie su cuenta diaria a **Usuario estándar**.
5. Cierre sesión y vuelva a iniciarla para que el cambio surta efecto.

Guarde la contraseña de la cuenta de administrador en un lugar seguro. Úsela solo cuando
Windows solicite elevación.

## macOS

1. Abra **Configuración del Sistema > Usuarios y Grupos**.
2. Compruebe si su cuenta aparece como **Admin**.
3. Cree una segunda cuenta de administrador.
4. Cambie su cuenta diaria a **Estándar**.
5. Use la cuenta de administrador al instalar software o cambiar la configuración del sistema.

## Linux

Compruebe sus grupos con:

```bash
id -nG
```

Si ve `sudo`, `wheel` o `admin`, su cuenta puede convertirse en root. Cree una
segunda cuenta para trabajo administrativo, luego elimine su cuenta diaria del
grupo de administradores. Mantenga al menos una cuenta de administrador funcional antes de cambiar cualquier cosa.

## Por qué vale la pena

La mayoría del software malicioso se ejecuta con los permisos del usuario que lo lanzó. Una cuenta
estándar convierte "el atacante posee el sistema" en "el atacante posee los archivos de un usuario",
que sigue siendo malo pero mucho más fácil de recuperar.

## Qué significa "desconocido"

Preflight no pudo leer la pertenencia a grupos. Abra la configuración de usuarios del sistema operativo
y compruebe el tipo de cuenta directamente.
