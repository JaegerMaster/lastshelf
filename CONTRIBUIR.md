# Cómo ayudar a Last Shelf

¡Gracias por querer echar la mano! Hay trabajo para todo tipo de personas.

## Sin programar

- **Comparte.** Deja Last Shelf (o qBittorrent) abierto: cada libro que tienes es una copia más en el mundo.
- **Dona espacio** (pestaña Descargar): llena unos GB con torrents completos de los que tienen menos seeders.
- **Adopta** las sugerencias de torrents casi muertos.
- **Prueba y avisa:** si algo falla, abre un *issue* con qué hiciste, qué esperabas y qué pasó.
  Copia el texto del registro, pero **quítale antes rutas personales y nombres de usuario**.
- **Explica:** guías, videos y respuestas a dudas en los grupos de la comunidad.

## Traducir

El diccionario de traducciones `TXT` está en `ui/translations.js`.

1. Copia el bloque `es: { … }` (y los `Object.assign(TXT.es, …)` y `TXT.es[...]` que vienen después) con el código
   de tu idioma, por ejemplo `fr`.
2. Traduce solo los valores, nunca las claves ni las `{variables}`.
3. Añade el idioma a `LOCALES` en `ui/translations.js` y al selector `#idioma` en `ui/index.html`.
4. Abre Last Shelf, elige tu idioma y revisa que nada se salga de su sitio.

## Programar

- El programa es **Python solo con la biblioteca estándar** (más `libtorrent` para el motor de piezas)
  y **una sola página** (`ui/index.html`, JavaScript sin dependencias ni compilación). Que siga así de simple de instalar.
- Archivos:
  - `lastshelf.py`: el programa local (servidor web en 127.0.0.1, listas, lector, motor, qBittorrent).
  - `lastshelf_nucleo.py`: hablar con qBittorrent, aplicar planes, reglas, inventario.
  - `lastshelf_library.py`: reúne los libros de las carpetas locales y del motor de descargas propio.
  - `lastshelf_reader.py`: detecta formatos de libros y prepara el contenido para el lector.
  - `motor_piezas.py`: bajar libros sueltos desde dentro de paquetes .tar/.zip, pieza por pieza.
  - `lastshelf_plans.py`: calcula planes con el catálogo y guarda el avance de los planes por partes.
  - `ui/`: estructura, estilos y código JavaScript de la interfaz, separados por función. Consulta el [mapa de archivos](ui/README.md).
- Ejecuta `python3 -m unittest discover -s tests` para las comprobaciones locales. Si tienes Node instalado, también
  verifica el JavaScript ensamblado. Prueba con qBittorrent o libtorrent cuando cambies su integración.
- Nada de rastreadores, analíticas ni servicios de terceros en la interfaz. Las portadas pasan por el proxy local.
- Seguridad: lo que viene dentro de un libro nunca debe poder ejecutar código (el lector usa iframes con
  `sandbox` y CSP). Si encuentras un fallo de seguridad, avísalo en privado al equipo, no en un *issue* público.

## Reglas de convivencia

- Last Shelf es **independiente**: no hables en nombre de Anna's Archive ni de ninguna biblioteca, y no uses sus logos.
- Respeto ante todo. Nada de compartir datos personales de nadie.
- Al contribuir aceptas que tu aporte se publique bajo la licencia **AGPL-3.0** del proyecto.
