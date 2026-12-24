// Liest die Fälle aus firmware/test/kompakt_probe.cpp und vergleicht sie mit dem Entpacker der Webseite
const fs = require('fs'), vm = require('vm'), path = require('path');
const C = vm.runInThisContext('(()=>{' + fs.readFileSync(path.join(__dirname, '../web/core.js'), 'utf8') + ';return{entpacke,CRC16,INV}})()');
const b = fs.readFileSync(process.argv[2]); let o = 0, faelle = 0, werte = 0;
while (o < b.length) {
  const n = b.readUInt16LE(o); o += 2; const lies = () => { const a = []; for (let i = 0; i < n; i++, o += 2) a.push(b.readUInt16LE(o)); return a; }, soll = [lies(), lies()], len = b.readUInt32LE(o); o += 4;
  const d = new Uint8Array(b.subarray(o, o + len)); o += len; const ist = [new Uint16Array(n).fill(C.INV), new Uint16Array(n).fill(C.INV)];
  let c = 0xFFFF; for (const x of [...d.subarray(0, 10), ...d.subarray(12)]) c = (c << 8 ^ C.CRC16[(c >> 8 ^ x) & 255]) & 0xFFFF;
  if (c !== (d[10] | d[11] << 8) || (d[8] | d[9] << 8) !== len - 12) { console.log('Prüfsumme oder Länge falsch, Fall', faelle); process.exit(1); }
  C.entpacke(d, 12, n, ist[0], ist[1], 0);
  for (let k = 0; k < 2; k++) for (let i = 0; i < n; i++) if (ist[k][i] !== soll[k][i]) { console.log('Fall', faelle, 'Kanal', k, 'Stelle', i, ist[k][i], 'statt', soll[k][i]); process.exit(1); }
  faelle++; werte += 2 * n;
}
console.log(`${faelle} Stücke, ${werte} Werte bitgenau gleich`);
