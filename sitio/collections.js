// The Last Shelf · landing and torrent map: what the collections are called and what is in them · SPDX-License-Identifier: AGPL-3.0-or-later

addTexts({
  en: {
    "shared_by.0": "Nobody is sharing it right now.",
    "shared_by.1": "Only 1 person is sharing it.",
    "shared_by.many": "{n} people are sharing it.",
    "kind.comics": "Comics",
    "kind.magazines": "Magazines and newspapers",
    "kind.papers": "Scientific papers and journals",
    "kind.theses": "Theses",
    "kind.chinese": "Chinese books, mostly academic",
    "kind.fiction": "Fiction",
    "kind.nonfiction": "Non-fiction and textbooks",
    "kind.standards": "Technical standards",
    "kind.books": "Books of every kind",
    "kind.data": "Data about books, not the books themselves",
    "kind.uploads": "Books and documents that volunteers collected",
    "kind.other": "Books and documents",
  },
  es: {
    "shared_by.0": "Ahora mismo nadie lo comparte.",
    "shared_by.1": "Solo 1 persona lo comparte.",
    "shared_by.many": "{n} personas lo comparten.",
    "kind.comics": "Cómics",
    "kind.magazines": "Revistas y periódicos",
    "kind.papers": "Artículos y revistas científicas",
    "kind.theses": "Tesis",
    "kind.chinese": "Libros chinos, sobre todo académicos",
    "kind.fiction": "Ficción",
    "kind.nonfiction": "No ficción y libros de texto",
    "kind.standards": "Normas técnicas",
    "kind.books": "Libros de todo tipo",
    "kind.data": "Datos sobre libros, no los libros",
    "kind.uploads": "Libros y documentos que reunió gente voluntaria",
    "kind.other": "Libros y documentos",
  },
  de: {
    "shared_by.0": "Gerade teilt ihn niemand.",
    "shared_by.1": "Nur 1 Person teilt ihn.",
    "shared_by.many": "{n} Personen teilen ihn.",
    "kind.comics": "Comics",
    "kind.magazines": "Zeitschriften und Zeitungen",
    "kind.papers": "Wissenschaftliche Artikel und Fachzeitschriften",
    "kind.theses": "Abschlussarbeiten",
    "kind.chinese": "Chinesische Bücher, vor allem Fachliteratur",
    "kind.fiction": "Romane und Erzählungen",
    "kind.nonfiction": "Sach- und Lehrbücher",
    "kind.standards": "Technische Normen",
    "kind.books": "Bücher aller Art",
    "kind.data": "Daten über Bücher, nicht die Bücher selbst",
    "kind.uploads": "Bücher und Dokumente, die Freiwillige gesammelt haben",
    "kind.other": "Bücher und Dokumente",
  },
  pt: {
    "shared_by.0": "Ninguém está compartilhando agora.",
    "shared_by.1": "Só 1 pessoa compartilha.",
    "shared_by.many": "{n} pessoas compartilham.",
    "kind.comics": "Quadrinhos",
    "kind.magazines": "Revistas e jornais",
    "kind.papers": "Artigos e revistas científicas",
    "kind.theses": "Teses",
    "kind.chinese": "Livros chineses, na maioria acadêmicos",
    "kind.fiction": "Ficção",
    "kind.nonfiction": "Não ficção e livros didáticos",
    "kind.standards": "Normas técnicas",
    "kind.books": "Livros de todo tipo",
    "kind.data": "Dados sobre livros, não os livros",
    "kind.uploads": "Livros e documentos reunidos por gente voluntária",
    "kind.other": "Livros e documentos",
  },
});

const sharedBy = (people) =>
  t("shared_by." + (people <= 0 ? 0 : people === 1 ? 1 : "many"), { n: num(people) });

const KNOWN_NAMES = {
  duxiu: "DuXiu",
  hathitrust: "HathiTrust",
  ia: "Internet Archive",
  ia2_acsmpdf: "Internet Archive (PDF)",
  zlib: "Z-Library",
  zlib3: "Z-Library 3",
  scihub: "Sci-Hub",
  aa_misc_data: "Misc data",
};
/** aacid/upload_files_r_journals → R journals */
function collectionName(path) {
  const id = path
    .split("/")
    .pop()
    .replace(/^upload_files_/, "")
    .replace(/_files$/, "");
  if (KNOWN_NAMES[id]) return KNOWN_NAMES[id];
  const name = id
    .replace(/^libgen_(li|rs)_/, "libgen.$1 ")
    .replace("academia_edu", "academia.edu")
    .replace("non_fic", "non-fiction")
    .replace(/fic$/, "fiction")
    .replace("standarts", "standards")
    .replace(/_/g, " ");
  return name[0].toUpperCase() + name.slice(1);
}
const shortName = (path) =>
  String(path || "")
    .split("/")
    .pop()
    .replace(/\.torrent$/, "")
    .replace(/annas_archive_(data|meta)__aacid__/, "");

// the first one that matches the path of the collection
const KINDS = [
  ["data", /metadata|misc_data|mirror|worldcat|gbooks/],
  ["comics", /comics|manga|hentai/],
  ["magazines", /magazines|magzdb|newsarch/],
  ["theses", /theses/],
  ["papers", /scihub|academia_edu|r_journals|nexus|_acm$|elsevier|pdcnet/],
  ["chinese", /duxiu|chinese/],
  ["nonfiction", /non_fic/],
  ["fiction", /_fic/],
  ["standards", /standarts/],
  ["books", /zlib|\/ia2?_|\/ia$|hathi/],
  ["uploads", /upload_files_/],
];
const kindId = (path) => KINDS.find(([, pattern]) => pattern.test(path))?.[0] || "other";
const kindOf = (path) => t("kind." + kindId(path));

// shortcut: only the name of the collection says it, as the catalog does not mark adult books; change it when it does
const isAdult = (path) => /hentai|adult|erotic|porn/i.test(path);
