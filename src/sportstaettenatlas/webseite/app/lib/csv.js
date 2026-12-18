// CSV zum Herunterladen (Semikolon, UTF-8 mit BOM – so öffnet Excel Umlaute richtig).
// Text, der mit = + - @ beginnt (außer Zahlen), bekommt ein ' davor: Excel würde ihn sonst als
// Formel ausführen (CSV-Injection), und Namen kommen aus öffentlichen Vorschlägen
const FORMEL = /^[=+\-@\t\r]/, ZAHL = /^[-+]?\d[\d.,]*$/;
export function csvText(zeilen) {
  const feld = v => {
    let t = String(v ?? "");
    if (typeof v === "string" && FORMEL.test(t) && !ZAHL.test(t)) t = "'" + t;
    return /[;"\r\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
  };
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
