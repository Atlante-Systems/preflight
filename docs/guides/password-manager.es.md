[English](password-manager.md)

# Gestor de contraseñas

**Qué comprueba Preflight:** si está instalado un gestor de contraseñas dedicado. Nunca
lee una bóveda, una contraseña maestra ni ninguna credencial guardada.

Reutilizar una contraseña significa que un sitio web vulnerado puede desbloquear su correo electrónico, banca
y cuentas sociales. Un gestor de contraseñas permite que cada sitio tenga una contraseña única mientras
usted recuerda solo una frase de contraseña segura.

## Elija uno

Estas son opciones comunes y conocidas:

- **Bitwarden** (código abierto, nivel gratuito, se sincroniza entre dispositivos)
- **KeePassXC** (código abierto, archivo local, no se requiere nube)
- **1Password** (de pago, pulido, planes familiares)
- **Proton Pass** (del equipo de Proton Mail)
- **Dashlane**, **NordPass**, **Enpass** o **Keeper** (alternativas de pago)

Use el que se ajuste a cómo trabaja. Una base de datos local de KeePassXC es una buena opción si
no quiere sincronización en la nube. Un gestor sincronizado es más fácil de usar entre sus
dispositivos.

## Configúrelo de forma segura

1. Instale la aplicación y cree una frase de contraseña maestra larga.
2. Active la autenticación de dos factores para la cuenta del gestor de contraseñas.
3. Importe las contraseñas de su navegador, luego desactive el guardado de contraseñas del navegador si
    quiere una única fuente de verdad.
4. Cambie primero las contraseñas más importantes: correo electrónico, banca y cualquier cuenta
    que pueda restablecer las demás.
5. Guarde el kit de recuperación o hoja de emergencia sin conexión, no solo en el mismo sistema.

## Si no quiere una aplicación dedicada

El gestor de contraseñas integrado en el navegador es mejor que reutilizar una contraseña, pero está
vinculado a ese navegador y esa cuenta. Un gestor dedicado es más fácil de auditar
y de mover entre dispositivos.

## Qué significa "no detectado"

Preflight no encontró una aplicación conocida. Eso es un aviso, no una acusación. Si ya
utiliza un gestor que Preflight no reconoce, puede ignorar el
hallazgo. Díganos el nombre para que pueda agregarlo a la lista.
