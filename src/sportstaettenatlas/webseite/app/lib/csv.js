// CSV zum Herunterladen (Semikolon, UTF-8 mit BOM – so öffnet Excel Umlaute richtig).
export function csvText(zeilen) {
  const feld = v => { const t = String(v ?? ""); return /[;"\r\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
  return zeilen.map(z => z.map(feld).join(";")).join("\r\n");
}
// zeilen: Kopf und Zeilen als Listen von Werten
export function ladeCsv(dateiname, zeilen) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob(["﻿" + csvText(zeilen)], { type: "text/csv;charset=utf-8" }));
  a.download = dateiname;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
