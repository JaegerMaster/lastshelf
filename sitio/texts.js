// The Last Shelf · landing: texts in every language · SPDX-License-Identifier: AGPL-3.0-or-later
addTexts({
  es: {
    "preservation.p":
      "Las bibliotecas comparten sus libros en paquetes grandes llamados torrents. Cuando se va la última persona que comparte uno, sus libros ya no se pueden bajar.",
    "stats.one": "de los torrents los comparte una sola persona.",
    "stats.few": "torrents tienen 3 personas o menos.",
    "stats.before": "El {d} eran {a}.",
    "stats.books": "libros los guardan las {p} personas que comparten con este programa.",
    "stats.hundred": "Si la biblioteca fueran 100 torrents",
    "stats.note": "Cada libro del estante es 1 de cada 100 torrents, contados en las últimas {h} horas.",
    "stats.nobody":
      "En la última revisión, nadie compartía {a} torrents. Ese número cambia mucho de una revisión a otra.",
    "people.0": "nadie",
    "people.1": "1 persona",
    "people.2": "2–3 personas",
    "people.4": "4 o más",
    story: "Las bibliotecas arden. Las copias sobreviven.",
    "story.p": "Un libro que solo existe en un lugar puede perderse en una noche.",
    "story.1.when": "Antigüedad",
    "story.1.title": "Alejandría",
    "story.1.p":
      "La biblioteca más famosa del mundo antiguo se perdió entre incendios, guerras y abandono. Los libros antiguos que aún podemos leer son los que alguien copió.",
    "story.2.when": "La era digital",
    "story.2.title": "Bibliotecas en la sombra",
    "story.2.p":
      "Gente voluntaria reunió millones de libros y artículos. Los publicó como torrents abiertos, para que ningún sitio web tuviera la única copia.",
    "story.3.when": "Hace poco",
    "story.3.title": "Los sitios se apagan",
    "story.3.p":
      "Se incautan dominios y se caen servidores. Los torrents siguen funcionando mientras haya gente compartiéndolos, pero juntos son demasiado grandes para una sola persona.",
    "story.4.when": "Ahora",
    "story.4.title": "The Last Shelf",
    "story.4.p":
      "Con este programa guardas los libros que te importan y compartes esos, mientras otras personas guardan otros.",
    title: "El último estante en pie.",
    intro:
      "Encuentra el libro que quieres y baja solo ese. Luego deja el programa abierto para que otra persona también pueda conseguirlo.",
    placeholder: "Título, autor o ISBN",
    get_app: "Descargar el programa",
    free: "Gratis y de código abierto, sin crear cuenta",
    how: "Cómo funciona",
    "how.1.title": "Busca",
    "how.1.p":
      "Busca entre 157 millones de libros y artículos. También puedes poner una regla, como todo lo de un autor.",
    "how.2.title": "Descarga",
    "how.2.p":
      "Recibes los libros que elegiste. Si uno está dentro de un paquete de varios terabytes, el programa baja solo las partes que lo contienen.",
    "how.3.title": "Lee y comparte",
    "how.3.p": "Lee tus libros en el programa. Mientras esté abierto, otras personas pueden bajarlos de ti.",
    preservation: "Algunos libros casi han desaparecido",
    "preservation.lend":
      "Si prestas 1 GB de disco, el programa lo llena con una parte que poca gente más guarda.",
    "preservation.map": "Ver todos los torrents en el mapa",
    download: "Descargar",
    "download.windows": "No hay que instalar nada. Queda junto al reloj y puede actualizarse solo.",
    "download.exe": "Descargar .exe",
    "download.source": "Necesita Python 3.9 a 3.13. Descomprímelo y ejecuta",
    "download.zip": "Descargar .tar.gz",
    "download.docker": "Para un servidor o NAS, con qBittorrent incluido. Pon tu contraseña y ejecuta",
    "download.guide": "Guía de instalación",
    verify: "Comprueba tu descarga",
    "verify.p":
      'Compilamos cada archivo <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/.forgejo/workflows/build.yml">en público</a> a partir del código fuente, y puedes leer <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/actions">los registros</a>. La huella de tu archivo debe coincidir con esta:',
    https: "¿Actualizas desde la 1.4.3 o anterior?",
    "https.p":
      "Si tu programa dice «falló la conexión segura (https)», tiene un error antiguo que también puede afectar al botón de actualizar. Baja aquí la última versión a mano.",
    faq: "Preguntas",
    "faq.1.q": "¿Son parte de Anna's Archive, LibGen o Z-Library?",
    "faq.1.a":
      "No, somos independientes y no hablamos en nombre de ninguna biblioteca. Solo usamos los metadatos y las listas de torrents que hicieron públicos.",
    "faq.2.q": "¿Alojan libros?",
    "faq.2.a":
      "No. Nuestros servidores solo tienen el catálogo, con los títulos, los autores y el torrent de cada archivo. Las personas se pasan los libros entre ellas por BitTorrent.",
    "faq.3.q": "¿Otras personas pueden ver mi IP?",
    "faq.3.a":
      "Sí. La ven las personas de las que bajas y con las que compartes, como en cualquier torrent. Según dónde vivas, quizá quieras usar una VPN. Eres responsable de lo que bajas.",
    "faq.4.q": "¿Qué manda el programa, y a quién?",
    "faq.4.a":
      "<p>Por defecto, solo habla con nuestro catálogo y nuestro sitio:</p><ul><li>Tus búsquedas. El catálogo no guarda direcciones IP.</li><li>Las huellas de tus archivos, para mostrar sus títulos y portadas.</li><li>Tus reglas y tus listas de libros que quieres y que no, cuando pides un plan de descarga. No se guardan.</li><li>Una consulta para saber si hay una versión nueva.</li></ul><p>Si usas Donar espacio, también manda qué torrents maneja Last Shelf, pero no lo demás de tu qBittorrent (antes de la 1.4.9, sí).</p><p>Si enciendes las estadísticas anónimas, cada 30 minutos manda cuánto compartes, qué piezas de torrent tienes y qué archivos coinciden con el catálogo, con un id al azar.</p>",
    "faq.5.q": "¿Puedo confiar en el .exe?",
    "faq.5.a":
      "Puedes comprobarlo tú. Lo compilamos en público a partir del código abierto y publicamos su huella. No pide permisos de administrador ni instala servicios. Windows puede avisar de «editor desconocido» porque aún no lo hemos firmado. Si prefieres no usarlo, están la versión de Python y Docker. Para quitarlo, borra su carpeta y %LOCALAPPDATA%\\TheLastShelf.",
    donate: "Apoya el proyecto",
    "donate.p":
      "El programa es gratis y lo seguirá siendo. Dejarlo abierto es la mejor forma de ayudar. Las donaciones solo pagan servidores, dominios y discos, y no desbloquean nada.",
    "donate.offline": "Las direcciones para donar vienen de nuestro catálogo, que ahora no responde.",
    copy: "Copiar",
    copied: "Copiado",
    open: "Abrir",
    "accounts.title": "Cuentas del mes",
    "accounts.total": "Total al mes",
    "accounts.covered": "Este mes va cubierto al {p} %",
    "guide.docker": "Instalar con Docker",
    "guide.docker.files": "Crea una carpeta y baja los dos archivos de configuración.",
    "guide.docker.password":
      "Abre <code>.env</code> y cambia <code>change-this-password</code> por tu propia contraseña. Deja <code>QBIT_PASSWORD</code> vacío: el programa descarga por su cuenta.",
    "guide.docker.start": "Arráncalo.",
    "guide.docker.open":
      "Abre <code>http://TU-SERVIDOR:8765</code>. El usuario es <code>lastshelf</code>, con la contraseña que elegiste.",
    "guide.docker.safety":
      "Úsalo en casa o por VPN. No abras el puerto 8765 a internet: la conexión no va cifrada.",
    "guide.docker.arm":
      "¿Raspberry Pi, Apple Silicon u otro equipo ARM? La imagen ya hecha es solo para Intel y AMD, así que constrúyela tú. Ejecuta esto en lugar del paso 1, y en el paso 3 usa docker compose up -d --build.",
    "guide.docker.trouble":
      "¿No arranca? El primer comando dice por qué. Si pone «Permission denied», ejecuta el segundo en Linux y arráncalo otra vez.",
    "guide.docker.update":
      "Para actualizar más adelante, ejecuta esto. En ARM, ejecuta git pull y repite el paso 3.",
    "guide.windows": "Instalar en Windows",
    "guide.windows.download":
      'Descarga <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">LastShelf.exe</a> y haz doble clic.',
    "guide.windows.warning":
      "Puede que Windows te avise, porque el archivo no está firmado. Compara su huella más abajo, en «Comprueba tu descarga». Si coincide, elige «Más información» y «Ejecutar de todas formas».",
    "guide.windows.open":
      "El programa se abre en tu navegador. Su icono queda junto al reloj: para cerrarlo, haz clic derecho y elige salir.",
    "guide.source": "Instalar en macOS o Linux",
    "guide.source.python":
      "Necesitas Python 3.9 a 3.13. Si solo tienes uno más nuevo, añade el 3.12, por ejemplo con <code>brew install python@3.12</code> en un Mac.",
    "guide.source.run":
      'Descarga el <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">.tar.gz</a>, abre una terminal en esa carpeta y ejecuta esto. La primera vez tarda un poco más.',
    "guide.source.open":
      "El programa se abre en tu navegador en <code>http://127.0.0.1:8765</code>. Pulsa Ctrl + C en la terminal para cerrarlo.",
  },
  de: {
    "preservation.p":
      "Bibliotheken teilen ihre Bücher in großen Paketen, den Torrents. Wenn die letzte Person geht, die eines davon teilt, lassen sich seine Bücher nicht mehr herunterladen.",
    "stats.one": "der Torrents werden nur von einer einzigen Person geteilt.",
    "stats.few": "Torrents haben höchstens 3 Personen.",
    "stats.before": "Am {d} waren es {a}.",
    "stats.books": "Bücher werden von den {p} Personen aufbewahrt, die mit dieser App teilen.",
    "stats.hundred": "Wenn die Bibliothek aus 100 Torrents bestünde",
    "stats.note": "Jedes Buch im Regal steht für 1 von 100 Torrents, gezählt über die letzten {h} Stunden.",
    "stats.nobody":
      "Bei der letzten Prüfung teilte niemand {a} Torrents. Diese Zahl schwankt stark von Prüfung zu Prüfung.",
    "people.0": "niemand",
    "people.1": "1 Person",
    "people.2": "2–3 Personen",
    "people.4": "4 oder mehr",
    story: "Bibliotheken brennen. Kopien überleben.",
    "story.p": "Ein Buch, das es nur an einem Ort gibt, kann in einer Nacht verloren gehen.",
    "story.1.when": "Antike",
    "story.1.title": "Alexandria",
    "story.1.p":
      "Die berühmteste Bibliothek der Antike ging durch Brände, Kriege und Vernachlässigung verloren. Die antiken Bücher, die wir noch lesen können, hat irgendwann jemand kopiert.",
    "story.2.when": "Das digitale Zeitalter",
    "story.2.title": "Schattenbibliotheken",
    "story.2.p":
      "Freiwillige haben Millionen Bücher und Artikel gesammelt. Sie haben sie als offene Torrents veröffentlicht, damit keine Website die einzige Kopie besitzt.",
    "story.3.when": "Vor Kurzem",
    "story.3.title": "Websites verschwinden",
    "story.3.p":
      "Domains werden beschlagnahmt, Server gehen offline. Die Torrents funktionieren weiter, solange Menschen sie teilen. Zusammen sind sie aber viel zu groß für eine einzelne Person.",
    "story.4.when": "Heute",
    "story.4.title": "The Last Shelf",
    "story.4.p":
      "Mit dieser App bewahrst du die Bücher auf, die dir wichtig sind, und teilst sie. Andere kümmern sich um andere Bücher.",
    title: "Das letzte Regal, das noch steht.",
    intro:
      "Finde das Buch, das du suchst, und lade nur dieses eine herunter. Lass die App danach offen, damit die nächste Person es auch bekommt.",
    placeholder: "Titel, Autor oder ISBN",
    get_app: "App herunterladen",
    free: "Kostenlos und Open Source, ohne Konto",
    how: "So funktioniert es",
    "how.1.title": "Finden",
    "how.1.p":
      "Durchsuche 157 Millionen Bücher und Artikel. Du kannst auch eine Regel festlegen, zum Beispiel alles von einem Autor.",
    "how.2.title": "Herunterladen",
    "how.2.p":
      "Du bekommst die Bücher, die du ausgewählt hast. Steckt eins in einem Archiv von mehreren Terabyte, lädt die App nur die Teile, in denen es liegt.",
    "how.3.title": "Lesen und teilen",
    "how.3.p":
      "Lies deine Bücher in der App. Solange sie offen ist, können andere sie von dir herunterladen.",
    preservation: "Manche Bücher sind fast verschwunden",
    "preservation.lend":
      "Wenn du 1 GB Speicher zur Verfügung stellst, füllt die App ihn mit einem Teil, den kaum jemand sonst aufbewahrt.",
    "preservation.map": "Alle Torrents auf der Karte ansehen",
    download: "Download",
    "download.windows":
      "Keine Installation nötig. Die App läuft neben der Uhr und kann sich selbst aktualisieren.",
    "download.exe": ".exe herunterladen",
    "download.source": "Braucht Python 3.9 bis 3.13. Entpacke die Datei und starte",
    "download.zip": ".tar.gz herunterladen",
    "download.docker": "Für Server oder NAS, qBittorrent ist dabei. Lege dein Passwort fest und starte",
    "download.guide": "Anleitung",
    verify: "Download überprüfen",
    "verify.p":
      'Wir bauen jede Datei <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/.forgejo/workflows/build.yml">öffentlich</a> aus dem Quellcode, und du kannst <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/actions">die Protokolle</a> lesen. Der Fingerabdruck deiner Datei sollte mit diesem übereinstimmen:',
    https: "Du hast noch Version 1.4.3 oder älter?",
    "https.p":
      "Wenn deine App „the secure connection (https) failed“ meldet, hat sie einen alten Fehler, der auch den Update-Knopf lahmlegen kann. Lade die neueste Version dann hier von Hand herunter.",
    faq: "Fragen",
    "faq.1.q": "Gehört ihr zu Anna's Archive, LibGen oder Z-Library?",
    "faq.1.a":
      "Nein, wir sind unabhängig und sprechen für keine Bibliothek. Wir nutzen nur die Metadaten und Torrent-Listen, die sie veröffentlicht haben.",
    "faq.2.q": "Liegen bei euch Bücher?",
    "faq.2.a":
      "Nein. Auf unseren Servern liegt nur der Katalog mit Titeln, Autoren und dem Torrent, in dem jede Datei steckt. Die Bücher schicken sich die Leute gegenseitig über BitTorrent.",
    "faq.3.q": "Können andere meine IP-Adresse sehen?",
    "faq.3.a":
      "Ja. Wie bei jedem Torrent ist sie für alle sichtbar, von denen du herunterlädst und mit denen du teilst. Je nachdem, wo du lebst, ist ein VPN sinnvoll. Du bist selbst dafür verantwortlich, was du herunterlädst.",
    "faq.4.q": "Was sendet die App, und an wen?",
    "faq.4.a":
      "<p>Standardmäßig spricht sie nur mit unserem Katalog und unserer Website:</p><ul><li>Deine Suchanfragen. Der Katalog speichert keine IP-Adressen.</li><li>Die Hashes deiner Dateien, um Titel und Cover anzuzeigen.</li><li>Deine Regeln und deine Listen mit Büchern, die du willst und nicht willst, wenn du einen Download-Plan anforderst. Sie werden nicht gespeichert.</li><li>Die Frage, ob es eine neue Version gibt.</li></ul><p>Wenn du „Donate space“ nutzt, sendet sie auch, welche Torrents Last Shelf verwaltet, aber nicht den Rest deines qBittorrent (vor 1.4.9 tat sie das).</p><p>Wenn du die anonymen Statistiken einschaltest, sendet sie alle 30 Minuten, wie viel du teilst, welche Torrent-Teile du hast und welche Dateien zum Katalog passen, zusammen mit einer zufälligen ID.</p>",
    "faq.5.q": "Kann ich der .exe vertrauen?",
    "faq.5.a":
      "Du kannst sie selbst prüfen. Wir bauen sie öffentlich aus dem offenen Quellcode und veröffentlichen ihren Fingerabdruck. Sie braucht keine Administratorrechte und installiert keine Dienste. Windows warnt eventuell vor einem unbekannten Herausgeber, weil wir sie noch nicht signiert haben. Wenn du sie lieber nicht ausführen willst, nimm die Python-Version oder Docker. Zum Entfernen löschst du ihren Ordner und %LOCALAPPDATA%\\TheLastShelf.",
    donate: "Das Projekt unterstützen",
    "donate.p":
      "Die App ist kostenlos und bleibt es. Am meisten hilfst du, wenn du sie offen lässt. Spenden bezahlen nur Server, Domains und Festplatten und schalten nichts frei.",
    "donate.offline": "Die Spendenadressen kommen aus unserem Katalog, der gerade nicht antwortet.",
    copy: "Kopieren",
    copied: "Kopiert",
    open: "Öffnen",
    "accounts.title": "Abrechnung des Monats",
    "accounts.total": "Gesamt pro Monat",
    "accounts.covered": "Dieser Monat ist zu {p} % gedeckt",
    "guide.docker": "Mit Docker einrichten",
    "guide.docker.files": "Lege einen Ordner an und lade die beiden Konfigurationsdateien.",
    "guide.docker.password":
      "Öffne <code>.env</code> und ersetze <code>change-this-password</code> durch dein eigenes Passwort. Lass <code>QBIT_PASSWORD</code> leer: Die App lädt selbst herunter.",
    "guide.docker.start": "Starte die App.",
    "guide.docker.open":
      "Öffne <code>http://DEIN-SERVER:8765</code>. Der Benutzer heißt <code>lastshelf</code>, dazu dein Passwort.",
    "guide.docker.safety":
      "Nutze die App zu Hause oder über ein VPN. Gib Port 8765 nicht im Internet frei, denn die Verbindung ist nicht verschlüsselt.",
    "guide.docker.arm":
      "Raspberry Pi, Apple Silicon oder ein anderer ARM-Rechner? Das fertige Image gibt es nur für Intel und AMD. Baue es deshalb selbst: Führe das hier statt Schritt 1 aus und nimm in Schritt 3 docker compose up -d --build.",
    "guide.docker.trouble":
      "Startet nicht? Der erste Befehl zeigt, warum. Steht dort „Permission denied“, führe unter Linux den zweiten aus und starte neu.",
    "guide.docker.update":
      "Zum Aktualisieren führst du das hier aus. Auf ARM nimmst du git pull und wiederholst Schritt 3.",
    "guide.windows": "Unter Windows einrichten",
    "guide.windows.download":
      'Lade <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">LastShelf.exe</a> herunter und öffne sie mit einem Doppelklick.',
    "guide.windows.warning":
      "Vielleicht warnt dich Windows, weil die Datei nicht signiert ist. Vergleiche ihren Fingerabdruck weiter unten bei „Download überprüfen“. Stimmt er überein, wähle „Weitere Informationen“ und „Trotzdem ausführen“.",
    "guide.windows.open":
      "Die App öffnet sich im Browser. Ihr Symbol bleibt neben der Uhr. Zum Beenden klickst du es mit rechts an.",
    "guide.source": "Unter macOS oder Linux einrichten",
    "guide.source.python":
      "Du brauchst Python 3.9 bis 3.13. Hast du nur eine neuere Version, installiere 3.12 dazu, auf dem Mac zum Beispiel mit <code>brew install python@3.12</code>.",
    "guide.source.run":
      'Lade die <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">.tar.gz</a> herunter, öffne in dem Ordner ein Terminal und gib das ein. Der erste Start dauert etwas länger.',
    "guide.source.open":
      "Die App öffnet sich im Browser unter <code>http://127.0.0.1:8765</code>. Mit Strg + C im Terminal beendest du sie.",
  },
  pt: {
    "preservation.p":
      "As bibliotecas compartilham seus livros em pacotes grandes chamados torrents. Quando a última pessoa que compartilha um deles sai, os livros não podem mais ser baixados.",
    "stats.one": "dos torrents são compartilhados por uma única pessoa.",
    "stats.few": "torrents têm 3 pessoas ou menos.",
    "stats.before": "Em {d} eram {a}.",
    "stats.books": "livros são guardados pelas {p} pessoas que compartilham com este programa.",
    "stats.hundred": "Se a biblioteca fossem 100 torrents",
    "stats.note": "Cada livro da estante é 1 em cada 100 torrents, contados nas últimas {h} horas.",
    "stats.nobody":
      "Na última verificação, ninguém compartilhava {a} torrents. Esse número muda muito de uma verificação para outra.",
    "people.0": "ninguém",
    "people.1": "1 pessoa",
    "people.2": "2–3 pessoas",
    "people.4": "4 ou mais",
    story: "Bibliotecas queimam. Cópias sobrevivem.",
    "story.p": "Um livro que só existe em um lugar pode se perder em uma noite.",
    "story.1.when": "Antiguidade",
    "story.1.title": "Alexandria",
    "story.1.p":
      "A biblioteca mais famosa do mundo antigo se perdeu entre incêndios, guerras e abandono. Os livros antigos que ainda podemos ler são os que alguém copiou.",
    "story.2.when": "A era digital",
    "story.2.title": "Bibliotecas-sombra",
    "story.2.p":
      "Voluntários reuniram milhões de livros e artigos. Eles os publicaram como torrents abertos, para que nenhum site tivesse a única cópia.",
    "story.3.when": "Recentemente",
    "story.3.title": "Os sites se apagam",
    "story.3.p":
      "Domínios são apreendidos e servidores caem. Os torrents continuam funcionando enquanto houver gente compartilhando, mas juntos são grandes demais para uma pessoa só.",
    "story.4.when": "Agora",
    "story.4.title": "The Last Shelf",
    "story.4.p":
      "Com este programa você guarda os livros que importam para você e compartilha esses, enquanto outras pessoas guardam outros.",
    title: "A última estante de pé.",
    intro:
      "Encontre o livro que você quer e baixe só esse. Depois deixe o programa aberto para que outra pessoa também possa consegui-lo.",
    placeholder: "Título, autor ou ISBN",
    get_app: "Baixar o programa",
    free: "Grátis e de código aberto, sem criar conta",
    how: "Como funciona",
    "how.1.title": "Busque",
    "how.1.p":
      "Busque entre 157 milhões de livros e artigos. Você também pode criar uma regra, como tudo de um autor.",
    "how.2.title": "Baixe",
    "how.2.p":
      "Você recebe os livros que escolheu. Se um deles está dentro de um pacote de vários terabytes, o programa baixa só as partes que o contêm.",
    "how.3.title": "Leia e compartilhe",
    "how.3.p":
      "Leia seus livros no programa. Enquanto ele estiver aberto, outras pessoas podem baixá-los de você.",
    preservation: "Alguns livros quase desapareceram",
    "preservation.lend":
      "Se você emprestar 1 GB de disco, o programa o preenche com uma parte que pouca gente mais guarda.",
    "preservation.map": "Ver todos os torrents no mapa",
    download: "Baixar",
    "download.windows": "Não precisa instalar nada. Fica ao lado do relógio e pode se atualizar sozinho.",
    "download.exe": "Baixar .exe",
    "download.source": "Precisa de Python 3.9 a 3.13. Descompacte e execute",
    "download.zip": "Baixar .tar.gz",
    "download.docker": "Para um servidor ou NAS, com qBittorrent incluído. Defina sua senha e execute",
    "download.guide": "Guia de instalação",
    verify: "Confira seu download",
    "verify.p":
      'Compilamos cada arquivo <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/.forgejo/workflows/build.yml">em público</a> a partir do código-fonte, e você pode ler <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/actions">os registros</a>. A impressão digital do seu arquivo deve ser igual a esta:',
    https: "Atualizando da 1.4.3 ou anterior?",
    "https.p":
      "Se o seu programa diz «a conexão segura (https) falhou», ele tem um erro antigo que também pode afetar o botão de atualizar. Baixe aqui a última versão manualmente.",
    faq: "Perguntas",
    "faq.1.q": "Vocês fazem parte do Anna's Archive, LibGen ou Z-Library?",
    "faq.1.a":
      "Não, somos independentes e não falamos em nome de nenhuma biblioteca. Só usamos os metadados e as listas de torrents que elas tornaram públicos.",
    "faq.2.q": "Vocês hospedam livros?",
    "faq.2.a":
      "Não. Nossos servidores só têm o catálogo, com os títulos, os autores e o torrent de cada arquivo. As pessoas passam os livros umas às outras por BitTorrent.",
    "faq.3.q": "Outras pessoas podem ver meu IP?",
    "faq.3.a":
      "Sim. As pessoas de quem você baixa e com quem compartilha podem vê-lo, como em qualquer torrent. Dependendo de onde você mora, talvez queira usar uma VPN. Você é responsável pelo que baixa.",
    "faq.4.q": "O que o programa envia, e para quem?",
    "faq.4.a":
      "<p>Por padrão, ele só fala com nosso catálogo e nosso site:</p><ul><li>Suas buscas. O catálogo não guarda endereços IP.</li><li>As impressões digitais dos seus arquivos, para mostrar títulos e capas.</li><li>Suas regras e suas listas de livros que quer e que não quer, quando você pede um plano de download. Elas não são guardadas.</li><li>Uma consulta para saber se há uma versão nova.</li></ul><p>Se você usa Doar espaço, ele também envia quais torrents o Last Shelf cuida, mas não o resto do seu qBittorrent (antes da 1.4.9, enviava).</p><p>Se você ligar as estatísticas anônimas, a cada 30 minutos ele envia quanto você compartilha, quais peças de torrent tem e quais arquivos conferem com o catálogo, com um id aleatório.</p>",
    "faq.5.q": "Posso confiar no .exe?",
    "faq.5.a":
      "Você mesmo pode conferir. Nós o compilamos em público a partir do código aberto e publicamos sua impressão digital. Não pede administrador nem instala serviços. O Windows pode avisar de «editor desconhecido» porque ainda não o assinamos. Se preferir não usá-lo, há a versão em Python e o Docker. Para remover, apague a pasta dele e %LOCALAPPDATA%\\TheLastShelf.",
    donate: "Apoie o projeto",
    "donate.p":
      "O programa é grátis e vai continuar sendo. Deixá-lo aberto é a melhor forma de ajudar. As doações só pagam servidores, domínios e discos, e não desbloqueiam nada.",
    "donate.offline": "Os endereços para doação vêm do nosso catálogo, que não está respondendo agora.",
    copy: "Copiar",
    copied: "Copiado",
    open: "Abrir",
    "accounts.title": "Contas do mês",
    "accounts.total": "Total por mês",
    "accounts.covered": "Este mês está coberto em {p} %",
    "guide.docker": "Instalar com Docker",
    "guide.docker.files": "Crie uma pasta e baixe os dois arquivos de configuração.",
    "guide.docker.password":
      "Abra <code>.env</code> e troque <code>change-this-password</code> pela sua própria senha. Deixe <code>QBIT_PASSWORD</code> vazio: o app baixa sozinho.",
    "guide.docker.start": "Inicie.",
    "guide.docker.open":
      "Abra <code>http://SEU-SERVIDOR:8765</code>. O usuário é <code>lastshelf</code>, com a senha que você escolheu.",
    "guide.docker.safety":
      "Use em casa ou por VPN. Não abra a porta 8765 para a internet: a conexão não é criptografada.",
    "guide.docker.arm":
      "Raspberry Pi, Apple Silicon ou outro computador ARM? A imagem pronta é só para Intel e AMD, então construa a sua. Execute isto no lugar do passo 1 e, no passo 3, use docker compose up -d --build.",
    "guide.docker.trouble":
      "Não inicia? O primeiro comando mostra o motivo. Se aparecer “Permission denied”, execute o segundo no Linux e inicie de novo.",
    "guide.docker.update":
      "Para atualizar depois, execute isto. Em ARM, execute git pull e repita o passo 3.",
    "guide.windows": "Instalar no Windows",
    "guide.windows.download":
      'Baixe o <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">LastShelf.exe</a> e clique duas vezes.',
    "guide.windows.warning":
      "O Windows pode avisar, porque o arquivo não é assinado. Compare a impressão digital mais abaixo, em “Confira seu download”. Se for igual, escolha “Mais informações” e “Executar assim mesmo”.",
    "guide.windows.open":
      "O app abre no seu navegador. O ícone fica ao lado do relógio: para fechar, clique nele com o botão direito e escolha sair.",
    "guide.source": "Instalar no macOS ou Linux",
    "guide.source.python":
      "Você precisa do Python 3.9 a 3.13. Se só tiver um mais novo, adicione o 3.12, por exemplo com <code>brew install python@3.12</code> no Mac.",
    "guide.source.run":
      'Baixe o <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">.tar.gz</a>, abra um terminal nessa pasta e execute isto. A primeira vez demora um pouco mais.',
    "guide.source.open":
      "O app abre no navegador em <code>http://127.0.0.1:8765</code>. Pressione Ctrl + C no terminal para parar.",
  },
  en: {
    "stats.one": "of torrents are shared by just one person.",
    "stats.few": "torrents have 3 people or fewer.",
    "stats.before": "On {d} it was {a}.",
    "stats.books": "books are kept by the {p} people sharing with this app.",
    "stats.hundred": "If the library were 100 torrents",
    "stats.note": "Each book on the shelf is 1 in 100 torrents, counted over the last {h} hours.",
    "stats.nobody":
      "At the last check, nobody was sharing {a} torrents. That number changes a lot from one check to the next.",
    "people.0": "nobody",
    "people.1": "1 person",
    "people.2": "2–3 people",
    "people.4": "4 or more",
    placeholder: "Title, author or ISBN",
    copy: "Copy",
    copied: "Copied",
    open: "Open",
    "accounts.title": "This month's accounts",
    "accounts.total": "Total per month",
    "accounts.covered": "This month is {p}% covered",
  },
});
