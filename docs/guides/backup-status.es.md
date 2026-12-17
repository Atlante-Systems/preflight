[English](backup-status.md)

# Estado de las copias de seguridad

**Qué comprueba Preflight:** si el software de copias de seguridad está configurado. No lee
sus archivos y no puede garantizar que una copia esté completa.

Una copia de seguridad es su única defensa contra un disco fallido, un robo o ransomware. El
objetivo es sencillo: al menos una copia de sus archivos importantes en un dispositivo
diferente, y una forma de restaurarla.

## Windows

1. Abra **Configuración > Sistema > Almacenamiento > Configuración avanzada de almacenamiento > Opciones de copia de seguridad**.
2. Active **Historial de archivos**, o instale una aplicación de copias de seguridad en la que confíe.
3. Elija una unidad externa o una ubicación de red.
4. Ejecute una copia de seguridad y restaure un archivo de prueba pequeño. Una copia de seguridad que nunca ha
   restaurado es solo una esperanza.

Historial de archivos es gratuito y está integrado. Backblaze, Acronis, Macrium, Duplicati y Veeam Agent son
alternativas comunes. Preflight solo nota que una aplicación está instalada. No puede confirmar que un trabajo se haya ejecutado.

## Linux

Elija uno y configúrelo:

- **Timeshift** para instantáneas del sistema en Linux Mint y Ubuntu.
- **deja-dup** para copias de archivos simples en GNOME.
- **restic** o **borg** para copias de seguridad cifradas y scriptables.
- **Back In Time** para una herramienta de instantáneas gráfica sencilla.

Ejecute una copia de seguridad y restaure un archivo de prueba. Mantenga el destino de las copias sin conexión o
en un sistema diferente, no en el mismo disco.

## macOS

1. Abra **Configuración del Sistema > General > Time Machine**.
2. Haga clic en **Agregar disco de copia de seguridad** y elija una unidad externa.
3. Active **Mostrar Time Machine en la barra de menús** para ver la última copia de seguridad.
4. Use **Entrar en Time Machine** para restaurar un archivo de prueba.

## Si no puede configurar una copia hoy

Empiece con los archivos que no puede recrear: documentos, fotos, registros de impuestos y exportaciones del
gestor de contraseñas. Cópielos a una unidad externa. Luego mejore el proceso cuando tenga tiempo.

## Qué significa "desconocido"

Si Preflight dice que el estado de las copias de seguridad no se pudo determinar, no encontró una configuración
que reconociera. Eso no es prueba de que no exista ninguna copia de seguridad. Consulte la aplicación o el servicio
que utiliza directamente.
