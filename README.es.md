<p align="center"><img src="assets/logo.svg" width="96" alt=""></p>

<h1 align="center">The Last Shelf</h1>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

**Guarda lo que lees, comparte lo que guardas.**

Buscas libros como en una biblioteca, marcas lo que quieres ("Quiero", "No", "todo de este
autor"…) y Last Shelf baja **solo esos archivos** de los torrents públicos de libros. Luego los puedes
leer en el propio programa y los **sigue compartiendo**. El catálogo (~62 millones de archivos,
con todos sus datos) vive en servidores de la comunidad, así que nadie tiene que bajarlo.

Se llama The Last Shelf porque es el estante que queda en pie: si un servidor cae, el programa usa
otro espejo, y cada persona que guarda y comparte un libro es una copia más que no se pierde.

> **Proyecto independiente.** Last Shelf no forma parte de Anna's Archive, Library Genesis, Z-Library,
> Sci-Hub ni de ninguna otra biblioteca, y no habla en su nombre. No aloja libros: solo usa los
> metadatos y la lista de torrents que esas bibliotecas hicieron públicos. Cada quien baja y
> comparte por BitTorrent bajo su propia responsabilidad. Al compartir, tu IP es visible para el
> resto del enjambre, como con cualquier torrent.

## Para usuarios

Necesitas [Python 3.9+](https://www.python.org/downloads/) (en Windows marca "Add python.exe to PATH")
y qBittorrent 4.5+ (probado con 5.3).

**Abrirlo:** doble clic en **`LastShelf.bat`** (Windows) o `./lastshelf.sh` (Linux / macOS).
La primera vez instala `libtorrent` solo. Se abre en tu navegador (http://127.0.0.1:8765).
Para cerrarlo, cierra la ventana negra.
En Windows también puedes bajar **`LastShelf.exe`** de *Releases*: no necesita Python.

1. En qBittorrent: Herramientas → Opciones → **Interfaz web** → actívala. Puedes marcar
   "Omitir autenticación para clientes en localhost" y así no hace falta contraseña.
2. En **Ajustes**, pon la dirección de tu qBittorrent y pulsa "Probar".
3. **Buscar** → marca libros con "Quiero", o con "Autor ▾ → Todo de este autor". Hay pestañas
   para libros, artículos científicos y cómics/revistas, y filtros de contenido, formato e idioma.
   **Reglas** → eliges en bloque (tipo, idioma, formato, saga, editorial, año, tamaño…).
4. **Descargar** → "Calcular plan" → "Enviar a qBittorrent".
   - Los libros sueltos los baja **qBittorrent**.
   - Los libros que solo existen **dentro de paquetes .tar/.zip** gigantes los baja el **motor de
     piezas** de Last Shelf: pide solo las piezas del torrent donde está tu libro (no el paquete
     entero), lo saca, comprueba su md5 y sigue compartiendo esas piezas. Los otros libros que
     venían completos en esas piezas se guardan también, en la carpeta **Extras**.
   - **🌱 Adopta:** Last Shelf te sugiere libros de torrents casi muertos (de 1 a 3 seeders) de tamaño
     parecido a lo que bajas. Es opcional, pero así ayudas a que no se pierdan.
   - **💚 Dona espacio:** pones cuántos GB quieres prestar y Last Shelf elige torrents **completos** con
     pocos seeders que quepan. Para preservar, sirven más las copias completas que las piezas sueltas.
5. **Mis libros** → todo lo que tienes (de qBittorrent, del motor de piezas, lo donado y tus propias
   carpetas), en estantería o lista, con **lector integrado** (EPUB, PDF, CBZ, FB2, TXT, HTML,
   imágenes; también reconoce los archivos sin extensión) y "Mostrar en carpeta".

Viene en español, English y Português, con modo oscuro. Tus listas, reglas y ajustes se guardan
en `mis_datos/`, en tu PC.

## En un servidor o NAS (Docker)

```sh
cp .env.ejemplo .env      # pon tus contraseñas
docker compose up -d      # Last Shelf + qBittorrent
```
Ábrelo en `http://TU-SERVIDOR:8765`: pide el usuario y la contraseña del `.env`.
Si no usas Docker: `python3 lastshelf.py --host 0.0.0.0 --usuario yo --clave algo-largo`.

## El catálogo

El catálogo lo sirve el proyecto desde varios servidores. En **Ajustes → Servidor del catálogo**
se pueden poner varias direcciones separadas por espacios: si una no responde, Last Shelf usa la siguiente.

## Límites conocidos

- El catálogo viene del último volcado público de metadatos (2026-02-08). Lo que se añadió
  después aparece en `torrents.json`, pero sin ficha.
- Faltan las posiciones de los 33 paquetes de scihub de 2026.
- Para que el motor de piezas comparta, Last Shelf tiene que estar abierto (igual que qBittorrent).

## Contacto

Preguntas, prensa o avisos de seguridad: **thelastshelf@tutamail.com**

## Licencia y contribuir

El programa es software libre bajo la **AGPL-3.0** (ver `LICENSE`): puedes usarlo, estudiarlo,
cambiarlo y compartirlo, siempre que compartas tus cambios con la misma licencia.
¿Quieres ayudar (traducir, programar, probar)? Lee [`CONTRIBUIR.md`](CONTRIBUIR.md).

## Gracias 📚

A **Anna's Archive**, **Library Genesis**, **Z-Library**, **Sci-Hub** y a toda la gente que siembra.
Su trabajo y los datos que hicieron públicos hacen posible Last Shelf. No hablamos en su nombre.
