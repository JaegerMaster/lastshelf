// The Last Shelf · setup guides: texts in every language · SPDX-License-Identifier: AGPL-3.0-or-later
addTexts({
  es: {
    title: "La app de The Last Shelf",
    intro: "Una app para las dos cosas: baja libros sueltos y mantiene vivos otros con el espacio que prestas.",
    "how.4.title": "Preserva",
    "download.docker": "Siempre encendido, para un servidor o NAS. Incluye qBittorrent.",
    guide: "Instálala paso a paso",
    how: "Qué hace la app",
    "how.1.title": "Busca",
    "how.1.p":
      "Busca entre 157 millones de libros y artículos. También puedes poner una regla, como todo lo de un autor.",
    "how.2.title": "Descarga",
    "how.2.p":
      "Recibes los libros que elegiste. Si uno está dentro de un paquete de varios terabytes, el programa baja solo las partes que lo contienen.",
    "how.3.title": "Lee y comparte",
    "how.3.p": "Lee tus libros en el programa. Mientras esté abierto, otras personas pueden bajarlos de ti.",
    "preservation.lend":
      "Si prestas 1 GB de disco, el programa lo llena con una parte que poca gente más guarda.",
    download: "Consigue la app",
    "download.windows": "No hay que instalar nada. Queda junto al reloj y puede actualizarse solo.",
    "download.exe": "Descargar .exe",
    "download.source": "Necesita Python 3.9 a 3.13 y un comando en la terminal.",
    "download.zip": "Descargar .tar.gz",
    "download.guide": "Guía de instalación",
    systems: "Elige dónde quieres usarlo.",
    more: "Conviene saber",
    verify: "Comprueba tu descarga",
    "verify.p":
      'Compilamos cada archivo <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/.forgejo/workflows/build.yml">en público</a> a partir del código fuente, y puedes leer <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/actions">los registros</a>. La huella de tu archivo debe coincidir con esta:',
    https: "¿Actualizas desde la 1.4.3 o anterior?",
    "https.p":
      "Si tu programa dice «falló la conexión segura (https)», tiene un error antiguo que también puede afectar al botón de actualizar. Baja aquí la última versión a mano.",
    "faq.4.a":
      "<p>Por defecto, solo habla con nuestro catálogo y nuestro sitio:</p><ul><li>Tus búsquedas. El catálogo no guarda direcciones IP.</li><li>Las huellas de tus archivos, para mostrar sus títulos y portadas.</li><li>Tus reglas y tus listas de libros que quieres y que no, cuando pides un plan de descarga. No se guardan.</li><li>Una consulta para saber si hay una versión nueva.</li></ul><p>Si usas Donar espacio, también manda qué torrents maneja Last Shelf, pero no lo demás de tu qBittorrent (antes de la 1.4.9, sí).</p><p>Si enciendes las estadísticas anónimas, cada 30 minutos manda cuánto compartes, qué piezas de torrent tienes y qué archivos coinciden con el catálogo, con un id al azar.</p>",
    "faq.5.q": "¿Puedo confiar en el .exe?",
    "faq.5.a":
      "Puedes comprobarlo tú. Lo compilamos en público a partir del código abierto y publicamos su huella. No pide permisos de administrador ni instala servicios. Windows puede avisar de «editor desconocido» porque aún no lo hemos firmado. Si prefieres no usarlo, están la versión de Python y Docker. Para quitarlo, borra su carpeta y %LOCALAPPDATA%\\TheLastShelf.",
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
    "guide.windows.download":
      'Descarga <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">LastShelf.exe</a> y haz doble clic.',
    "guide.windows.warning":
      "Puede que Windows te avise, porque el archivo no está firmado. Compara su huella más abajo, en «Comprueba tu descarga». Si coincide, elige «Más información» y «Ejecutar de todas formas».",
    "guide.windows.open":
      "El programa se abre en tu navegador. Su icono queda junto al reloj: para cerrarlo, haz clic derecho y elige salir.",
    "guide.source.python":
      "Necesitas Python 3.9 a 3.13. Si solo tienes uno más nuevo, añade el 3.12, por ejemplo con <code>brew install python@3.12</code> en un Mac.",
    "guide.source.run":
      'Descarga el <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">.tar.gz</a>, abre una terminal en esa carpeta y ejecuta esto. La primera vez tarda un poco más.',
    "guide.source.open":
      "El programa se abre en tu navegador en <code>http://127.0.0.1:8765</code>. Pulsa Ctrl + C en la terminal para cerrarlo.",
    "faq.4.q": "¿Qué manda el programa, y a quién?",
  },
  de: {
    title: "Die App von The Last Shelf",
    intro: "Eine App für beides: Sie lädt einzelne Bücher herunter und hält mit dem Speicherplatz, den du gibst, andere am Leben.",
    "how.4.title": "Bewahren",
    "download.docker": "Immer an, für einen Server oder ein NAS. qBittorrent ist dabei.",
    guide: "Schritt für Schritt einrichten",
    how: "Was die App kann",
    "how.1.title": "Finden",
    "how.1.p":
      "Durchsuche 157 Millionen Bücher und Artikel. Du kannst auch eine Regel festlegen, zum Beispiel alles von einem Autor.",
    "how.2.title": "Herunterladen",
    "how.2.p":
      "Du bekommst die Bücher, die du ausgewählt hast. Steckt eins in einem Archiv von mehreren Terabyte, lädt die App nur die Teile, in denen es liegt.",
    "how.3.title": "Lesen und teilen",
    "how.3.p":
      "Lies deine Bücher in der App. Solange sie offen ist, können andere sie von dir herunterladen.",
    "preservation.lend":
      "Wenn du 1 GB Speicher zur Verfügung stellst, füllt die App ihn mit einem Teil, den kaum jemand sonst aufbewahrt.",
    download: "Hol dir die App",
    "download.windows":
      "Keine Installation nötig. Die App läuft neben der Uhr und kann sich selbst aktualisieren.",
    "download.exe": ".exe herunterladen",
    "download.source": "Braucht Python 3.9 bis 3.13 und einen Befehl im Terminal.",
    "download.zip": ".tar.gz herunterladen",
    "download.guide": "Anleitung",
    systems: "Wähle, wo du sie nutzen willst.",
    more: "Gut zu wissen",
    verify: "Download überprüfen",
    "verify.p":
      'Wir bauen jede Datei <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/.forgejo/workflows/build.yml">öffentlich</a> aus dem Quellcode, und du kannst <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/actions">die Protokolle</a> lesen. Der Fingerabdruck deiner Datei sollte mit diesem übereinstimmen:',
    https: "Du hast noch Version 1.4.3 oder älter?",
    "https.p":
      "Wenn deine App „the secure connection (https) failed“ meldet, hat sie einen alten Fehler, der auch den Update-Knopf lahmlegen kann. Lade die neueste Version dann hier von Hand herunter.",
    "faq.4.a":
      "<p>Standardmäßig spricht sie nur mit unserem Katalog und unserer Website:</p><ul><li>Deine Suchanfragen. Der Katalog speichert keine IP-Adressen.</li><li>Die Hashes deiner Dateien, um Titel und Cover anzuzeigen.</li><li>Deine Regeln und deine Listen mit Büchern, die du willst und nicht willst, wenn du einen Download-Plan anforderst. Sie werden nicht gespeichert.</li><li>Die Frage, ob es eine neue Version gibt.</li></ul><p>Wenn du „Donate space“ nutzt, sendet sie auch, welche Torrents Last Shelf verwaltet, aber nicht den Rest deines qBittorrent (vor 1.4.9 tat sie das).</p><p>Wenn du die anonymen Statistiken einschaltest, sendet sie alle 30 Minuten, wie viel du teilst, welche Torrent-Teile du hast und welche Dateien zum Katalog passen, zusammen mit einer zufälligen ID.</p>",
    "faq.5.q": "Kann ich der .exe vertrauen?",
    "faq.5.a":
      "Du kannst sie selbst prüfen. Wir bauen sie öffentlich aus dem offenen Quellcode und veröffentlichen ihren Fingerabdruck. Sie braucht keine Administratorrechte und installiert keine Dienste. Windows warnt eventuell vor einem unbekannten Herausgeber, weil wir sie noch nicht signiert haben. Wenn du sie lieber nicht ausführen willst, nimm die Python-Version oder Docker. Zum Entfernen löschst du ihren Ordner und %LOCALAPPDATA%\\TheLastShelf.",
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
    "guide.windows.download":
      'Lade <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">LastShelf.exe</a> herunter und öffne sie mit einem Doppelklick.',
    "guide.windows.warning":
      "Vielleicht warnt dich Windows, weil die Datei nicht signiert ist. Vergleiche ihren Fingerabdruck weiter unten bei „Download überprüfen“. Stimmt er überein, wähle „Weitere Informationen“ und „Trotzdem ausführen“.",
    "guide.windows.open":
      "Die App öffnet sich im Browser. Ihr Symbol bleibt neben der Uhr. Zum Beenden klickst du es mit rechts an.",
    "guide.source.python":
      "Du brauchst Python 3.9 bis 3.13. Hast du nur eine neuere Version, installiere 3.12 dazu, auf dem Mac zum Beispiel mit <code>brew install python@3.12</code>.",
    "guide.source.run":
      'Lade die <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">.tar.gz</a> herunter, öffne in dem Ordner ein Terminal und gib das ein. Der erste Start dauert etwas länger.',
    "guide.source.open":
      "Die App öffnet sich im Browser unter <code>http://127.0.0.1:8765</code>. Mit Strg + C im Terminal beendest du sie.",
    "faq.4.q": "Was sendet die App, und an wen?",
  },
  pt: {
    title: "O app do The Last Shelf",
    intro: "Um app para as duas coisas: baixa livros avulsos e mantém outros vivos com o espaço que você empresta.",
    "how.4.title": "Preserve",
    "download.docker": "Sempre ligado, para um servidor ou NAS. Já vem com o qBittorrent.",
    guide: "Instale passo a passo",
    how: "O que o app faz",
    "how.1.title": "Busque",
    "how.1.p":
      "Busque entre 157 milhões de livros e artigos. Você também pode criar uma regra, como tudo de um autor.",
    "how.2.title": "Baixe",
    "how.2.p":
      "Você recebe os livros que escolheu. Se um deles está dentro de um pacote de vários terabytes, o programa baixa só as partes que o contêm.",
    "how.3.title": "Leia e compartilhe",
    "how.3.p":
      "Leia seus livros no programa. Enquanto ele estiver aberto, outras pessoas podem baixá-los de você.",
    "preservation.lend":
      "Se você emprestar 1 GB de disco, o programa o preenche com uma parte que pouca gente mais guarda.",
    download: "Baixe o app",
    "download.windows": "Não precisa instalar nada. Fica ao lado do relógio e pode se atualizar sozinho.",
    "download.exe": "Baixar .exe",
    "download.source": "Precisa de Python 3.9 a 3.13 e de um comando no terminal.",
    "download.zip": "Baixar .tar.gz",
    "download.guide": "Guia de instalação",
    systems: "Escolha onde quer usar.",
    more: "Bom saber",
    verify: "Confira seu download",
    "verify.p":
      'Compilamos cada arquivo <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/src/branch/main/.forgejo/workflows/build.yml">em público</a> a partir do código-fonte, e você pode ler <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/actions">os registros</a>. A impressão digital do seu arquivo deve ser igual a esta:',
    https: "Atualizando da 1.4.3 ou anterior?",
    "https.p":
      "Se o seu programa diz «a conexão segura (https) falhou», ele tem um erro antigo que também pode afetar o botão de atualizar. Baixe aqui a última versão manualmente.",
    "faq.4.a":
      "<p>Por padrão, ele só fala com nosso catálogo e nosso site:</p><ul><li>Suas buscas. O catálogo não guarda endereços IP.</li><li>As impressões digitais dos seus arquivos, para mostrar títulos e capas.</li><li>Suas regras e suas listas de livros que quer e que não quer, quando você pede um plano de download. Elas não são guardadas.</li><li>Uma consulta para saber se há uma versão nova.</li></ul><p>Se você usa Doar espaço, ele também envia quais torrents o Last Shelf cuida, mas não o resto do seu qBittorrent (antes da 1.4.9, enviava).</p><p>Se você ligar as estatísticas anônimas, a cada 30 minutos ele envia quanto você compartilha, quais peças de torrent tem e quais arquivos conferem com o catálogo, com um id aleatório.</p>",
    "faq.5.q": "Posso confiar no .exe?",
    "faq.5.a":
      "Você mesmo pode conferir. Nós o compilamos em público a partir do código aberto e publicamos sua impressão digital. Não pede administrador nem instala serviços. O Windows pode avisar de «editor desconhecido» porque ainda não o assinamos. Se preferir não usá-lo, há a versão em Python e o Docker. Para remover, apague a pasta dele e %LOCALAPPDATA%\\TheLastShelf.",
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
    "guide.windows.download":
      'Baixe o <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">LastShelf.exe</a> e clique duas vezes.',
    "guide.windows.warning":
      "O Windows pode avisar, porque o arquivo não é assinado. Compare a impressão digital mais abaixo, em “Confira seu download”. Se for igual, escolha “Mais informações” e “Executar assim mesmo”.",
    "guide.windows.open":
      "O app abre no seu navegador. O ícone fica ao lado do relógio: para fechar, clique nele com o botão direito e escolha sair.",
    "guide.source.python":
      "Você precisa do Python 3.9 a 3.13. Se só tiver um mais novo, adicione o 3.12, por exemplo com <code>brew install python@3.12</code> no Mac.",
    "guide.source.run":
      'Baixe o <a href="https://git.thelastshelf.org/thelastshelf/lastshelf/releases/latest">.tar.gz</a>, abra um terminal nessa pasta e execute isto. A primeira vez demora um pouco mais.',
    "guide.source.open":
      "O app abre no navegador em <code>http://127.0.0.1:8765</code>. Pressione Ctrl + C no terminal para parar.",
    "faq.4.q": "O que o programa envia, e para quem?",
  },
});
