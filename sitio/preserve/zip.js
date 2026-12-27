// The Last Shelf · a .zip made in the browser, without compression · SPDX-License-Identifier: AGPL-3.0-or-later

const CRC_TABLE = Uint32Array.from({ length: 256 }, (_, value) => {
  for (let i = 0; i < 8; i++) value = value & 1 ? (value >>> 1) ^ 0xedb88320 : value >>> 1;
  return value;
});
function crc32(bytes) {
  let crc = -1;
  for (const byte of bytes) crc = CRC_TABLE[(crc ^ byte) & 255] ^ (crc >>> 8);
  return ~crc >>> 0;
}
/** Little-endian numbers: each one is [value, how many bytes]. */
function littleEndian(...numbers) {
  return Uint8Array.from(
    numbers.flatMap(([value, size]) => Array.from({ length: size }, (_, i) => (value >>> (8 * i)) & 255)),
  );
}

/** `files` is [{name, bytes}]. shortcut: no ZIP64, so under 4 GB and 65,535 files; .torrent files are far smaller. */
function zip(files) {
  const parts = [],
    index = [];
  let offset = 0,
    indexSize = 0;
  for (const { name, bytes } of files) {
    const title = new TextEncoder().encode(name);
    // version, names in UTF-8, no compression, time, date (1 January 1980), checksum, sizes, length of the name, no extra
    const common = [[20, 2], [0x800, 2], [0, 2], [0, 2], [33, 2], [crc32(bytes), 4]]; // prettier-ignore
    common.push([bytes.length, 4], [bytes.length, 4], [title.length, 2], [0, 2]);
    parts.push(littleEndian([0x04034b50, 4], ...common), title, bytes);
    index.push(littleEndian([0x02014b50, 4], [20, 2], ...common, [0, 2], [0, 2], [0, 2], [0, 4], [offset, 4]), title);
    offset += 30 + title.length + bytes.length;
    indexSize += 46 + title.length;
  }
  const count = [files.length, 2];
  const end = littleEndian([0x06054b50, 4], [0, 2], [0, 2], count, count, [indexSize, 4], [offset, 4], [0, 2]);
  return new Blob([...parts, ...index, end], { type: "application/zip" });
}
