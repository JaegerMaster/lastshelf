<p align="center"><img src="assets/banner.svg" alt="The Last Shelf: guarda lo que lees, comparte lo que guardas" width="100%"></p>

<p align="center">
  <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest"><img alt="Latest version" src="https://img.shields.io/gitea/v/release/thelastshelf/lastshelf?gitea_url=https%3A%2F%2Fgit.thelastshelf.org&label=version&color=f59e0b"></a>
  <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/LICENSE"><img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-3b82f6"></a>
  <img alt="Windows · Linux · macOS · Docker" src="https://img.shields.io/badge/runs%20on-Windows%20·%20Linux%20·%20macOS%20·%20Docker-555">
  <img alt="English · Español · Português" src="https://img.shields.io/badge/UI-EN%20·%20ES%20·%20PT-10b981">
</p>

<p align="center">
  <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest"><b>⬇ Descargar</b></a> ·
  <a href="https://thelastshelf.org"><b>🌐 Página</b></a> ·
  <a href="https://thelastshelf.org/community/"><b>💬 Comunidad</b></a> ·
  <a href="#-apoya-el-proyecto"><b>💜 Apoyar</b></a>
  <br><sub><a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/README.md">English</a> · <b>Español</b></sub>
</p>

---

**Buscas libros como en una biblioteca, eliges exactamente los que quieres y The Last Shelf baja
solo esos archivos de los torrents públicos de libros.** Los lees en el lector integrado y los
sigues compartiendo para que nunca desaparezcan. Cada persona que guarda y comparte un libro es una
copia más que sobrevive: *el último estante en pie.*

<p align="center"><img src="assets/screenshots/library.jpg" alt="Mis libros" width="880"></p>

## ✨ Qué hace

<table>
<tr>
<td width="50%" valign="top">

### 🎯 Solo lo que eliges
Marca libros con **Quiero**, toma *todo de este autor* o escribe **reglas** (idioma, formato, saga,
editorial, año, tamaño…). Se bajan solo esos archivos, nunca el torrent entero.

</td>
<td width="50%" valign="top">

### 🧩 Libros dentro de paquetes gigantes
Algunos libros solo existen dentro de paquetes `.tar` de varios terabytes. El **motor de piezas** pide
al enjambre solo las piezas de tu libro, comprueba su md5 y las comparte. Un libro de un paquete de
3 TB ≈ 256 MB.

</td>
</tr>
<tr>
<td valign="top">

### 📖 Una biblioteca en tu computadora
Vista de estante o lista con portadas, filtros y un lector de EPUB, PDF, CBZ, FB2, TXT, HTML e
imágenes. Reconoce hasta archivos sin extensión.

</td>
<td valign="top">

