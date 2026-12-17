[English](router-defaults.md)

# Valores predeterminados del enrutador

**Qué comprueba Preflight:** la dirección de la puerta de enlace predeterminada. No se **conecta** al
enrutador, no abre la página de administración, no inicia sesión ni prueba una contraseña.

Preflight no puede saber si su enrutador aún usa la contraseña de fábrica. Solo puede
recordarle que lo revise. Ese recordatorio es importante porque un atacante en su Wi-Fi
o en internet podría alcanzar la página de administración del enrutador.

## Encuentre su enrutador

Preflight imprime la dirección de la puerta de enlace, generalmente algo como `192.168.1.1` o
`192.168.0.1`. Abra esa dirección en un navegador. Si no carga, revise la
etiqueta del enrutador o el manual para la dirección correcta.

## Revise la contraseña de administración

1. Abra la página de administración del enrutador en un navegador.
2. Inicie sesión. Si la contraseña sigue siendo `admin`, `password` o está impresa en la caja,
   cámbiela ahora.
3. Use una frase de contraseña larga y única. Guárdela en su gestor de contraseñas.
4. Cambie la contraseña de Wi-Fi también, especialmente si sigue siendo el valor predeterminado de fábrica.
5. Desactive la administración remota desde internet si no la necesita.
6. Instale actualizaciones del firmware del enrutador cuando el fabricante las ofrezca.

## No se quede fuera

- Anote la nueva contraseña de administración antes de guardar el cambio.
- Mantenga el manual del enrutador y el número de soporte del proveedor de servicios cerca.
- Si el enrutador pertenece a su proveedor de internet, consulte con ellos antes de cambiar
  configuraciones que no entienda.

## Lo que Preflight nunca hará

Preflight no adivinará una contraseña, probará un inicio de sesión, escaneará puertos ni cambiará la
configuración del enrutador. La comprobación es un recordatorio, no una sonda. Esto mantiene la herramienta segura para ejecutar
en redes que no posee.
