[English](disk-encryption.md)

# Cifrado de disco completo

**Qué comprueba Preflight:** si el disco del sistema está cifrado en reposo. Solo
lee el estado. Nunca activa, desactiva ni cambia una clave de recuperación.

El cifrado protege sus archivos si el sistema se pierde o es robado. Sin él, cualquiera
que extraiga el disco puede leer todo.

## Windows

La mayoría de los sistemas Windows 11 modernos admiten **cifrado de dispositivo**, incluso en Home.

1. Abra **Configuración > Privacidad y seguridad > Cifrado de dispositivo**.
2. Si está disponible, actívelo y siga las indicaciones.
3. Guarde la clave de recuperación en un lugar seguro. Una cuenta de Microsoft puede almacenarla, o
    imprímala y guárdela sin conexión.

En Windows Pro, use **Administrar BitLocker** desde el menú Inicio para más control.
Preflight puede necesitar una terminal elevada para leer el estado de BitLocker en algunos sistemas.
Si informa de que el estado no se pudo leer, compruebe la configuración manualmente.

## Linux

El cifrado de disco completo suele elegirse durante la instalación. Añadirlo a un
sistema en ejecución es arriesgado, así que planifíquelo con cuidado.

- Compruebe el dispositivo raíz con `lsblk -f` y `findmnt -n -o SOURCE /`.
- Si el origen raíz está bajo `/dev/mapper/`, es probable que esté cifrado.
- LUKS es el formato estándar de cifrado de disco en Linux.
- Ubuntu, Fedora y Linux Mint ofrecen **Cifrar la nueva instalación** durante
  la configuración.

Antes de reinstalar, haga una copia de seguridad de sus archivos. Cifrar un disco puede hacer que los datos
sean irrecuperables si se pierde la contraseña o la clave de recuperación.

## macOS

1. Abra **Configuración del Sistema > Privacidad y Seguridad > FileVault**.
2. Haga clic en **Activar FileVault**.
3. Guarde la clave de recuperación de forma segura. No la guarde solo en el mismo Mac.

FileVault cifra el disco de arranque y está activado de forma predeterminada en muchos Macs nuevos.

## Después de activar el cifrado

- Guarde la clave de recuperación en un lugar separado del sistema.
- Pruebe que puede arrancar y iniciar sesión normalmente.
- No desactive el cifrado solo porque una herramienta de copias sea lenta. Arregle la herramienta.

## Qué significa "desconocido"

Preflight no pudo leer el estado del cifrado. Eso no es lo mismo que "desactivado".
Abra la página de cifrado del sistema operativo y comprúebelo directamente.
