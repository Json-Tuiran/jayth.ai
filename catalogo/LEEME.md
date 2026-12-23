# Catálogo de componentes

Jayth lee este archivo (`componentes.json`, rama `main`) una vez por semana. Desde Ajustes › Actualizaciones también
se puede leer en cualquier momento. Sirve para ofrecer versiones nuevas de lo que usa por dentro sin publicar una
versión de Jayth. Solo contiene datos: ni órdenes ni argumentos para ejecutar. Jayth valida cada entrada y descarta
las que no entiende.

## Qué se puede poner

- `imagen`, `voz` y `memoria`: modelos nuevos. Si llevan `"reemplaza": ["id-anterior"]`, son la versión nueva de ese
  modelo: a quien lo tenga instalado se le ofrece actualizar, y la anterior se conserva o se borra según su ajuste.
  Cada archivo lleva:
  - `repo`: repositorio de Hugging Face;
  - `file`: ruta dentro del repositorio;
  - `size`: tamaño exacto en bytes;
  - `sha256`: huella del archivo.

  Una descarga que no coincide con el tamaño y la huella se rechaza.
- `musica` y `dictado`: igual, con el `repo` una sola vez. En `musica`, `max_seconds` es la canción más larga que admite el
  modelo (si falta, 360 s); en `imagen`, `max_side` es el lado mayor en píxeles.
- `min_app`: la versión mínima de Jayth que sabe usar ese modelo. Las versiones anteriores lo ignoran.
- `paquetes`: versiones probadas de los entornos de Python. Los nombres son `faster-whisper`, `kokoro-onnx`, `pandas`
  y los demás paquetes de esos entornos. Jayth solo ofrece actualizar un entorno a la versión que fija aquí.
- `motores` → `evitar`: compilaciones de llama.cpp o de stable-diffusion.cpp que no se deben ofrecer, por ejemplo
  porque rompen algún modelo. De los motores siempre se ofrece la última compilación oficial que lleve un día
  publicada y no esté en esta lista.

## Ejemplo de entrada

```json
"voz": [{
  "id": "zonos3-v2", "name": "ZONOS3 v2 (Zyphra)", "license": "Apache-2.0", "min_app": "0.11.0",
  "reemplaza": ["zonos3"], "repo": "ggml-org/ZONOS3-v2-GGUF",
  "files": [{"file": "ZONOS3-v2-Q8_0.gguf", "size": 123, "sha256": "<64 hex>"},
            {"file": "mmproj-ZONOS3-v2-F32.gguf", "size": 456, "sha256": "<64 hex>"}],
  "clone": true, "design": false, "speed": true, "voices": ["Ximena_es_F_1", "Rodrigo_es_M_1"],
  "about": {"es": "Voces más naturales…", "en": "More natural voices…"}
}]
```

# Lista corta de modelos

`modelos.json` son los modelos de texto que el asistente recomienda (★), uno o dos por tamaño. Jayth lee este archivo al
buscar modelos y usa el más nuevo entre él y el que trae dentro, así que al cambiarlo hay que poner la `fecha` del día.
De cada modelo:

- `repo`: repositorio de Hugging Face con los GGUF;
- `params` y `active`: parámetros en total y activos por palabra (`active` solo en los modelos por expertos, MoE);
- `q4`: bytes de la variante Q4 (la suma, si va en varios archivos);
- `vision`, `audio`, `ctx`, `created`: lo que admite, su contexto y su fecha de salida.

Solo entran modelos que sepan usar herramientas. Una entrada que no se entiende se descarta y las demás siguen valiendo.

Antes de publicar un cambio, comprueba los dos archivos con `python tests/test_componentes.py`.
