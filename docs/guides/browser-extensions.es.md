[English](browser-extensions.md)

# Extensiones de navegador

**Qué comprueba Preflight:** las extensiones instaladas en Chrome, Edge, Brave,
Chromium, Vivaldi, Opera y Firefox. Marca las extensiones que pueden leer o cambiar
información de todos los sitios web, o que solicitan permisos sensibles como cookies,
historial, descargas o depuración.

Las extensiones desconocidas o ilegibles **no se evalúan**. Preflight lo indica en
el informe en lugar de hacer suposiciones.

## Por qué importan los permisos amplios

Una extensión con acceso a todos los sitios web puede leer la página en la que estás.
Esto incluye tu correo, páginas bancarias y enlaces para restablecer la contraseña.
Una extensión útil puede venderse a un nuevo propietario o actualizarse con un peor
comportamiento más adelante.

Esto no significa que todas las extensiones con permisos amplios sean maliciosas.
Significa que merecen una decisión deliberada.

## Revisa tus extensiones

### Chrome, Edge, Brave, Chromium, Vivaldi

1. Abre la barra de búsqueda y introduce `chrome://extensions` (o `edge://extensions`,
   `brave://extensions`, `vivaldi://extensions`).
2. Activa el **Modo Desarrollador** solo si lo necesitas. Desactívalo después.
3. Para cada extensión, haz clic en **Detalles** y lee **Acceso a sitios**.
4. Elimina cualquier extensión que no reconozcas o ya no uses.
5. Elige preferiblemente **Al hacer clic** o **En sitios específicos** en lugar de
   **En todos los sitios** cuando la extensión siga funcionando así.

### Firefox

1. Abre **Complementos y temas** desde el menú.
2. Selecciona **Extensiones**.
3. Abre la pestaña de **Permisos** de cada extensión.
4. Elimina cualquier extensión que no reconozcas o ya no uses.

## Una regla sencilla

Mantén una extensión solo si se cumplen estas tres condiciones:

1. Sabes por qué está instalada.
2. La has usado en el último mes.
3. Confías en el autor o puedes limitarla a sitios específicos.

## Qué significa "desconocida" (*unknown*)

Si Preflight no pudo leer el manifiesto de una extensión, no la evaluó. Abre
la página de extensiones del navegador y revisa la extensión manualmente. Desconocida
no significa insegura, y que no esté marcada no significa que esté libre de riesgos.