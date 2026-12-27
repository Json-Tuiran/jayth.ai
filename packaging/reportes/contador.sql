-- Contador anónimo de la web (base de datos D1 del puente). Una fila por día y por cosa contada; nada sobre personas.
CREATE TABLE IF NOT EXISTS contador (
  dia   TEXT NOT NULL,               -- 2026-12-26 (hora de Colombia)
  que   TEXT NOT NULL,               -- visita, origen, sistema, pais o descarga
  valor TEXT NOT NULL,               -- es, youtube, windows, CO, mac-apple…
  n     INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (dia, que, valor)
);