### 🌱 Mantén vivos los libros
**Adoptar** sugiere libros de torrents casi muertos; **Donar espacio** le da a cada persona un bloque
distinto de ~1 GB de los torrents más raros (o torrents enteros si caben), así muchos discos chicos
cubren todo. **Lo que guardo** lista cada pieza que guardas para la biblioteca, con un enlace que abre el
[mapa de torrents](https://thelastshelf.org/map/) justo ahí (sales como «anonymous» salvo que elijas lo contrario).

</td>
</tr>
<tr>
<td valign="top">

### 💬 Comunidad, sin cuentas
Comenta cualquier libro y avisa de archivos malos (no abre, no es el libro, datos mal, malware…).
Eliges un apodo y te llevas un token: **sin correo ni contraseña.** Foro en
[thelastshelf.org/community](https://thelastshelf.org/community/).

</td>
<td valign="top">

### 🔒 Tuyo y privado
Tus listas y ajustes se guardan en tu computadora: el catálogo recibe tus reglas y listas solo para armar un plan, y
no las guarda. Sin cuentas, sin rastreo, sin anuncios. Las estadísticas
anónimas vienen apagadas; tú decides si las enciendes en Ajustes; con ellas encendidas también cuentan los torrents de la
biblioteca que ya compartías en qBittorrent por tu cuenta. Se reconocen en tu computadora y lo demás nunca se manda. Para ponerles título y portada, el programa le pregunta
al catálogo por tus archivos usando su huella.
Español, English y Português; modo claro y oscuro.

</td>
</tr>
</table>

## 🔄 Cómo funciona

```mermaid
flowchart LR
    A["🔎 Buscar<br>157M registros"] --> B["✅ Elegir<br>libros o reglas"]
    B --> C["🧮 Buscar fuentes<br>qué torrents, qué archivos"]
    C --> D["⬇ Motor propio o qBittorrent<br>solo esos archivos"]
    C --> E["🧩 Motor de piezas<br>libros dentro de paquetes"]
    D --> F["📖 Leer<br>y seguir compartiendo"]
    E --> F
```

El catálogo vive en los servidores del proyecto (con espejos), así que nadie tiene que bajarlo: el
programa le pregunta qué es cada libro y en qué torrent está, y luego lo baja con su motor
propio, o con tu qBittorrent si lo prefieres.

## 🖼️ Por dentro

<table>
  <tr>
    <td><img src="assets/screenshots/search.jpg" alt="Buscar"></td>
    <td><img src="assets/screenshots/book.jpg" alt="Ficha del libro"></td>
  </tr>
  <tr><td align="center"><b>Buscar</b></td><td align="center"><b>Ficha del libro</b></td></tr>
  <tr>
    <td><img src="assets/screenshots/library.jpg" alt="Mis libros"></td>
    <td><img src="assets/screenshots/download.jpg" alt="Bajando y compartiendo"></td>
  </tr>
  <tr><td align="center"><b>Mis libros</b></td><td align="center"><b>Bajando y compartiendo</b></td></tr>
</table>

## 🚀 Empezar

No hay que instalar nada más: el programa baja y comparte solo. ¿Ya usas
**[qBittorrent](https://www.qbittorrent.org/) 4.5+**? Activa su interfaz web (Herramientas → Opciones → **Interfaz web**)
y el programa lo usará; tú eliges en **Ajustes**.

| | Cómo | |
|---|---|---|
| 🪟 **Windows** | Baja `LastShelf.exe` y dale doble clic. No necesita Python. | [Descargar](https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest) |
| 🐍 **Sin el .exe** (Windows, Linux, macOS) | Python 3.9 a 3.13, descomprime y abre `LastShelf.bat` (Windows) o `./lastshelf.sh`. La primera vez instala `libtorrent` solo. | [.tar.gz / .zip](https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest) |
| 🐳 **Docker · NAS** | `docker compose up -d` levanta The Last Shelf **y** qBittorrent, con contraseña. | [Abajo](#-docker) |

Se abre en tu navegador en http://127.0.0.1:8765. Después:

1. **Buscar** y marca libros con **Quiero**, o pon **Reglas**.
2. **Descargas** → *Buscar fuentes* → *Bajar N libros*.
3. Lee y organiza todo en **Mis libros**.

En Windows no tiene ventana, solo un icono junto al reloj: un clic abre la página, y clic derecho → **Cerrar** lo
cierra. **Ajustes → Segundo plano** puede abrirlo al encender la computadora (viene apagado).

**Actualizaciones.** Cuando hay una versión nueva te avisa. `LastShelf.exe` puede actualizarse solo: baja la nueva de
Releases, compara su SHA-256 y se vuelve a abrir. Tus libros y ajustes se quedan. El aviso se apaga en **Ajustes**.
Casi siempre cambia solo el programa de adentro, no `LastShelf.exe`, así que el que bajes puede ser de una versión
anterior: la primera vez que lo abres se pone al día.

### 📖 Calibre

En **Ajustes → Carpeta para Calibre**, elige una carpeta vacía. La app deja ahí, una sola vez, una copia de cada libro
terminado que pediste. En Calibre elige esa misma carpeta en *Preferencias → Añadir libros → Adición automática*, acepta
su aviso, y cierra y abre Calibre. Borra lo que toma de esa carpeta, pero solo toma la copia, y tú sigues compartiendo el
original. Nunca le des a Calibre tu carpeta de descargas.

### 🐳 Docker

```sh
cp .env.example .env      # pon tus contraseñas
docker compose up -d      # The Last Shelf + qBittorrent, ya conectados
```

Abre `http://TU-SERVIDOR:8765`; pide el usuario y la contraseña del `.env`. La imagen se compila en
público: `docker pull git.thelastshelf.org/thelastshelf/lastshelf:latest`.

## 🔏 Compilado en público: comprueba tu descarga

Cada archivo de [Releases](https://git.thelastshelf.org/thelastshelf/lastshelf/releases) lo genera el [flujo público](.forgejo/workflows/build.yml)
de este repositorio a partir del código etiquetado, nunca en la computadora de alguien. Cada versión
trae la SHA-256 de sus archivos y el enlace a su registro de compilación. En Windows:

```bat
certutil -hashfile LastShelf.exe SHA256
```

El programa no pide permisos de administrador, no instala servicios, solo habla con el catálogo, este
repositorio (para ver si hay versión nueva), la red de torrents y tu qBittorrent si lo usas. Para quitarlo, borra su
carpeta y `%LOCALAPPDATA%\TheLastShelf`, donde el .exe desempaca sus archivos.

**¿Qué trae el .exe?** Un [lanzador pequeño](windows/launcher.c) y un zip común con Python, libtorrent y los archivos de
este repositorio tal cual. Puedes abrirlo con 7-Zip y comparar. El mismo código siempre da el mismo .exe.

**¿Tu antivirus se queja?** El .exe no está firmado, y algunos antivirus desconfían de cualquier programa nuevo sin
firma. Comprueba su SHA-256, o ábrelo desde el código: es el mismo programa.

## 🗂️ El catálogo

Lo sirve el proyecto desde varios espejos. En **Ajustes → Servidor del catálogo** puedes poner varias
direcciones separadas por espacios: si una no responde, se usa la siguiente.

**Límites conocidos:** el catálogo viene del último volcado público de metadatos (2026-02-08), así
que los archivos posteriores salen sin ficha; faltan las posiciones de los 33 paquetes de scihub de
2026; el motor de piezas comparte mientras The Last Shelf está abierto.

> **Proyecto independiente.** The Last Shelf no forma parte de Anna's Archive, Library Genesis,
> Z-Library, Sci-Hub ni de ninguna otra biblioteca, y no habla en su nombre. No aloja libros: solo
> usa los metadatos y la lista de torrents que esas bibliotecas hicieron públicos. Cada quien baja y
> comparte por BitTorrent bajo su propia responsabilidad. Al compartir, tu IP es visible para el
> resto del enjambre, como con cualquier torrent.

## 🤝 Contribuir

Traducciones, pruebas, código y documentación son bienvenidos. Lee [CONTRIBUIR.md](CONTRIBUIR.md),
pregunta en la [comunidad](https://thelastshelf.org/community/) o abre un issue.

## 💜 Apoya el proyecto

Gratis para siempre: sin pagos, sin cuentas, sin velocidad de pago. La donación más valiosa es
**dejar el programa abierto compartiendo**. Para ayudar con servidores y discos, las direcciones
para donar están en [thelastshelf.org](https://thelastshelf.org/#support) y en el enlace 💜 del programa.

## 📬 Contacto

Preguntas, prensa o reportes de seguridad: **thelastshelf@qrypty.com**

## 📜 Licencia

[AGPL-3.0-or-later](LICENSE): úsalo, estúdialo, cámbialo y compártelo, siempre que compartas tus
cambios con la misma licencia.

## 📚 Gracias

A **Anna's Archive**, **Library Genesis**, **Z-Library**, **Sci-Hub** y a todos los que comparten.
Su trabajo y los datos que hicieron públicos hacen posible The Last Shelf. No hablamos en su nombre.
